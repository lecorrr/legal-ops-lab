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
Board     https://tasks.fictio.test$port                the work on the website
Mail      https://mail.fictio.test$port
Status    https://status.fictio.test$port               what works, for colleagues
Outside   https://outside.fictio.test$port              the mail of everybody who is not the firm
          https://outside.fictio.test$port/telegram/    their Telegram
Flows     $editor                       n8n, opens only on this computer

To look around, sign in to the website and the CRM as admin. The passwords are in
secrets/site_admin_password and secrets/crm_admin_password. n8n knows it@fictio.test, with the
password in secrets/automation_password.

The people in staff/people.toml start in their mailbox. The password is in the file of that name
in secrets/mail/, such as secrets/mail/ostap, and invitations to the others wait inside. Whoever comes
from outside has them in the mailbox of their own, on "Outside".
TEXT

unknown=()

for name in "" www. crm. tasks. mail. status. outside.; do
    getent hosts "${name}fictio.test" > /dev/null || unknown+=("${name}fictio.test")
done

if ((${#unknown[@]} > 0)); then
    cat <<TEXT

This computer does not know these names yet. Add them once:

echo "127.0.0.1 ${unknown[*]}" | sudo tee -a /etc/hosts
TEXT
fi
