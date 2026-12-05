# Multi-stage build: install deps in a builder layer, copy only what's needed
# into a slim runtime image.

FROM python:3.11-slim AS builder

WORKDIR /build
COPY pyproject.toml .
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir --target=/deps \
       fastapi "uvicorn[standard]" pydantic sqlalchemy alembic psycopg2-binary \
       numpy scipy pandas pyarrow requests structlog slowapi

FROM python:3.11-slim

WORKDIR /app
ENV PYTHONPATH=/app:/deps
COPY --from=builder /deps /deps

COPY api/ api/
COPY ml/ ml/
COPY data/raw/.gitkeep data/raw/.gitkeep
COPY data/processed/.gitkeep data/processed/.gitkeep

# Train the model while the image is built, so it ships inside the image.
#
# It used to be trained when the container started. On Render's free tier the
# service sleeps after ~15 idle minutes, and its disk is wiped every time, so
# each wake-up re-downloaded the dataset and retrained (~75 s on a free
# instance) before the API could answer a single request. Training here moves
# that cost to deploy time: a wake-up now only starts uvicorn. Every deploy
# still retrains on the latest data, with the build date as the cutoff.
RUN python -m ml.pipeline.train --cutoff "$(date -u +%Y-%m-%d)" --output ml/artifacts \
    && test -f ml/artifacts/latest.pkl

COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod +x /app/docker-entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
