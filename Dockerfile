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

# The trained artifact is produced at container start (not baked into the
# image), so a redeploy always serves a model trained on the freshest data
# without requiring an image rebuild.
COPY docker-entrypoint.sh /app/docker-entrypoint.sh
RUN chmod +x /app/docker-entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["/app/docker-entrypoint.sh"]
