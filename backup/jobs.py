"""Work that is done every so often, and that the watch hears about."""

import fcntl
import sqlite3
import subprocess
import time
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from backup.databases import DatabaseError
from backup.restic import ResticError
from watch.sign import say

LOCK = Path("/tmp/job.lock")
AFTER_A_FAULT = timedelta(minutes=5)
PAUSE_SECONDS = 20


class Fault(Exception):
    """Something that a person has to look at. The words are for that person."""


FAULTS = (Fault, ResticError, DatabaseError, OSError, sqlite3.Error, subprocess.SubprocessError)


@dataclass
class Job:
    # As in watch/checks.toml.
    name: str
    # Returns what there is to tell when all went well.
    work: Callable[[], str]
    every: timedelta
    # A file that remembers over a restart when it went well for the last time.
    mark: Path
    _not_before: float = 0
    # What the watch has not heard yet.
    _to_tell: tuple[bool, str] | None = None

    def is_due(self) -> bool:
        last = self.mark.stat().st_mtime if self.mark.exists() else 0
        return time.time() >= max(last + self.every.total_seconds(), self._not_before)

    def do(self) -> bool:
        is_well = True
        try:
            with alone():
                words = self.work()
            self.mark.touch()
        except FAULTS as error:
            print(f"{self.name}: {error}", flush=True)
            is_well, words = False, f"Не вдалося: {error}"
            self._not_before = time.time() + AFTER_A_FAULT.total_seconds()
        self._to_tell = (is_well, words)
        self.tell()
        return is_well

    def tell(self) -> None:
        """The watch may be starting itself. The next sign of a job can be a week away."""
        if self._to_tell:
            is_well, words = self._to_tell
            if say(self.name, is_well=is_well, words=words):
                self._to_tell = None


def work_by_the_clock(jobs: Iterable[Job], *, as_long_as: Callable[[], bool]) -> None:
    while as_long_as():
        for job in jobs:
            if job.is_due():
                job.do()
            else:
                job.tell()
        time.sleep(PAUSE_SECONDS)


@contextmanager
def alone() -> Iterator[None]:
    """A command that a person gives waits until the work of the clock is done."""
    with LOCK.open("w") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield
