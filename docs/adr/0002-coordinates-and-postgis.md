# ADR 0002 – Coordinates before PostGIS

**Status:** accepted (temporary)

Locations store WGS84 latitude/longitude as `NUMERIC(9,6)`. With ~100 gyms (~150
locations) distance and travel filtering in Python is far below 1 ms and lets the test
suite run on SQLite as well as PostgreSQL. Travel time, not straight-line distance, is
the product's ranking signal, and it comes from the routing service anyway.

When map-area search ("classes within this viewport") or multi-city scale arrives, add a
`geography(Point, 4326)` column with a GiST index in a migration (the Compose/CI image is
already `postgis/postgis`) and move the bounding-box filter into SQL.
