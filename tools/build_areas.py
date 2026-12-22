"""Builds data/areas.json: favelas (red) and districts with many phone robberies (yellow).

Run: pip install pyshp shapely mapbox_vector_tile && python3 tools/build_areas.py

Every outline below is only a reference: follow() in roads.py moves its edge to the roads next to it, and neighbouring
areas of one colour are merged. Visitors see one message per colour (areas.js).

Red, favelas: IBGE's 2022 Census map often splits one large favela into several small ones with their own names. So favelas up
to GAP metres apart in Greater São Paulo count as one group, and a group is in when it adds up to MIN_BLOCKS census blocks.
The cutoff is the size of Parque das Flores, one of IBGE's 20 largest favelas in the state. LISTED holds the one favela on
that list that is still smaller. Each group becomes one simple shape with the streets around it as its edge (simple()).

Red, zones: Cracolândia and Glicério have no official border. ZONES holds a rough shape of each, and the result is every
census block whose middle falls inside it. RED_ZONES holds the ones Gigico drew. PARKS inside them stay unpainted.

Yellow: the districts with the most phone robberies in the two sources below, plus the ones Gigico named (ASKED) or drew
(YELLOW_ZONES). Outlines are the city's administrative districts from OpenStreetMap (ODbL), read from Nominatim, one request
every 2 seconds. The counts are per police district, and those borders differ a little. FINE holds the areas Gigico drew as
fine on 22 Dec 2026: what lies inside is not yellow, and the rest of the district stays yellow, except for small corners.
"""
import collections, concurrent.futures, json, pathlib, tempfile, time, urllib.parse, urllib.request, zipfile
import shapefile
from shapely import STRtree
from shapely.geometry import Polygon, shape
from shapely.ops import unary_union
from roads import REACH, follow, load, metres, tiles_near

OUT = pathlib.Path(__file__).parent.parent / "data" / "areas.json"
SSP = "January to June 2026"      # Metrópoles, 11 Aug 2026, from SSP-SP records per police district
SDP = "2026"                      # Instituto Sou da Paz ranking per neighborhood, from SSP-SP records, Gazeta Brasil, 21 Dec 2026

