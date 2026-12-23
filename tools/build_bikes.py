"""Builds data/bikes.json: the city's official bike network, for the "Bike paths" switch.

Run: python3 tools/build_bikes.py
Source: the layer "Rede cicloviária" (geoportal:via_bicicleta) of GeoSampa, the city's official map.
The city gives each stretch a type. Ciclovias (separated from cars) and the one ciclopassarela (a bike bridge) become "paths",
ciclofaixas (painted on the street) become "lanes". Ciclorrotas are left out: they are streets shared with cars.
Where a bike path runs along a metro or train line, it is moved next to it, so neither covers the other. That needs data/transit.json,
so run this again after tools/build_transit.py.
On 23 December 2026 the newest stretch in that layer had opened on 1 July 2024.
"""
import collections, json, math, pathlib, urllib.request

ROOT = pathlib.Path(__file__).parent.parent
URL = ("https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/ows?service=wfs&version=1.0.0&request=GetFeature"
       "&typeName=geoportal:via_bicicleta&outputFormat=application/json&srsName=EPSG:4326")
KIND = {"ciclovia": "paths", "ciclopassarela": "paths", "ciclofaixa": "lanes", "ciclorrota": None}
TOLERANCE = 1.5  # metres a point may be off the line before it is needed
JOIN = 3  # stretches whose ends are this close, in metres, become one line, so the dashes run on evenly
STEP = 25  # metres between the points where a line is compared with the metro and train lines
NEAR = 45  # metres to a metro or train line that count as running along it, if the directions match
TURN = 25  # degrees the two directions may differ
SHIFT = 300  # metres a bike line takes to move next to the metro line and back
BESIDE = .85  # from the middle of the outer metro line to the bike line, in places (see PLACE in transit.js)
MOST = 1.4  # places a bike line may move. Along a wider bundle of lines it stays where it is.

KX, KY = 111320 * math.cos(math.radians(23.55)), 110740
metres = lambda a, b: math.hypot((a[0] - b[0]) * KX, (a[1] - b[1]) * KY)


def join(lines):
    """Ties lines together end to end. At a crossing, the straightest way on wins."""
    lines = dict(enumerate(lines))
    heading = lambda a, b: math.atan2((b[1] - a[1]) * KY, (b[0] - a[0]) * KX)

    def out(line, end):  # the end point and the direction in which the line leaves it
        pts = line if end else line[::-1]
        back = next((p for p in reversed(pts[:-1]) if metres(p, pts[-1]) > 5), pts[0])
        return pts[-1], heading(back, pts[-1])

    ends = [(i, e, *out(l, e)) for i, l in lines.items() for e in (0, 1)]
    cells = collections.defaultdict(list)
    for end in ends:
        cells[round(end[2][0] * 20000), round(end[2][1] * 20000)].append(end)
    pairs = []
    for i, e, p, h in ends:
        cx, cy = round(p[0] * 20000), round(p[1] * 20000)
        for j, f, q, k in (x for a in (-1, 0, 1) for b in (-1, 0, 1) for x in cells.get((cx + a, cy + b), [])):
            if i < j and metres(p, q) <= JOIN:
                turn = abs((h - k) % (2 * math.pi) - math.pi)  # 0 is straight on
                if turn < math.radians(100):
                    pairs.append((turn, metres(p, q), (i, e), (j, f)))
    where, used = {i: i for i in lines}, set()
    first, last = {i: (i, 0) for i in lines}, {i: (i, 1) for i in lines}
    for _, _, a, b in sorted(pairs):
        x, y = where[a[0]], where[b[0]]
        if a in used or b in used or x == y:
            continue
        used |= {a, b}
        if last[x] != a:
            lines[x].reverse(); first[x], last[x] = last[x], first[x]
        if first[y] != b:
            lines[y].reverse(); first[y], last[y] = last[y], first[y]
        lines[x] += lines.pop(y)
        last[x] = last.pop(y); first.pop(y)
        for i, w in where.items():
            if w == y:
                where[i] = x
    return list(lines.values())


def simplify(line):
    """Douglas-Peucker."""
    if len(line) < 3:
        return line
    a, b = line[0], line[-1]
    dx, dy = (b[0] - a[0]) * KX, (b[1] - a[1]) * KY
    length = dx * dx + dy * dy

    def off(p):
        px, py = (p[0] - a[0]) * KX, (p[1] - a[1]) * KY
        t = max(0, min(1, (px * dx + py * dy) / length)) if length else 0
        return math.hypot(px - t * dx, py - t * dy)

    far = max(range(1, len(line) - 1), key=lambda i: off(line[i]))
    return simplify(line[:far + 1])[:-1] + simplify(line[far:]) if off(line[far]) > TOLERANCE else [a, b]


def evenly(line, step):
    """The same line with its points at equal distances, about step metres."""
    length = sum(metres(a, b) for a, b in zip(line, line[1:]))
    n, out, walked, i = max(1, round(length / step)), [line[0]], 0, 0
    for k in range(1, n):
        want = length * k / n
        while walked + metres(line[i], line[i + 1]) < want:
            walked += metres(line[i], line[i + 1]); i += 1
        a, b = line[i], line[i + 1]
        t = (want - walked) / metres(a, b)
        out.append([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t])
    return out + [line[-1]]


