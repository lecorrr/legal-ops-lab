#!/usr/bin/env bash
# EspoCRM writes the password of its database down when it is installed, and does not look at
# secrets/ again. With a new one there it would no longer start.
set -euo pipefail

if [[ $1 == apache2-foreground && $(bin/command config:get isInstalled) == true ]]; then
    bin/command config:set database.password "$(< "$ESPOCRM_DATABASE_PASSWORD_FILE")"
fi

exec docker-entrypoint.sh "$@"
