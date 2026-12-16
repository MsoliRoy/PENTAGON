#!/usr/bin/env bash
# PENTAGON secret rotation helper.
#
# Regenerates the host-side secrets that PENTAGON consumes from the production
# environment and (for database roles) applies them to PostgreSQL. Never prints
# the secret values; it writes them directly to the env file.
#
# Usage:
#   rotate-secrets.sh plan                    # dry run: show what will change
#   rotate-secrets.sh rotate-jwt              # rotate JWT secret only
#   rotate-secrets.sh rotate-db               # rotate DB role passwords
#   rotate-secrets.sh rotate-all              # JWT + DB (applies DB ALTER ROLE)
#
# Environment:
#   PENTAGON_ENV_FILE    Production env file   (default /opt/pentagon/.env)
#   PENTAGON_DB_CONTAINER Compose DB container (default pentagon-db-1)
#   PENTAGON_DB_NAME     Database name         (default pentagon)
set -euo pipefail

ENV_FILE="${PENTAGON_ENV_FILE:-/opt/pentagon/.env}"
DB_CONTAINER="${PENTAGON_DB_CONTAINER:-pentagon-db-1}"
DB_NAME="${PENTAGON_DB_NAME:-pentagon}"

ACTION="${1:-plan}"

require_env_file() {
  [ -f "${ENV_FILE}" ] || { echo "env file not found: ${ENV_FILE}" >&2; exit 1; }
}

generate_secret() {
  # base64 with 48 bytes => 64 chars, well above the 32-char minimums.
  openssl rand -base64 48 | tr -d '\n'
}

set_env() {
  # set_env KEY VALUE  -> add or replace KEY in the env file without printing it.
  local key="$1" value="$2"
  if grep -q "^${key}=" "${ENV_FILE}"; then
    sed -i.bak "s|^${key}=.*|${key}=${value}|" "${ENV_FILE}"
  else
    printf '%s=%s\n' "${key}" "${value}" >> "${ENV_FILE}"
  fi
}

rotate_jwt() {
  require_env_file
  local secret; secret="$(generate_secret)"
  set_env "JWT_SECRET_KEY" "${secret}"
  echo "rotated JWT_SECRET_KEY (restart the api service to apply)"
}

rotate_db() {
  require_env_file
  local migrator app
  migrator="$(generate_secret)"
  app="$(generate_secret)"
  set_env "PENTAGON_DB_PASSWORD" "${migrator}"
  set_env "PENTAGON_APP_DB_PASSWORD" "${app}"

  # Apply to PostgreSQL. pentagon_migrator can ALTER both roles.
  docker exec -i "${DB_CONTAINER}" psql \
    -U pentagon_migrator -d "${DB_NAME}" -v ON_ERROR_STOP=1 >/dev/null <<SQL
ALTER ROLE pentagon_migrator LOGIN PASSWORD '${migrator}';
ALTER ROLE pentagon_app LOGIN PASSWORD '${app}';
SQL
  echo "rotated PENTAGON_DB_PASSWORD and PENTAGON_APP_DB_PASSWORD (restart db + api to apply)"
}

case "${ACTION}" in
  plan)
    echo "plan: env file ${ENV_FILE}; container ${DB_CONTAINER}"
    echo "  rotate-jwt  -> regenerate JWT_SECRET_KEY"
    echo "  rotate-db   -> regenerate PENTAGON_DB_PASSWORD + PENTAGON_APP_DB_PASSWORD, then ALTER ROLE"
    echo "  rotate-all  -> both of the above"
    ;;
  rotate-jwt) rotate_jwt ;;
  rotate-db)  rotate_db ;;
  rotate-all) rotate_jwt; rotate_db ;;
  *)
    echo "unknown action: ${ACTION}" >&2
    echo "usage: $0 {plan|rotate-jwt|rotate-db|rotate-all}" >&2
    exit 2
    ;;
esac

# Remove the sed backup file if one was created.
rm -f "${ENV_FILE}.bak"
