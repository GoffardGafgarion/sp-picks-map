#!/usr/bin/env python3
"""Builds data/quiz.json, the traits behind the "What should I do?" quiz.

    python3 tools/build_quiz.py [visits.json]

Facts and opinions are kept apart:
- `traits` and `with` are judgement calls, made from the owner's reviews and what each place is. Edit them below.
- `hours`, `ticket` come from visits.json (the trip engine's research) or from FACTS below, each with its source.
A place that is not in TRAITS is never suggested. LEFT_OUT says why.
"""
import json, math, sys
from pathlib import Path

from build_pages import add_slugs   # the addresses of the place pages

ROOT = Path(__file__).resolve().parent.parent
places = json.loads((ROOT / "data/places.json").read_text())
add_slugs(places)
visits = {}
if len(sys.argv) > 1:
    visits = {v["url"]: v for v in json.loads(Path(sys.argv[1]).read_text())}

# Trait letters. A 2 after the letter means "this is what the place is about".
#   m morning  n night  v good vibes  f sophisticated  g grassroots  a art  h history  t nature
#   x adrenaline  s shopping  p sports (2 = matches to watch)  w views  b bars and mingling
#   o ball sports: football, volleyball, basketball (2 = big matches, a tour or the museum; 1 = courts to play on)
#   c architecture (from general knowledge of the buildings and their architects, and the reviews)
# After the bar, who it suits: S alone, D a date, F friends, K kids.
TRAITS = {
    # Landmarks, culture
    "São Paulo Cultural Center": "v2 a g2 c | S F",
    "Cine Belas Artes": "a2 n h | S D",
    "Japan House São Paulo": "a2 f v c2 | S D",
    "MIS - Sound and Image Museum": "a2 | S D F",
    "MASP - São Paulo Art Museum": "a2 f h c2 | S D",
    "Japanese Immigration Historical Museum": "h2 g | S",
    "Pinacoteca de São Paulo": "a2 h f c2 | S D",
    "Farol Santander": "w2 h a f n c2 | D F",
    "Football Museum": "p2 h o2 | F K",
    "Palmeiras Trophy Room": "p2 h o2 | F K",
    "São Paulo FC Memorial": "p2 h o2 | F K",
    "Corinthians Memorial": "p2 h g o2 | F K",
    "Museu Catavento": "h v c2 | F K",
    "Tomie Ohtake Museum": "a2 c2 | S D",
    "Ipiranga Museum": "h2 a c2 | S K",
    "Instituto Moreira Salles": "a2 f c2 | S D",
    "Afro Brasil Museum": "a2 h2 g c | S",
    "MAC - Contemporary Art Museum": "a2 w f c2 | S D",
    "MAM - Modern Art Museum": "a2 | S",
    "Lasar Segall Museum": "a2 h c | S",
    "MDS - Sexual Diversity Museum": "h2 g2 a | S F",
    "Itaú Cultural": "a h2 | S",
    "SESC Paulista Viewpoint": "w2 v c | S D F",
    "FIESP Cultural Center": "a2 g c2 | S",
    "Theatro Municipal": "a2 h2 f2 c2 | D",
    "Jewish Museum of São Paulo": "h2 a c | S",
    "Sé Cathedral": "h2 m c2 | S",
    "São Paulo Zoo": "t m | K",
    "Sambodromo do Anhembi": "n2 g2 b c | F",
    "Zu Lai Temple": "v2 h c | S D K",
    "USP's Geosciences Museum": "h2 t | S K",
    "SESC Pompéia": "c2 a h v | S D F K",
    "SESC Belenzinho": "a v c | S D F K",
    "Arts Plaza": "s2 g2 a v | D K",
    # Shops
    "Conjunto Nacional": "s h v c2 | S",
    "Galeria do Rock": "s2 g2 h c | S F",
    "Livraria da Travessa": "s2 v f | S D",
    "Livraria Martins Fontes": "s2 v | S",
    "Shopping Cidade São Paulo": "s2 | F",
    "Shopping Frei Caneca": "s2 | F",
    "Shopping JK Iguatemi": "s2 f2 w | D",
    "Shopping Pátio Paulista": "s2 | F K",
    "Morumbi Shopping": "s2 | F K",
    "Shopping Light": "s2 h c2 | S",
    "Cidade Matarazzo": "s2 f2 h c2 | D",
    "Pinheiros City Market": "s2 v c | S D F",
    "Anália Franco Shopping": "s2 f | F K",
    # Parks and trails
    "São Paulo Botanical Garden": "t2 v2 m | D K",
    "Aclimação Park": "t v2 m2 | S",
    "Juventude Park": "t h p v m o | F",
    "Carmo Park": "t2 v g m | K",
    "Povo Park – Mário Pimenta Camargo": "p m2 v | S F",
    "Tietê Ecological Park": "t2 m x | F K",
    "Belém Park – Manoel Pitta": "t v2 g m | K",
    "Jaraguá State Park": "t2 w2 x m2 | F",
    "Ibirapuera Park": "t v2 p a m2 c2 o | S D F K",
    "Independence Park": "t v2 h2 m c | D F K",
    "Trianon Park": "t2 v m | D",
    "Villa-Lobos Park": "t v2 p m2 o | F K",
    "Jardim da Luz Park": "t h a v | S",
    "Cantareira State Park - Núcleo Pedra Grande": "t2 w2 x m2 | F",
    "Mooca Park": "g2 p v o | K",
    "Toronto City Park": "t2 v2 m | D K",
    "Lina and Paulo Raia Park": "t v m | S",
    "Bicycles Park": "p m2 | S K",
    "Augusta Park": "v2 g2 t | S D F",
    "Butantã Institute Park": "t2 v2 h m | S D K",
    "USP's Clock Square": "v2 t2 m | S D F K",
    "Burle Marx Park": "t2 c2 v m | S D K",
    "Sunset Square": "w2 v2 g | S D F",
    # Football and sports
    "Rua Javari - Estádio Conde Rodolfo Crespi": "p2 g2 h o2 | F",
    "Pacaembu - Mercado Livre Arena": "p2 h c o2 | F K",
    "Morumbi - Estádio Cícero Pompeu de Toledo": "p2 c o2 | F K",
    "Nubank Parque": "p2 n o2 | F",
    "Itaquera - Neo Quimica Arena": "p2 g o2 | F K",
    "Ibirapuera Sports Hall": "p2 n o2 | F",
    "José Liberatti Sports Hall": "p2 n o2 | F",
    "Interlagos Autodrome": "p2 x2 | F",
    # Samba schools
    **{n: "n2 g2 b v | F" for n in [
        "Barroca Zona Sul", "Aguia de Ouro", "Mocidade Alegre", "Unidos de Vila Maria", "Mancha Verde",
        "Academicos do Tucuruvi", "Império de Casa Verde", "Dragões da Real", "Gaviões da Fiel",
        "Independente Tricolor"]},
    # Out of town
    "Santos": "v2 h g | D F K",
    "Guarujá": "v2 t m | F K",
    "Paranapiacaba": "h2 t2 x v c | S D F",
    "Prainha Branca": "t2 v2 x m | D F",
    "São Roque": "f2 v b | D F",
    "Socorro": "x2 t2 | F",
    "Boituva": "x2 w2 m2 | D F",
    "Praia Grande": "v g t | F K",
    "Coffee Museum": "h2 a f c2 | S D",
    "Vila Belmiro": "p2 h o2 | F K",
    "Santos FC Museum": "p2 h o2 | F K",
    "Tomie Ohtake Sculpture": "a2 w v | S D",
    "Santos City Aquarium": "t m | K",
    "Santos Beach Promenade": "v2 t m2 | S D K",
    "Niemeyer Viewpoint": "w2 a c2 | D",
    "Mont Serrat Sanctuary and Viewpoint": "w2 h | D F",
    "Choperia Terraço (São Vicente)": "b w2 v | D F",
    # Bars
    "Bar do Luiz Fernandes": "b2 g2 n | F",
    "Boteco Boa Praça": "b2 v n | F",
    "Charme da Paulista": "b2 g n | S F",
    "Good Game E-Sports Bar": "b2 n p | F",
    "Izakaya Issa": "b f n | D",
    "Kakurega Izakaya": "b f n | D",
    "Kuromoon": "b f2 v n | D",
    "Mocotó - Bar e Restaurante": "b g2 | F",
    "Prainha Paulista": "b2 g n | F",
    "Sancho Bar y Tapas": "b2 n | D F",
    "Soul Botequim": "b2 v n a | D F",
    "Tan Tan": "b2 f2 n | D F",
    "Varal Bar": "b2 n | F",
    "Formosa Hi-Fi": "b2 n2 a2 v f | D F",
    "Moela": "b2 g2 n | F",
    "Huevos de Oro": "b2 f n | D",
    "Santana Bar": "b2 f2 n | D",
    "Bardega": "b2 f2 n | D F",
    "Casa das Caldeiras": "b2 n h c v | F",
    "The Blue Pub": "b2 n p f | S F",
    "Blue Note": "f2 n2 a b w | D",
    # Nightclubs
    "Villa Country": "n2 b2 g | F",
    "Madame": "n2 b2 v | D F",
    "Casa Sincopada": "n2 g2 b v | S D F",
}

