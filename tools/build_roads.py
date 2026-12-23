#!/usr/bin/env python3
"""Build data/roads.bin: the streets a car can use, so the map can work out driving distances in the visitor's browser.

No routing service is asked, so the address where someone stays never leaves their device.
The streets come from the tiles the map itself shows (OpenFreeMap, zoom 14, from OpenStreetMap, ODbL). In and around the
city every street counts. Farther out only main roads do, plus every street near the places there.

Run it again once in a while for new streets, or after adding a place outside the city:
    pip install numpy scipy shapely mapbox_vector_tile
    python3 tools/build_roads.py

The file: "SPR1", then unsigned varints (LEB128; "signed" ones are zigzag). First the number of nodes. For each node:
latitude and longitude as signed steps of 0.00001 degrees from the node before, 1 if a trip can start or end there, the
number of its edges, and for each edge: how many nodes ahead its other end is, its length in metres, and
road class * 4 + direction (0 both ways, 1 from this node to the other, 2 from the other to this one).
"""
import collections
import concurrent.futures
import json
import math
from pathlib import Path

import mapbox_vector_tile
import numpy as np
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from shapely.geometry import shape

import roads

ROOT = Path(__file__).resolve().parent.parent
CITY = (-47.0, -23.85, -46.3, -23.3)   # the box in which app.js finds a place to stay (SP_BOX)
AROUND = 2500      # metres: every street this close to a place outside the city
MARGIN = .12       # degrees added around the places outside the city, for the main roads
CLASSES = ["motorway", "trunk", "primary", "secondary", "tertiary", "minor", "ramp"]   # app.js holds a speed for each
MAIN = {"motorway", "trunk", "primary", "secondary"}
LONGEST = 250      # metres: streets keep a node at least this often, so an address finds one close by


def read(job):
    """The streets of one tile, cut where they meet: rows of x0, y0, x1, y1, metres, class, direction."""
    (tx, ty), everything = job
    (x0, y1), (x1, y0) = roads.corner(tx, ty), roads.corner(tx + 1, ty + 1)
    layer = mapbox_vector_tile.decode(roads.download((tx, ty)).read_bytes(), default_options={"y_coord_down": True}).get("transportation")
    if not layer:
        return np.empty((0, 7))
    size, frame, lines, kinds, ways, levels = layer["extent"], shapely.box(x0, y0, x1, y1), [], [], [], []
    for f in layer["features"]:
        p = f["properties"]
        if p.get("class") not in CLASSES or p.get("access") == "no" or not (everything or p["class"] in MAIN):
            continue
        line = shapely.transform(shape(f["geometry"]), lambda c: np.column_stack([x0 + c[:, 0] / size * (x1 - x0), y1 - c[:, 1] / size * (y1 - y0)]))
        for part in shapely.get_parts(shapely.intersection(line, frame)):
            if part.geom_type == "LineString" and part.length > .5:
                lines.append(part)
                kinds.append(CLASSES.index("ramp" if p.get("ramp") else p["class"]))
                ways.append({1: 1, -1: 2}.get(p.get("oneway"), 0))
                levels.append((p.get("brunnel"), p.get("layer", 0)))
    if not lines:
        return np.empty((0, 7))
    lines, cuts = np.array(lines), collections.defaultdict(set)
    tree = shapely.STRtree(lines)
    # Streets on the same level meet where they cross. A bridge only meets what is at its two ends.
    a, b = tree.query(lines, predicate="intersects")
    keep = (a < b) & np.array([levels[i] == levels[j] for i, j in zip(a, b)], bool)
    for i, j, g in zip(a[keep], b[keep], shapely.intersection(lines[a[keep]], lines[b[keep]])):
        for x, y in shapely.get_coordinates(g):
            for k in (i, j):
                cuts[k].add(lines[k].project(shapely.Point(x, y)))
    ends = np.concatenate([shapely.get_point(lines, 0), shapely.get_point(lines, -1)])
    e, j = tree.query(ends, predicate="dwithin", distance=1)
    for k, where in zip(j, shapely.line_locate_point(lines[j], ends[e])):
        cuts[k].add(where)
    out = []
    for k, line in enumerate(lines):
        stops = [0]
        for c in sorted(cuts[k]) + [line.length]:
            if c - stops[-1] > 1.2:
                stops.append(c)
        if len(stops) == 1:
            stops.append(line.length)
        stops[-1] = line.length
        points = shapely.get_coordinates(shapely.line_interpolate_point(line, stops))
        for m in range(len(stops) - 1):
            out.append((*points[m], *points[m + 1], stops[m + 1] - stops[m], kinds[k], ways[k]))
    return np.array(out)


