FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 FF_SEED_DIR=/data/seed
WORKDIR /app
# security updates for the base image's system packages
RUN apt-get update && apt-get upgrade -y && rm -rf /var/lib/apt/lists/* \
 && useradd --create-home --uid 10001 app

COPY pyproject.toml ./
COPY app ./app
RUN pip install .
COPY alembic.ini ./
COPY migrations ./migrations
COPY --from=data seed /data/seed

# API, worker and beat
FROM base AS app
# the running API needs no installer; pip also carries its own vendored libraries
RUN pip uninstall -y pip setuptools wheel || true
USER app
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')"
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers"]

# Collector worker: adds OCR and a headless browser for JavaScript-rendered timetables.
FROM base AS collector
RUN apt-get update \
 && apt-get install -y --no-install-recommends tesseract-ocr tesseract-ocr-hun \
 && rm -rf /var/lib/apt/lists/* \
 && pip install ".[collector]" \
 && PLAYWRIGHT_BROWSERS_PATH=/opt/pw playwright install --with-deps chromium \
 && chmod -R o+rx /opt/pw
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/pw
USER app
CMD ["celery", "-A", "app.worker", "worker", "-Q", "collect", "--concurrency", "1"]
