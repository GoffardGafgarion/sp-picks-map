"""Builds data/areas.json: favelas (red) and districts with many phone robberies (yellow).

Run: pip install pyshp shapely && python3 tools/build_areas.py

Every area carries its name, only to tell them apart in the file. Visitors see one message per colour (areas.js).

Red, favelas: IBGE's 2022 Census map often splits one large favela into several small ones with their own names. So favelas up
to GAP metres apart in Greater São Paulo count as one group, and a group is in when it adds up to MIN_BLOCKS census blocks.
The cutoff is the size of Parque das Flores, one of IBGE's 20 largest favelas in the state. LISTED holds the one favela on
that list that is still smaller. The narrow space between the
favelas of a group is painted too, so the group reads as one place.

Red, zones: Cracolândia, Glicério and the zones around Diadema, Jabaquara and Parque do Carmo have no official border. ZONES holds a rough shape of each, and the result is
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
CITIES = set("Arujá|Barueri|Biritiba Mirim|Caieiras|Cajamar|Carapicuíba|Cotia|Diadema|Embu das Artes|Embu-Guaçu|Ferraz de Vasconcelos|Francisco Morato|Franco da Rocha|Guararema|Guarulhos|Itapecerica da Serra|Itapevi|Itaquaquecetuba|Jandira|Juquitiba|Mairiporã|Mauá|Mogi das Cruzes|Osasco|Pirapora do Bom Jesus|Poá|Ribeirão Pires|Rio Grande da Serra|Salesópolis|Santa Isabel|Santana de Parnaíba|Santo André|São Bernardo do Campo|São Caetano do Sul|São Lourenço da Serra|São Paulo|Suzano|Taboão da Serra|Vargem Grande Paulista".split("|"))
GONE = {("Do Moinho", "São Paulo")}  # last house demolished in September 2026
ZONES = {
    "Cracolândia": [(-46.6500, -23.5372), (-46.6440, -23.5312), (-46.6350, -23.5353), (-46.6350, -23.5385), (-46.6388, -23.5412), (-46.6430, -23.5405)],
    "Glicério": [(-46.6312, -23.5425), (-46.6265, -23.5425), (-46.6235, -23.5590), (-46.6300, -23.5600), (-46.6318, -23.5530)],
    # Drawn by Gigico on 22 Dec 2026. It holds Favela da Alba, which the census map only shows in small pieces.
    "Diadema and Cidade Ademar": [(-46.6693, -23.6564), (-46.6645, -23.6513), (-46.6606, -23.6515), (-46.6533, -23.6513), (-46.6489, -23.6527), (-46.6438, -23.6554), (-46.6354, -23.6606), (-46.6357, -23.6618), (-46.6332, -23.6648), (-46.6337, -23.6685), (-46.6331, -23.6716), (-46.6317, -23.6728), (-46.6295, -23.672), (-46.6271, -23.6692), (-46.6268, -23.6652), (-46.6254, -23.6632), (-46.6218, -23.6616), (-46.6188, -23.6586), (-46.6155, -23.6575), (-46.6139, -23.6558), (-46.6133, -23.6511), (-46.6133, -23.646), (-46.6122, -23.6452), (-46.6027, -23.6448), (-46.5998, -23.6497), (-46.5961, -23.6564), (-46.5929, -23.6638), (-46.5861, -23.6736), (-46.5836, -23.68), (-46.5811, -23.686), (-46.5789, -23.6941), (-46.5753, -23.7035), (-46.5729, -23.7135), (-46.571, -23.7236), (-46.5707, -23.7305), (-46.5858, -23.7313), (-46.6012, -23.7306), (-46.613, -23.7303), (-46.6218, -23.7291), (-46.6284, -23.727), (-46.6331, -23.7245), (-46.6423, -23.7229), (-46.6523, -23.7213), (-46.6592, -23.7176), (-46.6639, -23.7129), (-46.6677, -23.7048), (-46.6699, -23.6988), (-46.6709, -23.6914), (-46.6712, -23.6833), (-46.6713, -23.6712), (-46.6718, -23.6652), (-46.6706, -23.6605)],
    # Its west side is Favela da Alba, already red.
    "Jabaquara": [(-46.6597, -23.6401), (-46.6554, -23.6469), (-46.6550, -23.6473), (-46.6528, -23.6511), (-46.6523, -23.6512), (-46.6522, -23.6518), (-46.6518, -23.6519), (-46.6517, -23.6522), (-46.6512, -23.6524), (-46.6495, -23.6524), (-46.6486, -23.6519), (-46.6473, -23.6498), (-46.6463, -23.6486), (-46.6452, -23.6437), (-46.6429, -23.6391), (-46.6422, -23.6374), (-46.6416, -23.6341), (-46.6438, -23.6334), (-46.6447, -23.6328), (-46.6457, -23.6317), (-46.6460, -23.6317), (-46.6465, -23.6342), (-46.6473, -23.6351), (-46.6516, -23.6370), (-46.6555, -23.6390), (-46.6576, -23.6397), (-46.6594, -23.6397), (-46.6597, -23.6398)],
    "Around Parque do Carmo": [(-46.4961, -23.5511), (-46.4962, -23.5541), (-46.4957, -23.5581), (-46.4960, -23.5632), (-46.4959, -23.5883), (-46.4953, -23.5902), (-46.4938, -23.5917), (-46.4904, -23.5939), (-46.4862, -23.5957), (-46.4806, -23.5973), (-46.4735, -23.5987), (-46.4687, -23.5986), (-46.4585, -23.6009), (-46.4511, -23.6019), (-46.4418, -23.6020), (-46.4347, -23.6011), (-46.4331, -23.5918), (-46.4331, -23.5869), (-46.4333, -23.5771), (-46.4344, -23.5675), (-46.4344, -23.5613), (-46.4339, -23.5578), (-46.4336, -23.5517), (-46.4346, -23.5489), (-46.4351, -23.5459), (-46.4449, -23.5453), (-46.4575, -23.5452), (-46.4587, -23.5461), (-46.4607, -23.5492), (-46.4621, -23.5506), (-46.4688, -23.5522), (-46.4752, -23.5520), (-46.4768, -23.5514), (-46.4782, -23.5500), (-46.4795, -23.5496), (-46.4875, -23.5495), (-46.4933, -23.5487), (-46.4953, -23.5489)],
}
# The park inside that last zone, as Gigico drew it. Nothing in it is painted.
PARK = [(-46.4894, -23.5812), (-46.4900, -23.5830), (-46.4891, -23.5835), (-46.4886, -23.5849), (-46.4862, -23.5869), (-46.4844, -23.5874), (-46.4814, -23.5874), (-46.4797, -23.5893), (-46.4774, -23.5905), (-46.4726, -23.5921), (-46.4678, -23.5929), (-46.4647, -23.5954), (-46.4615, -23.5961), (-46.4603, -23.5961), (-46.4567, -23.5945), (-46.4508, -23.5941), (-46.4452, -23.5929), (-46.4436, -23.5917), (-46.4421, -23.5888), (-46.4421, -23.5873), (-46.4428, -23.5860), (-46.4434, -23.5861), (-46.4451, -23.5872), (-46.4489, -23.5873), (-46.4534, -23.5864), (-46.4545, -23.5857), (-46.4561, -23.5839), (-46.4566, -23.5805), (-46.4585, -23.5778), (-46.4586, -23.5732), (-46.4592, -23.5714), (-46.4615, -23.5689), (-46.4643, -23.5670), (-46.4662, -23.5663), (-46.4675, -23.5665), (-46.4686, -23.5695), (-46.4699, -23.5708), (-46.4782, -23.5753), (-46.4796, -23.5766), (-46.4810, -23.5788), (-46.4832, -23.5798), (-46.4886, -23.5806)]
# Inside the Glicério shape, but only yellow: next to Sé, above Rua Tabatinguera. Drawn by Gigico on 22 Dec 2026.
ONLY_YELLOW = [(-46.63293, -23.55196), (-46.63285, -23.55227), (-46.63033, -23.55238), (-46.62997, -23.55219), (-46.62913, -23.55216), (-46.62806, -23.55195), (-46.62811, -23.55149), (-46.62873, -23.55063), (-46.62959, -23.54878), (-46.63045, -23.54776), (-46.63097, -23.54785), (-46.63144, -23.54804), (-46.63190, -23.54849), (-46.63228, -23.54905), (-46.63255, -23.54964), (-46.63264, -23.55103), (-46.63272, -23.55149)]
CENSUS = "https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/setores/shp/UF/SP_setores_CD2022.zip"

FINE = [
    [(-46.6924, -23.5477), (-46.6882, -23.5479), (-46.6831, -23.5489), (-46.6793, -23.5497), (-46.6776, -23.5513), (-46.6759, -23.5548), (-46.6739, -23.5589), (-46.6709, -23.5587), (-46.6665, -23.5566), (-46.6626, -23.5557), (-46.6598, -23.5562), (-46.6570, -23.5584), (-46.6525, -23.5620), (-46.6481, -23.5651), (-46.6447, -23.5691), (-46.6411, -23.5722), (-46.6334, -23.5750), (-46.6331, -23.5778), (-46.6303, -23.5788), (-46.6275, -23.5780), (-46.6208, -23.5785), (-46.6141, -23.5812), (-46.6191, -23.5855), (-46.6203, -23.5885), (-46.6269, -23.5941), (-46.6280, -23.6000), (-46.6403, -23.6003), (-46.6503, -23.5995), (-46.6505, -23.5967), (-46.6475, -23.5900), (-46.6479, -23.5849), (-46.6505, -23.5804), (-46.6512, -23.5737), (-46.6533, -23.5724), (-46.6559, -23.5742), (-46.6642, -23.5788), (-46.6698, -23.5839), (-46.6720, -23.5941), (-46.6742, -23.6043), (-46.6768, -23.6079), (-46.6973, -23.6076), (-46.6959, -23.6043), (-46.6909, -23.5941), (-46.6902, -23.5900), (-46.6921, -23.5829), (-46.6959, -23.5768), (-46.7010, -23.5696), (-46.7021, -23.5656), (-46.6987, -23.5594), (-46.6971, -23.5554)],
    [(-46.6984, -23.6149), (-46.6952, -23.6149), (-46.6894, -23.6158), (-46.6853, -23.6175), (-46.6830, -23.6192), (-46.6794, -23.6216), (-46.6767, -23.6252), (-46.6727, -23.6322), (-46.6698, -23.6348), (-46.6722, -23.6368), (-46.6727, -23.6401), (-46.6718, -23.6431), (-46.6754, -23.6492), (-46.6798, -23.6530), (-46.6821, -23.6522), (-46.6866, -23.6512), (-46.6886, -23.6482), (-46.6939, -23.6476), (-46.6997, -23.6442), (-46.7024, -23.6450), (-46.7060, -23.6463), (-46.7092, -23.6454), (-46.7103, -23.6397), (-46.7128, -23.6330), (-46.7150, -23.6310), (-46.7119, -23.6277), (-46.7065, -23.6252), (-46.7024, -23.6231), (-46.7002, -23.6206), (-46.6988, -23.6165)],
    [(-46.6979, -23.5317), (-46.6979, -23.5343), (-46.6971, -23.5391), (-46.6961, -23.5417), (-46.6943, -23.5440), (-46.6911, -23.5459), (-46.6897, -23.5469), (-46.6842, -23.5489), (-46.6799, -23.5498), (-46.6779, -23.5504), (-46.6728, -23.5528), (-46.6662, -23.5552), (-46.6645, -23.5555), (-46.6636, -23.5551), (-46.6632, -23.5547), (-46.6624, -23.5536), (-46.6624, -23.5529), (-46.6621, -23.5520), (-46.6605, -23.5495), (-46.6586, -23.5456), (-46.6571, -23.5438), (-46.6572, -23.5435), (-46.6592, -23.5422), (-46.6598, -23.5417), (-46.6611, -23.5393), (-46.6630, -23.5377), (-46.6644, -23.5345), (-46.6653, -23.5340), (-46.6675, -23.5333), (-46.6707, -23.5330), (-46.6737, -23.5321), (-46.6757, -23.5309), (-46.6779, -23.5289), (-46.6805, -23.5273), (-46.6842, -23.5260), (-46.6860, -23.5259), (-46.6905, -23.5262), (-46.6971, -23.5262), (-46.6974, -23.5266), (-46.6976, -23.5296)],
]

# Red from Campo Limpo to Vila Gilda (Gigico, 22 Dec 2026, in words): the built-up part of these districts, down to the end of Vila Gilda.
SOUTHWEST = ("Campo Limpo to Vila Gilda", {"Campo Limpo", "Capão Redondo", "Jardim São Luís", "Jardim Ângela"}, -23.731)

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
# Gigico wants the part of Santo Amaro outside the green areas in yellow, though its rate is below the cutoff.
KEEP = {"Santo Amaro"}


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
    rough = {name: Polygon(corners) for name, corners in ZONES.items()}
    for i, r in enumerate(sectors.iterRecords()):
        name = r["NM_FCU"].strip().replace("Jova Rura", "Jova Rural")
        if r["CD_FCU"] and r["NM_MUN"] in CITIES and (name, r["NM_MUN"]) not in GONE:
            favelas[r["CD_FCU"], name, r["NM_MUN"]].append(block(i))
        if r["NM_MUN"] == "São Paulo" and r["NM_DIST"] in SOUTHWEST[1] and r["CD_SIT"] in {"1", "2", "3"} and (b := block(i)).representative_point().y > SOUTHWEST[2]:
            zones[SOUTHWEST[0]].append(b)
        # Cheap test on the bounding box first. CD_SIT 9 is water.
        x0, y0, x1, y1 = sectors.shape(i).bbox if r["NM_MUN"] in CITIES and r["CD_SIT"] != "9" else (0, 0, 0, 0)
        for zone, z in rough.items():
            a = z.bounds
            if x0 < a[2] and x1 > a[0] and y0 < a[3] and y1 > a[1] and z.contains((b := block(i)).representative_point()):
                zones[zone].append(b)
                break

    keys = sorted(favelas, key=lambda k: (-len(favelas[k]), k))
    shapes = [metres(unary_union(favelas[k])) for k in keys]
    tree = STRtree(shapes)

    def group(start):
        found, todo = set(), [start]
        while todo:
            i = todo.pop()
            if i not in found:
                found.add(i)
                todo += [j for j in tree.query(shapes[i], predicate="dwithin", distance=GAP) if j not in found]
        return found

    # The biggest favela comes first, so it names its group.
    out, seen = [], set()
    for start in range(len(keys)):
        if start in seen:
            continue
        ids = group(start)
        seen |= ids
        blocks = sum(len(favelas[keys[i]]) for i in ids)
        if blocks >= MIN_BLOCKS or keys[start][1] in LISTED:
            joined = unary_union([shapes[i] for i in ids]).buffer(GAP / 2 + 1).buffer(-GAP / 2 - 1)
            joined = unary_union([joined, *(shapes[i] for i in ids)])
            out.append(({"name": keys[start][1]}, tidy(metres(joined, back=True))))
    park = Polygon(PARK)
    # Some blocks here are so large that their middle falls outside the line, so the drawing itself is painted too.
    for name in ("Around Parque do Carmo", "Jabaquara"):
        zones[name].append(rough[name])
    zones["Glicério"] = [unary_union(zones["Glicério"]).difference(Polygon(ONLY_YELLOW))]
    zones = {n: tidy(unary_union(v).difference(park)) for n, v in zones.items()}
    zones["Jabaquara"] = tidy(zones["Jabaquara"].difference(zones["Diadema and Cidade Ademar"]))
    whole = unary_union([park, *zones.values()])
    # A favela inside a zone is already painted. What sticks out of the zone joins it, so the red never doubles.
    groups, out = out, []
    for p, g in groups:
        rest = tidy(g.difference(whole))
        if rest.area <= g.area * 0.02:
            continue
        zone = max(zones, key=lambda n: zones[n].intersection(g).area)
        if zones[zone].intersection(g).area > 0:
            zones[zone] = tidy(unary_union([zones[zone], rest]))
        else:
            out.append((p, rest))
    return out + [({"name": n}, g) for n, g in zones.items()]


def tidy(g, gap=0.00005):
    """Close hairline gaps between blocks and drop slivers under about 1,000 square metres."""
    g = g.buffer(gap).buffer(-gap)
    return MultiPolygon([p for p in getattr(g, "geoms", [g]) if p.area > 9e-8])


def main(outlines=None):
    red = red_areas()
    painted, fine = unary_union([g for _, g in red]), unary_union([Polygon(p) for p in FINE])
    # Close the narrow strip left between two neighbouring drawings.
    fine = metres(metres(fine).buffer(150).buffer(-150), back=True)
    districts = {n: shape((outlines or {}).get(n) or outline(n)).buffer(0) for n in YELLOW}
    density = {n: YELLOW[n][0] / (metres(g).area / 1e6) for n, g in districts.items()}
    yellow = []
    for name, g in districts.items():
        mostly_fine = g.intersection(fine).area > g.area / 2
        kept = name in KEEP or density[name] >= density["Santa Cecília"] and not mostly_fine
        print(f"{name}: {density[name]:.0f} per km2{', mostly fine' if mostly_fine else ''}{', yellow' if kept else ''}")
        if kept:
            # Cut out the red, so the two colours never mix, and drop scraps under 0.1 square kilometres.
            rest = tidy(g.difference(fine).difference(painted))
            yellow.append({"name": name, "shape": polygons(mapping(MultiPolygon([p for p in rest.geoms if metres(p).area > 1e5])))})
    data = {"red": [{**p, "shape": polygons(mapping(g))} for p, g in red], "yellow": yellow}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
