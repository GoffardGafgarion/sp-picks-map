"""Builds data/transit.json: metro and train lines with their real tracks, and the stations on them.

Run: pip install mapbox-vector-tile && python3 tools/build_transit.py
Tracks and station points come from OpenStreetMap (ODbL), read from the OpenFreeMap tiles the map already uses.
Only the station order, the colours and the open stretches are written by hand, below.
When a stretch opens, add its stations here and run this again.
"""
import collections, heapq, json, math, pathlib, re, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
import mapbox_vector_tile

ROOT = pathlib.Path(__file__).parent.parent
CACHE = pathlib.Path(tempfile.gettempdir()) / "sp-transit-tiles"
N = 2 ** 14  # tiles per side at zoom 14, the most detailed level
BOX = (-23.80, -47.02, -23.15, -46.14)  # south, west, north, east
START = (-23.5353, -46.6344)  # Luz. The download follows the rails from here.

EXPRESS = "GRU"  # a thinner line in the colour of Line 13, which it belongs to (black on the official map)

# (number, name, system, track kind, colour, stretches). Checked December 2026.
# Colours, routes and stops follow the state's official map, July 2026:
# https://triviatrens.s3.dualstack.sa-east-1.amazonaws.com/assets/gallery/docs/mapaderede.pdf
LINES = [
    (1, "Blue", "metro", "subway", "#0053a0", ["Tucuruvi|Parada Inglesa|Jardim São Paulo|Santana|Carandiru|Portuguesa-Tietê|Armênia|Tiradentes|Luz|São Bento|Sé|Japão|São Joaquim|Vergueiro|Paraíso|Ana Rosa|Vila Mariana|Santa Cruz|Praça da Árvore|Saúde|São Judas|Conceição|Jabaquara"]),
    (2, "Green", "metro", "subway", "#008062", ["Vila Madalena|Santuário|Clínicas|Consolação|Trianon|Brigadeiro|Paraíso|Ana Rosa|Chácara Klabin|Santos|Alto do Ipiranga|Sacomã|Tamanduateí|Vila Prudente"]),
    (3, "Red", "metro", "subway", "#ef4135", ["Palmeiras|Marechal|Santa Cecília|República|Anhangabaú|Sé|Pedro II|Brás|Bresser|Belém|Tatuapé|Carrão|Penha|Vila Matilde|Guilhermina|Patriarca|Artur Alvim|Corinthians"]),
    (4, "Yellow", "metro", "subway", "#ffd500", ["Luz|República|Higienópolis|Paulista|Oscar Freire|Fradique|Faria Lima|Pinheiros|Butantã|São Paulo –|Vila Sônia"]),
    (5, "Lilac", "metro", "subway", "#784e9f", ["Capão Redondo|Campo Limpo|Vila das Belezas|Giovanni|Santo Amaro|Largo Treze|Adolfo|Alto da Boa|Borba Gato|Brooklin|Campo Belo|Eucaliptos|Moema|AACD|Hospital São Paulo|Santa Cruz|Chácara Klabin"]),
    (6, "Orange", "metro", "subway", "#f37422", ["João Paulo I|Freguesia|Santa Marina|Água Branca|SESC|Perdizes"]),
    (7, "Ruby", "train", "rail", "#a01866", ["Palmeiras|Água Branca|Lapa|Piqueri|Pirituba|Vila Clarice|Jaraguá|Vila Aurora|Perus|Caieiras|Franco da Rocha|Baltazar|Francisco Morato|Botujuru|Campo Limpo Paulista|Várzea|Jundiaí"]),
    (8, "Diamond", "train", "rail", "#9e9e95", ["Júlio Prestes|Palmeiras|Lapa - Senac|Domingos|Imperatriz|Presidente Altino|Osasco|Comandante|Quitaúna|General|Carapicuíba|Santa Terezinha|Antônio João|Barueri|Jardim Belval|Jardim Silveira|Jandira|Sagrado|Engenheiro Cardoso|Itapevi|Santa Rita|Ambuitá|Amador Bueno"]),
    (9, "Emerald", "train", "rail", "#00a88e", ["Osasco|Presidente Altino|Ceasa|Villa Lobos|Cidade Universitária|Pinheiros|Hebraica|Cidade Jardim|Vila Olímpia|Berrini|Morumbi - Claro|Granja|João Dias|Santo Amaro|Socorro|Jurubatuba|Autódromo|Primavera|Grajaú|Mendes|Varginha"]),
    (10, "Turquoise", "train", "rail", "#007c8f", ["Palmeiras|Luz|Brás|Juventus|Ipiranga|Tamanduateí|São Caetano|Utinga|Prefeito Saladino|Santo André|Capuava|Mauá|Guapituba|Ribeirão|Rio Grande"]),
    (11, "Coral", "train", "rail", "#f04e22", ["Palmeiras|Luz|Brás|Tatuapé|Corinthians|Dom Bosco|José Bonifácio|Guaianases|Antonio Gianetti|Ferraz|Poá|Calmon|Suzano|Jundiapeba|Braz Cubas|Mogi|Estudantes"]),
    (12, "Sapphire", "train", "rail", "#013f88", ["Brás|Tatuapé|Engenheiro Goulart|USP|Comendador|São Miguel|Jardim Helena|Itaim|Jardim Romano|Engenheiro Manoel|Itaquaquecetuba|Aracaré|Calmon"]),
    (13, "Jade", "train", "rail", "#00ac5b", ["Engenheiro Goulart|Guarulhos-Cecap|Aeroporto Guarulhos"]),
    (15, "Silver", "metro", "monorail", "#848c90", ["Vila Prudente|Oratório|São Lucas|Camilo|Vila Tolstói|Vila União|Jardim Planalto|Sapopemba|Fazenda|São Mateus|Jardim Colonial"]),
    (17, "Gold", "metro", "monorail", "#917f57", ["Morumbi|Chucri|Vila Cordeiro|Campo Belo|Vereador|Brooklin Paulista|Aeroporto de Congonhas", "Brooklin Paulista|Washington Luís"]),
    # Stops only at Palmeiras-Barra Funda, Luz, Guarulhos-Cecap and the airport, plus Brás on the way back.
    # The other names only guide it along the tracks it shares.
    (EXPRESS, "Airport Express", "train", "rail", "#00ac5b", ["Palmeiras|Luz|Brás|Tatuapé|Engenheiro Goulart|Guarulhos-Cecap|Aeroporto Guarulhos"]),
]
# Spellings tidied for the map.
SHOW = {"Santo André-Prefeito Celso Daniel": "Santo André - Prefeito Celso Daniel", "Palmeiras-Barra Funda": "Palmeiras - Barra Funda", "Jurubatuba- Senac": "Jurubatuba - Senac"}
# Lines that share a corridor are drawn side by side: (line, from, to, place across the corridor).
SIDE = [(10, "Palmeiras", "Brás", -.5), (11, "Palmeiras", "Brás", .5), (9, "Osasco", "Presidente Altino", .5), (8, "Presidente Altino", "Osasco", .5),
        (3, "Brás", "Tatuapé", 1), (11, "Brás", "Tatuapé", 0), (12, "Brás", "Tatuapé", -1), (3, "Tatuapé", "Corinthians", 1), (11, "Tatuapé", "Corinthians", 0), (12, "Tatuapé", "Engenheiro Goulart", -1),
        (7, "Palmeiras", "Lapa", .5), (8, "Palmeiras", "Lapa - Senac", -.5), (8, "Júlio Prestes", "Palmeiras", -1.5), (17, "Morumbi", "Chucri", 1),
        (1, "Paraíso", "Ana Rosa", .5), (2, "Paraíso", "Ana Rosa", -.5),
        (EXPRESS, "Palmeiras", "Brás", -1.5), (EXPRESS, "Brás", "Engenheiro Goulart", -2), (EXPRESS, "Engenheiro Goulart", "Aeroporto Guarulhos", -1.25)]

