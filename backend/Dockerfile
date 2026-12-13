# --- Étape 1 : compilation du frontend React/Vite --------------------------
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend

COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
# Les tests et rapports ne servent pas au build de production
RUN rm -rf e2e test-results playwright-report dist && npm run build

# --- Étape 2 : exécution Python -------------------------------------------
FROM python:3.13-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PYTHONPATH=/srv/backend/src

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv

COPY backend/pyproject.toml /srv/backend/pyproject.toml
COPY backend/src /srv/backend/src
COPY backend/alembic /srv/backend/alembic
COPY backend/alembic.ini /srv/backend/alembic.ini
RUN pip install /srv/backend

COPY data /srv/data
COPY scripts/docker-entrypoint.sh /srv/scripts/docker-entrypoint.sh
COPY scripts/generate_demo_weather.py /srv/scripts/generate_demo_weather.py
COPY --from=frontend-builder /build/frontend/dist /srv/frontend/dist

RUN chmod +x /srv/scripts/docker-entrypoint.sh \
    && useradd --create-home --uid 10001 agrosignal \
    && chown -R agrosignal:agrosignal /srv
USER agrosignal

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://127.0.0.1:8000/health || exit 1

ENTRYPOINT ["/srv/scripts/docker-entrypoint.sh"]
CMD ["uvicorn", "agrosignal.main:app", "--host", "0.0.0.0", "--port", "8000"]
