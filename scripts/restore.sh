#!/usr/bin/env bash
# Brings everything back that is not in this repository: make restore, or make restore COPY=1a2b3c4d
# On a new computer too, with the two keys from the sheet in secrets/. A copy is fetched and tried
# out first. Until it is in order nothing changes.
set -euo pipefail

cd "$(dirname "$0")/.."

copy="${1:-latest}"
project="$(docker compose config | awk '$1 == "name:" { print $2; exit }')"

# One of the services, without the others that it needs in everyday life. It must not read the answer
# to the question below.
run() {
    docker compose --progress quiet run --rm --no-deps -T "$@" < /dev/null
}

scripts/secrets.sh
docker compose --progress quiet build backup
docker compose --progress quiet up --detach --wait --no-deps vault
run backup python3 -m backup fetch "$copy"

echo
echo "The website, the CRM, the board, the mail, the flows and secrets/ go back to that moment."
echo "Whatever came later is lost."
read -rp "Go on? [y/N] " answer
[[ $answer == y ]] || exit 1

# So that there is a way back from here as well.
if docker compose exec -T backup python3 -m backup now < /dev/null 2> /dev/null; then
    echo "The copy above shows how everything was a moment ago, in case you want it back."
else
    echo "The lab does not run, so there is no copy of how everything is now."
fi

docker compose --progress quiet down --remove-orphans
docker volume rm --force "${project}_db-data" > /dev/null
rm -f out/env-of-the-copy
run restore python3 -m backup.restore files

# The passwords are the old ones now, and "databases" gives them to the new server.
docker compose --progress quiet up --detach --wait db
run databases
run restore python3 -m backup.restore databases
scripts/up.sh

if [[ -e out/env-of-the-copy ]]; then
    echo
    echo "The settings of that time are in out/env-of-the-copy. Take over into .env what is missing there,"
    echo "then run: make up"
fi
