#!/usr/bin/env python3
"""Build the category pages (/restaurants, /museums, ...), a page per place (/places/masp...) and sitemap.xml.

Each page is index.html with its own title and address, plus a panel that lists the places of one topic.
The list is written into the page, because Google reads it there and doesn't open pins.

The result is not in the repository: .github/workflows/publish.yml runs this script each time the map is published.
To see the pages on your computer, run it from the repository's root:
    python3 tools/build_pages.py
"""
import json
import math
import os
import re
import unicodedata
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://map.saopauloforforeigners.com/"

# The public address of a Stripe payment link, for the tip button on /about. Empty: no sentence about tips and no button. Never a Stripe key.
TIP_LINK = os.environ.get("TIP_LINK", "https://buy.stripe.com/dRm28schI74w5hiaLu0Fi00")

# slug: the address. link: the short name on links to it. categories: a place with any of them is listed.
# bar: the category the search bar shows.
TOPICS = [
    {
        "slug": "restaurants", "link": "Restaurants", "categories": {"Restaurants"}, "bar": "Restaurants",
        "title": "Restaurants in São Paulo: A Local's Map and Reviews",
        "description": "{n} restaurants and cafés in São Paulo on one map, rated by a local, with prices per person in US$.",
        "heading": "Restaurants in São Paulo",
        "intro": "{n} restaurants and cafés, best first.",
    },
    {
        "slug": "bars", "link": "Bars", "categories": {"Bars"}, "bar": "Bars",
        "title": "Bars in São Paulo: A Local's Map and Reviews",
        "description": "{n} bars in São Paulo on one map, from botecos to izakayas, rated by a local, with prices per person in US$.",
        "heading": "Bars in São Paulo",
        "intro": "{n} bars, from botecos to izakayas, best first. Many are restaurants too.",
    },
    {
        "slug": "nightclubs", "link": "Nightclubs", "categories": {"Nightclubs"}, "bar": "Nightclubs",
        "title": "Nightclubs in São Paulo: A Local's Map",
        "description": "{n} nightclubs in São Paulo on one map, from electronic music to samba and forró, with a local's notes.",
        "heading": "Nightclubs in São Paulo",
        "intro": "{n} nightclubs, best first.",
    },
    {
        "slug": "museums", "link": "Museums", "categories": {"Museums"}, "bar": "Museums",
        "title": "Museums in São Paulo: A Local's Map and Reviews",
        "description": "{n} museums and cultural centers in São Paulo on one map, with a local's ratings and short reviews.",
        "heading": "Museums in São Paulo",
        "intro": "{n} museums and cultural centers, best first.",
    },
    {
        "slug": "parks", "link": "Parks", "categories": {"Parks"}, "bar": "Parks",
        "title": "Parks in São Paulo: A Local's Map and Reviews",
        "description": "{n} parks in São Paulo on one map, with a local's ratings and short reviews.",
        "heading": "Parks in São Paulo",
        "intro": "{n} parks, best first.",
    },
    {
        "slug": "landmarks", "link": "Landmarks", "categories": {"Landmarks"}, "bar": "Landmarks",
        "title": "Landmarks in São Paulo: A Local's Map and Reviews",
        "description": "{n} landmarks in and around São Paulo on one map, with a local's ratings and short reviews.",
        "heading": "Landmarks in São Paulo",
        "intro": "{n} landmarks in and around the city, best first.",
    },
    {
        "slug": "shopping", "link": "Shopping", "categories": {"Shopping", "Bookstore"}, "bar": "Shopping",
        "title": "Shopping in São Paulo: Malls, Markets and Bookstores",
        "description": "{n} places to shop in and around São Paulo on one map, with a local's honest reviews: malls, markets, shopping streets and bookstores.",
        "heading": "Shopping in São Paulo",
        "intro": "{n} malls, markets, shopping streets and bookstores in and around the city, including the ones I'd skip.",
    },
    {
        "slug": "malls", "link": "Malls", "categories": {"Mall"}, "bar": "Mall",
        "title": "Malls in São Paulo: A Local's Map and Reviews",
        "description": "{n} malls in São Paulo on one map, with a local's ratings and short reviews.",
        "heading": "Malls in São Paulo",
        "intro": "{n} malls, best first.",
    },
    {
        "slug": "bookstores", "link": "Bookstores", "categories": {"Bookstore"}, "bar": "Bookstore",
        "title": "Bookstores in São Paulo: A Local's Picks",
        "description": "{n} bookstores in São Paulo on one map, picked by a local.",
        "heading": "Bookstores in São Paulo",
        "intro": "{n} bookstores I've been to.",
    },
    {
        "slug": "stadiums", "link": "Stadiums", "categories": {"Stadiums"}, "bar": "Stadiums",
        "title": "Stadiums in São Paulo: Football, F1 and More",
        "description": "{n} stadiums and arenas in São Paulo on one map, from football grounds to the Interlagos racetrack, rated by a local.",
        "heading": "Stadiums in São Paulo",
        "intro": "{n} stadiums and arenas, from football grounds to the Interlagos racetrack.",
    },
    {
        "slug": "samba-schools", "link": "Samba schools", "categories": {"Samba School"}, "bar": "Samba School",
        "title": "Samba Schools in São Paulo: Map and Addresses",
        "description": "{n} samba schools in São Paulo on one map, with the address and Instagram of each. Shows are announced there.",
        "heading": "Samba schools in São Paulo",
        "intro": "{n} samba schools on the map, with their addresses. Shows are announced on each school's Instagram, so check it before you go.",
    },
    {
        "slug": "hikes", "link": "Hikes", "categories": {"Hikes"}, "bar": "Hikes",
        "title": "Hikes in São Paulo: A Local's Map",
        "description": "Hikes in São Paulo on a map, with a local's notes.",
        "heading": "Hikes in São Paulo",
        "intro": "The hikes on the map so far.",
    },
    {
        "slug": "day-trips", "link": "Day trips", "categories": {"Day Trips"}, "bar": "Day Trips",
        "title": "Day Trips from São Paulo: A Local's Map",
        "description": "Day trips from São Paulo on a map, with a local's notes.",
        "heading": "Day trips from São Paulo",
        "intro": "{n} day trips from the city, best first.",
    },
    {
        "slug": "seasonals", "link": "Seasonals", "categories": {"Seasonals"}, "bar": "Seasonals",
        "title": "Seasonal Events in São Paulo: A Local's Map",
        "description": "{n} seasonal picks in and around São Paulo on one map, from Carnival to Pride and the F1 race, with a local's notes.",
        "heading": "Seasonal events in São Paulo",
        "intro": "{n} seasonal picks in and around the city, best first.",
    },
]
# Shorter lists get a page, but Google is asked to leave it out: near-empty pages count against the whole site.
FEWEST_FOR_GOOGLE = 3


