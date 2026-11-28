#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

if [[ ! -f "$PROJECT_ROOT/.env" ]]; then
  bash "$SCRIPT_DIR/setup.sh"
else
  check_dependencies
fi

docker compose config --quiet || die 'Compose configuration is invalid.'
docker compose build
docker compose up -d
docker compose ps

printf '\nWaiting up to 5 minutes for Dispatcher readiness...\n'
ready=0
for ((attempt = 0; attempt < 60; attempt++)); do
  if curl --fail --silent --show-error --max-time 4 http://127.0.0.1:9080/readyz 2>/dev/null |
    python3 -c 'import json,sys; data=json.load(sys.stdin); sys.exit(0 if data.get("ready") else 1)' 2>/dev/null; then
    ready=1
    break
  fi
  sleep 5
done

if [[ "$ready" -ne 1 ]]; then
  docker compose logs --tail 100 dispatcher || true
  die 'Dispatcher did not become ready before timeout. Review logs and backend status.'
fi

printf '[OK] Dispatcher is ready. Run scripts/unix/verify.sh to validate Tor egress.\n'
