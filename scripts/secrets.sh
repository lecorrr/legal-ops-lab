#!/usr/bin/env bash
# Creates the lab's passwords, keys and certificate authority in secrets/. Files that are
# already there are left alone, so it is safe to run again. The passwords of people are not
# among them: "make staff" makes those of the mailboxes, and the others are chosen by their owners.
#
# With the word "new" it first deletes whatever can be made anew at any time, for "make new-secrets".
#
# The files are readable by everyone because the containers read them under other user ids;
# the folder itself is closed to other users of this machine.
set -euo pipefail

cd "$(dirname "$0")/.."
umask 022
mkdir -p secrets
chmod 700 secrets
cd secrets

# With these somebody signs in, and "make up" tells a new one to everybody who needs it.
renewable=(
    site_db_password crm_db_password tasks_db_password backup_db_password
    crm_admin_password site_admin_password automation_password tasks_audit_password
    site_mail_password crm_mail_password news_mail_password automation_mail_password
    tasks_mail_password watch_mail_password help_mail_password
    website_api_key website_api_secret automation_api_key assistant_api_key
    automation_hook_key audit_hook_key telegram_updates_key watch_key
    tasks_key webmail_key
)
# With these something was written that has to stay readable: requests that wait on the site, the keys
# inside n8n, links in old letters, the copies. The rest is set when a database is created, or
# elsewhere. The runbook says how to change each of them.
lasting=(site_salt automation_key news_key backup_key vault_password db_root_password telegram_token)

if [[ ${1-} == new ]]; then
    rm -f "${renewable[@]}"
fi

generated=0

for name in "${renewable[@]}" "${lasting[@]}"; do
    if [[ ! -s $name ]]; then
        # The CRM has no room for a longer news_key, and 128 bits are plenty for all of them.
        openssl rand -hex 16 > "$name"
        generated=$((generated + 1))
    fi
done

if [[ ! -s ca.key || ! -s ca.crt ]]; then
    # The constraint makes the CA useless for any name outside fictio.test, so trusting it
    # in a browser does not put other sites at risk.
    openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -noenc -days 1825 \
        -keyout ca.key -out ca.crt -subj "/O=legal-ops-lab/CN=Fictio lab CA" \
        -addext "basicConstraints=critical,CA:TRUE" \
        -addext "keyUsage=critical,keyCertSign,cRLSign" \
        -addext "nameConstraints=critical,permitted;DNS:fictio.test" 2> /dev/null
    chmod 644 ca.key
    generated=$((generated + 1))
fi

# Of a language model that somebody else runs. Empty is right for one on this computer.
touch ai_key

# The key that signs the firm's mail. The zone shows the public half.
if [[ ! -s dkim.key ]]; then
    openssl genrsa -out dkim.key 2048 2> /dev/null
    chmod 644 dkim.key
    generated=$((generated + 1))
fi

openssl rsa -in dkim.key -pubout -outform DER 2> /dev/null | openssl base64 -A > dkim.pub

echo "secrets/: $generated created"
