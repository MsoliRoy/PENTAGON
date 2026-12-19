#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "\${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$ROOT/.env.gateway.local"

command -v openssl >/dev/null 2>&1 || {
  echo "openssl is required to generate local-only credentials." >&2
  exit 1
}

if [[ -e "$ENV_FILE" ]]; then
  echo "Preserving existing $ENV_FILE; no credentials were overwritten."
  echo "Review it locally and ensure each key is non-empty before starting the integration."
  exit 0
fi

umask 077
{
  printf 'ENVIRONMENT=development\n'
  printf 'PENTAGON_API_PORT=8500\n'
  printf 'PENTAGON_WEB_PORT=3500\n'
  printf 'PENTAGON_DB_PORT=5543\n'
  printf 'PENTAGON_WORKER_TOKEN=\n'
  printf 'PENTAGON_MODEL_PROVIDER=roy_ai_gateway\n'
  printf 'PENTAGON_GATEWAY_BASE_URL=http://roy-ai-gateway:8080\n'
  printf 'PENTAGON_GATEWAY_API_KEY=%s\n' "$(openssl rand -hex 32)"
  printf 'PENTAGON_GATEWAY_MODEL_NAME=local/qwen2.5:0.5b\n'
  printf 'PENTAGON_GATEWAY_MAX_OUTPUT_TOKENS=256\n'
  printf 'LOCAL_OXCART_API_KEY=%s\n' "$(openssl rand -hex 32)"
  printf 'LOCAL_EVA_API_KEY=%s\n' "$(openssl rand -hex 32)"
  printf 'LOCAL_HANAWI_API_KEY=%s\n' "$(openssl rand -hex 32)"
  printf 'LOCAL_ROY_AI_ADMIN_KEY=%s\n' "$(openssl rand -hex 32)"
  printf 'LOCAL_OLLAMA_IMAGE=ollama/ollama:latest\n'
} > "$ENV_FILE"
chmod 600 "$ENV_FILE"

echo "Created $ENV_FILE with local-only credentials (mode 0600)."
echo "The PENTAGON worker token was left blank deliberately."
echo "After issuing a dedicated local worker token in PENTAGON, add it to PENTAGON_WORKER_TOKEN."
echo "Do not reuse the Railway staging or production gateway keys."
