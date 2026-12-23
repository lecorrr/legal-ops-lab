FROM ubuntu:26.04

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends dnsmasq-base ldnsutils nsd \
    && rm -rf /var/lib/apt/lists/*

COPY nsd.conf /etc/nsd/nsd.conf
COPY zones /etc/nsd/zones
COPY serve-zones /usr/local/bin/

USER nsd
CMD ["serve-zones"]
