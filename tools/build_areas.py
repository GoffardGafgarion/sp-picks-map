"""Builds data/areas.json: favelas (red) and districts with many phone robberies (yellow).

Run: pip install pyshp shapely && python3 tools/build_areas.py

Red, favelas: IBGE's 2022 Census map often splits one large favela into several small ones with their own names. So favelas up
to GAP metres apart in Greater São Paulo count as one group, and a group is in when it adds up to MIN_BLOCKS census blocks.
The cutoff is the size of Parque das Flores, one of IBGE's 20 largest favelas in the state. LISTED holds the one favela on
that list that is still smaller. The narrow space between the
favelas of a group is painted too, so the group reads as one place.
ADDED holds places Gigico pointed out that the rule misses, with a wider gap.

Red, zones: Cracolândia and Glicério have no official border. ZONES holds a rough shape of each, and the result is
every census block whose middle falls inside it, so the edges follow real streets.

Yellow: districts with at least as many phone robberies per square kilometre as Santa Cecília.
Outlines are the city's administrative districts from OpenStreetMap (ODbL), read from Nominatim, one request every 2 seconds.
Police districts have no public outlines there, so each count is divided by the area of the city district its police
station serves. That is approximate. FINE holds the areas Gigico drew as fine on 22 Dec 2026: they are never yellow,
and a district mostly inside them is left out whole.
"""
import collections, json, math, pathlib, tempfile, time, urllib.parse, urllib.request, zipfile
import shapefile
from shapely import STRtree, affinity
from shapely.geometry import MultiPolygon, Polygon, mapping, shape
from shapely.ops import unary_union

OUT = pathlib.Path(__file__).parent.parent / "data" / "areas.json"
SSP = "January to June 2026"      # Metrópoles, 11 Aug 2026, from SSP-SP records per police district
SDP = "2026"                      # Instituto Sou da Paz ranking per neighborhood, from SSP-SP records, Gazeta Brasil, 21 Dec 2026

GAP = 60          # metres between favelas of one group
MIN_BLOCKS = 24   # Parque das Flores
LISTED = {"Jardim Colombo"}  # 11,911 residents in 15 blocks
ADDED = {"Santo Estevan": 200}  # between Jardim Jabaquara and Vila Campestre: small favelas in a row
CITIES = set("Arujá|Barueri|Biritiba Mirim|Caieiras|Cajamar|Carapicuíba|Cotia|Diadema|Embu das Artes|Embu-Guaçu|Ferraz de Vasconcelos|Francisco Morato|Franco da Rocha|Guararema|Guarulhos|Itapecerica da Serra|Itapevi|Itaquaquecetuba|Jandira|Juquitiba|Mairiporã|Mauá|Mogi das Cruzes|Osasco|Pirapora do Bom Jesus|Poá|Ribeirão Pires|Rio Grande da Serra|Salesópolis|Santa Isabel|Santana de Parnaíba|Santo André|São Bernardo do Campo|São Caetano do Sul|São Lourenço da Serra|São Paulo|Suzano|Taboão da Serra|Vargem Grande Paulista".split("|"))
GONE = {("Do Moinho", "São Paulo")}  # last house demolished in September 2026
ZONE_DISTRICTS = {"Sé", "República", "Santa Cecília", "Bom Retiro", "Brás", "Liberdade", "Cambuci"}
ZONES = {
    "Cracolândia": ("Open drug use and street robbery. Avoid it, above all at night.",
                    [(-46.6500, -23.5372), (-46.6440, -23.5312), (-46.6350, -23.5353), (-46.6350, -23.5385), (-46.6388, -23.5412), (-46.6430, -23.5405)]),
    "Glicério": ("Car windows smashed in traffic, and street theft. Avoid walking here, and keep your phone away from the car window.",
                 [(-46.6312, -23.5425), (-46.6265, -23.5425), (-46.6235, -23.5590), (-46.6300, -23.5600), (-46.6318, -23.5530)]),
}
CENSUS = "https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/setores/shp/UF/SP_setores_CD2022.zip"

FINE = [
    [(-46.6924, -23.5477), (-46.6882, -23.5479), (-46.6831, -23.5489), (-46.6793, -23.5497), (-46.6776, -23.5513), (-46.6759, -23.5548), (-46.6739, -23.5589), (-46.6709, -23.5587), (-46.6665, -23.5566), (-46.6626, -23.5557), (-46.6598, -23.5562), (-46.6570, -23.5584), (-46.6525, -23.5620), (-46.6481, -23.5651), (-46.6447, -23.5691), (-46.6411, -23.5722), (-46.6334, -23.5750), (-46.6331, -23.5778), (-46.6303, -23.5788), (-46.6275, -23.5780), (-46.6208, -23.5785), (-46.6141, -23.5812), (-46.6191, -23.5855), (-46.6203, -23.5885), (-46.6269, -23.5941), (-46.6280, -23.6000), (-46.6403, -23.6003), (-46.6503, -23.5995), (-46.6505, -23.5967), (-46.6475, -23.5900), (-46.6479, -23.5849), (-46.6505, -23.5804), (-46.6512, -23.5737), (-46.6533, -23.5724), (-46.6559, -23.5742), (-46.6642, -23.5788), (-46.6698, -23.5839), (-46.6720, -23.5941), (-46.6742, -23.6043), (-46.6768, -23.6079), (-46.6973, -23.6076), (-46.6959, -23.6043), (-46.6909, -23.5941), (-46.6902, -23.5900), (-46.6921, -23.5829), (-46.6959, -23.5768), (-46.7010, -23.5696), (-46.7021, -23.5656), (-46.6987, -23.5594), (-46.6971, -23.5554)],
    [(-46.6984, -23.6149), (-46.6952, -23.6149), (-46.6894, -23.6158), (-46.6853, -23.6175), (-46.6830, -23.6192), (-46.6794, -23.6216), (-46.6767, -23.6252), (-46.6727, -23.6322), (-46.6698, -23.6348), (-46.6722, -23.6368), (-46.6727, -23.6401), (-46.6718, -23.6431), (-46.6754, -23.6492), (-46.6798, -23.6530), (-46.6821, -23.6522), (-46.6866, -23.6512), (-46.6886, -23.6482), (-46.6939, -23.6476), (-46.6997, -23.6442), (-46.7024, -23.6450), (-46.7060, -23.6463), (-46.7092, -23.6454), (-46.7103, -23.6397), (-46.7128, -23.6330), (-46.7150, -23.6310), (-46.7119, -23.6277), (-46.7065, -23.6252), (-46.7024, -23.6231), (-46.7002, -23.6206), (-46.6988, -23.6165)],
]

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


