"""Moves a rough outline onto the roads next to it.

The roads are the ones the map itself shows (OpenFreeMap vector tiles at zoom 14, from OpenStreetMap, ODbL), so a
snapped edge lies on a visible street. follow() looks for the cheapest loop around the outline: main roads are cheap,
side streets cost more, and the cost grows with the distance to the outline. Where there is no road, the edge of a park
or of water, a railway, and at last the rough outline itself can fill in.

Needs: pip install shapely mapbox_vector_tile
"""
import collections, concurrent.futures, functools, gzip, heapq, json, math, pathlib, tempfile, urllib.request
import mapbox_vector_tile
from shapely import STRtree, affinity, line_locate_point, points, segmentize
from shapely.geometry import LineString, Point, Polygon, box, shape
from shapely.ops import nearest_points, unary_union

ZOOM, N = 14, 2 ** 14
COST = {"motorway": 1, "trunk": 1, "primary": 1, "secondary": 1, "tertiary": 1.05, "minor": 1.6, "service": 2.8, "rail": 2, "transit": 2.5, "path": 3}
EDGE, OUTLINE = 2, 4        # cost of a park's or water's edge, and of the rough outline
REACH = 250          # metres an edge may move
TURN = 200
KX, KY = 111320 * math.cos(math.radians(23.6)), 110700


def metres(g, back=False):
    """Degrees to metres around São Paulo, or back."""
    return affinity.scale(g, *((1 / KX, 1 / KY) if back else (KX, KY)), origin=(0, 0))


def tile_of(x, y):
    s = math.sin(math.radians(y))
    return (x + 180) / 360 * N, (.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * N


def corner(x, y):
    return (x / N * 360 - 180) * KX, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / N)))) * KY


@functools.cache
def source():
    request = urllib.request.Request("https://tiles.openfreemap.org/planet", headers={"User-Agent": "map-prototype"})
    return json.load(urllib.request.urlopen(request, timeout=30))["tiles"][0]


def download(tile):
    file = pathlib.Path(tempfile.gettempdir()) / "sp-tiles" / f"{tile[0]}_{tile[1]}.pbf"
    if not file.exists():
        file.parent.mkdir(exist_ok=True)
        url = source().format(z=ZOOM, x=tile[0], y=tile[1])
        data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "map-prototype"}), timeout=30).read()
        file.write_bytes(gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data)
    return file


def read(tile):
    """[(cost, line)] in metres for one tile, cut at the tile's edge."""
    x, y = tile
    (x0, y1), (x1, y0) = corner(x, y), corner(x + 1, y + 1)
    frame, out, areas = box(x0, y0, x1, y1), [], []
    layers = mapbox_vector_tile.decode(download(tile).read_bytes(), default_options={"y_coord_down": True})
    for name in ("transportation", "water", "park", "landcover"):
        layer = layers.get(name, {"features": []})
        for f in layer["features"]:
            cost = COST.get(f["properties"].get("class")) if name == "transportation" else EDGE
            if cost is None or name == "landcover" and f["properties"].get("class") not in ("wood", "grass"):
                continue
            g = shape(f["geometry"])
            g = affinity.affine_transform(g, [(x1 - x0) / layer["extent"], 0, 0, (y0 - y1) / layer["extent"], x0, y1])
            if name == "transportation":
                if "Line" in g.geom_type:
                    out.append((cost, g.intersection(frame)))
            elif g.area > 20000:
                areas.append((name, g.buffer(0).intersection(frame)))
    return out, areas


@functools.cache
def tile(t):
    return read(t)


def load(tiles):
    """Reads many tiles at once, so that follow() finds them ready."""
    tiles = sorted(tiles)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        list(pool.map(download, tiles))
    ready = {}
    with concurrent.futures.ProcessPoolExecutor() as pool:
        ready.update(zip(tiles, pool.map(read, tiles, chunksize=4)))
    global tile
    tile = ready.__getitem__


def tiles_near(g, reach):
    """The tiles that a band around the outline of g (in metres) touches."""
    band = g.boundary.buffer(reach)
    x0, y0, x1, y1 = band.bounds
    a, b = tile_of(x0 / KX, y1 / KY), tile_of(x1 / KX, y0 / KY)
    found = [(x, y) for x in range(int(a[0]), int(b[0]) + 1) for y in range(int(a[1]), int(b[1]) + 1)]
    return [t for t in found if band.intersects(box(*corner(t[0], t[1] + 1), *corner(t[0] + 1, t[1])))]


def lines(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "LineString" and p.length > 0]


