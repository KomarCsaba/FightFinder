# OpenTripPlanner (public-transport travel times)

Optional. Without it the API uses a distance-based estimate and labels results as
such. With it, travel times come from real BKK timetables.

```bash
infrastructure/otp/download-data.sh                  # GTFS + OSM (~10 min)
docker compose --profile otp run --rm otp-build      # builds graph.obj (needs ~6 GB RAM)
docker compose --profile otp up -d otp
```

Then set `FF_OTP_URL=http://otp:8080/otp/gtfs/v1` for the `api` service and restart it.

- Times are computed for a typical training departure (Tuesday 17:00) and cached for a
  week per ~100 m origin/destination cell, so OTP load stays low.
- If OTP is slow or down, the API falls back to the estimate for 60 s at a time;
  search never fails because of OTP.
- Rebuild the graph monthly (BKK publishes timetable changes in the GTFS feed).
- Attribution required in the app: "Menetrendi adatok: BKK Zrt." and
  "© OpenStreetMap contributors".