LEFT_OUT = {
    "Crystal Lake Path": "officially forbidden to visit, says the review",
    "Obelisk to the 1932 Heroes": "couldn't confirm that the inside is open",
    "Barouche": "newest source found is from 2017",
    "CEAGESP": "recommended for its soup festival, May to August only",
    "Decathlon Paulista": "a sports shop, not an outing",
    "Plaza Sul Shopping": "everyday mall", "Shopping Interlagos": "everyday mall",
    "Shopping Market Place": "everyday mall", "Shopping Metrô Santa Cruz": "everyday mall",
    "Shopping Metrô Tucuruvi": "everyday mall", "Top Center Shopping": "everyday mall",
    "Praiamar Shopping": "everyday mall", "Miramar Shopping": "everyday mall",
    "Bixiga Antiques Market": "only on some days, and the quiz does not ask the day",
    "Benedito Calixto's Antiques Market": "only on some days, and the quiz does not ask the day",
    "Paulista Antiques Market": "only on some days, and the quiz does not ask the day",
    "Trianon Arts Market": "only on some days, and the quiz does not ask the day",
    "Ipiranga Market": "only on some days, and the quiz does not ask the day",
    "Eastern European Fair": "only on some days, and the quiz does not ask the day",
    "Feira Estranha": "only on some days, and the quiz does not ask the day",
    "USP's Museum of Archeology and Ethnology": "the exhibition may be closed: USP's own pages disagree",
}
# Bars that are in neither list are places for a cheap lunch or a snack. They are only used as food stops.

