# Data quality rules

The biggest product risk is sending someone to a class that does not happen. Every
class template therefore carries a verification status, a source and a last-verified time.

| Status | Meaning | Shown to users |
| --- | --- | --- |
| `owner_confirmed` | Gym staff confirmed it | ✓ green |
| `source_verified` | Matches the gym's official public schedule | ✓ blue |
| `needs_refresh` | Not re-confirmed recently (21 days for sources, 90 for owners) | ⟳ amber |
| `uncertain` | Conflicting sources, or vanished from source pending review | ? red |

## Collector pipeline (`app/collectors/pipeline.py`)

1. Refuse sources whose terms/robots.txt have not been reviewed (`usage_permitted = false`).
2. Fetch through `SafeFetcher`: http(s) only, public IPs only (re-checked on every redirect),
   robots.txt honoured, size and time limits, no credentials, never bypass logins.
3. Parse (adapter) → normalise (days, times, sport synonyms, level/type) → validate
   (plausible duration and hours, duplicates).
4. Same content hash as last run → only refresh `last_verified_at`.
5. More than half of the known classes vanished → **suspicious**: nothing is applied
   (almost always a site redesign, not mass cancellation).
6. New classes → created as `source_verified`.
7. Changed classes → updated, **unless** `owner_confirmed`: then a `change_request` is
   queued for a moderator.
8. Classes missing from the source are never deleted automatically: a `deactivate`
   change request is queued and the class is marked `uncertain`.
9. Every parsed result is kept as an immutable `source_versions` snapshot.

The nightly `mark_stale` job downgrades data nobody has re-confirmed. Users can report
wrong data through `POST /api/v1/reports`.

## Source formats

Most sources need no code: an admin creates the source with a data-defined parser
config (`DataSource.config`, see `backend/app/collectors/configured.py`) and checks the
result with a dry-run preview from an uploaded copy before the source is permitted.

| Format | Parser | Notes |
|---|---|---|
| HTML table, days as columns | `html_grid` | time may be in the first column |
| HTML table, one class per row | `html_records` | columns found by header names (Nap, Időpont, Edzés, Edző…) |
| Page text | `html_text` | "Hétfő" headings followed by "18:00-19:30 BJJ" lines |
| JavaScript-rendered page | any `html_*` + `render_js` | headless Chromium in the collector container; every request SSRF-checked, images/fonts blocked |
| PDF | `pdf` | PyMuPDF tables → text layer → OCR for scans |
| Image / poster | `image` | Tesseract (hun+eng); results stay `uncertain` until confirmed |
| Excel | `xlsx` | blank day cells inherit the row above (merged cells) |
| CSV | `csv` | delimiter sniffing, UTF-8 or Windows-1250 |

Changing a source's URL, adapter or config revokes its permission until it is reviewed
again. Sites with quirks still get a small code adapter in `collectors/adapters/`.
