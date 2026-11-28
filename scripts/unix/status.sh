#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"
check_dependencies

printf 'Container status\n'
docker compose ps
printf '\nDispatcher status\n'
curl --fail --silent --show-error --max-time 5 http://127.0.0.1:9080/status |
  python3 -m json.tool
