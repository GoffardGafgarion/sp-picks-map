#!/usr/bin/env python3
"""Build the topic pages (/samba-schools, /shopping, ...) and sitemap.xml.

Each page is index.html with its own title and address, plus a panel that lists the places of one topic.
The list is written into the page, because Google reads it there and doesn't open pins.

Run it from the repository's root after every change to index.html or data/places.json:
    python3 tools/build_pages.py
"""
import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://map.saopauloforforeigners.com/"

# slug: the address. categories: a place with any of them is listed. bar: the category the search bar shows.
TOPICS = [
    {
        "slug": "samba-schools",
        "categories": {"Samba School"},
        "bar": "Samba School",
        "title": "Samba Schools in São Paulo: Map and Addresses",
        "description": "{n} samba schools in São Paulo on one map, with the address and Instagram of each. Shows are announced there.",
        "heading": "Samba schools in São Paulo",
        "intro": "{n} samba schools on the map, with their addresses. Shows are announced on each school's Instagram, so check it before you go.",
    },
    {
        "slug": "shopping",
        "categories": {"Shopping", "Bookstore"},
        "bar": "Shopping",
        "title": "Shopping in São Paulo: Malls, Markets and Bookstores",
        "description": "{n} places to shop in and around São Paulo on one map, with a local's honest reviews: malls, markets, shopping streets and bookstores.",
        "heading": "Shopping in São Paulo",
        "intro": "{n} malls, markets, shopping streets and bookstores in and around the city, including the ones I'd skip.",
    },
]


def item(p):
    stars = ""
    if p["rating"]:
        n = p["rating"]
        stars = (f'{"" if p["visited"] else "Expected "}<span role="img" aria-label="{n} of 5 stars">'
                 f'{"★" * n}{"☆" * (5 - n)}</span>')
    badge = '<span class="badge went">I went</span>' if p["visited"] else '<span class="badge want">Not visited yet</span>'
    lines = [f'<h2><button type="button" data-url="{escape(p["url"])}">{escape(p["name"])}</button></h2>', f"<p>{badge}{stars}</p>"]
    if p["review"].strip():
        lines.append(f'<p>{escape(p["review"].strip())}</p>')
    if p["address"]:
        lines.append(f'<p class="dim">{escape(p["address"].removesuffix(", Brasil"))}</p>')
    if p.get("instagram", "").startswith("https://www.instagram.com/"):
        lines.append(f'<p><a href="{escape(p["instagram"])}" target="_blank" rel="noopener">Instagram</a></p>')
    return "<li>" + "\n".join(lines) + "</li>"


def swap(html, pattern, new):
    """Replace exactly one match, so a change in index.html can't silently break the pages."""
    html, n = re.subn(pattern, lambda _: new, html, flags=re.S)
    if n != 1:
        raise SystemExit(f"index.html: expected one match for {pattern!r}, found {n}")
    return html


def page(home, topic, places):
    listed = [p for p in places if p["lat"] is not None and topic["categories"] & set(p["categories"])]
    if not listed:
        raise SystemExit(f'{topic["slug"]}: no places')
    listed.sort(key=lambda p: (-(p["rating"] or 0), not p["visited"], p["name"]))
    text = {k: escape(topic[k].format(n=len(listed))) for k in ("title", "description", "heading", "intro")}
    url = SITE + topic["slug"]
    others = "".join(f'<a href="{t["slug"]}">{escape(t["heading"])}</a>' for t in TOPICS if t is not topic)
    items = "\n".join(map(item, listed))
    panel = f'''<div id="map"></div>
<main id="topic" data-bar="{escape(topic["bar"])}">
<button id="topic-toggle" type="button" aria-expanded="false" aria-controls="topic-body" aria-label="Show the list"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 15l7-7 7 7"/></svg></button>
<div id="topic-body">
<h1>{text["heading"]}</h1>
<p>{text["intro"]}</p>
<ol>
{items}
</ol>
<nav aria-label="More lists"><a href="./">All places on the map</a>{others}</nav>
</div>
</main>'''
    html = swap(home, r"<title>.*?</title>", f'<title>{text["title"]}</title>')
    html = swap(html, r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{text["description"]}">')
    html = swap(html, r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{url}">')
    html = swap(html, r'<script type="application/ld\+json">.*?</script>\n', "")   # the site's name belongs to the home page
    html = swap(html, r'<h1 class="unseen">.*?</h1>\n', "")
    html = swap(html, r"<body>", '<body class="has-topic">')
    html = swap(html, r'<div id="map"></div>', panel)
    return html.replace("<!DOCTYPE html>", "<!DOCTYPE html>\n<!-- Built by tools/build_pages.py. Don't edit this file: change index.html or the script. -->", 1)


def main():
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    places = json.loads((ROOT / "data/places.json").read_text(encoding="utf-8"))
    for topic in TOPICS:
        if f'href="{topic["slug"]}"' not in home:
            raise SystemExit(f'index.html has no link to {topic["slug"]}: Google finds the page through it')
        (ROOT / f'{topic["slug"]}.html').write_text(page(home, topic, places), encoding="utf-8")
    urls = "".join(f"  <url><loc>{SITE}{s}</loc></url>\n" for s in ["", *(t["slug"] for t in TOPICS)])
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n",
        encoding="utf-8")


if __name__ == "__main__":
    main()
