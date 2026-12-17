#!/usr/bin/env bash
set -euo pipefail

# Restore the seeded demo snapshot (Postgres + MinIO) in <= 30 s (FR-OPS-03).
# Usage:
#   bash infra/scripts/demo_reset.sh            # Restore snapshot (seeds & captures if none exists)
#   bash infra/scripts/demo_reset.sh --capture  # Seed/capture current state as the demo snapshot

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${ROOT_DIR}"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

POSTGRES_DB="${POSTGRES_DB:-phero}"
POSTGRES_USER="${POSTGRES_USER:-phero_app}"
S3_BUCKET="${S3_BUCKET:-phero-photos}"
S3_ACCESS_KEY="${S3_ACCESS_KEY:-minioadmin}"
S3_SECRET_KEY="${S3_SECRET_KEY:-minioadmin}"
SNAPSHOT_DIR="${DEMO_SNAPSHOT_DIR:-${ROOT_DIR}/.backups/demo-snapshot}"

START_TS="$(date +%s)"

capture_snapshot() {
  echo "==> Capturing demo snapshot to ${SNAPSHOT_DIR}"
  mkdir -p "${SNAPSHOT_DIR}/minio"
  docker compose exec -T db pg_dump -Fc -U "${POSTGRES_USER}" "${POSTGRES_DB}" >"${SNAPSHOT_DIR}/db.dump"
  docker compose exec -T minio sh -c "
    set -eu
    rm -rf /tmp/minio-snap
    mkdir -p /tmp/minio-snap
    mc alias set local http://127.0.0.1:9000 '${S3_ACCESS_KEY}' '${S3_SECRET_KEY}' >/dev/null
    mc mb --ignore-existing 'local/${S3_BUCKET}' >/dev/null
    mc mirror --quiet 'local/${S3_BUCKET}' /tmp/minio-snap
  "
  docker compose cp minio:/tmp/minio-snap/. "${SNAPSHOT_DIR}/minio/"
  docker compose exec -T minio rm -rf /tmp/minio-snap
}

if [[ "${1:-}" == "--capture" ]]; then
  capture_snapshot
  ELAPSED="$(( $(date +%s) - START_TS ))"
  echo "==> Snapshot captured in ${ELAPSED}s"
  exit 0
fi

if [[ ! -f "${SNAPSHOT_DIR}/db.dump" ]]; then
  echo "==> No existing demo snapshot found; migrating, seeding, and capturing baseline"
  docker compose exec -T api alembic upgrade head
  docker compose exec -T api python -m phero.infrastructure.db.seed
  capture_snapshot
  ELAPSED="$(( $(date +%s) - START_TS ))"
  echo "==> Demo baseline seeded and captured in ${ELAPSED}s"
  exit 0
fi

echo "==> Restoring Postgres (${POSTGRES_DB}) from ${SNAPSHOT_DIR}/db.dump"
docker compose exec -T db psql -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -v ON_ERROR_STOP=1 -c "
  DROP SCHEMA IF EXISTS langgraph CASCADE;
  DROP SCHEMA public CASCADE;
  CREATE SCHEMA public;
  CREATE EXTENSION IF NOT EXISTS vector;
" >/dev/null
docker compose exec -T db pg_restore \
  -U "${POSTGRES_USER}" \
  -d "${POSTGRES_DB}" \
  --no-owner \
  --no-privileges \
  <"${SNAPSHOT_DIR}/db.dump"

echo "==> Restoring MinIO bucket (${S3_BUCKET}) from ${SNAPSHOT_DIR}/minio"
docker compose exec -T minio sh -c "rm -rf /tmp/minio-restore && mkdir -p /tmp/minio-restore"
docker compose cp "${SNAPSHOT_DIR}/minio/." minio:/tmp/minio-restore/
docker compose exec -T minio sh -c "
  set -eu
  mc alias set local http://127.0.0.1:9000 '${S3_ACCESS_KEY}' '${S3_SECRET_KEY}' >/dev/null
  mc mb --ignore-existing 'local/${S3_BUCKET}' >/dev/null
  mc mirror --quiet --overwrite --remove /tmp/minio-restore 'local/${S3_BUCKET}'
  rm -rf /tmp/minio-restore
"

ELAPSED="$(( $(date +%s) - START_TS ))"
echo "==> Demo snapshot restored in ${ELAPSED}s"