KX = 111320 * math.cos(math.radians(23.5))
metres = lambda a, b: math.hypot((a[0] - b[0]) * 110740, (a[1] - b[1]) * KX)


def tile_of(lat, lng):
    return int((lng + 180) / 360 * N), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * N)


def download():
    CACHE.mkdir(exist_ok=True)
    curl = ["curl", "-sSf", "--retry", "3", "-m", "30", "--compressed"]
    url = json.loads(subprocess.run([*curl, "https://tiles.openfreemap.org/planet"], check=True, capture_output=True).stdout)["tiles"][0]
    version = url.split("/planet/")[1].split("/")[0]

    def get(t):
        f = CACHE / f"{version}_{t[0]}_{t[1]}.pbf"
        if not f.exists():
            subprocess.run([*curl, url.format(z=14, x=t[0], y=t[1]), "-o", f], check=True)
        return t, mapbox_vector_tile.decode(f.read_bytes(), default_options={"y_coord_down": True})

    saved = CACHE / f"{version}.json"
    if saved.exists():
        return json.loads(saved.read_text())

    (x0, y1), (x1, y0) = tile_of(BOX[0], BOX[1]), tile_of(BOX[2], BOX[3])
    todo, done, tracks, stops = {tile_of(*START)}, set(), [], []
    with ThreadPoolExecutor(8) as pool:
        while todo:
            done |= todo
            found = set()
            for (tx, ty), d in pool.map(get, sorted(todo)):
                def point(p, e):
                    return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty + p[1] / e) / N)))), (tx + p[0] / e) / N * 360 - 180
                rails = d.get("transportation", {"features": [], "extent": 1})
                e = rails["extent"]
                for f in rails["features"]:
                    p, g = f["properties"], f["geometry"]
                    if p.get("class") not in ("rail", "transit") or g["type"] not in ("LineString", "MultiLineString"):
                        continue
                    for c in [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]:
                        tracks.append((p.get("subclass"), p.get("service"), [point(z, e) for z in c]))
                        for x, y in c:
                            for out, dx, dy in ((x <= 0, -1, 0), (x >= e, 1, 0), (y <= 0, 0, -1), (y >= e, 0, 1)):
                                t = tx + dx, ty + dy
                                if out and x0 <= t[0] <= x1 and y0 <= t[1] <= y1:
                                    found.add(t)
                pois = d.get("poi", {"features": [], "extent": 1})
                for f in pois["features"]:
                    if f["properties"].get("class") == "railway" and f["properties"].get("name"):
                        name = re.sub(r"^Estação (da |de Metrô )?", "", f["properties"]["name"].split(";")[-1])
                        stops.append((name, *point(f["geometry"]["coordinates"], pois["extent"])))
            todo = found - done
    saved.write_text(json.dumps((tracks, stops)))
    return tracks, stops


