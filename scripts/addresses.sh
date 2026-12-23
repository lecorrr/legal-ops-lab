#!/usr/bin/env bash
# Says where the lab is and which file in secrets/ has the password for it.
set -euo pipefail

cd "$(dirname "$0")/.."

port="$(docker compose exec -T edge printenv HTTPS_PORT 2> /dev/null || true)"

if [[ -z $port ]]; then
    echo "The lab is not running. Start it with: make up" >&2
    exit 1
fi

editor="$(docker compose exec -T automation printenv N8N_EDITOR_BASE_URL)"

# Browsers leave the standard port out.
port=":$port"
port="${port%:443}"

cat <<TEXT

Website   https://www.fictio.test$port
          https://www.fictio.test$port/wp-admin/
CRM       https://crm.fictio.test$port
Mail      https://mail.fictio.test$port
Outside   https://outside.fictio.test$port              the mail of everybody who is not the firm
          https://outside.fictio.test$port/telegram/    their Telegram
Flows     $editor                       n8n, opens only on this computer

To look around, sign in to the website and the CRM as admin. The passwords are in
secrets/site_admin_password and secrets/crm_admin_password. n8n knows it@fictio.test, with the
password in secrets/automation_password.

The people in staff/people.toml start in their mailbox. The password is in the file of that name
in secrets/mail/, such as secrets/mail/ostap, and invitations to the CRM and the website wait inside.
TEXT

if ! getent hosts outside.fictio.test > /dev/null; then
    cat <<'TEXT'

This computer does not know these names yet. Add them once:

echo "127.0.0.1 fictio.test www.fictio.test crm.fictio.test mail.fictio.test outside.fictio.test" | sudo tee -a /etc/hosts
TEXT
fi
