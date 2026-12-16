#!/usr/bin/env bash
# PENTAGON database restore (compose Postgres).
#
# Restores a backup produced by backup.sh into the compose database. Refuses to
# run against what looks like production unless --confirm-production is passed.
#
# Usage:
#   restore.sh <dump.gz> [--confirm-production]
#
# Environment overrides:
#   PENTAGON_DB_CONTAINER  Compose DB container name (default pentagon-db-1)
#   PENTAGON_DB_NAME       Database name             (default pentagon)
#   PENTAGON_DB_USER       Restore role              (default pentagon_migrator)
set -euo pipefail

usage() {
  echo "usage: $0 <dump.gz> [--confirm-production]" >&2
  echo "       set PENTAGON_DB_CONTAINER to target a non-default container" >&2
  exit 2
}

DUMP="${1:-}"
[ -n "${DUMP}" ] || usage
[ -f "${DUMP}" ] || { echo "dump not found: ${DUMP}" >&2; exit 1; }

DB_CONTAINER="${PENTAGON_DB_CONTAINER:-pentagon-db-1}"
DB_NAME="${PENTAGON_DB_NAME:-pentagon}"
DB_USER="${PENTAGON_DB_USER:-pentagon_migrator}"

CONFIRM=0
for arg in "${@:2}"; do
  case "${arg}" in
    --confirm-production) CONFIRM=1 ;;
    *) usage ;;
  esac
done

# Guard rail: never restore into a live production database on a whim.
if [ "${CONFIRM}" != "1" ]; then
  echo "WARNING: this will overwrite data in '${DB_NAME}' on container '${DB_CONTAINER}'." >&2
  echo "If this is a live production database, stop. Re-run with --confirm-production to proceed." >&2
  exit 1
fi

# --clean --if-exists drops and recreates existing objects; --no-owner avoids
# coupling to the original role ownership.
gzip -dc "${DUMP}" | docker exec -i "${DB_CONTAINER}" pg_restore \
  -U "${DB_USER}" -d "${DB_NAME}" \
  --clean --if-exists --no-owner --no-comments

echo "restore complete"
