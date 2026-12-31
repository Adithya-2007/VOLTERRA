#!/bin/sh
set -e

echo "[VOLTERRA] Running Alembic database migrations..."
alembic upgrade head

if [ "${SEED_DEMO_DATA:-true}" = "true" ]; then
  echo "[VOLTERRA] Running idempotent synthetic demo seed..."
  python -m app.services.seed
fi

echo "[VOLTERRA] Starting FastAPI ASGI server on port ${PORT:-8000}..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips="*"
