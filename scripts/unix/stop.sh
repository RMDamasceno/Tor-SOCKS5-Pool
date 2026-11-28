#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"
check_docker_dependencies

case "${1:-}" in
  "")
    docker compose down
    ;;
  --volumes)
    printf 'WARNING: this removes all eight persistent Tor data volumes.\n'
    read -r -p 'Type DELETE to confirm volume removal: ' confirmation
    [[ "$confirmation" == "DELETE" ]] || die 'Cancelled. Volumes were not removed.'
    docker compose down --volumes
    ;;
  *)
    die 'Usage: scripts/unix/stop.sh [--volumes]'
    ;;
esac
