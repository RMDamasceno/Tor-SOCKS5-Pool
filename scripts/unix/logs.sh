#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"
check_docker_dependencies

if [[ "$#" -eq 0 ]]; then
  docker compose logs --follow
else
  docker compose logs "$@"
fi