# Places the owner asked for by name, although they expect 4 stars and the quiz asks 5 of places they haven't visited.
ASKED_FOR = {"Palmeiras Trophy Room", "São Paulo FC Memorial", "Corinthians Memorial", "Casa Sincopada"}

# Restaurants get their traits from type and price, in quiz.js. These are extra, asked for by the owner.
FOOD_TRAITS = {"Moocaires": {"o": 2}}

# Inside a red zone of Areas to avoid, and still suggested because the owner asked for it. The quiz shows this text.
WARNING = {
    "Museu Catavento": "Heads up: it's inside one of the areas to avoid on our map. Go straight there, in the daytime.",
}

# Researched on 2026-12-23. They replace what visits.json says. `check` = the source is old.
S = "https://turismosantos.com.br/en/"
TABLE = "the owner's table, column Opening hours"
FACTS = {
    "Butantã Institute Park": {"hours": "Tu-Su 07:00-17:00", "ticket": "Park free, museums R$ 10", "source": "https://saopauloparacriancas.com.br/parque-da-ciencia-butantan/"},
    "USP's Clock Square": {"hours": "Mo-Fr 05:00-20:00; Sa 05:00-14:00", "source": TABLE},
    "USP's Geosciences Museum": {"hours": "Tu-Fr 09:00-18:00; Sa 10:00-16:00", "ticket": "Free", "check": "a page from June 2025 says Mo-Fr 10:00-18:00: https://catracalivre.com.br/gira/museu-de-geociencias-usp-sp/", "source": TABLE},
    "Burle Marx Park": {"hours": "Mo-Su 07:00-19:00", "ticket": "Free", "source": "https://catracalivre.com.br/gira/parque-burle-marx-sp/"},
    "Sunset Square": {"hours": "Mo-Su 06:00-20:00", "check": "another source says it closes at 19:00", "source": TABLE},
    "SESC Pompéia": {"hours": "Tu-Sa 10:00-22:00; Su 10:00-19:00", "ticket": "Free to visit", "source": TABLE},
    "SESC Belenzinho": {"hours": "Tu-Sa 09:00-21:00; Su 09:00-18:00", "ticket": "Free to visit", "source": TABLE},
    "Anália Franco Shopping": {"hours": "Mo-Sa 10:00-22:00; Su 14:00-20:00", "source": TABLE},
    "Blue Note": {"hours": "Tu-Fr 12:00-01:30; Sa 19:00-02:00; Su 19:00-24:00", "source": TABLE},
    "Villa Country": {"hours": "Fr 18:00-24:00; Sa 14:00-24:00; Su 16:00-24:00", "check": "source from 2024", "source": TABLE},
    "Casa Sincopada": {"hours": "Fr 19:00-23:00; Sa 16:00-23:00; Su 14:00-21:00", "check": "hours from the opening program", "source": TABLE},
    "Madame": {"hours": "Fr,Sa 23:30-06:00; Su 19:00-24:00", "check": "source from 2021", "source": TABLE},
    "Pinheiros City Market": {"hours": "Mo-Sa 08:00-18:00", "source": "https://prefeitura.sp.gov.br/web/sesana/w/mercados-municipais-de-s%C3%A3o-paulo"},
    "MAM - Modern Art Museum": {"hours": "Tu-Su 10:00-18:00", "check": None, "source": "https://mam.org.br/wp-content/uploads/2026/09/release-en-reabertura-mam-sao-paulo.pdf"},
    "Pinacoteca de São Paulo": {"ticket": "R$ 40, free on Saturdays", "source": "https://blog.blablacar.com.br/?p=21419"},
    "Farol Santander": {"hours": "Tu-Su 09:00-20:00", "ticket": "R$ 45", "source": "https://www.farolsantander.com.br/en/sp/tickets"},
    "São Paulo Zoo": {"ticket": "From R$ 99.90", "source": "https://www.dci.com.br/dci-sp/zoologico-de-sao-paulo/232262"},
    "Santos City Aquarium": {"hours": "Tu-Su 09:00-18:00", "ticket": "R$ 20, cash or Pix", "source": "https://prensamercosur.org/2026/12/21/totalmente-renovado-aquario-de-santos-reabre-com-viagem-imersiva-pelo-fundo-do-mar/"},
    "Coffee Museum": {"hours": "Tu-Sa 09:00-18:00; Su 10:00-18:00", "ticket": "R$ 10, free on Saturdays", "source": S + "content/coffee-museum"},
    "Mont Serrat Sanctuary and Viewpoint": {"hours": "Mo-Th 08:00-20:00; Fr,Sa 08:00-02:00; Su 08:00-20:30", "ticket": "Funicular from R$ 33", "source": S + "content/monte-serrat"},
    "Santos FC Museum": {"hours": "Tu-Su 09:00-18:00", "ticket": "R$ 40, or R$ 80 with the stadium tour", "source": S + "node/89"},
    "Palmeiras Trophy Room": {"hours": "Mo-Fr 09:00-18:30; Sa,Su 09:00-18:00", "ticket": "R$ 90, with the stadium tour", "source": "https://www.palmeiras.com.br/sala-de-trofeus/"},
    "São Paulo FC Memorial": {"ticket": "R$ 40", "source": "https://passaportefc.com/produto/visita-ao-memorial/"},
    "Corinthians Memorial": {"hours": "Tu-Fr 10:00-17:00; Sa,Su 10:00-16:00", "ticket": "R$ 10", "source": "https://www.meutimao.com.br/noticias-do-corinthians/523832/corinthians-leva-taca-da-copa-do-brasil-ao-memorial-do-parque-sao-jorge-veja-horarios-de-visitacao"},
    "Vila Belmiro": {"hours": "Tu-Su 10:00-17:00", "ticket": "Tour R$ 80", "source": S + "node/89"},
    "Formosa Hi-Fi": {"hours": "Tu-Th,Su 19:00-24:00; Fr,Sa 19:00-02:00", "ticket": "R$ 20 entry", "check": "source from 2025", "source": "https://catracalivre.com.br/gira/formosa-hi-fi-sao-paulo/"},
    "Moela": {"hours": "Mo-Fr 18:00-24:00; Sa 12:00-24:00; Su 14:00-22:00", "check": "source from 2021", "source": "https://baressp.com.br/bares/moela"},
    "Bardega": {"hours": "Tu-Sa 18:30-01:00", "source": "https://www.baressp.com.br/bares/bardega-wine-bar"},
    "Santana Bar": {"hours": "Mo,We-Fr 16:00-21:00; Sa,Su 14:00-21:00", "check": "source from 2022", "source": "https://www.baressp.com.br/bares/santana-bar"},
    "Soul Botequim": {"hours": "Tu-Th 16:00-24:00; Fr,Sa 12:00-24:00; Su 12:00-21:00", "check": "source from 2024", "source": "https://www.baressp.com.br/bares/soul-botequim"},
}

