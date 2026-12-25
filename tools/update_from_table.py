#!/usr/bin/env python3
"""Bring the edits of the "All places" table to the map.

Download the table as .xlsx, then, from the repository's root:
    pip install openpyxl
    python3 tools/update_from_table.py table.xlsx            # says what would change, writes nothing
    python3 tools/update_from_table.py table.xlsx --write    # changes data/places.json and rebuilds the pages

A row and a place are the same when they have the same Google Maps link. When only the name matches, the link was changed.
Anything that isn't ready is held back and listed, with its row number, and the rest goes ahead:
- a new row without a name, stars, visited, categories or position
- a value the map can't use: other stars than 1 to 5, an unknown category, a review that isn't in English
- a place whose row is gone from the table: it stays on the map until you name it with --remove
- the ticks of "Gian's pick": they wait for --picks, given once the owner has finished picking
- the tick of a place without a review: it becomes a pick once it has one (the owner's choice)

A new row without a position gets the one its link points to (needs the network). The end of the report lists what to
write back into the table, because this script only reads it.
"""
import argparse
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACES = ROOT / "data/places.json"

SHEET = "All places"
COLUMNS = {   # the table's header: the key in places.json
    "Place": "name", "Address": "address", "Latitude": "lat", "Longitude": "lng", "Visited": "visited", "Stars": "rating",
    "Price per person (USD)": "price_usd", "Review": "review", "Categories": "categories", "Restaurant type": "cuisine",
    "Main dishes": "dishes", "Google Maps link": "url", "Bar level": "bar_level", "Gian's pick": "pick", "Instagram": "instagram",
}
OPTIONAL = ("bar_level", "pick", "instagram", "website")   # left out of places.json when empty
PRICES = {"US$ 1–10", "US$ 10–20", "US$ 20–40", "US$ 40–60", "US$ 60+"}
LEVELS = {"Boteco": 1, "Bar": 2, "Upscale": 3}
# What the owner types: what the map calls it
CATEGORY_NAMES = {"Restaurant": "Restaurants", "Bar": "Bars", "Museum": "Museums", "Park": "Parks", "Landmark": "Landmarks",
                  "Day Trip": "Day Trips", "Seasonal": "Seasonals", "Nightclub": "Nightclubs", "Stadium": "Stadiums", "Hike": "Hikes",
                  "Samba Schools": "Samba School", "Malls": "Mall", "Bookstores": "Bookstore", "Football Stadiums": "Stadiums"}
TYPE_NAMES = {"Desserts": "Dessert"}
# Common Portuguese words that are not English words and rarely part of a name
PORTUGUESE = set("não muito muita é são está um uma com para mas bem lugar comida atendimento ótimo ótima bom boa preço também mais foi".split())
CITY = (-47.0, -23.85, -46.3, -23.3)   # the same box as in build_roads.py


class Held(Exception):
    """A value that isn't ready for the map."""


def words(value):
    return [w.strip() for w in str(value or "").split(";") if w.strip()]


def text(value):
    return re.sub(" {2,}", " ", str(value if value is not None else "")).strip()


def read_table(path):
    """The filled rows, as (row number, {header: value})."""
    try:
        import openpyxl
    except ImportError:
        raise SystemExit("openpyxl is missing: pip install openpyxl")
    book = openpyxl.load_workbook(path, data_only=True)
    if SHEET not in book.sheetnames:
        raise SystemExit(f'the file has no sheet "{SHEET}", only {", ".join(book.sheetnames)}')
    rows = list(book[SHEET].iter_rows(values_only=True))
    header = [text(h) for h in rows[0]]
    if missing := [c for c in COLUMNS if c not in header]:
        raise SystemExit(f'columns missing from the table: {", ".join(missing)}')
    out = []
    for number, row in enumerate(rows[1:], 2):
        row = dict(zip(header, row))
        if any(text(row[c]) for c in COLUMNS if c != "Gian's pick"):   # that column has a checkbox below the last place too
            out.append((number, row))
    if not out:
        raise SystemExit("the table has no places")
    return out


