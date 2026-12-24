"""What "make status" says to the administrator."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from watch import __main__ as program
from watch.history import History
from watch.plan import read_checks
from watch.states import NOT_HEARD, State

NOW = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)
TODAY = NOW.date()


@pytest.fixture
def history(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> History:
    monkeypatch.setattr(program, "MEMORY", tmp_path / "watch.db")
    return History(tmp_path / "watch.db")


def lines(capsys: pytest.CaptureFixture[str]) -> dict[str, str]:
    """The mark in front of each name."""
    program.status()
    shown = capsys.readouterr().out.partition("\n\n")[0].splitlines()
    return {line[2:].partition("  ")[0].strip(): line[0] for line in shown}


def test_what_is_not_known_yet_is_not_called_well(
    history: History, capsys: pytest.CaptureFixture[str]
) -> None:
    states = {"site": State("Відкривається за 56 мс."), "backup": State(NOT_HEARD)}
    history.record(states, {}, TODAY)
    marks = lines(capsys)
    assert marks["Сайт"] == "✓"
    assert marks["Резервні копії"] == marks["CRM"] == "…"


def test_a_failure_has_a_mark_of_its_own_until_it_is_an_outage(
    history: History, capsys: pytest.CaptureFixture[str]
) -> None:
    once = State("Не відповідає.", 1, NOW)
    history.record({"site": once, "crm": State("Не відповідає.", 3, NOW, True)}, {}, TODAY)
    marks = lines(capsys)
    assert (marks["Сайт"], marks["CRM"]) == ("?", "✗")


def test_it_says_when_to_ask_again(history: History, capsys: pytest.CaptureFixture[str]) -> None:
    program.status()
    assert "за одну-дві хвилини" in capsys.readouterr().out
    history.record({check: State("Гаразд.") for check in read_checks("")}, {}, TODAY)
    program.status()
    assert "хвилини" not in capsys.readouterr().out