# One neutral line for places the owner hasn't written about. Never shown as the owner's words.
SAMBA = "One of the city's Carnival samba schools. Go on a rehearsal or party night, and check their Instagram for dates."
ABOUT = {
    "Rua Javari - Estádio Conde Rodolfo Crespi": "Juventus' tiny old ground in Mooca. Go on a match day.",
    "São Paulo Botanical Garden": "Gardens, lakes and Atlantic Forest in the south of the city.",
    "Shopping Frei Caneca": "A mall near Paulista and Augusta, with a cinema and a theater.",
    "Livraria Martins Fontes": "A big bookstore on Paulista.",
    "Pacaembu - Mercado Livre Arena": "The city's classic stadium from 1940. The Football Museum is in the same building.",
    "Morumbi - Estádio Cícero Pompeu de Toledo": "Home of São Paulo FC, with guided tours.",
    "Nubank Parque": "Home of Palmeiras, with guided tours and big concerts.",
    "Itaquera - Neo Quimica Arena": "Home of Corinthians and of the 2014 World Cup opening match, with guided tours.",
    "Cantareira State Park - Núcleo Pedra Grande": "A forest walk up to a huge rock with the whole city below.",
    "Theatro Municipal": "The 1911 opera house. There are free guided visits in English.",
    "Shopping Light": "A mall inside a historic downtown building, beside the Viaduto do Chá.",
    "Augusta Park": "A pocket of green downtown that neighbors spent decades fighting for.",
    "Jewish Museum of São Paulo": "Jewish history and art inside a former synagogue.",
    "Coffee Museum": "The old Coffee Exchange in Santos, now a museum with a café.",
    "Vila Belmiro": "The Santos FC ground where Pelé played.",
    "Santos FC Museum": "Pelé's club tells its story, inside the stadium.",
    "Palmeiras Trophy Room": "The club's trophies, inside Nubank Parque. It closes three hours before Palmeiras' home games.",
    "São Paulo FC Memorial": "The club's trophies, inside Morumbi stadium. Pick a day and time online before you go.",
    "Corinthians Memorial": "The club's trophies and history, at its old home in Parque São Jorge.",
    "Tomie Ohtake Sculpture": "A giant sculpture by the sea, made for 100 years of Japanese immigration.",
    "Santos City Aquarium": "It reopened in December 2026 after a full renovation.",
    "Santos Beach Promenade": "Kilometers of gardens between the avenue and the sand.",
    "Niemeyer Viewpoint": "A lookout over the bay, designed by Oscar Niemeyer.",
    "Mont Serrat Sanctuary and Viewpoint": "A hilltop chapel with a view all around. Take the funicular or 402 steps.",
    "Bar do Luiz Fernandes": "A traditional neighborhood boteco.",
    "Kakurega Izakaya": "A Japanese bar for skewers and small plates.",
    "Mocotó - Bar e Restaurante": "Food from Brazil's Northeast, far from the tourist trail.",
    "Prainha Paulista": "An easy bar for a beer near Paulista.",
    "Sancho Bar y Tapas": "A Spanish bar for tapas.",
    "Soul Botequim": "A boteco in Brooklin with craft beer, cocktails and jazz on most days.",
    "Tan Tan": "Cocktails and ramen in Pinheiros.",
    "Varal Bar": "A bar for a night out with friends.",
    "Formosa Hi-Fi": "Bar and dance floor under the Viaduto do Chá, playing vinyl only, on a serious sound system.",
    "Huevos de Oro": "A Spanish bar for tapas and drinks.",
    "Santana Bar": "A small cocktail bar in a Pinheiros townhouse, with a long list of classics.",
    "Bardega": "Pour your own wine: about 110 labels, by the taste or the glass.",
}

