# ADR 0001 – Python modular monolith

**Status:** accepted

The hardest problems are data collection, normalisation and optimisation, where Python's
ecosystem (BeautifulSoup/Scrapy/Playwright, PyMuPDF, Tesseract, OR-Tools) is strongest.
One FastAPI deployable with strict module boundaries (`app/modules/*`: models, schemas,
service, router) keeps operations simple; collectors and optimisation run as separate
worker processes so they can never slow down user searches. Pure domain functions
(occurrence expansion, pricing DP, CP-SAT model, normalizer, diff) take plain dataclasses
and have no DB access, which keeps them fast to test.