def looks_portuguese(review):
    return len(PORTUGUESE & set(re.findall(r"[^\W\d]+", review.lower()))) >= 3


def read_categories(row, known, known_types):
    """The categories and the restaurant types. The owner may put a type among the categories."""
    categories, types = [], [TYPE_NAMES.get(t, t) for t in words(row["Restaurant type"])]
    for c in words(row["Categories"]):
        c = CATEGORY_NAMES.get(c, c)
        c = TYPE_NAMES.get(c, c)
        if c not in known and c in known_types:
            types.append(c)
            c = "Restaurants"
        if c not in known:
            raise Held(f'unknown category "{c}"')
        categories.append(c)
    if not categories:
        raise Held("no categories")
    return list(dict.fromkeys(categories)), list(dict.fromkeys(types))


def read_links(value):
    """The Instagram column also takes another website."""
    url = text(value)
    if not url:
        return {}
    if not url.startswith("https://"):
        raise Held(f'"{url}" in Instagram is not an https link')
    if urllib.parse.urlsplit(url).hostname in ("www.instagram.com", "instagram.com"):
        return {"instagram": "https://www.instagram.com" + urllib.parse.urlsplit(url).path}
    return {"website": url}


def read_row(row, known, known_types):
    """What the row says, by key of places.json, and why some of it is held back."""
    new, held = {}, []

    def take(read):
        try:
            new.update(read())
        except Held as e:
            held.append(str(e))

    def categories():
        found, types = read_categories(row, known, known_types)
        return {"categories": found, "category": found[0], "cuisine": types}

    def stars():
        if row["Stars"] not in (1, 2, 3, 4, 5):
            raise Held(f'stars are "{text(row["Stars"])}", not 1 to 5')
        return {"rating": int(row["Stars"])}

    def visited():
        if text(row["Visited"]) not in ("Yes", "No"):
            raise Held(f'visited is "{text(row["Visited"])}", not Yes or No')
        return {"visited": text(row["Visited"]) == "Yes"}

    def price():
        if text(row["Price per person (USD)"]) not in PRICES | {""}:
            raise Held(f'"{text(row["Price per person (USD)"])}" is not one of the price ranges')
        return {"price_usd": text(row["Price per person (USD)"])}

    def review():
        if looks_portuguese(text(row["Review"])):
            raise Held("the review looks Portuguese: translate it in the table")
        return {"review": text(row["Review"])}

    def level():
        if text(row["Bar level"]) not in {*LEVELS, ""}:
            raise Held(f'unknown bar level "{text(row["Bar level"])}"')
        return {"bar_level": LEVELS.get(text(row["Bar level"]))}

    def position():
        lat, lng = row["Latitude"], row["Longitude"]
        if lat is None and lng is None:
            return {}
        if not all(isinstance(n, (int, float)) for n in (lat, lng)) or not (-35 < lat < 6 and -75 < lng < -33):
            raise Held("the position is not in Brazil")
        return {"lat": lat, "lng": lng}

    def name():
        if not text(row["Place"]):
            raise Held("no name")
        return {"name": text(row["Place"])}

    for read in (name, stars, visited, categories, price, review, level, position):
        take(read)
    take(lambda: {"instagram": None, "website": None, **read_links(row["Instagram"])})
    new.update(address=text(row["Address"]), dishes=words(row["Main dishes"]), pick=row["Gian's pick"] is True or None)
    return new, held


class StayHere(urllib.request.HTTPRedirectHandler):
    """Hand back a redirect instead of following it."""
    def http_error_302(self, request, answer, code, message, headers):
        return answer
    http_error_301 = http_error_303 = http_error_307 = http_error_302