# Public parks and buildings with no gate price, from general knowledge, not looked up one by one.
FREE_GUESS = ["Aclimação Park", "Juventude Park", "Carmo Park", "Povo Park – Mário Pimenta Camargo", "Tietê Ecological Park",
    "Belém Park – Manoel Pitta", "Ibirapuera Park", "Independence Park", "Trianon Park", "Villa-Lobos Park",
    "Jardim da Luz Park", "Mooca Park", "Toronto City Park", "Lina and Paulo Raia Park", "Bicycles Park", "Augusta Park",
    "Sé Cathedral", "São Paulo Cultural Center", "Santos Beach Promenade", "Tomie Ohtake Sculpture", "Niemeyer Viewpoint",
    "Galeria do Rock", "Conjunto Nacional", "USP's Clock Square", "Sunset Square"]


def km(a, b):
    k = math.cos(math.radians(a["lat"]))
    return 111.32 * math.hypot(a["lat"] - b["lat"], (a["lng"] - b["lng"]) * k)


def in_ring(x, y, ring):
    inside = False
    for (a, b), (c, d) in zip(ring, ring[1:] + ring[:1]):
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            inside = not inside
    return inside


red = [ring for area in json.loads((ROOT / "data/areas.json").read_text())["red"] for poly in area["shape"] for ring in poly]
in_red = lambda p: sum(in_ring(p["lng"], p["lat"], r) for r in red) % 2 == 1
transit = json.loads((ROOT / "data/transit.json").read_text())
stations = transit["stations"]
SE = {"lat": -23.5503, "lng": -46.6339}
# Out of town: a day trip, or farther than 22 km from Sé
reach = lambda p: "out" if "Day Trips" in p["categories"] or km(p, SE) > 22 else "metro" if min(km(p, s) for s in stations) <= 1.5 else "city"
good = lambda p: p["rating"] >= (4 if p["visited"] or p["name"] in ASKED_FOR else 5)   # the trip engine's bar for quality

