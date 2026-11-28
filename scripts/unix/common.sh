#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$PROJECT_ROOT"

die() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

check_supported_os() {
  case "$(uname -s)" in
    Linux|Darwin) ;;
    *)
      die "Unsupported operating system: $(uname -s). These scripts support Linux and macOS."
      ;;
  esac
}

check_docker_dependencies() {
  check_supported_os

  command -v docker >/dev/null 2>&1 || die 'Docker CLI not found. Install Docker Engine (Linux) or Docker Desktop (macOS).'
  docker compose version >/dev/null 2>&1 || die 'Docker Compose plugin not found. Install Docker Compose v2 or newer.'

  if ! docker info >/dev/null 2>&1; then
    case "$(uname -s)" in
      Darwin)
        die 'Docker Engine is not reachable. Start Docker Desktop and wait until its status is Running.'
        ;;
      Linux)
        die 'Docker Engine is not reachable. Start the docker service and verify your user has permission to access the Docker socket. On systems using the docker group, log out and back in after membership changes.'
        ;;
    esac
  fi

  printf '[OK] OS: %s\n' "$(uname -s)"
  printf '[OK] Docker CLI: %s\n' "$(docker --version)"
  printf '[OK] Docker Engine: reachable\n'
  printf '[OK] Compose: %s\n' "$(docker compose version)"
}

check_dependencies() {
  check_docker_dependencies
  command -v curl >/dev/null 2>&1 || die 'curl not found. Install curl using your operating system package manager.'
  command -v python3 >/dev/null 2>&1 || die 'Python 3 not found. Install Python 3.9 or newer.'

  python3 - <<'PY' || die 'Python 3.9 or newer is required.'
import sys
if sys.version_info < (3, 9):
    raise SystemExit(1)
PY

  printf '[OK] curl: %s\n' "$(curl --version | head -n 1)"
  printf '[OK] Python: %s\n' "$(python3 --version)"
}

require_env() {
  [[ -f "$PROJECT_ROOT/.env" ]] || die 'Missing .env. Run scripts/unix/setup.sh first.'
}