def slugify(text):
    text = unicodedata.normalize("NFKD", text.replace("&", " and ").replace("’", "").replace("'", ""))
    return re.sub(r"[^a-z0-9]+", "-", text.encode("ascii", "ignore").decode().lower()).strip("-")


def add_slugs(places):
    """Name each place's page after the place, plus the street when two places share a name."""
    names = [slugify(p["name"]) for p in places]
    for p, name in zip(places, names):
        p["slug"] = name if names.count(name) == 1 else f'{name}-{slugify(p["address"].split(",")[0])}'
    slugs = [p["slug"] for p in places]
    if len(set(slugs)) < len(slugs) or not all(slugs):
        raise SystemExit(f"places without a page name of their own: {sorted({s for s in slugs if slugs.count(s) > 1 or not s})}")


def item(p):
    """A place on a list, kept short: the page of the place has the rest."""
    badge, stars = marks(p)
    lines = [f'<div class="name"><h2><a href="places/{p["slug"]}" data-url="{escape(p["url"])}">{escape(p["name"])}</a></h2> <span class="marks">{badge}{stars}</span></div>']
    if p["review"].strip():
        lines.append(f'<div class="review"><p class="take">{escape(p["review"].strip())}</p></div>')   # app.js adds "Read more" when it's cut
    price = f'{escape(p["price_usd"])} per person' if p["price_usd"] else ""
    line = " · ".join(filter(None, [price, escape(short_address(p["address"]))]))
    if line:
        lines.append(f'<p class="dim where">{line}</p>')   # app.js adds the distance from the visitor's stay
    lines += outside_links(p)
    return "<li>" + "\n".join(lines) + "</li>"


MAPS = "Directions on Google Maps"   # shown as an icon, like in the pop-ups


def link(text, url):
    if text == MAPS:
        return (f'<a class="to-maps" href="{escape(url)}" target="_blank" rel="noopener" title="{text}" aria-label="{text}">'
                '<svg aria-hidden="true"><use href="#directions"/></svg></a>')
    return f'<a href="{escape(url)}" target="_blank" rel="noopener">{text}</a>'


