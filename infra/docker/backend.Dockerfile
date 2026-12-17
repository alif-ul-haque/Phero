# syntax=docker/dockerfile:1

FROM python:3.12-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DEFAULT_TIMEOUT=120 \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY backend/pyproject.toml /build/backend/pyproject.toml
COPY backend/src /build/backend/src

RUN pip install --retries 10 /build/backend


FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    MODELS_DIR="/models"

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libglib2.0-0 \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /opt/venv /opt/venv

RUN groupadd --gid 10001 phero \
    && useradd --uid 10001 --gid 10001 --create-home --shell /bin/bash phero \
    && mkdir -p /app/backend /models \
    && chown -R phero:phero /app /models

WORKDIR /app/backend

COPY --chown=phero:phero backend/pyproject.toml /app/backend/pyproject.toml
COPY --chown=phero:phero backend/alembic.ini /app/backend/alembic.ini
COPY --chown=phero:phero backend/migrations /app/backend/migrations
COPY --chown=phero:phero backend/src /app/backend/src
COPY --chown=phero:phero ml/models/manifest.json /app/ml/models/manifest.json
COPY --chown=phero:phero data/brands/lexicon.csv /app/data/brands/lexicon.csv
COPY --chown=phero:phero data/epr/clauses.jsonl /app/data/epr/clauses.jsonl
COPY --chown=phero:phero infra/scripts/fetch_models.py /app/infra/scripts/fetch_models.py
COPY --chown=phero:phero infra/scripts/fetch_models.sh /app/infra/scripts/fetch_models.sh

USER phero

EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=5s --start-period=15s --retries=12 \
    CMD curl -fsS http://localhost:8000/healthz || exit 1

CMD ["uvicorn", "phero.presentation.main:app", "--host", "0.0.0.0", "--port", "8000"]
