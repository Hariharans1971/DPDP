#!/bin/sh
set -eu

if [ "${RUN_DB_MIGRATIONS:-true}" = "true" ]; then
  echo "[dpdp-ready-web] Running safe Prisma database migrations..."
  npx --no-install prisma migrate deploy
fi

echo "[dpdp-ready-web] Starting Next.js production server..."
exec node server.js
