"""Builds data/rides.json: the order of the stations on each metro and train line, with minutes between them.

Run after tools/build_transit.py: python3 tools/build_rides.py
The minutes are estimates. Each metro line's end-to-end time is shared out by the distance between its stations.
End-to-end times: https://en.wikipedia.org/wiki/S%C3%A3o_Paulo_Metro (read December 2026).
No end-to-end times were found for the trains, lines 7 to 13, so they go at the average speed of metro Line 3.
"""
import ast, json, math, pathlib

ROOT = pathlib.Path(__file__).parent.parent
MINUTES = {1: 39, 2: 26, 3: 34, 4: 19, 5: 35, 15: 21, 17: 15}
# Line 6 only runs Monday to Friday, 10:00 to 15:00, for now. The airport trains and the shuttle have their own rules.
SKIP = {6, "GRU", "GRU shuttle"}

source = ast.parse((ROOT / "tools/build_transit.py").read_text())
names = {"SHUTTLE": "GRU shuttle", "EXPRESS": "GRU"}
node = next(n.value for n in source.body if isinstance(n, ast.Assign) and n.targets[0].id == "LINES")
value = lambda n: names[n.id] if isinstance(n, ast.Name) else ast.literal_eval(n)
LINES = [[value(x) for x in t.elts] for t in node.elts]
stations = json.loads((ROOT / "data/transit.json").read_text())["stations"]


def km(a, b):
    return math.hypot((a["lat"] - b["lat"]) * 110.74, (a["lng"] - b["lng"]) * 111.32 * math.cos(math.radians(23.5)))


def find(short, ref):
    hits = [i for i, s in enumerate(stations) if ref in s["lines"] and s["name"].startswith(short)]
    exact = [i for i in hits if stations[i]["name"] == short]
    assert len(exact or hits) == 1, (short, ref, [stations[i]["name"] for i in hits])
    return (exact or hits)[0]


routes = {ref: [[find(s, ref) for s in part.split("|")] for part in parts] for ref, _, _, _, _, parts in LINES if ref not in SKIP}
length = lambda stops: sum(km(stations[a], stations[b]) for a, b in zip(stops, stops[1:]))
pace = {ref: MINUTES[ref] / length(routes[ref][0]) for ref in MINUTES}
out = []
for ref, name, system, _, color, _ in LINES:
    for stops in routes.get(ref, []):
        p = pace.get(ref, pace[3])
        out.append({"ref": ref, "name": name, "system": system, "color": color,
                    "stops": [[stations[i]["name"], stations[i]["system"]] for i in stops],
                    "minutes": [round(km(stations[a], stations[b]) * p, 1) for a, b in zip(stops, stops[1:])]})
(ROOT / "data/rides.json").write_text("[\n" + ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in out) + "\n]\n")
print(len(out), "stretches", {x["ref"]: round(sum(x["minutes"])) for x in out})
