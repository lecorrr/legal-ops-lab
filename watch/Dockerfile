FROM ubuntu:26.04

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        ca-certificates python3 python3-dnspython tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --home-dir /srv --shell /usr/sbin/nologin watch \
    && install --directory --owner watch /var/lib/watch

COPY . /srv/watch/

WORKDIR /srv
USER watch
EXPOSE 8000
CMD ["python3", "-m", "watch"]
