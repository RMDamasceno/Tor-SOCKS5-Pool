#!/usr/bin/env bash
set -Eeuo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPT_DIR/common.sh"
check_dependencies

ready_payload="$(curl --fail --silent --show-error --max-time 5 http://127.0.0.1:9080/readyz)" ||
  die 'Dispatcher readiness endpoint is not reachable.'
printf '%s' "$ready_payload" |
  python3 -c 'import json,sys; data=json.load(sys.stdin); sys.exit(0 if data.get("ready") else 1)' ||
  die 'No Tor backend is ready.'

response_file="$(mktemp)"
trap 'rm -f "$response_file"' EXIT

printf 'Checking HTTPS egress through SOCKS5/Tor...\n'
curl --fail --silent --show-error --max-time 60 \
  --proxy socks5h://127.0.0.1:9050 \
  https://check.torproject.org/api/ip \
  --output "$response_file" ||
  die 'SOCKS5 HTTPS request failed.'

python3 - "$response_file" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    result = json.load(handle)

if not result.get("IsTor"):
    raise SystemExit("FAIL: the request was not identified as exiting through Tor.")

print(f"Tor exit IP observed: {result.get('IP', 'not reported')}")
print("Egress validation passed.")
PY
