# Postfix, Dovecot and Rspamd in one image, so that they agree about users and sockets. Each of
# them runs in a container of its own.
FROM ubuntu:26.04

RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install --yes --no-install-recommends \
        ca-certificates certbot dovecot-imapd dovecot-lmtpd dovecot-sieve openssl postfix rspamd \
    && rm -rf /var/lib/apt/lists/* \
    && usermod --append --groups postfix _rspamd \
    && useradd --system --home-dir /srv/mail --shell /usr/sbin/nologin vmail \
    && install --directory --owner=vmail --group=vmail --mode=700 /srv/mail

COPY postfix /etc/postfix
COPY dovecot /etc/dovecot
COPY rspamd /etc/rspamd
COPY programs /etc/mail-programs
COPY bin /usr/local/bin/

# DMARC finds the owner of mail.example.com.ua with a list of public endings. ".test" is reserved
# for labs like this one, so it is not on it.
RUN echo test >> /usr/share/rspamd/effective_tld_names.dat

# What is left out needs Redis or lists from the internet, and the lab has neither.
RUN for module in asn fuzzy_check greylist history_redis known_senders mid multimap neural phishing \
        ratelimit rbl replies reputation surbl url_redirector whitelist; do \
        echo 'enabled = false;' > "/etc/rspamd/local.d/$module.conf"; \
    done \
    && sed -i '/maps.rspamd.com/d' /etc/rspamd/modules.d/mime_types.conf \
    && : > /etc/rspamd/statistic.conf \
    && rspamadm configtest \
    && sievec /etc/dovecot/junk.sieve
