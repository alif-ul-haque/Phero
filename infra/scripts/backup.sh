#!/usr/bin/env bash
set -euo pipefail

# Nightly/on-demand backup: pg_dump -Fc + MinIO bucket mirror with 7-day retention.
# Usage: bash infra/scripts/backup.sh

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
BACKUP_ROOT="${BACKUP_DIR:-${ROOT_DIR}/.backups}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"

STAMP="$(date -u +%Y%m%d-%H%M%S)"
DEST="${BACKUP_ROOT}/nightly/${STAMP}"
mkdir -p "${DEST}/minio"

echo "==> Backing up Postgres (${POSTGRES_DB}) to ${DEST}/db.dump"
docker compose exec -T db pg_dump -Fc -U "${POSTGRES_USER}" "${POSTGRES_DB}" >"${DEST}/db.dump"

echo "==> Mirroring MinIO bucket (${S3_BUCKET}) to ${DEST}/minio"
docker compose exec -T minio sh -c "
  set -eu
  rm -rf /tmp/minio-backup
  mkdir -p /tmp/minio-backup
  mc alias set local http://127.0.0.1:9000 '${S3_ACCESS_KEY}' '${S3_SECRET_KEY}' >/dev/null
  mc mb --ignore-existing 'local/${S3_BUCKET}' >/dev/null
  mc mirror --quiet 'local/${S3_BUCKET}' /tmp/minio-backup
"
docker compose cp minio:/tmp/minio-backup/. "${DEST}/minio/"
docker compose exec -T minio rm -rf /tmp/minio-backup

echo "==> Pruning backups older than ${RETENTION_DAYS} days"
find "${BACKUP_ROOT}/nightly" -mindepth 1 -maxdepth 1 -type d -mtime +"${RETENTION_DAYS}" -exec rm -rf {} +

echo "==> Backup complete: ${DEST}"
