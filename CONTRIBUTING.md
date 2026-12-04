# Contributing

- Backend: `ruff check`, `ruff format`, `pytest` must pass. New schema changes need an
  Alembic migration (`alembic revision --autogenerate`); CI runs `alembic check`.
- Frontend: `npm run lint`, `npm run typecheck`, `npm test`. Every UI string goes into
  both `messages/hu.json` and `messages/en.json`.
- New data source: add an adapter in `backend/app/collectors/adapters/`, a saved fixture in
  `data/fixtures/`, a parser test, and a reviewed entry in `data/source-registry/`.
- Never commit real personal data or scraped content from sources that have not been reviewed.