def rails():
    """Finds the metro and train lines that run along a stretch: how far to its right in metres, and their place in the corridor."""
    cells = collections.defaultdict(set)
    for l in json.loads((ROOT / "data/transit.json").read_text(encoding="utf-8"))["lines"]:
        for part in l["parts"]:
            sides = [part["side"], part.get("to", part["side"])]
            for a, b in zip(part["path"], part["path"][1:]):
                for x, y in evenly([a, b], 50):
                    cells[round(x * 1000), round(y * 1000)].add((*a, *b, min(sides), max(sides)))

    def along(p, q):
        x, y = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
        length = metres(p, q)
        ux, uy = (q[0] - p[0]) * KX / length, (q[1] - p[1]) * KY / length
        hits = []
        for ax, ay, bx, by, low, high in {s for i in (-1, 0, 1) for j in (-1, 0, 1) for s in cells.get((round(x * 1000) + i, round(y * 1000) + j), ())}:
            dx, dy = (bx - ax) * KX, (by - ay) * KY
            size = math.hypot(dx, dy)
            if not size:
                continue
            same = (dx * ux + dy * uy) / size
            if abs(same) < math.cos(math.radians(TURN)):
                continue
            t = max(0, min(1, ((x - ax) * KX * dx + (y - ay) * KY * dy) / size ** 2))
            ox, oy = (ax - x) * KX + t * dx, (ay - y) * KY + t * dy
            if math.hypot(ox, oy) <= NEAR:
                hits.append((ox * uy - oy * ux, *((low, high) if same > 0 else (-high, -low))))
        return hits
    return along


def place(near):
    """The side to move to: the shorter way, or the way the path already lies when both are about as long."""
    left, right = min(h[1] for h in near) - BESIDE, max(h[2] for h in near) + BESIDE
    lies_left = sum(h[0] for h in near) > 0
    return round(min(left, right, key=lambda s: abs(s) - (.4 if (s == left) == lies_left else 0)), 2)


def beside(line, along):
    """Cuts a line into (points, side, side at the end). Side 0 is its real position."""
    pts = evenly(line, STEP)
    n, shift = len(pts) - 1, SHIFT // STEP
    hits = [along(a, b) if metres(a, b) else [] for a, b in zip(pts, pts[1:])]
    runs = []
    for i in (i for i, h in enumerate(hits) if h):
        if runs and i - runs[-1][1] <= 2 * shift:
            runs[-1][1] = i + 1
        else:
            runs.append([i, i + 1])
    # A short stretch along the metro is only a crossing, and a winding path only touches the line here and there.
    share = lambda r: sum(bool(h) for h in hits[r[0]:r[1]])
    runs = [(*r, place([h for hs in hits[r[0]:r[1]] for h in hs])) for r in runs if share(r) * STEP >= 150 and share(r) >= .6 * (r[1] - r[0])]
    runs = [r for r in runs if abs(r[2]) <= MOST]
    if not runs:
        return [(line, 0, 0)]
    out, at = [], 0
    for a, b, side in runs:
        a, b = (0 if a - at < shift else a), (n if n - b < shift else b)
        if a:
            if a - shift > at:
                out.append((pts[at:a - shift + 1], 0, 0))
            out.append((pts[a - shift:a + 1], 0, side))
        out.append((pts[a:b + 1], side, side))
        at = b
        if b < n:
            at = b + shift
            out.append((pts[b:at + 1], side, 0))
    if at < n:
        out.append((pts[at:], 0, 0))
    return out


def main():
    along = rails()
    with urllib.request.urlopen(URL, timeout=120) as r:
        features = json.load(r)["features"]
    found = {"paths": [], "lanes": []}
    for f in features:
        kind = KIND[f["properties"]["tx_tipo_via_bicicleta"]]  # stops here if the city adds a type
        if kind:
            g = f["geometry"]
            found[kind] += [list(l) for l in ([g["coordinates"]] if g["type"] == "LineString" else g["coordinates"])]
    km = lambda lines: sum(metres(a, b) for l in lines for a, b in zip(l, l[1:])) / 1000
    data = {}
    for kind, lines in found.items():
        count, before = len(lines), km(lines)
        joined = join(lines)
        short = lambda l: [[round(x, 5), round(y, 5)] for x, y in l]
        plain, moved = [], []
        for l in joined:
            for path, side, to in beside(l, along):
                if side != to:
                    moved.append({"path": short(path), "side": side, "to": to})
                elif side:
                    moved.append({"path": short(simplify(path)), "side": side})
                else:
                    plain.append(short(simplify(path)))
        data[kind] = {"plain": plain, "moved": moved}
        print(f"{kind}: {count} stretches, {before:.1f} km drawn -> {len(joined)} lines, {km(plain):.1f} km in place, {km([m['path'] for m in moved]):.1f} km moved next to a metro or train line")
    print("newest opening date:", max(f["properties"]["tx_data_inauguracao"] or "" for f in features))
    (ROOT / "data/bikes.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
