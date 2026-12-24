"""When the office reads about the week, and what."""

from datetime import datetime, timedelta

import pytest

from tasks.audit.cards import Card
from tasks.audit.week import next_monday, summary
from tasks.audit.work import FIRM_TIME

NOW = datetime(2026, 12, 28, 9, tzinfo=FIRM_TIME)


@pytest.mark.parametrize(
    ("now", "monday"),
    [
        ("2026-12-24T15:00", "2026-12-28T09:00:00+02:00"),
        ("2026-12-28T08:59", "2026-12-28T09:00:00+02:00"),
        ("2026-12-28T09:00", "2027-01-04T09:00:00+02:00"),
        # The clocks change in between, and nine o'clock stays nine o'clock.
        ("2027-03-27T12:00", "2027-03-29T09:00:00+03:00"),
    ],
)
def test_the_summary_comes_on_monday_morning(now: str, monday: str) -> None:
    moment = datetime.fromisoformat(now).replace(tzinfo=FIRM_TIME)
    assert next_monday(moment).isoformat() == monday


def card(number: int, **values: object) -> Card:
    return Card(number, f"WEB-{number}", "Биті посилання", "", "Черга", **values)  # type: ignore[arg-type]


def test_the_summary_counts_the_cards_and_names_the_late_ones() -> None:
    day = timedelta(days=1)
    cards = [
        card(1, is_done=True, done_at=NOW - 2 * day),
        card(2, is_done=True, done_at=NOW - 8 * day),
        card(3, due=NOW - day, assignees=("Олена Синиця", "Максим Байда")),
        card(4, due=NOW - 3 * day),
        card(5, due=NOW + day, assignees=("Олена Синиця",)),
        card(6, assignees=("Марта Гнатюк",)),
    ]
    assert summary(cards, NOW, "https://tasks/1") == {
        "done": 1,
        "open": 4,
        "unassigned": 1,
        "overdue": [
            {"label": "WEB-4", "title": "Биті посилання", "due": "25.12", "people": ""},
            {
                "label": "WEB-3",
                "title": "Биті посилання",
                "due": "27.12",
                "people": "Олена Синиця, Максим Байда",
            },
        ],
        "board": "https://tasks/1",
    }
