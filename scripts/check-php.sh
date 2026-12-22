#!/usr/bin/env bash
# The checks that need PHP and the code of WordPress and EspoCRM. Runs inside the image that
# tools/php describes; "make check" starts it.
set -euo pipefail

shellcheck scripts/*.sh db/*.sh site/bin/*
php-cs-fixer check --diff --show-progress=none
phpstan analyse --no-progress --memory-limit=1G
phpunit
