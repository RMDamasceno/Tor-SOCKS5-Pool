#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

check_dependencies

if [[ ! -f "$PROJECT_ROOT/.env" ]]; then
  secret="$(python3 -c 'import secrets; print(secrets.token_hex(48))')"
  (umask 077; printf 'TOR_CONTROL_PASSWORD=%s\n' "$secret" > "$PROJECT_ROOT/.env")
  chmod 600 "$PROJECT_ROOT/.env"
  printf '[OK] Created .env with a random Tor ControlPort password.\n'
else
  printf '[INFO] Existing .env preserved.\n'
fi

docker compose config --quiet || die 'docker compose config failed. Check .env and docker-compose.yml.'
printf '[OK] Compose configuration is valid.\n'
printf 'Run scripts/unix/start.sh to build and start the stack.\n'
