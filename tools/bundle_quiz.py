#!/usr/bin/env python3
"""Puts the quiz in one file, for a private test page: python3 tools/bundle_quiz.py out.html"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
read = lambda f: (ROOT / f).read_text()
quiz = json.loads(read("data/quiz.json"))
for q in quiz["places"]:
    q.pop("source", None)
used = {q["name"] for q in quiz["places"]}
KEEP = ["name", "lat", "lng", "visited", "rating", "price_usd", "review", "category", "categories", "cuisine", "dishes", "url"]
places = []
for p in json.loads(read("data/places.json")):
    if p["name"] in used or "Restaurants" in p["categories"] and p["rating"] >= (4 if p["visited"] else 5):
        places.append({k: p[k] if k != "review" or p["name"] in used else "" for k in KEEP})
data = "[" + ",\n".join(json.dumps(p, ensure_ascii=False) for p in places) + "],\n" + json.dumps(quiz, ensure_ascii=False)
page = read("quiz.html")
page = re.sub(r'<link rel="stylesheet" href="(\w+\.css)\?v=\d+">', lambda m: "<style>\n" + read(m[1]) + "</style>", page)
page = page.replace('<script src="food.js', "<script>window.QUIZ_DATA=[" + data.replace("<", "\\u003c") + "];</script>\n<script src=\"food.js", 1)
page = re.sub(r'<script src="([\w-]+\.js)\?v=\d+"></script>', lambda m: "<script>\n" + read(m[1]) + "</script>", page)
Path(sys.argv[1]).write_text(page)
