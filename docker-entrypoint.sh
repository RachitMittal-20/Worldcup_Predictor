#!/bin/sh
set -e

echo "Running database migrations..."
cd /app && python -m alembic -c api/alembic.ini upgrade head || echo "Migration step skipped/failed (non-Postgres or first boot) -- continuing"

if [ ! -f "ml/artifacts/latest.pkl" ]; then
  echo "No model artifact found, training..."
  CUTOFF=$(date -u +%Y-%m-%d)
  python -m ml.pipeline.train --cutoff "$CUTOFF" --output ml/artifacts
fi

echo "Starting API server..."
exec python -m uvicorn api.app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
