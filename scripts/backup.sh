#!/usr/bin/env bash
# PENTAGON database backup (compose Postgres).
#
# Creates a compressed pg_dump custom-format archive, optionally uploads it via a
# pluggable hook, and prunes expired backups. Safe to run from cron.
#
# Environment overrides:
#   PENTAGON_DB_CONTAINER   Compose DB container name   (default pentagon-db-1)
#   PENTAGON_DB_NAME        Database name               (default pentagon)
#   PENTAGON_DB_USER        Dump role                   (default pentagon_migrator)
#   PENTAGON_BACKUP_DIR     Local archive directory     (default /opt/pentagon/backups)
#   PENTAGON_RETENTION_DAYS Retention window            (default 30)
#   PENTAGON_UPLOAD_HOOK    Optional executable invoked as: <hook> <archive-path>
#                           (upload to your encrypted object store here)
set -euo pipefail

DB_CONTAINER="${PENTAGON_DB_CONTAINER:-pentagon-db-1}"
DB_NAME="${PENTAGON_DB_NAME:-pentagon}"
DB_USER="${PENTAGON_DB_USER:-pentagon_migrator}"
BACKUP_DIR="${PENTAGON_BACKUP_DIR:-/opt/pentagon/backups}"
RETENTION_DAYS="${PENTAGON_RETENTION_DAYS:-30}"
UPLOAD_HOOK="${PENTAGON_UPLOAD_HOOK:-}"

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT="${BACKUP_DIR}/pentagon-${STAMP}.dump.gz"

mkdir -p "${BACKUP_DIR}"

# Custom-format dump, compressed. --no-owner/--no-privileges so a restore does
# not require the original roles to exist identically.
docker exec "${DB_CONTAINER}" pg_dump \
  -U "${DB_USER}" -d "${DB_NAME}" \
  -Fc --no-owner --no-privileges --no-comments \
  | gzip > "${OUT}"

# A dump that yields an empty archive means the database was unreachable.
test -s "${OUT}" || { echo "backup produced an empty archive" >&2; rm -f "${OUT}"; exit 1; }

if [ -n "${UPLOAD_HOOK}" ]; then
  "${UPLOAD_HOOK}" "${OUT}"
fi

find "${BACKUP_DIR}" -name 'pentagon-*.dump.gz' -mtime "+${RETENTION_DAYS}" -delete

echo "backup complete: ${OUT} ($(du -h "${OUT}" | cut -f1))"
