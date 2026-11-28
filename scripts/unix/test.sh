#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"
check_docker_dependencies
require_env

docker compose build dispatcher
docker compose run --rm --no-deps dispatcher \
  python -m unittest discover -s /app/tests -v
