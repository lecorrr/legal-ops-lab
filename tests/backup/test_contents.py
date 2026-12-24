"""Whether everything that has to be copied is copied."""

import re
from pathlib import Path

import pytest

from backup.contents import DATA, DATABASES, LEFT_OUT, SQLITE_FILES

ROOT = Path(__file__).parents[2]
COMPOSE = (ROOT / "compose.yaml").read_text(encoding="utf-8")

# A new volume belongs into the services "backup" and "restore", or here with a reason.
NOT_COPIED = {
    "db-data": "its databases are written out",
    "ca-data": "the authority of the lab starts again from its key in secrets/",
    "filter-cache": "the filter learns that again",
    "mail-queue": "letters on their way would go out a second time",
    "mail-sockets": "exists only in memory",
    "model-door": "is only a way to the language model",
    "telegram-data": "belongs to somebody else, whom the lab plays",
    "watch-data": "says how things were with the old server",
    "backup-work": "is only for the work itself",
    "vault-data": "is where the copies are",
}


def mounted_in(service: str) -> set[str]:
    [section] = re.findall(rf"^  {service}:\n(.*?)^  \w", COMPOSE, re.MULTILINE | re.DOTALL)
    return set(re.findall(rf"- ([\w-]+):{DATA}/\1", section))


def test_no_volume_is_forgotten() -> None:
    names = COMPOSE.partition("\nvolumes:\n")[2].partition("\nsecrets:\n")[0]
    volumes = set(re.findall(r"^  ([\w-]+):", names, re.MULTILINE))
    assert volumes == mounted_in("backup") | NOT_COPIED.keys()
    assert not mounted_in("backup") & NOT_COPIED.keys()


def test_what_is_copied_can_come_back() -> None:
    assert mounted_in("restore") == mounted_in("backup")


@pytest.mark.parametrize("path", [*LEFT_OUT, *(f"{DATA}/{file}" for file in SQLITE_FILES)])
def test_the_names_of_the_volumes_are_right(path: str) -> None:
    assert Path(path).relative_to(DATA).parts[0] in mounted_in("backup")


def test_every_database_is_written_out() -> None:
    script = (ROOT / "db/databases.sh").read_text(encoding="utf-8")
    assert set(re.findall(r"^for name in (.+); do$", script, re.MULTILINE)) == {" ".join(DATABASES)}


def test_the_copies_are_tried_with_a_server_of_the_same_kind() -> None:
    """Corrections of a version come one by one, and the two may differ in them."""
    dockerfile = (ROOT / "backup/Dockerfile").read_text(encoding="utf-8")
    [real] = set(re.findall(r"image: mariadb:(\d+\.\d+)\.", COMPOSE))
    assert re.findall(r"FROM mariadb:(\d+\.\d+)\.", dockerfile) == [real]
