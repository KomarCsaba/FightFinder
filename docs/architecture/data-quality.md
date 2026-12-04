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