names = [p["name"] for p in places]
for n in [*FOOD_TRAITS, *TRAITS, *LEFT_OUT, *FACTS, *ABOUT, *FREE_GUESS]:
    assert names.count(n) == 1, f"{n}: found {names.count(n)} times in places.json"

out = []
for p in places:
    cats = set(p["categories"])
    if p["name"] not in TRAITS:
        if good(p) and cats - {"Restaurants", "Seasonals"} and p["name"] not in LEFT_OUT and "Bars" not in cats:
            raise SystemExit(f"{p['name']} has no traits: add it to TRAITS or LEFT_OUT")
        continue
    assert good(p) and in_red(p) == (p["name"] in WARNING), p["name"]
    vibe, company = TRAITS[p["name"]].split("|")
    q = {"name": p["name"], "slug": p["slug"], "traits": {t[0]: int(t[1:] or 1) for t in vibe.split()}, "with": company.split()}
    fact = {k: v for k, v in visits.get(p["url"], {}).items() if k in ("hours", "ticket", "check", "event")}
    fact.update(FACTS.get(p["name"], {}))
    q.update({k: v for k, v in fact.items() if v})
    ticket = q.get("ticket", "")
    if ticket.startswith("Free") or "free" in ticket or p["name"] in FREE_GUESS:
        q["cheap"] = 2 if not ticket.startswith("R$") else 1
    if p["name"] in FREE_GUESS and not ticket:
        q["free_guess"] = True
    if not p["review"]:
        q["about"] = SAMBA if "Samba School" in cats else ABOUT[p["name"]]
    if p["name"] in ASKED_FOR:
        q["asked_for"] = True
    if p["name"] in WARNING:
        q["warning"] = WARNING[p["name"]]
    q["reach"] = reach(p)
    out.append(q)

# Every good restaurant and bar outside the red zones. Its traits follow from its type and price, in quiz.js.
food = [{"url": p["url"], "slug": p["slug"], "reach": reach(p), **({"traits": FOOD_TRAITS[p["name"]]} if p["name"] in FOOD_TRAITS else {})} for p in places
        if {"Restaurants", "Bars"} & set(p["categories"]) and good(p) and not in_red(p) and p["name"] not in LEFT_OUT]
assert len({p["url"] for p in places}) == len(places), "two places share a link"
(ROOT / "data/quiz.json").write_text('{"food": [\n' + ",\n".join(json.dumps(f, ensure_ascii=False) for f in food) + '\n],\n"places": [\n' + ",\n".join(json.dumps(q, ensure_ascii=False) for q in out) + "\n]}\n")
bars = [p["name"] for p in places if "Bars" in p["categories"] and good(p) and p["name"] not in TRAITS and p["name"] not in LEFT_OUT]
print(len(out), "places;", len(food), "restaurants and bars;", len(LEFT_OUT), "left out;", len(bars), "everyday bars:", ", ".join(bars))
for r in ("metro", "city", "out"):
    print(r, sum(q["reach"] == r for q in out), [q["name"] for q in out if q["reach"] == r] if r != "metro" else "")
print("no hours:", [q["name"] for q in out if not q.get("hours") and not q.get("event")])
