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

SHUTTLE = "GRU shuttle"  # not on the official map, so the grey is ours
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
    # The Aeromóvel: free, every day from 4:00 to midnight, back and forth between the train station and Terminal 3.
    # https://www.guarulhoshoje.com.br/2026/09/30/aeromovel-de-guarulhos-amplia-horario-e-passa-a-operar-no-mesmo-periodo-dos-trens-da-cptm/
    (SHUTTLE, "Airport shuttle", "shuttle", "light_rail", "#3c4146", ["Integração CPTM|Terminal 1|Terminal 2|Terminal 3"]),
]
# Spellings tidied for the map.
SHOW = {"Santo André-Prefeito Celso Daniel": "Santo André - Prefeito Celso Daniel", "Palmeiras-Barra Funda": "Palmeiras - Barra Funda", "Jurubatuba- Senac": "Jurubatuba - Senac"}
# Lines that share a corridor are drawn side by side, all measured from one track so they stay parallel.
# (line, line whose track it takes, from, to)
FOLLOW = [(10, 11, "Palmeiras", "Brás"), (12, 11, "Brás", "Engenheiro Goulart"), (12, 11, "Aracaré", "Calmon"), (13, 12, "Engenheiro Goulart", "Guarulhos-Cecap"),
          (8, 11, "Júlio Prestes", "Palmeiras"), (8, 7, "Palmeiras", "Lapa - Senac"), (9, 8, "Osasco", "Ceasa"), (17, 9, "Morumbi", "Chucri"), (2, 1, "Paraíso", "Santos"),
          (EXPRESS, 11, "Palmeiras", "Tatuapé"), (EXPRESS, 12, "Tatuapé", "Engenheiro Goulart"), (EXPRESS, 13, "Engenheiro Goulart", "Aeroporto Guarulhos")]
# (line, from, to, place across the corridor, in line widths to the right of the way the stations are listed).
# The Airport Express is thinner, so it sits .8 from its neighbour instead of 1.
SIDE = [(3, "Palmeiras", "Marechal", 1.5), (3, "Brás", "Corinthians", .5), (10, "Palmeiras", "Brás", .5), (11, "Palmeiras", "Estudantes", -.5),
        (12, "Brás", "Engenheiro Goulart", -1.5), (12, "Engenheiro Goulart", "Aracaré", -.5), (12, "Aracaré", "Calmon", -1.5),
        (13, "Engenheiro Goulart", "Guarulhos-Cecap", -1.5), (13, "Guarulhos-Cecap", "Aeroporto Guarulhos", -.5),
        (EXPRESS, "Palmeiras", "Brás", -1.3), (EXPRESS, "Brás", "Guarulhos-Cecap", -2.3), (EXPRESS, "Guarulhos-Cecap", "Aeroporto Guarulhos", -1.3),
        (7, "Palmeiras", "Lapa", .5), (8, "Júlio Prestes", "Palmeiras", -1.5), (8, "Palmeiras", "Lapa - Senac", -.5), (8, "Imperatriz", "Osasco", .5),
        (9, "Osasco", "Ceasa", .5), (9, "Berrini", "Granja", .5), (17, "Morumbi", "Vila Cordeiro", 1), (1, "Vergueiro", "Vila Mariana", .5), (2, "Brigadeiro", "Chácara Klabin", -.5)]
SHIFT = 400  # metres a line takes to move from one place to the next
AFTER = {(1, "Vila Mariana"), (2, "Chácara Klabin"), (10, "Brás"), (8, "Palmeiras"), (8, "Lapa - Senac"), (7, "Lapa"), (8, "Osasco")}  # changes place after the station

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


