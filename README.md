# São Paulo picks map

Prototype of a mobile-first map of curated places to go in São Paulo.

- `index.html`, `app.css`, `app.js`: the page. MapLibre GL JS with OpenFreeMap tiles. Three questions on the first visit, then the map, a filters screen and a pop-up on each pin. The search is kept in the browser's local storage only.
- `pins.js`: the pin colour and illustration of each category. The map and the first question both draw from it.
- `data/places.json`: São Paulo places from Google Maps reviews, saved lists and the cuisine tagging doc. Coordinates come from Google reviews or OpenStreetMap lookups.
- `data/stations.json`: metro and train stations (name, lat, lng) from OpenStreetMap (ODbL), December 2026. Used to rank places that are easy to reach without a car.

When `app.css`, `app.js` or `pins.js` changes, raise its `?v=` number in `index.html`, so browsers and hosting caches don't serve the old file.

The pin illustrations are a first draft. Restaurants share one until they get their own.
