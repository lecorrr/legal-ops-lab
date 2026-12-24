FROM restic/restic:0.20.0 AS restic

FROM restic/rest-server:0.15.0 AS rest-server

# The same series as the server "db". Its programs write the databases out, and once a week a server
# of this kind has to read them.
FROM mariadb:11.8.10

# Everything that is missing comes from Ubuntu.
RUN rm -f /etc/apt/sources.list.d/mariadb.list \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/* \
    # The number is in docs/real-domain.md, for a vault in a folder of the computer.
    && useradd --uid 990 --no-create-home --shell /usr/sbin/nologin vault \
    && install --directory --owner vault --mode 700 /vault

COPY --from=restic /usr/bin/restic /usr/local/bin/
COPY --from=rest-server /usr/bin/rest-server /usr/local/bin/
COPY . /srv/backup/
COPY --from=watch __init__.py sign.py words.py /srv/watch/

WORKDIR /srv
ENTRYPOINT []
CMD ["python3", "-m", "backup"]
