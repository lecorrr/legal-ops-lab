FROM ubuntu:26.04

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        ca-certificates python3 tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --home-dir /srv --shell /usr/sbin/nologin assistant \
    && install --directory --owner assistant --mode 700 /run/door

COPY . /srv/assistant/
COPY --from=watch __init__.py sign.py /srv/watch/

WORKDIR /srv
USER assistant
CMD ["python3", "-m", "assistant"]
