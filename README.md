# São Paulo picks map

Prototype of a mobile-first map of curated places to go in São Paulo.

- `index.html`, `app.css`, `app.js`: the page. MapLibre GL JS with OpenFreeMap tiles. Three questions on the first visit, then the map, a filters screen and a pop-up on each pin. The search is kept in the browser's local storage only.
- `data/places.json`: São Paulo places from Google Maps reviews, saved lists and the cuisine tagging doc. Coordinates come from Google reviews or OpenStreetMap lookups.
- `data/stations.json`: metro and train stations (name, lat, lng) from OpenStreetMap (ODbL), December 2026. Used to rank places that are easy to reach without a car.

Pins are placeholders until the illustrated set is designed.
