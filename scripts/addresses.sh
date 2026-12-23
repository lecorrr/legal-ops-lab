#!/usr/bin/env bash
# Says where the lab is and which file in secrets/ has the password for it.
set -euo pipefail

cd "$(dirname "$0")/.."

port="$(docker compose exec -T edge printenv HTTPS_PORT 2> /dev/null || true)"

if [[ -z $port ]]; then
    echo "The lab is not running. Start it with: make up" >&2
    exit 1
fi

# Browsers leave the standard port out.
port=":$port"
port="${port%:443}"

cat <<TEXT

Website   https://www.fictio.test$port
          https://www.fictio.test$port/wp-admin/  user admin, password in secrets/site_admin_password
CRM       https://crm.fictio.test$port            user admin, password in secrets/crm_admin_password
          after "make demo" also marta (intake), ostap, solomiia and yurii (lawyers),
          password in secrets/demo_password
Mail      https://mail.fictio.test$port           user marta, ostap, solomiia, yurii or it,
          password in the file of that name in secrets/mail/
Outside   https://outside.fictio.test$port        the mail of everybody who is not the firm
TEXT

if ! getent hosts outside.fictio.test > /dev/null; then
    cat <<'TEXT'

This computer does not know these names yet. Add them once:

echo "127.0.0.1 fictio.test www.fictio.test crm.fictio.test mail.fictio.test outside.fictio.test" | sudo tee -a /etc/hosts
TEXT
fi
