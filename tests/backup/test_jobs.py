"""When work is done, and that the watch always hears how it went."""

import os
import time
from datetime import timedelta
from pathlib import Path

import pytest

from backup import jobs
from backup.jobs import Fault, Job

HOUR = timedelta(hours=1)


class World:
    """A clock that only moves when told to, and a watch that can be deaf."""

    def __init__(self) -> None:
        self.now = 1_800_000_000.0
        self.hears = True
        self.heard: list[tuple[str, bool, str]] = []

    def time(self) -> float:
        return self.now

    def say(self, name: str, *, is_well: bool, words: str) -> bool:
        if self.hears:
            self.heard.append((name, is_well, words))
        return self.hears


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> World:
    world = World()
    monkeypatch.setattr(jobs, "say", world.say)
    monkeypatch.setattr(time, "time", world.time)
    monkeypatch.setattr(jobs, "LOCK", tmp_path / "lock")
    return world


class Work:
    """Goes wrong as long as there is a reason."""

    def __init__(self) -> None:
        self.reason = ""
        self.times = 0

    def __call__(self) -> str:
        self.times += 1
        if self.reason:
            raise Fault(self.reason)
        return "Зроблено."


def new_job(work: Work, folder: Path, world: World) -> Job:
    """As after a restart. The file gets the time of the clock in this test."""
    job = Job("backup", work, HOUR, folder / "last-copy")
    if job.mark.exists():
        os.utime(job.mark, (world.now, world.now))
    return job


def test_work_is_done_every_hour_also_after_a_restart(world: World, tmp_path: Path) -> None:
    work = Work()
    job = new_job(work, tmp_path, world)
    assert job.is_due()
    assert job.do()
    job = new_job(work, tmp_path, world)
    assert not job.is_due()
    world.now += HOUR.total_seconds()
    assert job.is_due()


def test_a_fault_is_told_at_once_and_the_work_tried_again_soon(
    world: World, tmp_path: Path
) -> None:
    work = Work()
    job = new_job(work, tmp_path, world)
    work.reason = "сховище не відповідає"
    assert not job.do()
    assert world.heard == [("backup", False, "Не вдалося: сховище не відповідає")]
    assert not job.is_due()
    world.now += jobs.AFTER_A_FAULT.total_seconds()
    assert job.is_due()
    work.reason = ""
    assert job.do()
    assert world.heard[-1] == ("backup", True, "Зроблено.")


def test_what_the_watch_did_not_hear_is_said_again(world: World, tmp_path: Path) -> None:
    job = new_job(Work(), tmp_path, world)
    world.hears = False
    job.do()
    job.tell()
    assert world.heard == []
    world.hears = True
    job.tell()
    job.tell()
    assert world.heard == [("backup", True, "Зроблено.")]
