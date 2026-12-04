# FightFinder

**Budapest összes küzdősportedzése egyetlen, kereshető órarendben.**
*Every combat sports class in Budapest, in one searchable schedule.*

A FightFinder nem teremlista, hanem edzéskereső: konkrét, a felhasználónak megfelelő
edzésalkalmakat talál sportág, időpont, tudásszint, ár és utazási idő alapján, és
automatikusan összeállít heti edzéstervet a költségkeret figyelembevételével.

> **Állapot:** korai fejlesztés (MVP-alap). A megjelenített termek **fiktív mintaadatok**
> („Minta …”), valódi termek adatai csak a forrás felhasználási feltételeinek ellenőrzése
> után kerülnek be. Lásd: [docs/roadmap.md](docs/roadmap.md).

## Mi működik már

| Terület | Állapot |
| --- | --- |
| Sportághierarchia + szinonimák (`thai box` → Muay Thai, elgépelés-tűrés) | ✅ |
| Termek több helyszínnel, árakkal, felszereltséggel | ✅ |
| Heti órarend-sablonok, kéthetes edzések, egyszeri elmaradás/módosítás, ünnepi zárva tartás | ✅ |
| Részletes kereső (sportág, nap, időablak, szint, kerület, nyelv, próbaedzés, ár, utazási idő), megosztható URL | ✅ |
| Utazási idő – OpenTripPlanner 2 (BKK GTFS + OSM, `FF_OTP_URL`), kiesésnél heurisztikus becslés | ✅ |
| Bérletoptimalizáló (pontos DP, `Decimal`) | ✅ |
| Automatikus edzéstervező (OR-Tools CP-SAT): ütközés, utazás, költségkeret, pihenőnap, foglaltság | ✅ |
| Adatgyűjtő keretrendszer: SSRF-védett, robots.txt-t tisztelő letöltő, normalizáló, validátor, változásérzékelő | ✅ |
| Forrásformátumok: HTML-táblázat/szöveg, PDF (táblázat → szöveg → OCR), plakátkép (OCR, „bizonytalan”), Excel, CSV, JavaScriptes oldal; adminból konfigurálható, előnézettel | ✅ |
| Értesítések (oldalon belül, e-mail, Web Push) mentett órák elmaradásáról/változásáról; teremvezetői emlékeztető; Celery háttérfeladatok | ✅ |
| Térképes kereső (MapLibre + OpenFreeMap), PWA (offline oldal, telepíthető) | ✅ |
| SEO: sportág × kerület oldalak, sitemap, robots; beágyazható órarend-widget termeknek | ✅ |
| Adatminőség: ellenőrzési állapotok, teremvezetői adat védelme, gyanús scrape elutasítása, hibabejelentés | ✅ |
| Kétnyelvű (hu/en) Next.js felület: főoldal, kereső, heti órarend, termek, sportágak, tervező; mobil + sötét/világos mód | ✅ |
| Belépés (Supabase Auth, e-mailes link), backendoldali JWT-ellenőrzés, szerepkörök + teremhez kötött jogosultság | ✅ |
| Teremprofil-igénylés → admin jóváhagyás → teremvezetői felület (edzések szerkesztése, megerősítése, alkalom lemondása, zárva tartás, árak) | ✅ |
| Moderáció: adatmódosítások jóváhagyása, hibabejelentések, igénylések, adatforrások, felhasználók, auditnapló | ✅ |
| Mentett heti edzéstervek ütközésjelzéssel, naptár-feliratkozás (iCalendar), GDPR export/törlés | ✅ |
| Foglalás, fizetés | ⏳ [roadmap](docs/roadmap.md) |

## Felépítés

```
backend/    FastAPI moduláris monolit (Python 3.12+, SQLAlchemy 2, Alembic, OR-Tools)
  app/modules/   sports · geography · gyms · schedules · search · routing · pricing · optimizer · quality
  app/collectors/ adatgyűjtés: base · fetcher · parsers · normalizer · validator · change_detector · pipeline · adapters
frontend/   Next.js 15 (App Router), TypeScript, Tailwind CSS 4, next-intl
data/       seed (sportágak, kerületek, fiktív termek) · fixtures (parser-tesztekhez) · source-registry
docs/       roadmap, ADR-ek, adatminőségi szabályok
infrastructure/  Caddy
```