def metres(g, back=False):
    """Degrees to metres around São Paulo, or back."""
    kx, ky = 111320 * math.cos(math.radians(23.6)), 110700
    return affinity.scale(g, *((1 / kx, 1 / ky) if back else (kx, ky)), origin=(0, 0))


def red_areas():
    """[(properties, shape)] for the favela groups and the zones."""
    folder = pathlib.Path(tempfile.gettempdir()) / "sp-census"
    folder.mkdir(exist_ok=True)
    if not (folder / "sp.zip").exists():
        urllib.request.urlretrieve(CENSUS, folder / "sp.zip")
    zipfile.ZipFile(folder / "sp.zip").extractall(folder)
    sectors = shapefile.Reader(str(folder / "SP_setores_CD2022.shp"), encoding="utf-8")
    block = lambda i: shape(sectors.shape(i).__geo_interface__).buffer(0)
    favelas, zones = collections.defaultdict(list), collections.defaultdict(list)
    rough = {name: Polygon(corners) for name, (_, corners) in ZONES.items()}
    for i, r in enumerate(sectors.iterRecords()):
        name = r["NM_FCU"].strip().replace("Jova Rura", "Jova Rural")
        if r["CD_FCU"] and r["NM_MUN"] in CITIES and (name, r["NM_MUN"]) not in GONE:
            favelas[r["CD_FCU"], name, r["NM_MUN"]].append(block(i))
        if r["NM_MUN"] == "São Paulo" and r["NM_DIST"] in ZONE_DISTRICTS:
            b = block(i)
            for zone, z in rough.items():
                if z.contains(b.representative_point()):
                    zones[zone].append(b)

    keys = sorted(favelas, key=lambda k: (-len(favelas[k]), k))
    shapes = [metres(unary_union(favelas[k])) for k in keys]
    tree = STRtree(shapes)

    def group(start, gap):
        found, todo = set(), [start]
        while todo:
            i = todo.pop()
            if i not in found:
                found.add(i)
                todo += [j for j in tree.query(shapes[i], predicate="dwithin", distance=gap) if j not in found]
        return found

    # The biggest favela comes first, so it names its group.
    out, seen = [], set()
    for start in range(len(keys)):
        gap = ADDED.get(keys[start][1], GAP)
        if start in seen:
            continue
        ids = group(start, gap)
        seen |= ids
        blocks = sum(len(favelas[keys[i]]) for i in ids)
        if blocks >= MIN_BLOCKS or gap != GAP or keys[start][1] in LISTED:
            joined = unary_union([shapes[i] for i in ids]).buffer(gap / 2 + 1).buffer(-gap / 2 - 1)
            joined = unary_union([joined, *(shapes[i] for i in ids)])
            out.append(({"name": keys[start][1], "city": keys[start][2], "others": len(ids) - 1, "blocks": blocks}, tidy(metres(joined, back=True))))
    return out + [({"name": n, "why": ZONES[n][0]}, tidy(unary_union(v))) for n, v in zones.items()]


def tidy(g, gap=0.00005):
    """Close hairline gaps between blocks and drop slivers under about 1,000 square metres."""
    g = g.buffer(gap).buffer(-gap)
    return MultiPolygon([p for p in getattr(g, "geoms", [g]) if p.area > 9e-8])


def main(outlines=None):
    red = red_areas()
    painted, fine = unary_union([g for _, g in red]), unary_union([Polygon(p) for p in FINE])
    districts = {n: shape((outlines or {}).get(n) or outline(n)).buffer(0) for n in YELLOW}
    density = {n: YELLOW[n][0] / (metres(g).area / 1e6) for n, g in districts.items()}
    yellow = []
    for name, g in districts.items():
        mostly_fine = g.intersection(fine).area > g.area / 2
        kept = density[name] >= density["Santa Cecília"] and not mostly_fine
        print(f"{name}: {density[name]:.0f} per km2{', fine' if mostly_fine else ''}{', yellow' if kept else ''}")
        if kept:
            count, police, period = YELLOW[name]
            # Cut out the red, so the two colours never mix.
            yellow.append({"name": name, "robberies": count, "police": police, "period": period, "shape": polygons(mapping(tidy(g.difference(fine).difference(painted))))})
    data = {"red": [{**p, "shape": polygons(mapping(g))} for p, g in red], "yellow": yellow}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