def short_address(address):
    """Without the postcode and, for places in the city, without the city: every list says São Paulo."""
    address = re.sub(r",? \d{5}-\d{3}$", "", address.removesuffix(", Brasil"))
    return re.sub(r", São Paulo(?: - SP)?$", "", address)


def marks(p):
    """The badge and the stars."""
    stars = ""
    if p["rating"]:
        n = p["rating"]
        stars = (f'{"" if p["visited"] else "Expected "}<span role="img" aria-label="{n} of 5 stars">'
                 f'{"★" * n}{"☆" * (5 - n)}</span>')
    badge = '<span class="badge went">I went</span>' if p["visited"] else '<span class="badge want">Not visited yet</span>'
    return badge, stars


def facts(p):
    """The lines about a place on its own page."""
    lines = [f'<p>{"".join(marks(p))}</p>']
    kinds = " · ".join(filter(None, [", ".join(p["categories"]), ", ".join(p["cuisine"])]))
    lines.append(f'<p class="dim">{escape(kinds)}</p>')
    if p["review"].strip():
        lines.append(f'<p>{escape(p["review"].strip())}</p>')
    if p["price_usd"]:
        lines.append(f'<p>{escape(p["price_usd"])} per person</p>')
    if p["address"]:
        lines.append(f'<p class="dim">{escape(p["address"].removesuffix(", Brasil"))}</p>')
    return lines + outside_links(p, directions=True)


def outside_links(p, directions=False):
    links = []
    if p.get("instagram", "").startswith("https://www.instagram.com/"):
        links.append(("Instagram", p["instagram"]))
    if p.get("website", "").startswith("https://"):
        links.append(("Website", p["website"]))
    if directions and p["url"].startswith("https://"):
        links.append((MAPS, p["url"]))
    return ['<p class="links">' + "".join(link(t, u) for t, u in links) + "</p>"] if links else []


def swap(html, pattern, new):
    """Replace exactly one match, so a change in index.html can't silently break the pages."""
    html, n = re.subn(pattern, lambda _: new, html, flags=re.S)
    if n != 1:
        raise SystemExit(f"index.html: expected one match for {pattern!r}, found {n}")
    return html


def places_of(topic, places):
    return [p for p in places if p["lat"] is not None and topic["categories"] & set(p["categories"])]


def page(home, topic, places):
    listed = places_of(topic, places)
    if not listed:
        raise SystemExit(f'{topic["slug"]}: no places')
    listed.sort(key=lambda p: (not p.get("pick"), -(p["rating"] or 0), not p["visited"], p["name"]))
    text = {k: escape(topic[k].format(n=len(listed))) for k in ("title", "description", "heading", "intro")}
    others = "".join(f'<a href="{t["slug"]}">{t["link"]}</a>' for t in TOPICS if t is not topic)
    items = "\n".join(map(item, listed))
    body = f'''<h1>{text["heading"]}</h1>
<p>{text["intro"]}</p>
<ol>
{items}
</ol>
<nav aria-label="More lists"><a href="./">All places on the map</a>{others}</nav>'''
    return fill(home, topic["slug"], text["title"], text["description"], topic["bar"], body, len(listed) >= FEWEST_FOR_GOOGLE)


