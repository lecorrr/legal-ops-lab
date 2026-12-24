"""Times as people in the office say them."""

from datetime import UTC, datetime, timedelta

import pytest

from watch.words import clock, day, duration, size

NOW = datetime(2026, 12, 24, 22, 30, tzinfo=UTC)


def test_the_clock_is_the_one_on_the_wall_of_the_office() -> None:
    assert day(NOW).isoformat() == "2026-12-25"
    assert clock(NOW, NOW) == "00:30"
    assert clock(NOW - timedelta(hours=1), NOW) == "24.12, 23:30"


@pytest.mark.parametrize(
    ("time", "words"),
    [
        (timedelta(seconds=5), "1 хв"),
        (timedelta(minutes=59), "59 хв"),
        (timedelta(minutes=60), "1 год"),
        (timedelta(minutes=135), "2 год 15 хв"),
        (timedelta(hours=49), "2 дн."),
    ],
)
def test_a_duration(time: timedelta, words: str) -> None:
    assert duration(time) == words


@pytest.mark.parametrize(
    ("number", "words"),
    [
        (0, "0 Б"),
        (999, "999 Б"),
        (1500, "1,5 КБ"),
        (12_345_678, "12 МБ"),
        (2_400_000_000, "2,4 ГБ"),
        (5e15, "5000 ТБ"),
    ],
)
def test_a_size(number: float, words: str) -> None:
    assert size(number) == words
