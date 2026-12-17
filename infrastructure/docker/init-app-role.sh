#!/bin/sh
set -eu

: "${PENTAGON_APP_DB_PASSWORD:?PENTAGON_APP_DB_PASSWORD must be set}"

psql --set=ON_ERROR_STOP=1 \
  --username "$POSTGRES_USER" \
  --dbname "$POSTGRES_DB" \
  --set=app_password="$PENTAGON_APP_DB_PASSWORD" <<'SQL'
CREATE ROLE pentagon_app LOGIN PASSWORD :'app_password';
GRANT CONNECT ON DATABASE pentagon TO pentagon_app;
GRANT USAGE ON SCHEMA public TO pentagon_app;
ALTER DEFAULT PRIVILEGES FOR ROLE pentagon_migrator IN SCHEMA public
  GRANT SELECT ON TABLES TO pentagon_app;
ALTER DEFAULT PRIVILEGES FOR ROLE pentagon_migrator IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO pentagon_app;
SQL
