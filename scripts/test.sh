#!/usr/bin/env bash
# Starts a second, empty lab on ports of its own, runs the end-to-end tests against it and
# removes it. The lab you work with is not touched. Arguments go to pytest.
set -euo pipefail

cd "$(dirname "$0")/.."
export COMPOSE_PROJECT_NAME=legal-ops-lab-test VERSION=test
export HTTPS_PORT="${TEST_HTTPS_PORT:-7444}" HTTP_PORT="${TEST_HTTP_PORT:-7081}"
export NETWORK="${TEST_NETWORK:-10.213.8}" AUTOMATION_PORT="${TEST_AUTOMATION_PORT:-7679}"
# Short enough to see them renewed while the tests run.
export CERT_LIFETIME=5m CERT_CHECK_SECONDS=10 ROUND_SECONDS=5 WATCH_SECONDS=5
# The stand-ins, also when your lab has a real bot and a real watch.
export TELEGRAM_API="" TELEGRAM_OFFICE_CHAT="" TELEGRAM_ALERT_CHAT="" TELEGRAM_BOT_URL=""
export WATCH_URL="" ALERT_SMTP="" ALERT_EMAIL="" HEARTBEAT_URL=""
# The tests have colleagues of their own, so that yours can change.
export STAFF_LIST="$PWD/tests/e2e/people.toml" MAIL_PASSWORDS="$PWD/out/test-passwords"

# For the second lab and the browser. A computer whose memory runs out stands still.
check_memory() {
    local needed_mb="${TEST_MEMORY_MB:-3000}" free_mb

    [[ -r /proc/meminfo ]] || return 0
    free_mb=$(($(awk '/^MemAvailable:/ {print $2}' /proc/meminfo) / 1024))

    if ((free_mb < needed_mb)); then
        echo "The tests need $needed_mb MB of free memory, and this computer has $free_mb MB." >&2
        echo "Close something first, or run them all the same: TEST_MEMORY_MB=0 make test" >&2
        exit 1
    fi
}

finish() {
    local status=$?

    if ((status != 0)); then
        mkdir -p out
        # By time, and not one program after the other.
        docker compose logs --no-color --timestamps 2>&1 | LC_ALL=C sort --stable --key=3,3 > out/test.log
        echo "The logs of the test lab are in out/test.log" >&2
    fi

    docker compose --progress quiet down --volumes --remove-orphans --timeout 3
    rm -rf "$MAIL_PASSWORDS"
}

docker compose --progress quiet down --volumes --remove-orphans --timeout 3
check_memory
rm -rf out/failed
trap finish EXIT
docker compose up --build --detach --wait
python3 -m staff apply --yes > /dev/null
(cd tests/e2e && uv run --locked pytest "$@")
