#!/usr/bin/env bash
# Starts a second, empty lab on ports of its own, runs the end-to-end tests against it and
# removes it. The lab you work with is not touched. Arguments go to pytest.
set -euo pipefail

cd "$(dirname "$0")/.."
export COMPOSE_PROJECT_NAME=legal-ops-lab-test VERSION=test
export HTTPS_PORT="${TEST_HTTPS_PORT:-7444}" HTTP_PORT="${TEST_HTTP_PORT:-7081}"
export NETWORK="${TEST_NETWORK:-10.213.8}"
# Short enough to see them renewed while the tests run.
export CERT_LIFETIME=5m CERT_CHECK_SECONDS=10
# The tests have colleagues of their own, so that yours can change.
export STAFF_LIST="$PWD/tests/e2e/people.toml" MAIL_PASSWORDS="$PWD/out/test-passwords"

finish() {
    local status=$?

    if ((status != 0)); then
        mkdir -p out
        docker compose logs --no-color --timestamps > out/test.log 2>&1
        echo "The logs of the test lab are in out/test.log" >&2
    fi

    docker compose --progress quiet down --volumes --remove-orphans --timeout 3
    rm -rf "$MAIL_PASSWORDS"
}

docker compose --progress quiet down --volumes --remove-orphans --timeout 3
trap finish EXIT
docker compose up --build --detach --wait
python3 -m staff apply --yes > /dev/null
(cd tests/e2e && uv run --locked pytest "$@")