def route(edges, stops):
    """Shortest way along the tracks past every station point, without changing tracks at the stations.

    Returns the path and the position in it of each station."""
    near = lambda s: {p: metres(p, s) * 2 for p in edges if metres(p, s) < 250}
    cost, backs = near(stops[0]), []
    for a, b in zip(stops, stops[1:]):
        best, back, left, limit = dict(cost), {}, near(b), math.inf
        goals, extra, heap = {}, dict(left), [(d, p) for p, d in cost.items()]
        heapq.heapify(heap)
        while heap:
            d, p = heapq.heappop(heap)
            if d > limit:
                break
            if d > best[p]:
                continue
            if p in extra:
                goals[p] = d + extra[p]
                limit = min(limit, goals[p] + 600)  # other tracks at this station may suit the next stretch better
            for q, w in edges[p]:
                if d + w < best.get(q, math.inf):
                    best[q] = d + w; back[q] = p; heapq.heappush(heap, (d + w, q))
        assert goals, f"no track between {a} and {b}"
        cost = goals; backs.append(back)
    path = [min(cost, key=cost.get)]
    at = [0]
    for back in reversed(backs):
        while path[-1] in back:
            path.append(back[path[-1]])
        at.append(len(path) - 1)
    return path[::-1], [len(path) - 1 - i for i in reversed(at)]


def lengths(pts):
    out = [0]
    for a, b in zip(pts, pts[1:]):
        out.append(out[-1] + metres(a, b))
    return out


