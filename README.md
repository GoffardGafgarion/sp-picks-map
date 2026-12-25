# São Paulo picks map

Prototype of a mobile-first map of curated places to go in São Paulo.

- `index.html`, `app.css`, `app.js`: the page. MapLibre GL JS with OpenFreeMap tiles. Three questions on the first visit, then the map, a filters screen and a pop-up on each pin. The search is kept in the browser's local storage only.
- `pins.js`: the pin colour and illustration of each category. The map and the first question both draw from it.
- `preview/index.html`: loads the newest draft, meaning the open pull request with the latest commit, or main when none is open. Share its one fixed address: https://raw.githack.com/GoffardGafgarion/sp-picks-map/a689f0f1ae2a0e3a2d3cf2a73c22e32a2603e50c/preview/index.html
- `areas.js`, `data/areas.json`: the "Areas to avoid" switch, off by default. Red: large favelas, counting neighbouring ones together (IBGE, 2022 Census), Cracolândia, Glicério, and the zones around Diadema, Jabaquara, Cursino, Brasilândia, Parque do Carmo and Jaguaré, and from Campo Limpo to Vila Gilda, leaving out Parque do Carmo and Parque Lina e Paulo Raia. Yellow: the districts with the most phone robberies in 2026, Cambuci, and the zones drawn around Vila Madalena and Pinheiros and in Vila Leopoldina and Berrini, minus the areas marked as fine. `tools/build_areas.py` holds the sources and the drawn outlines and builds the file, and `tools/roads.py` moves every edge to the nearest roads.
- `data/places.json`: São Paulo places from Google Maps reviews, saved lists and the cuisine tagging doc. Coordinates come from Google reviews or OpenStreetMap lookups.
  A bar that also serves meals has the categories `Restaurants` and `Bars`, in that order: it is found under both, and gets the restaurant pin unless the search is for bars and not restaurants.
  `bar_level` is how posh a bar is: 1 boteco, 2 bar, 3 upscale. The slider that asks for it shows only once some bars have one. The names are in `LEVELS` in `app.js`.
  `pick: true` marks one of Gian's picks (column "Gian's pick" of the Sheet). A ticked place without a review isn't one until it has a text. Among the places that match a search, picks come first, on the map and on the list pages. The "Gian's picks" filter shows only once there are some.
  `rating` is the stars given after a visit, or the expected stars when `visited` is false.
- `data/transit.json`: metro and train lines (real tracks, colours) and stations, from OpenStreetMap (ODbL), December 2026. Drawn on the map, and used to rank places that are easy to reach without a car. Built by `tools/build_transit.py`, which also holds the station order: add new stations there when they open.
- `transit.js`: draws those lines and the station symbols on the map, and runs the "Metro and train" switch, on by default.

- `bikes.js`, `data/bikes.json`: the "Bike paths" switch, off by default. Solid lines are ciclovias, dashed lines are ciclofaixas; ciclorrotas (streets shared with cars) are left out. From the layer "Rede cicloviária" of GeoSampa, the city's official map. Built by `tools/build_bikes.py`: run it again when the city updates the layer.

- `restaurants.html`, `museums.html` and the other pages at the root, `sitemap.xml`: one list page per category, for Google. `places/`: one page per place, named after it. Places without a review get a page that Google is asked to skip. Built by `python3 tools/build_pages.py` from `index.html` and `data/places.json`. They are not in the repository: publishing builds them, so run it only to see them on your computer. New topics are added in that script.

- `quiz.html`, `quiz.css`, `quiz-page.js`, `quiz.js`: draft of the "What should I do?" quiz, not linked from the map yet. Five questions, one suggestion, up to three more. `quiz.js` does the choosing. `quiz-art.js` holds the drawings of the personality types. `data/quiz.json` holds each place's traits, hours and tickets, built by `tools/build_quiz.py`, where the traits are edited. It takes the hours from the trip engine's `visits.json`, given as its argument: without it, most hours and tickets go missing. `tools/bundle_quiz.py` puts it all in one file for a private test page.

- `about.html`: the info page, with the tip button. Built by `tools/build_pages.py` from `tools/about.html`. `TIP_LINK` in that script is the public address of a Stripe payment link. While it is empty, the page doesn't mention tips. Never put a Stripe key in this repository.

- `track.js`: visit statistics with Umami Cloud, on every page: page views, places opened, and the types, cuisines and budgets searched. Never the stay or anything typed. `WEBSITE` is the public website id; while it is empty, nothing is sent. Open the map once with `#ignore-me` at the end of its address to leave a browser out.

## Updating places from the table

The owner edits the "All places" table. To bring the edits to the map, download the table as .xlsx and run:

```
pip install openpyxl
python3 tools/update_from_table.py table.xlsx           # says what would change
python3 tools/update_from_table.py table.xlsx --write   # changes data/places.json
```

Rows that aren't ready, removed rows and the "Gian's pick" ticks are held back and listed: the top of the script says why. New columns are added in its `COLUMNS`.

## Publishing and tests

`.github/workflows/publish.yml` runs on every pull request and on every change to main: it builds the pages, tests the table's rules, the data and the pages (`tests/*.py`), then uses the map in a real browser (`tests/browser.test.cjs`). On main it publishes only when every test passes, so a broken version never replaces the live one. It needs Settings > Pages > Source set to "GitHub Actions". To run the tests by hand:

```
python3 tools/build_pages.py
python3 -m unittest discover tests
node --test tests/browser.test.cjs   # needs Playwright with Chromium
```

## Other notes

When `app.css`, `app.js`, `transit.js`, `bikes.js`, `track.js` or `pins.js` changes, raise its `?v=` number in `index.html`, so browsers and hosting caches don't serve the old file.

Restaurants share one until they get their own.

`googleca31f91fe1210426.html` proves to Google Search Console that the owner controls this address. Never delete it.

`data/roads.bin` holds the streets behind "X km from you" on the lists and in the pop-ups (by car, worked out in the browser by `routes.js`). It rarely needs an update: run `python3 tools/build_roads.py` after adding a place outside the city, or now and then for new streets, and raise its `?v=` in `app.js`.
