"""Builds data/areas.json: favelas (red) and districts with many phone robberies (yellow).

Run: pip install pyshp shapely && python3 tools/build_areas.py

Red, favelas: those in Greater São Paulo with more than 10,000 residents (2022 Census). The residents come from
IBGE's list of the 20 largest favelas in the state, published by Jornal de Brasília on 8 Nov 2024, and the outlines
from IBGE's census map. The list also has Vila Esperança, which the census map places in Cubatão, outside Greater São Paulo.

Red, zones: Cracolândia and Glicério have no official border. ZONES holds a rough shape of each, and the result is
every census block whose middle falls inside it, so the edges follow real streets.

Yellow: outlines are the city's administrative districts from OpenStreetMap (ODbL), read from Nominatim, one request every 2 seconds.
Police districts have no public outlines there, so each count is shown on the city district its police station serves. That is approximate.
A district is in when its police district recorded at least as many phone robberies as Santa Cecília (358),
or when it is in the ten neighborhoods with the most phone robberies.
"""
import collections, json, math, pathlib, tempfile, time, urllib.parse, urllib.request, zipfile
import shapefile
from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.ops import unary_union

OUT = pathlib.Path(__file__).parent.parent / "data" / "areas.json"
SSP = "January to June 2026"      # Metrópoles, 11 Aug 2026, from SSP-SP records per police district
SDP = "2026"                      # Instituto Sou da Paz ranking per neighborhood, from SSP-SP records, Gazeta Brasil, 21 Dec 2026

# code in the census map: residents
FAVELAS = {
    "35503080492": 58_527,  # Paraisópolis, São Paulo
    "35503080012": 55_583,  # Heliópolis, São Paulo
    "35487080070": 28_466,  # Vila São Pedro, São Bernardo do Campo
    "35294010007": 26_835,  # Chafik / Macuco, Mauá
    "35294010003": 26_046,  # Jardim Oratório, Mauá
    "35503081076": 20_513,  # Jardim Nova Harmonia, São Paulo
    "35503080338": 18_217,  # Vila Jacuí AB, São Paulo
    "35503080782": 17_952,  # Cantinho do Céu / Parque Eucalipto, São Paulo
    "35503080828": 16_739,  # Jardim Felicidade / Jova Rura, São Paulo
    "35503081093": 16_553,  # Recanto do Paraiso / Recanto Dos Humildes I / Cptm Recanto, São Paulo
    "35503080752": 15_485,  # Safira, São Paulo
    "35478090061": 12_342,  # Complexo CDHU, Santo André
    "35503082071": 12_309,  # Parque das Flores / Jardim Continental / COHAB, São Paulo
    "35503080518": 12_224,  # Santa Terezinha, São Paulo
    "35503080362": 11_911,  # Jardim Colombo, São Paulo
    "35344010144": 10_182,  # Colinas d'Oeste, Osasco
}
ZONE_DISTRICTS = {"Sé", "República", "Santa Cecília", "Bom Retiro", "Brás", "Liberdade", "Cambuci"}
ZONES = {
    "Cracolândia": ("Open drug use and street robbery. Avoid it, above all at night.",
                    [(-46.6500, -23.5372), (-46.6440, -23.5312), (-46.6350, -23.5353), (-46.6350, -23.5385), (-46.6388, -23.5412), (-46.6430, -23.5405)]),
    "Glicério": ("Car windows smashed in traffic, and street theft. Avoid walking here, and keep your phone away from the car window.",
                 [(-46.6312, -23.5425), (-46.6265, -23.5425), (-46.6235, -23.5590), (-46.6300, -23.5600), (-46.6318, -23.5530)]),
}
CENSUS = "https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/setores/shp/UF/SP_setores_CD2022.zip"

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


def red_areas():
    """[(properties, shape)] for the favelas and the zones."""
    folder = pathlib.Path(tempfile.gettempdir()) / "sp-census"
    folder.mkdir(exist_ok=True)
    if not (folder / "sp.zip").exists():
        urllib.request.urlretrieve(CENSUS, folder / "sp.zip")
    zipfile.ZipFile(folder / "sp.zip").extractall(folder)
    sectors = shapefile.Reader(str(folder / "SP_setores_CD2022.shp"), encoding="utf-8")
    block = lambda i: shape(sectors.shape(i).__geo_interface__).buffer(0)
    parts, info = collections.defaultdict(list), {}
    rough = {name: Polygon(corners) for name, (_, corners) in ZONES.items()}
    for i, r in enumerate(sectors.iterRecords()):
        if r["CD_FCU"] in FAVELAS:
            parts[r["CD_FCU"]].append(block(i))
            info[r["CD_FCU"]] = {"name": r["NM_FCU"].strip().replace("Jova Rura", "Jova Rural"), "city": r["NM_MUN"], "residents": FAVELAS[r["CD_FCU"]]}
        if r["NM_MUN"] == "São Paulo" and r["NM_DIST"] in ZONE_DISTRICTS:
            b = block(i)
            for name, z in rough.items():
                if z.contains(b.representative_point()):
                    parts[name].append(b)
                    info[name] = {"name": name, "why": ZONES[name][0]}
    assert len(parts) == len(FAVELAS) + len(ZONES)
    return [(info[k], tidy(unary_union(v))) for k, v in parts.items()]


def tidy(g, gap=0.00005):
    """Close hairline gaps between blocks and drop slivers under about 1,000 square metres."""
    g = g.buffer(gap).buffer(-gap)
    return MultiPolygon([p for p in getattr(g, "geoms", [g]) if p.area > 9e-8])


def main(outlines=None):
    red = red_areas()
    painted = unary_union([g for _, g in red])
    yellow = []
    for name, (count, police, period) in YELLOW.items():
        g = shape((outlines or {}).get(name) or outline(name)).buffer(0)
        # Cut out the red, so the two colours never mix.
        yellow.append({"name": name, "robberies": count, "police": police, "period": period, "shape": polygons(mapping(tidy(g.difference(painted))))})
    data = {"red": [{**p, "shape": polygons(mapping(g))} for p, g in red], "yellow": yellow}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