def network(rows):
    """Joins the tiles into one network and keeps the part where every node can reach every other."""
    ends = np.concatenate([rows[:, 0:2], rows[:, 2:4]])
    pairs = cKDTree(ends).query_pairs(1.5, output_type="ndarray")
    total = len(ends)
    _, node = connected_components(coo_matrix((np.ones(len(pairs)), pairs.T), shape=(total, total)), directed=False)
    count = np.bincount(node)
    xy = np.column_stack([np.bincount(node, ends[:, i]) / count for i in (0, 1)])
    s, t = node[:len(rows)], node[len(rows):]
    way = rows[:, 6].astype(int)
    there, back = way != 2, way != 1
    one, two = np.concatenate([s[there], t[back]]), np.concatenate([t[there], s[back]])
    _, part = connected_components(coo_matrix((np.ones(len(one)), (one, two)), shape=(len(xy),) * 2), directed=True, connection="strong")
    big = part == np.bincount(part).argmax()
    keep = big[s] & big[t] & (s != t)
    print(f"{len(xy)} nodes, {big.sum()} in the connected network")
    return xy, list(zip(s[keep].tolist(), t[keep].tolist(), rows[keep, 4].tolist(), rows[keep, 5].astype(int).tolist(), way[keep].tolist()))


def simplify(xy, edges):
    """Drops the nodes in the middle of a street, where there is nothing to choose."""
    at, live = collections.defaultdict(set), dict(enumerate(edges))
    for i, (s, t, *_) in live.items():
        at[s].add(i)
        at[t].add(i)
    fresh = len(edges)
    for n in list(at):
        if len(at[n]) != 2:
            continue
        i, j = at[n]
        a, b = live[i], live[j]
        if a[0] == n:
            a = (a[1], a[0], a[2], a[3], (0, 2, 1)[a[4]])
        if b[1] == n:
            b = (b[1], b[0], b[2], b[3], (0, 2, 1)[b[4]])
        if a[0] == b[1] or a[3] != b[3] or a[4] != b[4] or (a[2] + b[2] > LONGEST and CLASSES[a[3]] not in ("motorway", "ramp")):
            continue
        for k, end in ((i, a[0]), (j, b[1])):
            del live[k]
            at[end].discard(k)
        del at[n]
        live[fresh] = (a[0], b[1], a[2] + b[2], a[3], a[4])
        at[a[0]].add(fresh)
        at[b[1]].add(fresh)
        fresh += 1
    return list(live.values())


def varint(out, n, signed=False):
    n = int(n)
    if signed:
        n = n * 2 if n >= 0 else -n * 2 - 1
    while n > 127:
        out.append(n & 127 | 128)
        n >>= 7
    out.append(n)


def write(xy, edges, file):
    lat, lng = np.round(xy[:, 1] / roads.KY * 1e5).astype(int), np.round(xy[:, 0] / roads.KX * 1e5).astype(int)
    # Neighbours in the city sit close together in the file, which keeps its numbers short.
    def z(n):
        a, b = int(lat[n]) + 3000000, int(lng[n]) + 5000000
        return sum((a >> i & 1) << 2 * i + 1 | (b >> i & 1) << 2 * i for i in range(23))
    order = {n: i for i, n in enumerate(sorted({e[0] for e in edges} | {e[1] for e in edges}, key=z))}
    out, mine, door = bytearray(b"SPR1"), collections.defaultdict(list), set()
    for s, t, metres, kind, way in edges:
        if CLASSES[kind] not in ("motorway", "ramp"):
            door.update((s, t))
        if order[s] > order[t]:
            s, t, way = t, s, (0, 2, 1)[way]
        mine[s].append((order[t] - order[s], max(1, round(metres)), kind * 4 + way))
    varint(out, len(order))
    la = ln = 0
    for n in order:
        varint(out, lat[n] - la, True)
        varint(out, lng[n] - ln, True)
        la, ln = lat[n], lng[n]
        varint(out, n in door)
        varint(out, len(mine[n]))
        for edge in mine[n]:
            for value in edge:
                varint(out, value)
    file.write_bytes(out)
    print(f"{len(order)} nodes, {len(edges)} edges, {len(out) / 1e6:.2f} MB")


def tiles(w, s, e, n):
    (x0, y0), (x1, y1) = roads.tile_of(w, n), roads.tile_of(e, s)
    return {(x, y) for x in range(int(x0), int(x1) + 1) for y in range(int(y0), int(y1) + 1)}


def main():
    places = [p for p in json.loads((ROOT / "data/places.json").read_text(encoding="utf-8")) if p["lat"] is not None]
    away = [p for p in places if not (CITY[0] < p["lng"] < CITY[2] and CITY[1] < p["lat"] < CITY[3])]
    full = tiles(*CITY)
    for p in away:
        dy, dx = AROUND / roads.KY, AROUND / roads.KX
        full |= tiles(p["lng"] - dx, p["lat"] - dy, p["lng"] + dx, p["lat"] + dy)
    lngs, lats = [p["lng"] for p in away] + [CITY[0], CITY[2]], [p["lat"] for p in away] + [CITY[1], CITY[3]]
    all_tiles = sorted(full | tiles(min(lngs) - MARGIN, min(lats) - MARGIN, max(lngs) + MARGIN, max(lats) + MARGIN))
    print(f"{len(all_tiles)} tiles, {len(full)} of them with every street")
    with concurrent.futures.ThreadPoolExecutor(12) as pool:
        list(pool.map(roads.download, all_tiles))
    with concurrent.futures.ProcessPoolExecutor() as pool:
        rows = np.concatenate(list(pool.map(read, [(t, t in full) for t in all_tiles], chunksize=8)))
    xy, edges = network(rows)
    write(xy, simplify(xy, edges), ROOT / "data/roads.bin")


if __name__ == "__main__":
    main()