def follow(polygon, reach=REACH, near=90):
    """The outline of a polygon (metres, no holes) moved to the roads at most `reach` metres away. `near` is how far
    off a road may be before it costs twice as much."""
    ring = polygon.exterior
    band = ring.buffer(reach)
    costly, areas = [], collections.defaultdict(list)
    for t in tiles_near(polygon, reach):
        roads, green = tile(t)
        costly += [(c, p) for c, g in roads if g.intersects(band) for p in lines(g.intersection(band))]
        for name, g in green:
            if g.intersects(band):
                areas[name].append(g.buffer(.5))
    for parts in areas.values():
        costly += [(EDGE, p) for p in lines(unary_union(parts).simplify(2).boundary.intersection(band))]
    roads = STRtree([p for c, p in costly if c < EDGE] or [ring])
    loose = [ring]
    for i in range(int(ring.length // 60)):
        p = ring.interpolate(i * 60)
        q = nearest_points(roads.geometries[roads.nearest(p)], p)[0]
        d = p.distance(q)
        if 1 < d < reach:   # a link from the outline to the nearest road, a little past it so that the two cross
            loose.append(LineString([p, (q.x + (q.x - p.x) / d, q.y + (q.y - p.y) / d)]))
    costly += [(OUTLINE, p) for p in loose]

    # Cut everything where it crosses, and give each piece the cheapest cost of the lines it lies on.
    tree = STRtree([p for _, p in costly])
    graph = collections.defaultdict(list)
    where = {}
    key = lambda c: (round(c[0] / 2), round(c[1] / 2))
    pieces = lines(segmentize(unary_union([p for _, p in costly]), 40))
    segments = [(a, b) for p in pieces for a, b in zip(p.coords, p.coords[1:])]
    mids = points([((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in segments])
    cost = [OUTLINE] * len(segments)
    for s, i in zip(*tree.query(mids, predicate="dwithin", distance=.3)):
        cost[s] = min(cost[s], costly[i][0])
    offs, along, total = ring.distance(mids), {}, ring.length
    for (a, b), c, d in zip(segments, cost, offs):
        a_, b_ = key(a), key(b)
        if a_ == b_:
            continue
        for k, p in ((a_, a), (b_, b)):
            if k not in where:
                where[k], along[k] = p, line_locate_point(ring, Point(p))
        length = math.dist(a, b)
        step = (along[b_] - along[a_] + total / 2) % total - total / 2
        if abs(step) > 4 * length + 60:   # a jump to another arm of the outline, not a step along it
            continue
        price = length * c * (1 + (d / near) ** 2)
        graph[a_].append((b_, price))
        graph[b_].append((a_, price))

    # The cheapest loop that goes once around, through the node that is best placed on a main road.
    used = {}
    for (a, b), c, d in zip(segments, cost, offs):
        for k in (key(a), key(b)):
            if len(graph[k]) > 2:
                used[k] = min(used.get(k, 1e9), c * (1 + (d / near) ** 2))
    start = min(used, key=used.get)
    zero = along[start]
    placed = lambda k: (along[k] - zero) % total
    first = (start, 0, None)
    queue, seen, back, count = [(0, 0, first)], {first: 0}, {}, 0
    best = None
    while queue:
        d, _, state = heapq.heappop(queue)
        k, lap, before = state
        if d > seen[state]:
            continue
        if (k, lap) == (start, 1):
            best = [k]
            while state in back:
                state = back[state]
                best.append(state[0])
            break
        for other, price in graph[k]:
            a, b = placed(k), placed(other)
            now = lap + (1 if a > total * .75 and b < total * .25 else -1 if a < total * .25 and b > total * .75 else 0)
            if abs(now) > 1 or other == before:
                continue
            if before:   # a turn costs up to TURN metres, so the loop prefers one straight road to a staircase
                u, v, w = where[before], where[k], where[other]
                p, q = (v[0] - u[0], v[1] - u[1]), (w[0] - v[0], w[1] - v[1])
                price += TURN / 2 * (1 - (p[0] * q[0] + p[1] * q[1]) / (math.hypot(*p) * math.hypot(*q) or 1))
            state2 = (other, now, k)
            if d + price < seen.get(state2, 1e18):
                seen[state2], back[state2] = d + price, state
                count += 1
                heapq.heappush(queue, (d + price, count, state2))
    if not best:
        raise ValueError("no loop around the outline")
    # Take off spikes and notches under 30 metres wide.
    g = Polygon([where[k] for k in best]).buffer(0).buffer(-15, join_style=2).buffer(30, join_style=2).buffer(-15, join_style=2)
    return max(getattr(g, "geoms", [g]), key=lambda p: p.area)
