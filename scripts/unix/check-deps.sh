#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"

printf 'Tor SOCKS5 Pool dependency validation\n'
printf 'Project: %s\n\n' "$PROJECT_ROOT"
check_dependencies
printf '\nDependency validation passed.\n'
