FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends tor netcat-openbsd ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o debian-tor -g debian-tor /var/lib/tor

COPY entrypoint.sh /usr/local/bin/tor-entrypoint
RUN chmod 0755 /usr/local/bin/tor-entrypoint

USER debian-tor
EXPOSE 9050 9051
ENTRYPOINT ["/usr/local/bin/tor-entrypoint"]