## Fejlesztői környezet

Követelmények: Python 3.12+, Node 22, PostgreSQL 16 (vagy Docker).

```bash
docker compose up -d db
```

```bash
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -e ".[dev]"
```

```bash
cd backend && alembic upgrade head && python -m app.seed && uvicorn app.main:app --reload
```

API-dokumentáció: <http://localhost:8000/api/docs>

```bash
cd frontend && npm install && npm run dev
```

Felület: <http://localhost:3000/hu>

Teljes stack Dockerrel:

```bash
docker compose up --build
```

```bash
docker compose exec api python -m app.seed
```

## Belépés (Supabase)

1. Hozz létre egy Supabase projektet, és kapcsold be az e-mailes (magic link) belépést.
2. Backend: `FF_JWT_JWKS_URL=https://<project-ref>.supabase.co/auth/v1/.well-known/jwks.json`
   (régebbi projekteknél helyette `FF_JWT_SECRET`), és `FF_ADMIN_EMAILS=["te@example.com"]`.
3. Frontend: `NEXT_PUBLIC_SUPABASE_URL` és `NEXT_PUBLIC_SUPABASE_ANON_KEY`.

A szerepköröket a backend tárolja, a tokenben lévő szerepkör-állításokat figyelmen kívül
hagyja. A teremvezetői jog mindig egy konkrét teremhez kötődik (`gym_members`).

Helyi fejlesztéshez Supabase nélkül (csak `npm run dev` alatt működik):

```bash
cd backend && FF_JWT_SECRET=valami-hosszu-titok python -m app.devtoken te@example.com
```

A kapott tokent a böngésző konzoljában: `localStorage.setItem("ff-dev-token", "<token>")`,
a backendet pedig ugyanazzal az `FF_JWT_SECRET`-tel kell indítani.

## Tesztek

```bash
cd backend && pytest
```

```bash
cd backend && FF_TEST_DATABASE_URL=postgresql+psycopg://fightfinder:fightfinder@localhost:5432/fightfinder_test pytest
```

```bash
cd frontend && npm test && npm run lint && npm run typecheck
```

Böngészős végponttól végpontig tesztek (Playwright + axe akadálymentességi ellenőrzés,
asztali és mobil nézet; a backend saját SQLite-adatbázissal indul a 8100-as porton):

```bash
cd frontend && npm run build:e2e && npm run e2e
```

API-szerződés: ha a backend sémái változnak, `cd frontend && npm run gen:api` frissíti az
`openapi.json`-t és a TypeScript-típusokat; a CI eltérés esetén hibát jelez.

A CI (GitHub Actions) mindezt futtatja, valódi PostgreSQL-lel, ellenőrzi, hogy a migrációk
egyeznek a modellekkel, és hogy az API-szerződés naprakész. A `security` workflow CodeQL-t,
Gitleaks titokkeresést, `pip-audit`/`npm audit` függőségellenőrzést és Trivy képszkennelést futtat.

## Példa API-hívások

```bash
curl "localhost:8000/api/v1/classes?sports=thai%20box,kickbox&day=kedd&start_after=17:00&level=beginner"
```

```bash
curl -X POST localhost:8000/api/v1/plans/optimize -H 'Content-Type: application/json' \
  -d '{"sports":["kickbox","muay thai"],"sessions_per_week":4,"max_monthly_cost_huf":35000,"min_rest_days":1}'
```

## Adatgyűjtési elvek

Minden forráshoz külön adapter tartozik. Egy forrás csak akkor aktiválható, ha a
felhasználási feltételeit és a `robots.txt`-t ellenőriztük (`usage_permitted`). A gyűjtő
nem kerül meg bejelentkezést vagy hozzáférés-korlátozást. Részletek:
[docs/architecture/data-quality.md](docs/architecture/data-quality.md).
