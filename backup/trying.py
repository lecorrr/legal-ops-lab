"""Brings a copy back, to see whether everything is in it. Nothing outside /work changes."""

import filecmp
import shutil
import time
from datetime import UTC, datetime
from pathlib import Path

from backup import restic
from backup.contents import DATABASES, DUMPS, SQLITE_FILES, WORK, within
from backup.databases import check_sqlite, scratch_server
from backup.jobs import Fault
from backup.restic import Snapshot
from watch.words import FIRM_TIME, clock, size

FETCHED = WORK / "fetched"
_DRILL = WORK / "drill"

# The databases need more room than their dumps, and a server some for itself.
_TIMES_THE_SIZE = 3
_ROOM_FOR_A_SERVER = 10**9


def drill() -> str:
    began = time.monotonic()
    try:
        snapshot = _fetch("latest", _DRILL)
        _check(_DRILL)
    finally:
        shutil.rmtree(_DRILL, ignore_errors=True)
    seconds = round(time.monotonic() - began)
    print(f"{_name(snapshot)} could be restored in {seconds} s, databases included", flush=True)
    when = clock(snapshot.time, datetime.now(UTC))
    return f"Копію від {when} відновлено за {seconds} с. Бази збіглися до байта."


def bring(which: str) -> None:
    """The first half of a restore. The second is in restore.py."""
    snapshot = _fetch(which, FETCHED)
    _check(FETCHED)
    print(f"{_name(snapshot)} is here and in order: {snapshot.files} files, {snapshot.size} bytes")


def _fetch(which: str, folder: Path) -> Snapshot:
    """restic compares every file that it has written with what was saved."""
    shutil.rmtree(folder, ignore_errors=True)
    found = [each for each in restic.snapshots() if which == "latest" or each.id.startswith(which)]
    if not found:
        raise Fault("копій ще немає" if which == "latest" else f"копії {which} немає")
    snapshot = found[-1]
    needed = _TIMES_THE_SIZE * snapshot.size + _ROOM_FOR_A_SERVER
    free = shutil.disk_usage(WORK).free
    if free < needed:
        raise Fault(f"треба {size(needed)} вільного місця, а є {size(free)}")
    restic.run("restore", snapshot.id, f"--target={folder}", "--verify")
    return snapshot


def _check(folder: Path) -> None:
    """The databases go into an empty server. Written out again, they have to be the same files."""
    dumps = within(folder, DUMPS)
    for file in SQLITE_FILES:
        check_sqlite(dumps / file)
    with scratch_server(folder) as server:
        for name in DATABASES:
            server.load(dumps / f"{name}.sql")
            server.dump(name, folder / f"{name}-again.sql")
            if not filecmp.cmp(dumps / f"{name}.sql", folder / f"{name}-again.sql", shallow=False):
                raise Fault(f"база {name} після відновлення не така, як була")


def _name(snapshot: Snapshot) -> str:
    return f"Copy {snapshot.short_id} of {snapshot.time.astimezone(FIRM_TIME):%d.%m.%Y %H:%M}"