def graph(tracks, kind):
    """Track points every 15 m at most, joined where tiles and tracks meet."""
    edges, ends, cells = collections.defaultdict(list), [], collections.defaultdict(list)
    for sub, service, line in tracks:
        if sub != kind:
            continue
        cost = 6 if service in ("yard", "spur") else 2 if service else 1
        line = [tuple(p) for p in line]
        pts = [line[0]]
        for a, b in zip(line, line[1:]):
            n = max(1, math.ceil(metres(a, b) / 15))
            pts += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(1, n + 1)]
        for a, b in zip(pts, pts[1:]):
            edges[a].append((b, metres(a, b) * cost)); edges[b].append((a, metres(a, b) * cost))
        ends += [pts[0], pts[-1]]
    for p in edges:
        cells[int(p[0] * 5000), int(p[1] * 5000)].append(p)
    near = lambda p, r: [q for i in range(-1, 2) for j in range(-1, 2) for q in cells.get((int(p[0] * 5000) + i, int(p[1] * 5000) + j), []) if metres(p, q) <= r]
    for p in ends:
        for q in near(p, 10):
            if q != p:
                edges[p].append((q, metres(p, q) * 3 + 1)); edges[q].append((p, metres(p, q) * 3 + 1))
    return edges


def route(edges, a, b):
    """Shortest way along the tracks between two station points, starting from any track within 250 m."""
    best, back, heap = {}, {}, []
    for p in edges:
        d = metres(p, a)
        if d < 250:
            best[p] = d * 2; heapq.heappush(heap, (d * 2, p))
    goals = {p: metres(p, b) * 2 for p in edges if metres(p, b) < 250}
    end = (math.inf, None)
    while heap:
        d, p = heapq.heappop(heap)
        if d > end[0]:
            break
        if d > best[p]:
            continue
        if p in goals and d + goals[p] < end[0]:
            end = d + goals[p], p
        for q, w in edges[p]:
            if d + w < best.get(q, math.inf):
                best[q] = d + w; back[q] = p; heapq.heappush(heap, (d + w, q))
    assert end[1], f"no track between {a} and {b}"
    path = [end[1]]
    while path[-1] in back:
        path.append(back[path[-1]])
    return path[::-1]


