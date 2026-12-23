FROM ubuntu:26.04

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends ca-certificates python3 \
    && rm -rf /var/lib/apt/lists/*

COPY standin.py page.html updates.py /srv/
RUN install --directory --owner nobody /var/lib/telegram

USER nobody
ENTRYPOINT ["python3"]