GAP = 60          # metres between favelas of one group
HULL = 250        # a favela group becomes one simple shape: gaps up to twice this many metres are bridged
MIN_BLOCKS = 24   # Parque das Flores
LISTED = {"Jardim Colombo"}  # 11,911 residents in 15 blocks
CITIES = set("Arujá|Barueri|Biritiba Mirim|Caieiras|Cajamar|Carapicuíba|Cotia|Diadema|Embu das Artes|Embu-Guaçu|Ferraz de Vasconcelos|Francisco Morato|Franco da Rocha|Guararema|Guarulhos|Itapecerica da Serra|Itapevi|Itaquaquecetuba|Jandira|Juquitiba|Mairiporã|Mauá|Mogi das Cruzes|Osasco|Pirapora do Bom Jesus|Poá|Ribeirão Pires|Rio Grande da Serra|Salesópolis|Santa Isabel|Santana de Parnaíba|Santo André|São Bernardo do Campo|São Caetano do Sul|São Lourenço da Serra|São Paulo|Suzano|Taboão da Serra|Vargem Grande Paulista".split("|"))
GONE = {("Do Moinho", "São Paulo")}  # last house demolished in September 2026
ZONES = {
    "Cracolândia": [(-46.6500, -23.5372), (-46.6440, -23.5312), (-46.6350, -23.5353), (-46.6350, -23.5385), (-46.6388, -23.5412), (-46.6430, -23.5405)],
    "Glicério": [(-46.6312, -23.5425), (-46.6265, -23.5425), (-46.6235, -23.5590), (-46.6300, -23.5600), (-46.6318, -23.5530)],
}
# Drawn by Gigico on 22 Dec 2026, a reference for follow().
RED_ZONES = {
    "Diadema and Cidade Ademar": [(-46.6693, -23.6564), (-46.6645, -23.6513), (-46.6606, -23.6515), (-46.6533, -23.6513), (-46.6489, -23.6527), (-46.6438, -23.6554), (-46.6354, -23.6606), (-46.6357, -23.6618), (-46.6332, -23.6648), (-46.6337, -23.6685), (-46.6331, -23.6716), (-46.6317, -23.6728), (-46.6295, -23.672), (-46.6271, -23.6692), (-46.6268, -23.6652), (-46.6254, -23.6632), (-46.6218, -23.6616), (-46.6188, -23.6586), (-46.6155, -23.6575), (-46.6139, -23.6558), (-46.6133, -23.6511), (-46.6133, -23.646), (-46.6122, -23.6452), (-46.6027, -23.6448), (-46.5998, -23.6497), (-46.5961, -23.6564), (-46.5929, -23.6638), (-46.5861, -23.6736), (-46.5836, -23.68), (-46.5811, -23.686), (-46.5789, -23.6941), (-46.5753, -23.7035), (-46.5729, -23.7135), (-46.571, -23.7236), (-46.5707, -23.7305), (-46.5858, -23.7313), (-46.6012, -23.7306), (-46.613, -23.7303), (-46.6218, -23.7291), (-46.6284, -23.727), (-46.6331, -23.7245), (-46.6423, -23.7229), (-46.6523, -23.7213), (-46.6592, -23.7176), (-46.6639, -23.7129), (-46.6677, -23.7048), (-46.6699, -23.6988), (-46.6709, -23.6914), (-46.6712, -23.6833), (-46.6713, -23.6712), (-46.6718, -23.6652), (-46.6706, -23.6605)],
    # Its west side is Favela da Alba.
    "Jabaquara": [(-46.6597, -23.6401), (-46.6554, -23.6469), (-46.6550, -23.6473), (-46.6528, -23.6511), (-46.6523, -23.6512), (-46.6522, -23.6518), (-46.6518, -23.6519), (-46.6517, -23.6522), (-46.6512, -23.6524), (-46.6495, -23.6524), (-46.6486, -23.6519), (-46.6473, -23.6498), (-46.6463, -23.6486), (-46.6452, -23.6437), (-46.6429, -23.6391), (-46.6422, -23.6374), (-46.6416, -23.6341), (-46.6438, -23.6334), (-46.6447, -23.6328), (-46.6457, -23.6317), (-46.6460, -23.6317), (-46.6465, -23.6342), (-46.6473, -23.6351), (-46.6516, -23.6370), (-46.6555, -23.6390), (-46.6576, -23.6397), (-46.6594, -23.6397), (-46.6597, -23.6398)],
    "Around Parque do Carmo": [(-46.4961, -23.5511), (-46.4962, -23.5541), (-46.4957, -23.5581), (-46.4960, -23.5632), (-46.4959, -23.5883), (-46.4953, -23.5902), (-46.4938, -23.5917), (-46.4904, -23.5939), (-46.4862, -23.5957), (-46.4806, -23.5973), (-46.4735, -23.5987), (-46.4687, -23.5986), (-46.4585, -23.6009), (-46.4511, -23.6019), (-46.4418, -23.6020), (-46.4347, -23.6011), (-46.4331, -23.5918), (-46.4331, -23.5869), (-46.4333, -23.5771), (-46.4344, -23.5675), (-46.4344, -23.5613), (-46.4339, -23.5578), (-46.4336, -23.5517), (-46.4346, -23.5489), (-46.4351, -23.5459), (-46.4449, -23.5453), (-46.4575, -23.5452), (-46.4587, -23.5461), (-46.4607, -23.5492), (-46.4621, -23.5506), (-46.4688, -23.5522), (-46.4752, -23.5520), (-46.4768, -23.5514), (-46.4782, -23.5500), (-46.4795, -23.5496), (-46.4875, -23.5495), (-46.4933, -23.5487), (-46.4953, -23.5489)],
    "Jaguaré": [(-46.7805, -23.5570), (-46.7806, -23.5621), (-46.7803, -23.5631), (-46.7796, -23.5635), (-46.7652, -23.5636), (-46.7619, -23.5640), (-46.7574, -23.5641), (-46.7554, -23.5643), (-46.7511, -23.5639), (-46.7480, -23.5640), (-46.7424, -23.5636), (-46.7417, -23.5629), (-46.7416, -23.5618), (-46.7425, -23.5604), (-46.7426, -23.5594), (-46.7417, -23.5591), (-46.7364, -23.5584), (-46.7341, -23.5574), (-46.7320, -23.5574), (-46.7299, -23.5586), (-46.7292, -23.5585), (-46.7289, -23.5503), (-46.7305, -23.5493), (-46.7355, -23.5467), (-46.7372, -23.5455), (-46.7400, -23.5430), (-46.7441, -23.5379), (-46.7492, -23.5335), (-46.7492, -23.5318), (-46.7485, -23.5307), (-46.7475, -23.5296), (-46.7460, -23.5284), (-46.7412, -23.5257), (-46.7414, -23.5218), (-46.7407, -23.5190), (-46.7409, -23.5185), (-46.7421, -23.5180), (-46.7431, -23.5180), (-46.7436, -23.5183), (-46.7447, -23.5192), (-46.7459, -23.5209), (-46.7474, -23.5239), (-46.7480, -23.5259), (-46.7487, -23.5268), (-46.7492, -23.5270), (-46.7509, -23.5270), (-46.7519, -23.5268), (-46.7529, -23.5274), (-46.7538, -23.5285), (-46.7549, -23.5314), (-46.7549, -23.5367), (-46.7540, -23.5387), (-46.7537, -23.5416), (-46.7543, -23.5430), (-46.7557, -23.5452), (-46.7559, -23.5464), (-46.7558, -23.5483), (-46.7576, -23.5494), (-46.7585, -23.5494), (-46.7588, -23.5493), (-46.7613, -23.5477), (-46.7620, -23.5462), (-46.7641, -23.5440), (-46.7674, -23.5419), (-46.7711, -23.5403), (-46.7716, -23.5403), (-46.7721, -23.5410), (-46.7724, -23.5425), (-46.7725, -23.5462), (-46.7730, -23.5469), (-46.7747, -23.5479), (-46.7751, -23.5484), (-46.7769, -23.5514), (-46.7802, -23.5557)],
    # Its northwest tip leaves out Plaza Sul Shopping, as Gigico asked.
    "Cursino": [(-46.6298, -23.6328), (-46.6300, -23.6372), (-46.6298, -23.6374), (-46.6283, -23.6374), (-46.6264, -23.6371), (-46.6241, -23.6370), (-46.6186, -23.6364), (-46.6165, -23.6364), (-46.6158, -23.6366), (-46.6149, -23.6374), (-46.6143, -23.6375), (-46.6142, -23.6373), (-46.6147, -23.6357), (-46.6152, -23.6349), (-46.6159, -23.6340), (-46.6171, -23.6323), (-46.6183, -23.6295), (-46.6193, -23.6265), (-46.6197, -23.6233), (-46.6200, -23.6227), (-46.6217, -23.6207), (-46.6229, -23.6199), (-46.6238, -23.6192), (-46.6249, -23.6187), (-46.6252, -23.6195), (-46.6256, -23.6210), (-46.6274, -23.6214), (-46.6281, -23.6230), (-46.6284, -23.6248), (-46.6293, -23.6275)],
    "Brasilândia": [(-46.7180, -23.4592), (-46.7180, -23.4596), (-46.7157, -23.4605), (-46.7144, -23.4620), (-46.7138, -23.4624), (-46.7092, -23.4619), (-46.7080, -23.4611), (-46.7062, -23.4612), (-46.7049, -23.4616), (-46.7042, -23.4623), (-46.7035, -23.4624), (-46.7024, -23.4617), (-46.7005, -23.4610), (-46.6990, -23.4599), (-46.6984, -23.4597), (-46.6965, -23.4597), (-46.6953, -23.4602), (-46.6939, -23.4616), (-46.6921, -23.4621), (-46.6908, -23.4626), (-46.6888, -23.4642), (-46.6800, -23.4643), (-46.6797, -23.4640), (-46.6797, -23.4625), (-46.6794, -23.4616), (-46.6790, -23.4607), (-46.6778, -23.4594), (-46.6778, -23.4552), (-46.6771, -23.4537), (-46.6767, -23.4524), (-46.6771, -23.4521), (-46.6782, -23.4521), (-46.6805, -23.4517), (-46.6829, -23.4508), (-46.6832, -23.4504), (-46.6832, -23.4485), (-46.6833, -23.4481), (-46.6842, -23.4473), (-46.6854, -23.4468), (-46.6878, -23.4463), (-46.6899, -23.4455), (-46.6912, -23.4451), (-46.6933, -23.4450), (-46.6956, -23.4453), (-46.6976, -23.4458), (-46.6987, -23.4464), (-46.6992, -23.4470), (-46.6998, -23.4472), (-46.7014, -23.4471), (-46.7024, -23.4469), (-46.7036, -23.4460), (-46.7051, -23.4457), (-46.7109, -23.4421), (-46.7112, -23.4421), (-46.7128, -23.4453), (-46.7130, -23.4497), (-46.7134, -23.4509), (-46.7137, -23.4523), (-46.7140, -23.4531), (-46.7140, -23.4535), (-46.7141, -23.4537), (-46.7151, -23.4536), (-46.7157, -23.4542), (-46.7159, -23.4549), (-46.7156, -23.4553), (-46.7156, -23.4561), (-46.7161, -23.4570), (-46.7175, -23.4584)],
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
# Red no more: the blocks at Conceição station. Drawn by Gigico in green on 22 Dec 2026 and laid here on the streets nearest to it.
# It also takes the strip between Parque Lina e Paulo Raia and the avenue, which would be left as a thin arm.
NOT_RED = [(-46.64407, -23.63576), (-46.64420, -23.63520), (-46.64450, -23.63500), (-46.64512, -23.63452), (-46.64549, -23.63424), (-46.64579, -23.63397), (-46.64610, -23.63393), (-46.64637, -23.63410), (-46.64652, -23.63331), (-46.64656, -23.63272), (-46.64650, -23.63196), (-46.64573, -23.63165), (-46.64388, -23.63283), (-46.64142, -23.63396), (-46.64080, -23.63481), (-46.64117, -23.63673), (-46.64176, -23.63671), (-46.64210, -23.63670), (-46.64265, -23.63701), (-46.64327, -23.63681), (-46.64370, -23.63673), (-46.64376, -23.63616), (-46.64404, -23.63617)]
# Drawn by Gigico later on 22 Dec 2026, each a reference for follow(). They are laid over the finished areas, so the other edges
# stay where they are. The added ones reach into the areas next to them, so that no gap is left between the two.
MORE_RED = {
    "Vila Santa Catarina": [(-46.6622, -23.6464), (-46.6626, -23.6465), (-46.6628, -23.6470), (-46.6624, -23.6475), (-46.6624, -23.6483), (-46.6630, -23.6493), (-46.6641, -23.6505), (-46.6652, -23.6519), (-46.6661, -23.6529), (-46.6666, -23.6536), (-46.6666, -23.6540), (-46.6661, -23.6546), (-46.6646, -23.6551), (-46.6586, -23.6534), (-46.6554, -23.6534), (-46.6516, -23.6524), (-46.6527, -23.6499), (-46.6543, -23.6467), (-46.6567, -23.6449), (-46.6578, -23.6432), (-46.6600, -23.6452)],
    "Tamanduateí": [(-46.5973, -23.5999), (-46.5973, -23.5965), (-46.5975, -23.5930), (-46.5978, -23.5898), (-46.5976, -23.5879), (-46.5971, -23.5875), (-46.5956, -23.5881), (-46.5940, -23.5878), (-46.5929, -23.5893), (-46.5902, -23.5927), (-46.5882, -23.5939), (-46.5863, -23.5962), (-46.5832, -23.6000), (-46.5788, -23.6055), (-46.5798, -23.6085), (-46.5802, -23.6113), (-46.5809, -23.6118), (-46.5832, -23.6117), (-46.5863, -23.6108), (-46.5883, -23.6102), (-46.5902, -23.6120), (-46.5929, -23.6099), (-46.5948, -23.6064), (-46.5967, -23.6029), (-46.5979, -23.6011)],
}
MORE_YELLOW = {
    "Sacomã": [(-46.6095, -23.5981), (-46.6055, -23.5978), (-46.6054, -23.5972), (-46.6026, -23.5970), (-46.5971, -23.5966), (-46.5971, -23.5982), (-46.5974, -23.5996), (-46.5958, -23.6016), (-46.5953, -23.6049), (-46.5948, -23.6073), (-46.5932, -23.6097), (-46.5922, -23.6126), (-46.5922, -23.6148), (-46.5937, -23.6148), (-46.5974, -23.6153), (-46.6011, -23.6153), (-46.6052, -23.6143), (-46.6071, -23.6133), (-46.6079, -23.6122), (-46.6067, -23.6095), (-46.6084, -23.6087), (-46.6087, -23.6083), (-46.6085, -23.6076), (-46.6115, -23.6060), (-46.6111, -23.6051), (-46.6102, -23.6055), (-46.6089, -23.6039), (-46.6093, -23.6025), (-46.6094, -23.6001)],
    "Barra Funda": [(-46.6939, -23.5083), (-46.6936, -23.5089), (-46.6904, -23.5095), (-46.6874, -23.5103), (-46.6844, -23.5111), (-46.6817, -23.5124), (-46.6795, -23.5140), (-46.6770, -23.5149), (-46.6721, -23.5156), (-46.6662, -23.5162), (-46.6587, -23.5171), (-46.6543, -23.5175), (-46.6533, -23.5203), (-46.6582, -23.5235), (-46.6597, -23.5262), (-46.6610, -23.5258), (-46.6642, -23.5255), (-46.6681, -23.5250), (-46.6721, -23.5245), (-46.6748, -23.5242), (-46.6785, -23.5238), (-46.6810, -23.5229), (-46.6844, -23.5217), (-46.6877, -23.5209), (-46.6899, -23.5203), (-46.6919, -23.5167), (-46.6938, -23.5117), (-46.6948, -23.5094)],
}
NOT_YELLOW = {
    "Congonhas Airport": [(-46.6608, -23.6177), (-46.6598, -23.6179), (-46.6579, -23.6186), (-46.6565, -23.6194), (-46.6550, -23.6206), (-46.6538, -23.6210), (-46.6522, -23.6219), (-46.6510, -23.6230), (-46.6500, -23.6245), (-46.6490, -23.6261), (-46.6480, -23.6281), (-46.6470, -23.6302), (-46.6471, -23.6308), (-46.6480, -23.6320), (-46.6487, -23.6329), (-46.6487, -23.6337), (-46.6485, -23.6348), (-46.6487, -23.6353), (-46.6502, -23.6360), (-46.6515, -23.6365), (-46.6526, -23.6362), (-46.6543, -23.6360), (-46.6553, -23.6354), (-46.6557, -23.6349), (-46.6575, -23.6351), (-46.6589, -23.6350), (-46.6605, -23.6348), (-46.6605, -23.6339), (-46.6602, -23.6330), (-46.6611, -23.6325), (-46.6632, -23.6317), (-46.6648, -23.6310), (-46.6665, -23.6297), (-46.6662, -23.6294), (-46.6644, -23.6287), (-46.6628, -23.6282), (-46.6620, -23.6277), (-46.6617, -23.6266), (-46.6616, -23.6248), (-46.6619, -23.6224), (-46.6619, -23.6200), (-46.6615, -23.6185)],
    "Vila Alexandria": [(-46.6698, -23.6352), (-46.6687, -23.6357), (-46.6671, -23.6368), (-46.6653, -23.6380), (-46.6636, -23.6390), (-46.6629, -23.6401), (-46.6628, -23.6410), (-46.6633, -23.6422), (-46.6647, -23.6436), (-46.6662, -23.6444), (-46.6680, -23.6449), (-46.6704, -23.6452), (-46.6720, -23.6450), (-46.6732, -23.6446), (-46.6739, -23.6436), (-46.6744, -23.6421), (-46.6746, -23.6403), (-46.6745, -23.6395), (-46.6735, -23.6380), (-46.6720, -23.6363), (-46.6710, -23.6357)],
}
CENSUS = "https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_de_setores_censitarios__divisoes_intramunicipais/censo_2022/setores/shp/UF/SP_setores_CD2022.zip"

FINE = [
    [(-46.6924, -23.5477), (-46.6882, -23.5479), (-46.6831, -23.5489), (-46.6793, -23.5497), (-46.6776, -23.5513), (-46.6759, -23.5548), (-46.6739, -23.5589), (-46.6709, -23.5587), (-46.6665, -23.5566), (-46.6626, -23.5557), (-46.6598, -23.5562), (-46.6570, -23.5584), (-46.6525, -23.5620), (-46.6481, -23.5651), (-46.6447, -23.5691), (-46.6411, -23.5722), (-46.6334, -23.5750), (-46.6331, -23.5778), (-46.6303, -23.5788), (-46.6275, -23.5780), (-46.6208, -23.5785), (-46.6141, -23.5812), (-46.6191, -23.5855), (-46.6203, -23.5885), (-46.6269, -23.5941), (-46.6280, -23.6000), (-46.6403, -23.6003), (-46.6503, -23.5995), (-46.6505, -23.5967), (-46.6475, -23.5900), (-46.6479, -23.5849), (-46.6505, -23.5804), (-46.6512, -23.5737), (-46.6533, -23.5724), (-46.6559, -23.5742), (-46.6642, -23.5788), (-46.6698, -23.5839), (-46.6720, -23.5941), (-46.6742, -23.6043), (-46.6768, -23.6079), (-46.6973, -23.6076), (-46.6959, -23.6043), (-46.6909, -23.5941), (-46.6902, -23.5900), (-46.6921, -23.5829), (-46.6959, -23.5768), (-46.7010, -23.5696), (-46.7021, -23.5656), (-46.6987, -23.5594), (-46.6971, -23.5554)],
    [(-46.6984, -23.6149), (-46.6952, -23.6149), (-46.6894, -23.6158), (-46.6853, -23.6175), (-46.6830, -23.6192), (-46.6794, -23.6216), (-46.6767, -23.6252), (-46.6727, -23.6322), (-46.6698, -23.6348), (-46.6722, -23.6368), (-46.6727, -23.6401), (-46.6718, -23.6431), (-46.6754, -23.6492), (-46.6798, -23.6530), (-46.6821, -23.6522), (-46.6866, -23.6512), (-46.6886, -23.6482), (-46.6939, -23.6476), (-46.6997, -23.6442), (-46.7024, -23.6450), (-46.7060, -23.6463), (-46.7092, -23.6454), (-46.7103, -23.6397), (-46.7128, -23.6330), (-46.7150, -23.6310), (-46.7119, -23.6277), (-46.7065, -23.6252), (-46.7024, -23.6231), (-46.7002, -23.6206), (-46.6988, -23.6165)],
    [(-46.6979, -23.5317), (-46.6979, -23.5343), (-46.6971, -23.5391), (-46.6961, -23.5417), (-46.6943, -23.5440), (-46.6911, -23.5459), (-46.6897, -23.5469), (-46.6842, -23.5489), (-46.6799, -23.5498), (-46.6779, -23.5504), (-46.6728, -23.5528), (-46.6662, -23.5552), (-46.6645, -23.5555), (-46.6636, -23.5551), (-46.6632, -23.5547), (-46.6624, -23.5536), (-46.6624, -23.5529), (-46.6621, -23.5520), (-46.6605, -23.5495), (-46.6586, -23.5456), (-46.6571, -23.5438), (-46.6572, -23.5435), (-46.6592, -23.5422), (-46.6598, -23.5417), (-46.6611, -23.5393), (-46.6630, -23.5377), (-46.6644, -23.5345), (-46.6653, -23.5340), (-46.6675, -23.5333), (-46.6707, -23.5330), (-46.6737, -23.5321), (-46.6757, -23.5309), (-46.6779, -23.5289), (-46.6805, -23.5273), (-46.6842, -23.5260), (-46.6860, -23.5259), (-46.6905, -23.5262), (-46.6971, -23.5262), (-46.6974, -23.5266), (-46.6976, -23.5296)],
]

# Red from Campo Limpo to Vila Gilda (Gigico, 22 Dec 2026, in words): the built-up part of these districts, down to the end of Vila Gilda.
# Drawn by Gigico as yellow, a reference for follow(). These win over the green areas.
YELLOW_ZONES = {
    "Vila Madalena and Pinheiros": [(-46.7041, -23.5630), (-46.7039, -23.5658), (-46.7016, -23.5708), (-46.7004, -23.5721), (-46.6968, -23.5745), (-46.6932, -23.5735), (-46.6901, -23.5715), (-46.6892, -23.5698), (-46.6870, -23.5682), (-46.6778, -23.5644), (-46.6780, -23.5631), (-46.6788, -23.5614), (-46.6829, -23.5561), (-46.6828, -23.5554), (-46.6784, -23.5526), (-46.6781, -23.5514), (-46.6788, -23.5507), (-46.6811, -23.5499), (-46.6838, -23.5494), (-46.6868, -23.5476), (-46.6908, -23.5467), (-46.6969, -23.5414), (-46.6998, -23.5415), (-46.7005, -23.5428), (-46.7005, -23.5439), (-46.6983, -23.5453), (-46.6968, -23.5469), (-46.6960, -23.5488), (-46.6957, -23.5521), (-46.6985, -23.5568)],
    "Vila Leopoldina": [(-46.7478, -23.5312), (-46.7473, -23.5326), (-46.7466, -23.5337), (-46.7463, -23.5341), (-46.7444, -23.5353), (-46.7428, -23.5365), (-46.7402, -23.5387), (-46.7389, -23.5401), (-46.7349, -23.5429), (-46.7336, -23.5442), (-46.7332, -23.5442), (-46.7319, -23.5432), (-46.7306, -23.5425), (-46.7294, -23.5413), (-46.7293, -23.5410), (-46.7293, -23.5395), (-46.7307, -23.5379), (-46.7324, -23.5363), (-46.7351, -23.5329), (-46.7370, -23.5311), (-46.7392, -23.5284), (-46.7409, -23.5267), (-46.7412, -23.5267), (-46.7428, -23.5282), (-46.7443, -23.5292), (-46.7453, -23.5300), (-46.7468, -23.5306), (-46.7478, -23.5308)],
    "Berrini": [(-46.6770, -23.6086), (-46.6802, -23.6128), (-46.6820, -23.6107), (-46.6838, -23.6092), (-46.6860, -23.6077), (-46.6886, -23.6059), (-46.6901, -23.6048), (-46.6919, -23.6043), (-46.6928, -23.6047), (-46.6936, -23.6063), (-46.6943, -23.6075), (-46.6952, -23.6078), (-46.6974, -23.6078), (-46.6980, -23.6085), (-46.6985, -23.6101), (-46.6987, -23.6113), (-46.6988, -23.6127), (-46.6990, -23.6136), (-46.6952, -23.6138), (-46.6925, -23.6144), (-46.6904, -23.6152), (-46.6877, -23.6160), (-46.6849, -23.6168), (-46.6826, -23.6195), (-46.6785, -23.6136), (-46.6772, -23.6105), (-46.6765, -23.6079)],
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
# Gigico drew the yellow part of Itaim Bibi anew (see "Berrini") and wanted the rest of Jardim Paulista off the map.
REDRAWN = ["Itaim Bibi", "Jardim Paulista"]



def coordinates(g):
    """[[ring, ...], ...] in degrees, for the page."""
    g = metres(g.simplify(3), back=True)
    return [[[[round(x, 5), round(y, 5)] for x, y in ring.coords] for ring in (p.exterior, *p.interiors)] for p in getattr(g, "geoms", [g])]


def outline(name):
    q = {"q": f"{'' if name in ASKED else 'Distrito '}{name}, São Paulo", "format": "jsonv2", "polygon_geojson": 1, "limit": 10,
         "viewbox": "-47.0,-23.3,-46.1,-24.0", "bounded": 1, "countrycodes": "br"}
    req = urllib.request.Request("https://nominatim.openstreetmap.org/search?" + urllib.parse.urlencode(q), headers={"User-Agent": "map-prototype"})
    hits = json.load(urllib.request.urlopen(req, timeout=30))
    time.sleep(2)
    return next(h for h in hits if h["category"] == "boundary" and "Polygon" in h["geojson"]["type"])["geojson"]


def red_areas():
    """The rough outlines in metres of the zones and the favela groups, and the water."""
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

    groups, seen = [], set()
    for start in range(len(keys)):
        if start in seen:
            continue
        ids = group(start)
        seen |= ids
        blocks = sum(len(favelas[keys[i]]) for i in ids)
        if blocks >= MIN_BLOCKS or keys[start][1] in LISTED:
            joined = unary_union([shapes[i] for i in ids]).buffer(GAP / 2 + 1).buffer(-GAP / 2 - 1)
            groups.append(joined)

    outlines = {n: metres(Polygon(corners)) for n, corners in RED_ZONES.items()}
    outlines |= {n: close(metres(unary_union(v)), 60).simplify(30) for n, v in zones.items()}
    outlines["Glicério"] = outlines["Glicério"].difference(metres(Polygon(ONLY_YELLOW)))
    loose = []
    for g in groups:
        zone = max(outlines, key=lambda n: outlines[n].intersection(g).area)
        rest = g.difference(outlines[zone])
        if rest.area == g.area:
            loose.append(simple(g, HULL))
        elif rest.area > g.area * .2:   # a good part sticks out of the zone, so the zone grows around it
            outlines[zone] = close(outlines[zone].union(g), 60).simplify(30)
    return [close(unary_union([*outlines.values(), *loose]), 20)], metres(unary_union(water)).simplify(5)


def parts(g, smallest=0):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > smallest]


def close(g, gap):
    """Bridges gaps up to twice `gap` metres and fills the holes."""
    return unary_union([Polygon(p.exterior) for p in parts(g.buffer(gap, 2).buffer(-gap, 2))])


def simple(g, gap):
    """One plain shape around scattered pieces: gaps bridged, holes filled, arms under 40 metres wide cut off."""
    plain = close(g, gap).buffer(40, 2)   # the streets around a favela lie a little outside it
    return (plain.buffer(-60, 2).buffer(60, 2) or plain).simplify(30)


def main(outlines=None):
    red, water = red_areas()
    red = [p for g in red for p in parts(g, 60000)]
    parks = [metres(Polygon(PARKS["Parque do Carmo"])), metres(Polygon(PARKS["Parque Lina e Paulo Raia"]))]
    cut = metres(Polygon(NOT_RED))
    later = [metres(Polygon(corners)) for corners in (*MORE_RED.values(), *MORE_YELLOW.values(), *NOT_YELLOW.values())]

    fine = metres(unary_union([Polygon(corners) for corners in FINE]))
    yellow = [metres(Polygon(corners)) for corners in YELLOW_ZONES.values()]
    for name in [*(n for n in YELLOW if n not in SOUTHWEST[1] and n not in REDRAWN), *ASKED]:
        rest = metres(shape((outlines or {}).get(name) or outline(name)).buffer(0)).difference(fine)
        # Drop corners a drawing left over, under a square kilometre, and the strips under 300 metres wide between a drawing and the district's border, such as the river bank.
        wide = rest.buffer(-150, join_style=2).buffer(151, join_style=2).intersection(rest)
        yellow += parts(wide, 1e6)
    yellow = parts(close(unary_union(yellow), 20))

    # Move every edge to the roads. A park keeps its own edge where it has one.
    load(set().union(*(tiles_near(g, REACH) for g in [*red, *yellow, *parks[:1], cut, *later])))
    with concurrent.futures.ProcessPoolExecutor() as pool:
        carmo, cut, *moved = pool.map(follow, [parks[0], cut, *later, *red, *yellow])
    later, moved = moved[:len(later)], moved[len(later):]
    red, yellow = moved[:len(red)], moved[len(red):]
    red += later[:len(MORE_RED)]
    yellow += later[len(MORE_RED):-len(NOT_YELLOW)]
    fine = unary_union(later[-len(NOT_YELLOW):])
    unpainted = unary_union([carmo, parks[1], water])
    red = close(unary_union(red), 20).difference(unary_union([unpainted, cut]))
    yellow = close(unary_union(yellow), 20).difference(unary_union([red, water, fine]))
    red, yellow = (g.buffer(-20, join_style=2).buffer(20, join_style=2) for g in (red, yellow))   # no strips under 40 metres
    data = {"red": [{"shape": coordinates(p)} for p in parts(red, 60000)], "yellow": [{"shape": coordinates(p)} for p in parts(yellow, 30000)]}
    OUT.write_text(json.dumps(data, separators=(",", ":")))


if __name__ == "__main__":
    main()
