#!/bin/sh
set -eu

: "${TOR_CONTROL_PASSWORD:?TOR_CONTROL_PASSWORD is required}"
: "${TOR_SOCKS_PORT:=9050}"
: "${TOR_CONTROL_PORT:=9051}"

HASHED_PASSWORD="$(tor --hash-password "$TOR_CONTROL_PASSWORD" | tail -n 1)"
if [ -z "$HASHED_PASSWORD" ]; then
  echo "Could not generate Tor control password hash" >&2
  exit 1
fi

cat > /tmp/torrc <<TORRC
ClientOnly 1
SocksPort 0.0.0.0:${TOR_SOCKS_PORT} IsolateSOCKSAuth IsolateClientAddr
SocksPolicy accept 127.0.0.1/32
SocksPolicy accept 172.16.0.0/12
SocksPolicy reject *
ControlPort 0.0.0.0:${TOR_CONTROL_PORT}
HashedControlPassword ${HASHED_PASSWORD}
CookieAuthentication 0
DataDirectory /var/lib/tor
SafeLogging 1
Log notice stdout
TORRC

exec tor -f /tmp/torrc
