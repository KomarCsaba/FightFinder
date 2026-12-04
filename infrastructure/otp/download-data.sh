#!/usr/bin/env sh
# Downloads the inputs for the OpenTripPlanner graph into infrastructure/otp/data:
#  - BKK GTFS (public timetable feed, CC BY 4.0 – attribute "BKK Zrt." in the app)
#  - OpenStreetMap extract for Hungary (© OpenStreetMap contributors, ODbL),
#    cut to the Budapest area with osmium when available (much smaller graph).
set -eu
cd "$(dirname "$0")"
mkdir -p data
GTFS_URL="${GTFS_URL:-https://go.bkk.hu/api/static/v1/public-gtfs/budapest_gtfs.zip}"
OSM_URL="${OSM_URL:-https://download.geofabrik.de/europe/hungary-latest.osm.pbf}"
curl -fL --retry 3 -o data/budapest_gtfs.zip "$GTFS_URL"
curl -fL --retry 3 -o data/hungary-latest.osm.pbf "$OSM_URL"
if command -v osmium >/dev/null 2>&1; then
  # Budapest + agglomeration bounding box
  osmium extract -b 18.80,47.30,19.35,47.70 data/hungary-latest.osm.pbf -o data/budapest.osm.pbf --overwrite
  rm data/hungary-latest.osm.pbf
else
  mv data/hungary-latest.osm.pbf data/budapest.osm.pbf
fi
cp build-config.json router-config.json data/
echo "Done. Build the graph: docker compose --profile otp run --rm otp-build"
