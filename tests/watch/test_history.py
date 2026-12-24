"""What the watch still knows after a restart."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from watch.history import DAYS, History, Sign
from watch.look import Seen
from watch.states import State

NOW = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)
TODAY = NOW.date()


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "watch.db"


def test_an_outage_goes_on_after_a_restart(path: Path) -> None:
    states = {"crm": State("Відповідає помилкою 502.", 7, NOW, True, "edge", NOW, NOW, True)}
    History(path).record(states | {"site": State("Гаразд.")}, {}, TODAY)
    assert History(path).states() == states | {"site": State("Гаразд.")}


def test_the_days_show_the_part_of_the_looks_that_went_well(path: Path) -> None:
    history = History(path)
    for is_well in (True, True, True, False):
        history.record({}, {"site": is_well}, TODAY)
    history.record({}, {"site": True}, TODAY - timedelta(days=1))
    assert history.days() == {"site": {TODAY: 0.75, TODAY - timedelta(days=1): 1.0}}


def test_only_the_days_that_are_shown_are_kept(path: Path) -> None:
    history = History(path)
    for back in range(DAYS + 5):
        history.record({}, {"site": True}, TODAY - timedelta(days=back))
    history.record({}, {"site": True}, TODAY)
    expected = {TODAY - timedelta(days=back) for back in range(DAYS)}
    assert set(history.days()["site"]) == expected
    assert min(expected) == date(2026, 11, 25)


def test_the_last_sign_of_a_program_counts(path: Path) -> None:
    history = History(path)
    assert history.sign("backup") is None
    history.note_sign("backup", Seen(True, "42 МБ."), NOW - timedelta(hours=1))
    history.note_sign("backup", Seen(False, "Немає місця."), NOW)
    assert History(path).sign("backup") == Sign(NOW, Seen(False, "Немає місця."))


def test_a_letter_waits_until_it_is_dropped(path: Path) -> None:
    history = History(path)
    for subject in ("перший", "другий"):
        history.post("mail", subject, "текст", NOW)
    first, second = History(path).outbox()
    assert (first.subject, second.subject, first.at) == ("перший", "другий", NOW)
    history.drop(first)
    assert history.outbox() == [second]
