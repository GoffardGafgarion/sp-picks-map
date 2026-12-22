"""Builds data/areas.json: favelas (red) and districts with many phone robberies (yellow).

Run: pip install pyshp shapely && python3 tools/build_areas.py

Every area carries its name, only to tell them apart in the file. Visitors see one message per colour (areas.js).

Red, favelas: IBGE's 2022 Census map often splits one large favela into several small ones with their own names. So favelas up
to GAP metres apart in Greater São Paulo count as one group, and a group is in when it adds up to MIN_BLOCKS census blocks.
The cutoff is the size of Parque das Flores, one of IBGE's 20 largest favelas in the state. LISTED holds the one favela on
that list that is still smaller. The narrow space between the
favelas of a group is painted too, so the group reads as one place.

Red, zones: Cracolândia and Glicério have no official border. ZONES holds a rough shape of each, and the result is every
census block whose middle falls inside it, so the edges follow real streets. RED_ZONES are painted exactly as drawn.

Yellow: the districts with the most phone robberies in the two sources below, plus the ones Gigico named (ASKED) or drew
(YELLOW_ZONES). Outlines are the city's administrative districts from OpenStreetMap (ODbL), read from Nominatim, one request
every 2 seconds. The counts are per police district, and those borders differ a little. FINE holds the areas Gigico drew as
fine on 22 Dec 2026: exactly what lies inside those lines is never yellow, and the rest of the district stays yellow.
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
}
# Drawn by Gigico on 22 Dec 2026, painted exactly as drawn.
RED_ZONES = {
    "Diadema and Cidade Ademar": [(-46.6693, -23.6564), (-46.6645, -23.6513), (-46.6606, -23.6515), (-46.6533, -23.6513), (-46.6489, -23.6527), (-46.6438, -23.6554), (-46.6354, -23.6606), (-46.6357, -23.6618), (-46.6332, -23.6648), (-46.6337, -23.6685), (-46.6331, -23.6716), (-46.6317, -23.6728), (-46.6295, -23.672), (-46.6271, -23.6692), (-46.6268, -23.6652), (-46.6254, -23.6632), (-46.6218, -23.6616), (-46.6188, -23.6586), (-46.6155, -23.6575), (-46.6139, -23.6558), (-46.6133, -23.6511), (-46.6133, -23.646), (-46.6122, -23.6452), (-46.6027, -23.6448), (-46.5998, -23.6497), (-46.5961, -23.6564), (-46.5929, -23.6638), (-46.5861, -23.6736), (-46.5836, -23.68), (-46.5811, -23.686), (-46.5789, -23.6941), (-46.5753, -23.7035), (-46.5729, -23.7135), (-46.571, -23.7236), (-46.5707, -23.7305), (-46.5858, -23.7313), (-46.6012, -23.7306), (-46.613, -23.7303), (-46.6218, -23.7291), (-46.6284, -23.727), (-46.6331, -23.7245), (-46.6423, -23.7229), (-46.6523, -23.7213), (-46.6592, -23.7176), (-46.6639, -23.7129), (-46.6677, -23.7048), (-46.6699, -23.6988), (-46.6709, -23.6914), (-46.6712, -23.6833), (-46.6713, -23.6712), (-46.6718, -23.6652), (-46.6706, -23.6605)],
    # Its west side is Favela da Alba.
    "Jabaquara": [(-46.6597, -23.6401), (-46.6554, -23.6469), (-46.6550, -23.6473), (-46.6528, -23.6511), (-46.6523, -23.6512), (-46.6522, -23.6518), (-46.6518, -23.6519), (-46.6517, -23.6522), (-46.6512, -23.6524), (-46.6495, -23.6524), (-46.6486, -23.6519), (-46.6473, -23.6498), (-46.6463, -23.6486), (-46.6452, -23.6437), (-46.6429, -23.6391), (-46.6422, -23.6374), (-46.6416, -23.6341), (-46.6438, -23.6334), (-46.6447, -23.6328), (-46.6457, -23.6317), (-46.6460, -23.6317), (-46.6465, -23.6342), (-46.6473, -23.6351), (-46.6516, -23.6370), (-46.6555, -23.6390), (-46.6576, -23.6397), (-46.6594, -23.6397), (-46.6597, -23.6398)],
    "Around Parque do Carmo": [(-46.4961, -23.5511), (-46.4962, -23.5541), (-46.4957, -23.5581), (-46.4960, -23.5632), (-46.4959, -23.5883), (-46.4953, -23.5902), (-46.4938, -23.5917), (-46.4904, -23.5939), (-46.4862, -23.5957), (-46.4806, -23.5973), (-46.4735, -23.5987), (-46.4687, -23.5986), (-46.4585, -23.6009), (-46.4511, -23.6019), (-46.4418, -23.6020), (-46.4347, -23.6011), (-46.4331, -23.5918), (-46.4331, -23.5869), (-46.4333, -23.5771), (-46.4344, -23.5675), (-46.4344, -23.5613), (-46.4339, -23.5578), (-46.4336, -23.5517), (-46.4346, -23.5489), (-46.4351, -23.5459), (-46.4449, -23.5453), (-46.4575, -23.5452), (-46.4587, -23.5461), (-46.4607, -23.5492), (-46.4621, -23.5506), (-46.4688, -23.5522), (-46.4752, -23.5520), (-46.4768, -23.5514), (-46.4782, -23.5500), (-46.4795, -23.5496), (-46.4875, -23.5495), (-46.4933, -23.5487), (-46.4953, -23.5489)],
    "Jaguaré": [(-46.7805, -23.5570), (-46.7806, -23.5621), (-46.7803, -23.5631), (-46.7796, -23.5635), (-46.7652, -23.5636), (-46.7619, -23.5640), (-46.7574, -23.5641), (-46.7554, -23.5643), (-46.7511, -23.5639), (-46.7480, -23.5640), (-46.7424, -23.5636), (-46.7417, -23.5629), (-46.7416, -23.5618), (-46.7425, -23.5604), (-46.7426, -23.5594), (-46.7417, -23.5591), (-46.7364, -23.5584), (-46.7341, -23.5574), (-46.7320, -23.5574), (-46.7299, -23.5586), (-46.7292, -23.5585), (-46.7289, -23.5503), (-46.7305, -23.5493), (-46.7355, -23.5467), (-46.7372, -23.5455), (-46.7400, -23.5430), (-46.7441, -23.5379), (-46.7492, -23.5335), (-46.7492, -23.5318), (-46.7485, -23.5307), (-46.7475, -23.5296), (-46.7460, -23.5284), (-46.7412, -23.5257), (-46.7414, -23.5218), (-46.7407, -23.5190), (-46.7409, -23.5185), (-46.7421, -23.5180), (-46.7431, -23.5180), (-46.7436, -23.5183), (-46.7447, -23.5192), (-46.7459, -23.5209), (-46.7474, -23.5239), (-46.7480, -23.5259), (-46.7487, -23.5268), (-46.7492, -23.5270), (-46.7509, -23.5270), (-46.7519, -23.5268), (-46.7529, -23.5274), (-46.7538, -23.5285), (-46.7549, -23.5314), (-46.7549, -23.5367), (-46.7540, -23.5387), (-46.7537, -23.5416), (-46.7543, -23.5430), (-46.7557, -23.5452), (-46.7559, -23.5464), (-46.7558, -23.5483), (-46.7576, -23.5494), (-46.7585, -23.5494), (-46.7588, -23.5493), (-46.7613, -23.5477), (-46.7620, -23.5462), (-46.7641, -23.5440), (-46.7674, -23.5419), (-46.7711, -23.5403), (-46.7716, -23.5403), (-46.7721, -23.5410), (-46.7724, -23.5425), (-46.7725, -23.5462), (-46.7730, -23.5469), (-46.7747, -23.5479), (-46.7751, -23.5484), (-46.7769, -23.5514), (-46.7802, -23.5557)],
}
# Parks inside the red zones that Gigico wants unpainted.
PARKS = {
    # As Gigico drew it.
    "Parque do Carmo": [(-46.4894, -23.5812), (-46.4900, -23.5830), (-46.4891, -23.5835), (-46.4886, -23.5849), (-46.4862, -23.5869), (-46.4844, -23.5874), (-46.4814, -23.5874), (-46.4797, -23.5893), (-46.4774, -23.5905), (-46.4726, -23.5921), (-46.4678, -23.5929), (-46.4647, -23.5954), (-46.4615, -23.5961), (-46.4603, -23.5961), (-46.4567, -23.5945), (-46.4508, -23.5941), (-46.4452, -23.5929), (-46.4436, -23.5917), (-46.4421, -23.5888), (-46.4421, -23.5873), (-46.4428, -23.5860), (-46.4434, -23.5861), (-46.4451, -23.5872), (-46.4489, -23.5873), (-46.4534, -23.5864), (-46.4545, -23.5857), (-46.4561, -23.5839), (-46.4566, -23.5805), (-46.4585, -23.5778), (-46.4586, -23.5732), (-46.4592, -23.5714), (-46.4615, -23.5689), (-46.4643, -23.5670), (-46.4662, -23.5663), (-46.4675, -23.5665), (-46.4686, -23.5695), (-46.4699, -23.5708), (-46.4782, -23.5753), (-46.4796, -23.5766), (-46.4810, -23.5788), (-46.4832, -23.5798), (-46.4886, -23.5806)],
    # From OpenStreetMap (ODbL), way 117976453.
    "Parque Lina e Paulo Raia": [(-46.64404, -23.63584), (-46.64403, -23.63618), (-46.64376, -23.63616), (-46.64367, -23.63681), (-46.64377, -23.63682), (-46.64381, -23.63687), (-46.64341, -23.63707), (-46.64322, -23.63678), (-46.64311, -23.63685), (-46.64301, -23.63688), (-46.64265, -23.63702), (-46.64236, -23.63679), (-46.64210, -23.63669), (-46.64211, -23.63604), (-46.64213, -23.63556), (-46.64223, -23.63557), (-46.64223, -23.63560), (-46.64224, -23.63563), (-46.64227, -23.63567), (-46.64230, -23.63569), (-46.64233, -23.63570), (-46.64237, -23.63570), (-46.64241, -23.63569), (-46.64246, -23.63573), (-46.64249, -23.63575), (-46.64253, -23.63578), (-46.64262, -23.63582), (-46.64271, -23.63585), (-46.64281, -23.63586), (-46.64288, -23.63587), (-46.64298, -23.63588), (-46.64310, -23.63588), (-46.64321, -23.63587), (-46.64330, -23.63585), (-46.64343, -23.63582), (-46.64349, -23.63581), (-46.64359, -23.63578), (-46.64362, -23.63577), (-46.64363, -23.63577), (-46.64369, -23.63579), (-46.64376, -23.63580), (-46.64381, -23.63581), (-46.64388, -23.63582), (-46.64396, -23.63583)],
}
# Inside the Glicério shape, but only yellow: next to Sé, above Rua Tabatinguera. Drawn by Gigico on 22 Dec 2026.
ONLY_YELLOW = [(-46.63293, -23.55196), (-46.63285, -23.55227), (-46.63033, -23.55238), (-46.62997, -23.55219), (-46.62913, -23.55216), (-46.62806, -23.55195), (-46.62811, -23.55149), (-46.62873, -23.55063), (-46.62959, -23.54878), (-46.63045, -23.54776), (-46.63097, -23.54785), (-46.63144, -23.54804), (-46.63190, -23.54849), (-46.63228, -23.54905), (-46.63255, -23.54964), (-46.63264, -23.55103), (-46.63272, -23.55149)]
CENSUS = "https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/setores/shp/UF/SP_setores_CD2022.zip"

FINE = [
    [(-46.6924, -23.5477), (-46.6882, -23.5479), (-46.6831, -23.5489), (-46.6793, -23.5497), (-46.6776, -23.5513), (-46.6759, -23.5548), (-46.6739, -23.5589), (-46.6709, -23.5587), (-46.6665, -23.5566), (-46.6626, -23.5557), (-46.6598, -23.5562), (-46.6570, -23.5584), (-46.6525, -23.5620), (-46.6481, -23.5651), (-46.6447, -23.5691), (-46.6411, -23.5722), (-46.6334, -23.5750), (-46.6331, -23.5778), (-46.6303, -23.5788), (-46.6275, -23.5780), (-46.6208, -23.5785), (-46.6141, -23.5812), (-46.6191, -23.5855), (-46.6203, -23.5885), (-46.6269, -23.5941), (-46.6280, -23.6000), (-46.6403, -23.6003), (-46.6503, -23.5995), (-46.6505, -23.5967), (-46.6475, -23.5900), (-46.6479, -23.5849), (-46.6505, -23.5804), (-46.6512, -23.5737), (-46.6533, -23.5724), (-46.6559, -23.5742), (-46.6642, -23.5788), (-46.6698, -23.5839), (-46.6720, -23.5941), (-46.6742, -23.6043), (-46.6768, -23.6079), (-46.6973, -23.6076), (-46.6959, -23.6043), (-46.6909, -23.5941), (-46.6902, -23.5900), (-46.6921, -23.5829), (-46.6959, -23.5768), (-46.7010, -23.5696), (-46.7021, -23.5656), (-46.6987, -23.5594), (-46.6971, -23.5554)],
    [(-46.6984, -23.6149), (-46.6952, -23.6149), (-46.6894, -23.6158), (-46.6853, -23.6175), (-46.6830, -23.6192), (-46.6794, -23.6216), (-46.6767, -23.6252), (-46.6727, -23.6322), (-46.6698, -23.6348), (-46.6722, -23.6368), (-46.6727, -23.6401), (-46.6718, -23.6431), (-46.6754, -23.6492), (-46.6798, -23.6530), (-46.6821, -23.6522), (-46.6866, -23.6512), (-46.6886, -23.6482), (-46.6939, -23.6476), (-46.6997, -23.6442), (-46.7024, -23.6450), (-46.7060, -23.6463), (-46.7092, -23.6454), (-46.7103, -23.6397), (-46.7128, -23.6330), (-46.7150, -23.6310), (-46.7119, -23.6277), (-46.7065, -23.6252), (-46.7024, -23.6231), (-46.7002, -23.6206), (-46.6988, -23.6165)],
    [(-46.6979, -23.5317), (-46.6979, -23.5343), (-46.6971, -23.5391), (-46.6961, -23.5417), (-46.6943, -23.5440), (-46.6911, -23.5459), (-46.6897, -23.5469), (-46.6842, -23.5489), (-46.6799, -23.5498), (-46.6779, -23.5504), (-46.6728, -23.5528), (-46.6662, -23.5552), (-46.6645, -23.5555), (-46.6636, -23.5551), (-46.6632, -23.5547), (-46.6624, -23.5536), (-46.6624, -23.5529), (-46.6621, -23.5520), (-46.6605, -23.5495), (-46.6586, -23.5456), (-46.6571, -23.5438), (-46.6572, -23.5435), (-46.6592, -23.5422), (-46.6598, -23.5417), (-46.6611, -23.5393), (-46.6630, -23.5377), (-46.6644, -23.5345), (-46.6653, -23.5340), (-46.6675, -23.5333), (-46.6707, -23.5330), (-46.6737, -23.5321), (-46.6757, -23.5309), (-46.6779, -23.5289), (-46.6805, -23.5273), (-46.6842, -23.5260), (-46.6860, -23.5259), (-46.6905, -23.5262), (-46.6971, -23.5262), (-46.6974, -23.5266), (-46.6976, -23.5296)],
]

# Red from Campo Limpo to Vila Gilda (Gigico, 22 Dec 2026, in words): the built-up part of these districts, down to the end of Vila Gilda.
# Drawn by Gigico as yellow, painted exactly as drawn. These win over the green areas.
YELLOW_ZONES = {
    "Vila Madalena and Pinheiros": [(-46.7041, -23.5630), (-46.7039, -23.5658), (-46.7016, -23.5708), (-46.7004, -23.5721), (-46.6968, -23.5745), (-46.6932, -23.5735), (-46.6901, -23.5715), (-46.6892, -23.5698), (-46.6870, -23.5682), (-46.6778, -23.5644), (-46.6780, -23.5631), (-46.6788, -23.5614), (-46.6829, -23.5561), (-46.6828, -23.5554), (-46.6784, -23.5526), (-46.6781, -23.5514), (-46.6788, -23.5507), (-46.6811, -23.5499), (-46.6838, -23.5494), (-46.6868, -23.5476), (-46.6908, -23.5467), (-46.6969, -23.5414), (-46.6998, -23.5415), (-46.7005, -23.5428), (-46.7005, -23.5439), (-46.6983, -23.5453), (-46.6968, -23.5469), (-46.6960, -23.5488), (-46.6957, -23.5521), (-46.6985, -23.5568)],
    "Vila Leopoldina": [(-46.7465, -23.5318), (-46.7465, -23.5342), (-46.7455, -23.5354), (-46.7409, -23.5382), (-46.7378, -23.5405), (-46.7368, -23.5414), (-46.7338, -23.5435), (-46.7334, -23.5436), (-46.7328, -23.5435), (-46.7303, -23.5408), (-46.7300, -23.5403), (-46.7301, -23.5392), (-46.7310, -23.5373), (-46.7356, -23.5330), (-46.7379, -23.5299), (-46.7407, -23.5270), (-46.7411, -23.5269), (-46.7418, -23.5272), (-46.7448, -23.5294), (-46.7459, -23.5306)],
}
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
# Yellow because Gigico asked. The sources above have no count for it.
ASKED = ["Cambuci"]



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
    q = {"q": f"{'' if name in ASKED else 'Distrito '}{name}, São Paulo", "format": "jsonv2", "polygon_geojson": 1, "limit": 10,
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
    rough, water = {name: Polygon(corners) for name, corners in ZONES.items()}, []
    for i, r in enumerate(sectors.iterRecords()):
        name = r["NM_FCU"].strip().replace("Jova Rura", "Jova Rural")
        if r["CD_FCU"] and r["NM_MUN"] in CITIES and (name, r["NM_MUN"]) not in GONE:
            favelas[r["CD_FCU"], name, r["NM_MUN"]].append(block(i))
        if r["NM_MUN"] == "São Paulo" and r["NM_DIST"] in SOUTHWEST[1] and r["CD_SIT"] in {"1", "2", "3"} and (b := block(i)).representative_point().y > SOUTHWEST[2]:
            zones[SOUTHWEST[0]].append(b)
        # CD_SIT 9 is water, such as the Billings reservoir. No zone paints it.
        if r["NM_MUN"] in CITIES and r["CD_SIT"] == "9":
            water.append(block(i))
        # Cheap test on the bounding box first.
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
    parks = unary_union([Polygon(corners) for corners in PARKS.values()])
    zones["Glicério"] = [unary_union(zones["Glicério"]).difference(Polygon(ONLY_YELLOW))]
    zones = {n: unary_union(v) for n, v in zones.items()}
    for name, corners in RED_ZONES.items():
        zones[name] = Polygon(corners).difference(unary_union([parks, *water, *zones.values()]))
    zones = {n: tidy(g) for n, g in zones.items()}
    whole = unary_union([parks, *zones.values()])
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
    painted = unary_union([g for _, g in red])
    fine = unary_union([Polygon(corners) for corners in FINE])
    drawn = {n: Polygon(corners).difference(painted) for n, corners in YELLOW_ZONES.items()}
    # Cut out the red and the drawn zones, so no two colours mix.
    taken = unary_union([fine, painted, *drawn.values()])
    yellow = []
    for name in [*(n for n in YELLOW if n not in SOUTHWEST[1]), *ASKED]:
        rest = tidy(shape((outlines or {}).get(name) or outline(name)).buffer(0).difference(taken))
        # Drop scraps and the strips under 300 metres wide between a drawing and the district's border, such as the river bank.
        m = metres(rest)
        wide = m.buffer(-150, join_style=2).buffer(151, join_style=2).intersection(m)
        parts = [metres(p, back=True) for p in getattr(wide, "geoms", [wide]) if p.area > 1e5]
        if parts:
            yellow.append({"name": name, "shape": polygons(mapping(MultiPolygon(parts)))})
    yellow += [{"name": n, "shape": polygons(mapping(tidy(g)))} for n, g in drawn.items()]
    data = {"red": [{**p, "shape": polygons(mapping(g))} for p, g in red], "yellow": yellow}
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))


if __name__ == "__main__":
    main()