def position_of(url):
    """Where a Google Maps link points: (lat, lng) or None. The full link of the place holds it."""
    try:
        if "!3d" not in url:   # a short link: its first redirect is the full one
            request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.build_opener(StayHere).open(request, timeout=20) as answer:
                url = urllib.parse.unquote(answer.headers.get("Location", ""))
    except OSError:
        return None
    found = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", url)
    return found and (float(found[1]), float(found[2]))


def show(value, other=None):
    """A value for the report. A long one is cut around its first difference from the other."""
    value, other = ("; ".join(v) if isinstance(v, list) else str("" if v is None else v) for v in (value, other))
    start = next((i for i, (a, b) in enumerate(zip(value, other)) if a != b), 0) if len(value) >= 70 else 0
    start = max(0, start - 25)
    return f'"{"..." * (start > 0)}{value[start:start + 67]}{"..." * (len(value) > start + 67)}"'


def merge(rows, places, picks=False, remove=(), locate=position_of):
    """The new list of places and the report. Touches no file."""
    known = {c for p in places for c in p["categories"]}
    known_types = {c for p in places for c in p["cuisine"]}
    report = {k: [] for k in ("New", "Changed", "Removed", "Held back", "Check", "Write back into the table")}
    by_url = {p["url"]: p for p in places}
    urls = [text(row["Google Maps link"]) for _, row in rows]
    free = {}   # places that lost their row, by name: maybe only their link was changed
    for p in places:
        if p["url"] not in urls:
            free.setdefault(p["name"], []).append(p)
    result, seen, waiting = {}, set(), 0

    for (number, row), url in zip(rows, urls):
        label = f'row {number}, {text(row["Place"]) or "no name"}'
        if not url.startswith("https://"):
            report["Held back"].append(f"{label}: no Google Maps link")
            continue
        if url in seen:
            report["Held back"].append(f"{label}: another row has the same Google Maps link")
            continue
        seen.add(url)
        old = by_url.get(url)
        moved = False
        if not old and len(free.get(text(row["Place"]), [])) == 1:
            old, moved = free.pop(text(row["Place"]))[0], True
        new, held = read_row(row, known, known_types)
        if new.get("pick") and not new.get("review", (old or {}).get("review")):
            new["pick"] = None
            report["Held back"].append(f"{label}: ticked as Gian's pick, but it has no review yet")
        if (new.get("pick") or None) != ((old or {}).get("pick") or None) and not picks:
            waiting += 1
        if not picks:
            new.pop("pick")

        if not old:
            missing = [k for k in ("name", "rating", "visited", "categories") if k not in new]
            if not missing and "lat" not in new and "the position is not in Brazil" not in held:
                if spot := locate(url):
                    new["lat"], new["lng"] = spot
                    report["Write back into the table"].append(f"{label}: Latitude {spot[0]}, Longitude {spot[1]}")
                else:
                    held.append("no position, and its link doesn't say where it is")
            if missing or held or "lat" not in new:
                report["Held back"].append(f'{label} (new): {"; ".join(held)}')
                continue
            place = {k: new.get(k) for k in ("name", "address", "lat", "lng", "visited", "rating", "price_usd", "review", "category", "categories", "cuisine", "dishes")}
            place["url"] = url
            report["New"].append(f'{label}: {show(place["categories"])}, {place["rating"]} stars')
            if not place["address"]:
                report["Check"].append(f"{label}: no address")
        else:
            place = dict(old, url=url)
            if held:
                report["Held back"].append(f'{label}: {"; ".join(held)}. The map keeps what it has')
            if "categories" not in new:
                new.pop("cuisine", None)
            if moved:
                report["Changed"].append(f"{label}: Google Maps link, check that the pin is still in the right spot")
            if "lat" in new and (old["lat"], old["lng"]) != (new["lat"], new["lng"]):
                place["lat"], place["lng"] = new["lat"], new["lng"]
                report["Changed"].append(f'{label}: pin {old["lat"]}, {old["lng"]} -> {new["lat"]}, {new["lng"]}')
            for key in new:
                before = text(old.get(key)) if isinstance(old.get(key), str) else old.get(key)
                if key not in ("category", "lat", "lng") and (before or None) != (new[key] or None):
                    place[key] = new[key]
                    report["Changed"].append(f"{label}: {key} {show(old.get(key), new[key])} -> {show(new[key], old.get(key))}")
            place["category"] = place["categories"][0]
            if place["name"] != old["name"]:
                report["Check"].append(f"{label}: the name changed, so its page gets a new address and tools/build_quiz.py may name the old one")
        for key in OPTIONAL:
            if new.get(key):
                place[key] = new[key]
            elif not place.get(key):
                place.pop(key, None)
        if "Bars" in place["categories"] and not place.get("bar_level"):
            report["Check"].append(f"{label}: a bar without a level, so the slider hides it")
        for t in place["cuisine"]:
            if t not in known_types:
                report["Check"].append(f'{label}: new restaurant type "{t}", without a drawing in food.js')
        if (not old or (old["lat"], old["lng"]) != (place["lat"], place["lng"])) and not (CITY[0] < place["lng"] < CITY[2] and CITY[1] < place["lat"] < CITY[3]):
            report["Check"].append(f"{label}: outside the city, so run tools/build_roads.py")
        result[id(old) if old else url] = place

    # The order of places.json stays, so a change shows as a change. New places go last.
    kept = []
    unknown = set(remove) - {p["name"] for p in places}
    if unknown:
        raise SystemExit(f'--remove: not on the map: {", ".join(sorted(unknown))}')
    for p in places:
        if id(p) in result:
            if p["name"] in remove and sum(q["name"] == p["name"] for q in places) == 1:
                raise SystemExit(f'--remove: {p["name"]} still has a row in the table')
            kept.append(result.pop(id(p)))
        elif p["name"] in remove and p["url"] not in urls:
            report["Removed"].append(p["name"])
        else:
            if p["url"] not in urls:
                report["Held back"].append(f'{p["name"]}: its row is gone. To take it off the map: --remove "{p["name"]}"')
            kept.append(p)
    if waiting:
        report["Held back"].append(f"Gian's picks: {waiting} ticks differ from the map. They wait for --picks")
    return kept + list(result.values()), report


