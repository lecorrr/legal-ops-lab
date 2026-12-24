FROM vikunja/vikunja:2.9.1 AS vikunja

# The task manager is a single file. What is around it here is for our own programs: the setup of
# the board, the accounts and the audit of the site.
FROM ubuntu:26.04

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        ca-certificates python3 python3-openpyxl tzdata \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --system --home-dir /srv --shell /usr/sbin/nologin tasks \
    && install --directory --owner tasks /srv/files

COPY --from=vikunja /app/vikunja/vikunja /usr/local/bin/
COPY config.yml /etc/vikunja/
COPY . /srv/tasks/
COPY --from=watch __init__.py sign.py /srv/watch/

WORKDIR /srv
USER tasks
EXPOSE 3456
# Links in letters go without the port when it is the usual one.
CMD ["sh", "-c", "VIKUNJA_SERVICE_PUBLICURL=${VIKUNJA_SERVICE_PUBLICURL%:443} exec vikunja web"]
