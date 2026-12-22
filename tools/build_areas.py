"""Builds data/areas.json: favelas (red) and districts with many phone robberies (yellow).

Run: pip install pyshp shapely && python3 tools/build_areas.py

Red: IBGE's 2022 Census map of favelas and urban communities, in the 39 cities of Greater São Paulo.
IBGE splits each favela into census sectors. Those with fewer than MIN_SECTORS are left out as too small.
The outlines are from 2022, so later removals or growth don't show.

Yellow: outlines are the city's administrative districts from OpenStreetMap (ODbL), read from Nominatim, one request every 2 seconds.
Police districts have no public outlines there, so each count is shown on the city district its police station serves. That is approximate.
A district is in when its police district recorded at least as many phone robberies as Santa Cecília (358),
or when it is in the ten neighborhoods with the most phone robberies.
"""
import collections, json, math, pathlib, tempfile, time, urllib.parse, urllib.request, zipfile
import shapefile
from shapely.geometry import mapping, shape
from shapely.ops import unary_union

OUT = pathlib.Path(__file__).parent.parent / "data" / "areas.json"
SSP = "January to June 2026"      # Metrópoles, 11 Aug 2026, from SSP-SP records per police district
SDP = "2026"                      # Instituto Sou da Paz ranking per neighborhood, from SSP-SP records, Gazeta Brasil, 21 Dec 2026

MIN_SECTORS = 3
GONE = {("Do Moinho", "São Paulo")}  # last house demolished in September 2026
CENSUS = "https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/setores/shp/UF/SP_setores_CD2022.zip"
CITIES = set("Arujá|Barueri|Biritiba Mirim|Biritiba-Mirim|Caieiras|Cajamar|Carapicuíba|Cotia|Diadema|Embu das Artes|Embu-Guaçu|Ferraz de Vasconcelos|Francisco Morato|Franco da Rocha|Guararema|Guarulhos|Itapecerica da Serra|Itapevi|Itaquaquecetuba|Jandira|Juquitiba|Mairiporã|Mauá|Mogi das Cruzes|Osasco|Pirapora do Bom Jesus|Poá|Ribeirão Pires|Rio Grande da Serra|Salesópolis|Santa Isabel|Santana de Parnaíba|Santo André|São Bernardo do Campo|São Caetano do Sul|São Lourenço da Serra|São Paulo|Suzano|Taboão da Serra|Vargem Grande Paulista".split("|"))

# district: (phone robberies, police district, period)
YELLOW = {
    "Pinheiros": (1209, "Pinheiros", SSP), "Capão Redondo": (1168, "Capão Redondo", SSP),
    "Campo Limpo": (848, "Campo Limpo", SSP), "Jardim São Luís": (830, "Parque Santo Antônio", SSP),
    "Perdizes": (675, "Perdizes", SSP), "Santo Amaro": (666, "Santo Amaro", SSP),
    "Consolação": (642, "Consolação", SSP), "Sé": (579, "Sé", SSP),
    "Jardim Ângela": (577, "Jardim Herculano", SSP), "Pari": (491, "Pari", SSP),
    "Itaim Bibi": (489, "Monções", SSP), "Vila Mariana": (430, "Vila Clementino", SSP),
    "Lapa": (412, "Lapa", SSP), "Brás": (390, "Brás", SSP),
    "Jardim Paulista": (379, "Jardins", SSP), "Campo Belo": (375, "Campo Belo", SSP),
    "Santa Cecília": (358, "Santa Cecília", SSP),
    "República": (881, None, SDP), "Bela Vista": (816, None, SDP),
}


def simplify(ring, tol=0.00012):
    """Douglas-Peucker, about 13 m."""
    def run(a):
        if len(a) < 3:
            return a
        (x0, y0), (x1, y1) = a[0], a[-1]
        n = math.hypot(x1 - x0, y1 - y0)
        d = [abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / n if n else math.hypot(x - x0, y - y0) for x, y in a]
        i = max(range(len(a)), key=d.__getitem__)
        return run(a[:i + 1])[:-1] + run(a[i:]) if d[i] > tol else [a[0], a[-1]]
    return [[round(x, 5), round(y, 5)] for x, y in run([p[:2] for p in ring])]


def polygons(g):
    parts = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    return [[r for r in map(simplify, p) if len(r) > 3] for p in parts]


def outline(name):
    q = {"q": f"Distrito {name}, São Paulo", "format": "jsonv2", "polygon_geojson": 1, "limit": 10,
         "viewbox": "-47.0,-23.3,-46.1,-24.0", "bounded": 1, "countrycodes": "br"}
    req = urllib.request.Request("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(q), headers={"User-Agent": "map-prototype"})
    hits = json.load(urllib.request.urlopen(req, timeout=30))
    time.sleep(2)
    return next(h for h in hits if h["category"] == "boundary" and "Polygon" in h["geojson"]["type"])["geojson"]


def favelas():
    folder = pathlib.Path(tempfile.gettempdir()) / "sp-census"
    folder.mkdir(exist_ok=True)
    if not (folder / "sp.zip").exists():
        urllib.request.urlretrieve(CENSUS, folder / "sp.zip")
    zipfile.ZipFile(folder / "sp.zip").extractall(folder)
    sectors = shapefile.Reader(str(folder / "SP_setores_CD2022.shp"), encoding="utf-8")
    groups = collections.defaultdict(list)
    for i, r in enumerate(sectors.iterRecords()):
        if r["CD_FCU"] and r["NM_MUN"] in CITIES:
            groups[r["CD_FCU"], r["NM_FCU"], r["NM_MUN"]].append(i)
    out = []
    for (_, name, city), ids in sorted(groups.items()):
        if len(ids) >= MIN_SECTORS and (name.strip(), city) not in GONE:
            area = unary_union([shape(sectors.shape(i).__geo_interface__).buffer(0) for i in ids])
            out.append({"name": name.strip(), "city": city, "shape": polygons(mapping(area))})
    return out


def main(outlines=None):
    yellow = [{"name": n, "robberies": c, "police": p, "period": t, "shape": polygons((outlines or {}).get(n) or outline(n))}
              for n, (c, p, t) in YELLOW.items()]
    OUT.write_text(json.dumps({"red": favelas(), "yellow": yellow}, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