def simplify(pts, tol=3):
    keep, stack = {0, len(pts) - 1}, [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        ax, ay, bx, by = pts[i][1] * KX, pts[i][0] * 110740, pts[j][1] * KX, pts[j][0] * 110740
        L = math.hypot(bx - ax, by - ay)
        far, k = 0, None
        for m in range(i + 1, j):
            x, y = pts[m][1] * KX - ax, pts[m][0] * 110740 - ay
            t = max(0, min(1, (x * (bx - ax) + y * (by - ay)) / L ** 2)) if L else 0
            d = math.hypot(x - t * (bx - ax), y - t * (by - ay))
            if d > far:
                far, k = d, m
        if far > tol:
            keep.add(k); stack += [(i, k), (k, j)]
    return [pts[i] for i in sorted(keep)]


def main():
    tracks, stops = download()
    graphs = {k: graph(tracks, k) for k in ("subway", "rail", "monorail")}

    def find(short, kind, prev):
        hits = [s for s in stops if s[0] == short] or [s for s in stops if s[0].startswith(short)]
        assert hits, f"station not found: {short}"
        # The same name can stand for a metro and a train station: take the one closest to this kind of track.
        gap = lambda s: min((metres(p, s[1:]) for p in graphs[kind]), default=9e9)
        return hits[0] if len(hits) == 1 else min(hits, key=lambda s: (gap(s) + (metres(s[1:], prev) / 100 if prev else 0)))

    lines, stations = [], {}
    for ref, name, system, kind, color, stretches in LINES:
        parts = []
        for stretch in stretches:
            shorts, found = stretch.split("|"), []
            for s in shorts:
                found.append(find(s, kind, found[-1][1:] if found else None))
            segs = [route(graphs[kind], a[1:], b[1:]) for a, b in zip(found, found[1:])]
            for i, seg in enumerate(segs):
                ratio = sum(metres(a, b) for a, b in zip(seg, seg[1:])) / metres(found[i][1:], found[i + 1][1:])
                if ratio > 1.35:
                    print(f"check line {ref}: {shorts[i]} to {shorts[i + 1]} is {ratio:.2f} times the straight line")
            # Consecutive stretches must meet: both ends move to the station's point on the track.
            for i, s in enumerate(found):
                at = segs[i][0] if i < len(segs) else segs[-1][-1]
                if 0 < i < len(segs):
                    segs[i - 1].append(at)
                if ref == EXPRESS:  # every station it uses is already on another line
                    continue
                key = SHOW.get(s[0], s[0]), system
                stations.setdefault(key, []).append((ref, at))
            side = [0] * len(segs)
            for r, a, b, place in SIDE:
                if r == ref and a in shorts and b in shorts:
                    i, j = shorts.index(a), shorts.index(b)
                    side[i:j] = [place] * (j - i)
            i = 0
            while i < len(segs):
                j = i
                run = list(segs[i])
                while j + 1 < len(segs) and side[j + 1] == side[i]:
                    j += 1; run += segs[j][1:]
                parts.append({"side": side[i], "path": [[round(p[1], 5), round(p[0], 5)] for p in simplify(run)]})
                i = j + 1
        lines.append({"ref": ref, "name": name, "system": system, "color": color, **({"thin": True} if ref == EXPRESS else {}), "parts": parts})
    out = []
    for (name, system), at in stations.items():
        lat, lng = (sum(p[k] for _, p in at) / len(at) for k in (0, 1))
        spread = max(metres((lat, lng), p) for _, p in at)
        if spread > 150:
            print(f"check {name}: its lines are {spread:.0f} m from the symbol")
        out.append({"name": name, "system": system, "lines": sorted({r for r, _ in at}), "lat": round(lat, 5), "lng": round(lng, 5)})
        # Platforms far apart, such as lines 1 and 4 at Luz, get a symbol each when zoomed in.
        if spread > 40:
            out[-1]["platforms"] = [{"lat": round(p[0], 5), "lng": round(p[1], 5)} for _, p in at]
    out.sort(key=lambda s: (s["name"], s["system"]))
    rows = lambda items: ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in items)
    (ROOT / "data/transit.json").write_text(f'{{"lines":[\n{rows(lines)}\n],"stations":[\n{rows(out)}\n]}}\n')
    print(len(lines), "lines,", len(out), "stations")


main()
