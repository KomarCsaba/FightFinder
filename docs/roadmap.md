# Roadmap

Priorities follow section 12 of the system design. ✅ done · 🟡 partial · ⏳ not started

## Phase 1 – Core (critical)

| Module | Status | Notes |
| --- | --- | --- |
| Gym directory (brands, locations, prices, facilities) | ✅ | Coaches, images, reviews later |
| Central schedule (templates, exceptions, closures) | ✅ | Occurrences are derived on the fly; materialise into `class_occurrences` when bookings arrive |
| Advanced search + shareable URLs | ✅ | Age group, accepted passes, gear rental supported in API |
| Data collection engine | 🟡 | HTML grid/row parsers, pipeline, change detection. **Next:** Playwright, PyMuPDF, Tesseract, openpyxl parsers; Celery + Celery Beat scheduling; per-source rate limits |
| Data quality | 🟡 | Statuses, owner-data protection, suspicious-scrape guard, staleness job, user reports. **Next:** moderation UI for `change_requests` / `data_reports` |
| Administration | ⏳ | Needs auth (Supabase) + RBAC + audit log |

## Phase 2 – Differentiators (high)

| Module | Status | Notes |
| --- | --- | --- |
| Travel-time search | 🟡 | Heuristic estimator behind `TravelTimeEstimator`; **next:** OpenTripPlanner with BKK GTFS + OSM, Redis cache |
| Training optimizer | ✅ | Synchronous CP-SAT (5 s cap); move to Celery job + `/optimization-jobs/{id}` |
| Membership optimizer | ✅ | Single-gym exact DP; **next:** multi-location memberships, sport passes (Multisport etc.) |
| Map search | ⏳ | MapLibre GL + `/api/v1/map/gyms` (endpoint exists) |
| SEO landing pages | 🟡 | Sport and gym pages with canonical/hreflang/JSON-LD; **next:** `/budapest/{sport}/{district}`, sitemap.xml |
| Personal planner, iCal export, notifications | ⏳ | Needs auth |
| Gym owner dashboard + embeddable widget | ⏳ | Needs auth + claim verification |

## Phase 3 – Optional

Coach profiles, training journal, events, reviews, bookings (transactional locking), Stripe billing.

## Infrastructure / quality

- ✅ Docker Compose, Caddy, GitHub Actions CI (lint, tests on SQLite + PostgreSQL, migration drift check, frontend build)
- ⏳ PostGIS geography column + GiST index (ADR 0002), Prometheus/Grafana/Sentry, Playwright E2E + axe-core, k6, CodeQL/Trivy/Gitleaks
- ⏳ Generate frontend types from OpenAPI (`npm run gen:api`)
