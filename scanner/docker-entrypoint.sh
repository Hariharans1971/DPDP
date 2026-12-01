#!/bin/sh
set -eu

echo "[dpdp-ready-scanner] Validating runtime environment configuration..."
python -c "from app.core.config import get_settings; get_settings()"

if [ "${RUN_DB_MIGRATIONS:-true}" = "true" ]; then
  echo "[dpdp-ready-scanner] Running Alembic database migrations..."
  alembic upgrade head
fi

exec "$@"
