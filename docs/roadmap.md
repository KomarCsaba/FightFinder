# Roadmap

Priorities follow section 12 of the system design. ✅ done · 🟡 partial · ⏳ not started

## Phase 1 – Core (critical)

| Module | Status | Notes |
| --- | --- | --- |
| Gym directory (brands, locations, prices, facilities) | ✅ | Coaches, images, reviews later |
| Central schedule (templates, exceptions, closures) | ✅ | Occurrences are derived on the fly; materialise into `class_occurrences` when bookings arrive |
| Advanced search + shareable URLs | ✅ | Age group, accepted passes, gear rental supported in API |
| Data collection engine | 🟡 | HTML grid/row parsers, pipeline, change detection. **Next:** Playwright, PyMuPDF, Tesseract, openpyxl parsers; Celery + Celery Beat scheduling; per-source rate limits |
| Data quality | 🟡 | Statuses, owner-data protection, suspicious-scrape guard, staleness job, user reports, moderation UI |
| Administration | ✅ | Moderation queues, claims, sources, users, audit log. **Next:** duplicate merging, source creation UI, usage analytics |

## Phase 2 – Differentiators (high)

| Module | Status | Notes |
| --- | --- | --- |
| Travel-time search | 🟡 | Heuristic estimator behind `TravelTimeEstimator`; **next:** OpenTripPlanner with BKK GTFS + OSM, Redis cache |
| Training optimizer | ✅ | Synchronous CP-SAT (5 s cap); move to Celery job + `/optimization-jobs/{id}` |
| Membership optimizer | ✅ | Single-gym exact DP; **next:** multi-location memberships, sport passes (Multisport etc.) |
| Map search | ⏳ | MapLibre GL + `/api/v1/map/gyms` (endpoint exists) |
| SEO landing pages | 🟡 | Sport and gym pages with canonical/hreflang/JSON-LD; **next:** `/budapest/{sport}/{district}`, sitemap.xml |
| Personal planner + iCal export | ✅ | Saved plans, conflict detection, revocable calendar subscription URL. **Next:** drag & drop (dnd-kit), FullCalendar view |
| Notifications | ⏳ | Owner cancellations/changes already land in `class_exceptions` + audit log; next: notify users whose saved plans contain the class (Resend e-mail, Web Push) via Celery |
| Gym owner dashboard | ✅ | Edit/confirm/discontinue classes, cancel single sessions, closures, prices (API). **Next:** price editing UI, coach management, statistics |
| Embeddable widget | ⏳ | iframe widget serving the gym's weekly schedule |

## Phase 3 – Optional

Coach profiles, training journal, events, reviews, bookings (transactional locking), Stripe billing.

## Infrastructure / quality

- ✅ Docker Compose, Caddy, GitHub Actions CI (lint, tests on SQLite + PostgreSQL, migration drift check, frontend build)
- ⏳ PostGIS geography column + GiST index (ADR 0002), Prometheus/Grafana/Sentry, Playwright E2E + axe-core, k6, CodeQL/Trivy/Gitleaks
- ⏳ Generate frontend types from OpenAPI (`npm run gen:api`)