def fill(home, path, title, description, bar, body, for_google, attributes=""):
    """index.html with this title, address and panel. `title` and `description` are already escaped."""
    panel = f'''<div id="map"></div>
<main id="topic" data-bar="{escape(bar)}"{attributes}>
<button id="topic-toggle" type="button" aria-expanded="false" aria-controls="topic-body" aria-label="Show the list"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 15l7-7 7 7"/></svg></button>
<div id="topic-body">
<button id="topic-close" type="button" class="x" aria-label="Close the list">×</button>
{body}
</div>
</main>'''
    html = swap(home, r"<title>.*?</title>", f'<title>{title}</title>')
    html = swap(html, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{description}">')
    html = swap(html, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{SITE}{path}">')
    html = swap(html, r'<script type="application/ld\+json">.*?</script>\n', "")   # the site's name belongs to the home page
    html = swap(html, r'<h1 class="unseen">.*?</h1>\n', "")
    if not for_google:
        html = swap(html, r'<link rel="canonical"', '<meta name="robots" content="noindex">\n<link rel="canonical"')
    html = swap(html, r"<body>", '<body class="has-topic">')
    html = swap(html, r'<div id="map"></div>', panel)
    return html.replace("<!DOCTYPE html>", "<!DOCTYPE html>\n<!-- Built by tools/build_pages.py. Don't edit this file: change index.html or the script. -->", 1)


def km(a, b):
    r = math.pi / 180
    h = (math.sin((b["lat"] - a["lat"]) * r / 2) ** 2
         + math.cos(a["lat"] * r) * math.cos(b["lat"] * r) * math.sin((b["lng"] - a["lng"]) * r / 2) ** 2)
    return 12742 * math.asin(math.sqrt(h))


def distance(d):
    return f"{max(50, round(d * 20) * 50)} m" if d < 1 else f"{d:.1f} km"


NEARBY = 5


def place_page(home, p, places):
    """One place: what its pop-up says, written into the page, and the closest other places."""
    name, review = p["name"], " ".join(p["review"].split())
    where = "" if "São Paulo" in name or "São Paulo" not in p["address"] else ", São Paulo"
    title = f"{name}{where}: " + ("A Local's Review" if review and p["visited"] else "Map and Address")
    if review:
        description = review if len(review) <= 155 else review[:155].rsplit(" ", 1)[0].rstrip(",.;:- ") + "…"
    else:
        description = f"{name} on a local's map of São Paulo."
    near = sorted((q for q in places if q is not p and q["lat"] is not None), key=lambda q: km(p, q))[:NEARBY]
    rows = "\n".join(f'<li><a href="places/{q["slug"]}" data-near="{escape(q["url"])}">{escape(q["name"])}</a> <span class="dim">{distance(km(p, q))}</span></li>' for q in near)
    mine = [t for t in TOPICS if t["categories"] & set(p["categories"])]
    lists = "".join(f'<a href="{t["slug"]}">{escape(t["heading"])}</a>' for t in mine)
    lines = "\n".join(facts(p))
    body = f'''<h1>{escape(name)}</h1>
{lines}
<h2 class="near">Nearby on the map</h2>
<p class="dim">Distances are in a straight line.</p>
<ul>
{rows}
</ul>
<nav aria-label="Lists"><a href="./">All places on the map</a>{lists}</nav>'''
    bar = mine[0]["bar"] if mine else ""
    # Without a review the page says little that Google doesn't have already, so Google is asked to leave it out.
    html = fill(home, f'places/{p["slug"]}', escape(title), escape(description), bar, body, bool(review), f' data-place="{escape(p["url"])}"')
    # The page is one folder down.
    return re.sub(r'(href|src)="(?![a-z]+:|#)(?:\./)?', r'\1="../', html)


def about_page(home, places):
    """tools/about.html with today's numbers. It uses the same versions of the shared files as the map."""
    html = (ROOT / "tools/about.html").read_text(encoding="utf-8")
    if not TIP_LINK:
        html = re.sub(r"<!-- tip -->.*?<!-- /tip -->\n?", "", html, flags=re.S)
    on_map = [p for p in places if p["lat"] is not None]
    for key, value in {
        "places": len(on_map), "visited": sum(p["visited"] for p in on_map), "tip": escape(TIP_LINK),
        **{key: re.search(file + r"\?v=\d+", home)[0] for key, file in {"css": "app.css", "pins": "pins.js", "food": "food.js", "track": "track.js"}.items()},
    }.items():
        html = html.replace("{" + key + "}", str(value))
    if "data-gap" in html:
        print("about.html still has a stand-in (data-gap): don't publish it")
    return html


def main():
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    places = json.loads((ROOT / "data/places.json").read_text(encoding="utf-8"))
    add_slugs(places)
    for topic in TOPICS:
        if f'href="{topic["slug"]}"' not in home:
            raise SystemExit(f'index.html has no link to {topic["slug"]}: Google finds the page through it')
        (ROOT / f'{topic["slug"]}.html').write_text(page(home, topic, places), encoding="utf-8")
    (ROOT / "about.html").write_text(about_page(home, places), encoding="utf-8")
    folder = ROOT / "places"
    folder.mkdir(exist_ok=True)
    for old in folder.glob("*.html"):   # pages of places that were removed or renamed
        if old.stem not in {p["slug"] for p in places}:
            old.unlink()
    for p in places:
        (folder / f'{p["slug"]}.html').write_text(place_page(home, p, places), encoding="utf-8")
    urls = "".join(f"  <url><loc>{SITE}{s}</loc></url>\n" for s in ["", "about", *(t["slug"] for t in TOPICS if len(places_of(t, places)) >= FEWEST_FOR_GOOGLE), *(f'places/{p["slug"]}' for p in places if p["review"].strip())])
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
