#!/usr/bin/env bash
# Builds and starts the lab.
set -euo pipefail

cd "$(dirname "$0")/.."
scripts/secrets.sh

# Compose 2 loses the names of the containers when it changes the network under a running lab.
# Stopping the lab first avoids that, and the data stays.
config="$(docker compose config)"
network="$(awk '$1 == "name:" { print $2; exit }' <<< "$config")_default"
addresses="$(awk '$1 == "ip_range:" { print $2; exit }' <<< "$config")"

if current="$(docker network inspect --format '{{json .IPAM.Config}}' "$network" 2> /dev/null)" \
    && [[ $current != *"\"$addresses\""* ]]; then
    echo "The lab's network has changed: stopping the lab first"
    docker compose down --remove-orphans
fi

# Programs read their passwords and keys when they start, and Compose does not notice that one has
# been replaced. Without this an old password would go on working.
start=(docker compose up --build --detach --wait --remove-orphans)
checksum="$(find secrets -maxdepth 1 -type f ! -name .started-with -exec sha256sum {} + \
    | sort | sha256sum)"

if [[ ! -e secrets/.started-with || $(< secrets/.started-with) != "$checksum" ]]; then
    start+=(--force-recreate)
fi

"${start[@]}"
echo "$checksum" > secrets/.started-with
scripts/addresses.sh

# In a new lab everybody on the list gets their accounts. Later a person decides about changes.
if ! docker compose exec -T mailboxes test -s /srv/accounts/list; then
    python3 -m staff apply --yes > /dev/null
    echo
    echo "Everybody in staff/people.toml has their accounts now. Whoever got a new one in the CRM or on"
    echo "the website finds an invitation in the mailbox."
fi

status=0
changes="$(python3 -m staff plan)" || status=$?

if ((status == 3)); then
    printf '\n%s\n' "The accounts are not as staff/people.toml says:" "$changes" "To change them: make staff"
elif ((status != 0)); then
    exit "$status"
fi
