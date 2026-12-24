"""Copies are complete, closed to others, and safe from whoever breaks into the lab."""

import json
import re
from datetime import UTC, datetime, timedelta

import pytest

from lab import compose, wait_for
from phones import technicians_read

PACKS = "find /vault/lab/data -type f -printf '%s %p\\n' | sort -n | tail -1 | cut -d ' ' -f 2"


def backup(*arguments: str) -> str:
    return compose("exec", "-T", "backup", "python3", "-m", "backup", *arguments)


def restic(*arguments: str) -> str:
    """From the side of the lab, with everything that somebody would find there."""
    return backup("restic", "--quiet", *arguments)


def vault(script: str) -> str:
    """On the other computer."""
    return compose("exec", "-T", "vault", "sh", "-c", script).strip()


def clean() -> str:
    return compose("exec", "-T", "vault", "python3", "-m", "backup.vault", "clean")


def copies() -> list[str]:
    """Their names, the oldest first."""
    return [each["short_id"] for each in json.loads(restic("snapshots", "--json"))]


@pytest.fixture(scope="module", autouse=True)
def fresh_copy() -> None:
    backup("now")


def test_the_first_copy_was_made_and_tried_without_asking() -> None:
    log = compose("logs", "backup")
    assert re.search(r"Copy \w{8}: \d+ files, \d+ bytes", log)
    assert re.search(r"Copy \w{8} of .+ could be restored in \d+ s, databases included", log)


def test_a_copy_has_everything_that_is_not_in_the_repository() -> None:
    content = restic("ls", "latest").splitlines()
    for path in (
        "/work/dumps/site.sql",
        "/work/dumps/crm.sql",
        "/work/dumps/tasks.sql",
        "/work/dumps/automation-data/database.sqlite",
        "/work/dumps/webmail-data/sqlite.db",
        "/data/crm-data/config-internal.php",
        "/data/mail-accounts/list",
        "/lab/secrets/dkim.key",
    ):
        assert path in content
    assert any(re.fullmatch(r"/data/mailboxes/marta/.+/(cur|new)/.+", path) for path in content)
    assert not [path for path in content if path.startswith("/data/crm-data/cache")]


def test_nobody_reads_a_copy_without_the_key() -> None:
    assert vault("grep -rlaE 'CREATE TABLE|fictio' /vault/lab || echo none") == "none"
    with pytest.raises(RuntimeError, match="wrong password or no key found"):
        compose(
            *("exec", "-T", "--env", "RESTIC_PASSWORD_FILE=/run/secrets/watch_key", "backup"),
            *("python3", "-m", "backup", "restic", "ls", "latest"),
        )


def test_whoever_breaks_into_the_lab_cannot_delete_the_copies() -> None:
    before = copies()
    with pytest.raises(RuntimeError, match="403 Forbidden"):
        restic("forget", before[-1])
    assert copies() == before


def test_a_damaged_copy_is_noticed_and_told() -> None:
    before = len(technicians_read("Не працює: Пробне відновлення"))
    largest = vault(PACKS)
    vault(f"chmod u+w {largest} && cp -p {largest} /tmp/whole")
    try:
        vault(f"dd if=/dev/zero of={largest} bs=1 seek=1000 count=5000 conv=notrunc 2> /dev/null")
        with pytest.raises(RuntimeError):
            backup("drill")
        alerts = wait_for(
            lambda: technicians_read("Не працює: Пробне відновлення")[before:], "the alert"
        )
        assert "Не вдалося" in alerts[0]
    finally:
        vault(f"cat /tmp/whole > {largest} && touch -r /tmp/whole {largest} && rm /tmp/whole")
    assert "could be restored" in backup("drill")


def test_old_copies_become_fewer() -> None:
    """All of the last two days stay, then one of each day, and the very first. The dates are set in
    the vault as well, as if the copies had come on that day."""
    day = datetime.now(UTC) - timedelta(days=5)
    for hour in (9, 12, 15):
        then = f"{day:%Y-%m-%d} {hour:02}:00:00"
        restic("backup", "--tag", "old", "--time", then, "/data/mail-accounts")
        vault(f'touch -d "{then}" "$(ls -t /vault/lab/snapshots/* | head -1)"')
    recent = len(copies()) - 3
    clean()
    left = json.loads(restic("snapshots", "--json"))
    old = [each["time"] for each in left if "old" in each.get("tags", [])]
    assert [time[11:13] for time in old] == ["09", "15"]
    assert len(left) == recent + 2


def test_a_copy_with_a_false_date_stops_the_cleaning() -> None:
    """With many of them the good copies would be thrown away as superfluous."""
    restic("backup", "--time", "2026-06-01 12:00:00", "/data/mail-accounts")
    before = copies()
    with pytest.raises(RuntimeError, match=r"має дату 01\.06\.2026"):
        clean()
    assert copies() == before
    # The administrator looks at it, and removes it on the other computer.
    vault(f"restic forget {before[0]}")
    clean()


def test_a_vault_that_has_become_empty_is_not_filled_in_silence() -> None:
    vault("mv /vault/lab /vault/elsewhere")
    try:
        with pytest.raises(RuntimeError, match="сховище порожнє, хоча копії вже були"):
            backup("now")
    finally:
        vault("rm -rf /vault/lab && mv /vault/elsewhere /vault/lab")
    backup("now")