def print_report(report):
    for title, lines in report.items():
        if lines:
            print(f"\n{title} ({len(lines)})")
            for line in lines:
                print("  " + line)
    if not any(report[k] for k in ("New", "Changed", "Removed")):
        print("\nNothing to bring to the map.")


def main():
    parser = argparse.ArgumentParser(description="Bring the edits of the table to the map.")
    parser.add_argument("table", help='the table "All places", downloaded as .xlsx')
    parser.add_argument("--write", action="store_true", help="change data/places.json and rebuild the pages")
    parser.add_argument("--picks", action="store_true", help='bring the ticks of "Gian\'s pick" too')
    parser.add_argument("--remove", action="append", default=[], metavar="NAME", help="take a place off the map whose row is gone")
    args = parser.parse_args()

    places = json.loads(PLACES.read_text(encoding="utf-8"))
    rows = read_table(args.table)
    merged, report = merge(rows, places, args.picks, args.remove)
    print(f"{len(rows)} rows in the table, {len(places)} places on the map now, {len(merged)} after this")
    print_report(report)
    if not args.write:
        print("\nNothing was written. Add --write to change the map's files.")
        return
    if merged != places:
        PLACES.write_text(json.dumps(merged, ensure_ascii=False, indent=1), encoding="utf-8")
        subprocess.run([sys.executable, str(ROOT / "tools/build_pages.py")], check=True)
        print("\ndata/places.json and the pages are up to date. The quiz has its own list: tools/build_quiz.py")


if __name__ == "__main__":
    main()
