# São Paulo picks map

Prototype of a mobile-first map of curated places to go in São Paulo.

- `index.html`, `app.css`, `app.js`: the page. MapLibre GL JS with OpenFreeMap tiles. Three questions on the first visit, then the map, a filters screen and a pop-up on each pin. The search is kept in the browser's local storage only.
- `pins.js`: the pin colour and illustration of each category. The map and the first question both draw from it.
- `preview/index.html`: loads the newest draft, meaning the open pull request with the latest commit, or main when none is open. Share its one fixed address: https://raw.githack.com/GoffardGafgarion/sp-picks-map/a689f0f1ae2a0e3a2d3cf2a73c22e32a2603e50c/preview/index.html
- `areas.js`, `data/areas.json`: the "Areas to avoid" switch, off by default. Red: large favelas, counting neighbouring ones together (IBGE, 2022 Census), Cracolândia, Glicério, and the zones around Diadema, Jabaquara, Cursino, Brasilândia, Parque do Carmo and Jaguaré, and from Campo Limpo to Vila Gilda, leaving out Parque do Carmo and Parque Lina e Paulo Raia. Yellow: the districts with the most phone robberies in 2026, Cambuci, and the zones drawn around Vila Madalena and Pinheiros and in Vila Leopoldina and Berrini, minus the areas marked as fine. `tools/build_areas.py` holds the sources and the drawn outlines and builds the file, and `tools/roads.py` moves every edge to the nearest roads.
- `data/places.json`: São Paulo places from Google Maps reviews, saved lists and the cuisine tagging doc. Coordinates come from Google reviews or OpenStreetMap lookups.
  `rating` is the stars given after a visit, or the expected stars when `visited` is false.
- `data/transit.json`: metro and train lines (real tracks, colours) and stations, from OpenStreetMap (ODbL), December 2026. Drawn on the map, and used to rank places that are easy to reach without a car. Built by `tools/build_transit.py`, which also holds the station order: add new stations there when they open.
- `transit.js`: draws those lines and the station symbols on the map, and runs the "Metro and train" switch, on by default.

- `trip.js`: the trip engine. Turns the stay, interests, specific wishes, dates, meal budget and ways of getting around into a day-by-day plan with times, from the picks, with fixed rules. Not used by the map yet.
- `data/visits.json`: opening hours, visit times, tickets and doubts to check for the places that aren't restaurants. A missing value means no source was found.
- `data/rides.json`: station order and estimated minutes per metro and train line, built by `tools/build_rides.py`.
- `restaurants.html`, `museums.html` and the other pages at the root, `sitemap.xml`: one list page per category, for Google. `places/`: one page per place, named after it. Places without a review get a page that Google is asked to skip. Built by `python3 tools/build_pages.py` from `index.html` and `data/places.json`. Run it after every change to either, and commit the result. New topics are added in that script.

- `about.html`: the info page, with the tip button. Built by `tools/build_pages.py` from `tools/about.html`. `TIP_LINK` in that script is the public address of a Stripe payment link. While it is empty, the page has no tip section. Never put a Stripe key in this repository.

When `app.css`, `app.js`, `transit.js` or `pins.js` changes, raise its `?v=` number in `index.html`, so browsers and hosting caches don't serve the old file.

Restaurants share one until they get their own.
