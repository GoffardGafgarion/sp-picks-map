"""Builds data/bikes.json: the city's official bike network, for the "Bike paths" switch.

Run: python3 tools/build_bikes.py
Source: the layer "Rede cicloviária" (geoportal:via_bicicleta) of GeoSampa, the city's official map.
The city gives each stretch a type. Ciclovias (separated from cars) and the one ciclopassarela (a bike bridge) become "paths",
ciclofaixas (painted on the street) become "lanes". Ciclorrotas are left out: they are streets shared with cars.
On 23 December 2026 the newest stretch in that layer had opened on 1 July 2024.
"""
import collections, json, math, pathlib, urllib.request

ROOT = pathlib.Path(__file__).parent.parent
URL = ("https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/ows?service=wfs&version=1.0.0&request=GetFeature"
       "&typeName=geoportal:via_bicicleta&outputFormat=application/json&srsName=EPSG:4326")
KIND = {"ciclovia": "paths", "ciclopassarela": "paths", "ciclofaixa": "lanes", "ciclorrota": None}
TOLERANCE = 1.5  # metres a point may be off the line before it is needed
JOIN = 3  # stretches whose ends are this close, in metres, become one line, so the dashes run on evenly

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


def main():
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
        data[kind] = [[[round(x, 5), round(y, 5)] for x, y in simplify(l)] for l in joined]
        print(f"{kind}: {count} stretches, {before:.1f} km drawn -> {len(joined)} lines, {km(data[kind]):.1f} km, {sum(map(len, data[kind]))} points")
    print("newest opening date:", max(f["properties"]["tx_data_inauguracao"] or "" for f in features))
    (ROOT / "data/bikes.json").write_text(json.dumps(data, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