def smooth(pts, step=10, reach=80):
    """Points every 10 m, each the average of its surroundings, so a change of track is a gentle curve."""
    far = lengths(pts)
    n = max(2, round(far[-1] / step))
    even, k = [], 0
    for i in range(n + 1):
        d = far[-1] * i / n
        while k < len(pts) - 2 and far[k + 1] < d:
            k += 1
        t = (d - far[k]) / (far[k + 1] - far[k]) if far[k + 1] > far[k] else 0
        even.append(tuple(pts[k][c] + (pts[k + 1][c] - pts[k][c]) * t for c in (0, 1)))
    for _ in range(2):
        out = []
        for i in range(len(even)):
            r = min(reach // step, i, len(even) - 1 - i)
            out.append(tuple(sum(q[c] for q in even[i - r:i + r + 1]) / (2 * r + 1) for c in (0, 1)))
        even = out
    return even


def closest(p, pts):
    return min(range(len(pts)), key=lambda i: metres(p, pts[i]))


def project(p, pts):
    """The point of the line pts nearest to p."""
    k, best = closest(p, pts), (math.inf, None)
    for a, b in zip(pts[max(0, k - 1):k + 1], pts[max(0, k - 1) + 1:k + 2]):
        ax, ay, bx, by = 0, 0, (b[1] - a[1]) * KX, (b[0] - a[0]) * 110740
        x, y = (p[1] - a[1]) * KX, (p[0] - a[0]) * 110740
        t = max(0, min(1, (x * bx + y * by) / (bx * bx + by * by or 1)))
        q = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        best = min(best, (metres(p, q), q))
    return best


def follow(pts, master, i, j):
    """Moves pts[i..j] onto the master line, from the first to the last point where the two run side by side.

    Outside those points the move fades out along the line, so the way in and out has no sharp bend."""
    def beside(k):
        d, q = project(pts[k], master)
        m = closest(q, master)
        a, b = pts[max(0, k - 2)], pts[min(len(pts) - 1, k + 2)]
        c, e = master[max(0, m - 2)], master[min(len(master) - 1, m + 2)]
        ux, uy, vx, vy = (b[1] - a[1]) * KX, (b[0] - a[0]) * 110740, (e[1] - c[1]) * KX, (e[0] - c[0]) * 110740
        return d < 60 and abs(ux * vy - uy * vx) < .07 * math.hypot(ux, uy) * math.hypot(vx, vy)  # about 4 degrees

    shared = [k for k in range(i, j + 1) if beside(k)]
    a, b = shared[0], shared[-1]
    out = [project(p, master)[1] if a <= k <= b else p for k, p in enumerate(pts)]
    fade = lambda t: 1 - t * t * (3 - 2 * t)
    for edge, way in ((a, -1), (b, 1)):
        move = [out[edge][c] - pts[edge][c] for c in (0, 1)]
        for n in range(1, 40):
            k = edge + way * n
            if 0 <= k < len(pts):
                out[k] = tuple(pts[k][c] + move[c] * fade(n / 40) for c in (0, 1))
    return out


def simplify(pts, tol=.3):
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
    graphs = {k: graph(tracks, k) for k in ("subway", "rail", "monorail", "light_rail")}

    def find(short, kind, prev):
        hits = [s for s in stops if s[0] == short] or [s for s in stops if s[0].startswith(short)]
        assert hits, f"station not found: {short}"
        # The same name can stand for a metro and a train station: take the one closest to this kind of track.
        gap = lambda s: min((metres(p, s[1:]) for p in graphs[kind]), default=9e9)
        return hits[0] if len(hits) == 1 else min(hits, key=lambda s: (gap(s) + (metres(s[1:], prev) / 100 if prev else 0)))

    lines, stations, drawn = [], {}, {}
    for ref, name, system, kind, color, stretches in LINES:
        drawn[ref] = []
        for stretch in stretches:
            shorts, found = stretch.split("|"), []
            for s in shorts:
                found.append(find(s, kind, found[-1][1:] if found else None))
            path, at = route(graphs[kind], [s[1:] for s in found])
            for i in range(len(at) - 1):
                ratio = lengths(path[at[i]:at[i + 1] + 1])[-1] / metres(found[i][1:], found[i + 1][1:])
                if ratio > 1.35:
                    print(f"check line {ref}: {shorts[i]} to {shorts[i + 1]} is {ratio:.2f} times the straight line")
            points = [path[i] for i in at]
            path = smooth(path, reach=20 if ref == SHUTTLE else 80)  # the shuttle has tight curves
            drawn[ref].append([shorts, found, path, [closest(p, path) for p in points]])

    order = {ref: n for n, ref in enumerate((11, 7, 1, 8, 9, 10, 12, 13, 17, 2, EXPRESS))}  # a line is ready before others follow it
    for ref, other, a, b in sorted(FOLLOW, key=lambda f: order[f[0]]):
        row = drawn[ref][0]
        shorts, _, path, at = row
        row[2] = follow(path, drawn[other][0][2], at[shorts.index(a)], at[shorts.index(b)])
    for rows in drawn.values():  # a branch starts on the track of its own main line
        for row in rows[1:]:
            row[2] = follow(row[2], rows[0][2], 0, len(row[2]) - 1)

    for ref, name, system, kind, color, stretches in LINES:
        parts = []
        for shorts, found, path, at in drawn[ref]:
            if ref != EXPRESS:  # every station it uses is already on another line
                for s, i in zip(found, at):
                    if s[0] == "Integração CPTM":  # the train station already has a symbol
                        continue
                    stations.setdefault((SHOW.get(s[0], s[0]), system), []).append((ref, path[i]))
            place = [0] * (len(at) - 1)
            for r, a, b, side in SIDE:
                if r == ref and a in shorts and b in shorts:
                    i, j = shorts.index(a), shorts.index(b)
                    place[i:j] = [side] * (j - i)
            # A line changes place little by little, before the station where the new place starts, or after it (AFTER).
            # Those parts go from place "side" to place "to" and keep every point: transit.js draws the slant for each zoom.
            far, cuts = lengths(path), [(0, place[0], None)]
            for i in range(1, len(place)):
                if place[i] != place[i - 1]:
                    end = far[at[i]] + (SHIFT if (ref, shorts[i]) in AFTER else 0)
                    a, b = (next(k for k, f in enumerate(far) if f >= d) for d in (end - SHIFT, end))
                    cuts += [(a, place[i - 1], place[i]), (b, place[i], None)]
            for (i, side, to), (j, *_) in zip(cuts, [*cuts[1:], (len(path) - 1,)]):
                if j > i:
                    piece = [p for p, before in zip(path[i:j + 1], [None, *path[i:j]]) if p != before]
                    if to is None:
                        piece = simplify(piece)
                    parts.append({"side": side, **({} if to is None else {"to": to}), "path": [[round(p[1], 6), round(p[0], 6)] for p in piece]})
        lines.append({"ref": ref, "name": name, "system": system, "color": color, **({"thin": True} if ref in (EXPRESS, SHUTTLE) else {}), "parts": parts})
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
