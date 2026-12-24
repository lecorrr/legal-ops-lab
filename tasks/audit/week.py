"""What the office reads about the board on Monday."""

import json
from collections.abc import Sequence
from datetime import datetime, time, timedelta
from typing import Any
from urllib.request import Request, urlopen

from tasks.audit.cards import Card

SENT_AT = time(9)
MONDAY = 0
WEEK = timedelta(days=7)


def next_monday(now: datetime) -> datetime:
    """The next time to send it, always in the future."""
    day = now.date() + timedelta(days=(MONDAY - now.weekday()) % 7)
    moment = datetime.combine(day, SENT_AT, now.tzinfo)
    return moment if moment > now else moment + WEEK


def summary(cards: Sequence[Card], now: datetime, board: str) -> dict[str, Any]:
    still_open = [card for card in cards if not card.is_done]
    overdue = sorted(
        (card for card in still_open if card.due and card.due < now),
        key=lambda card: card.due or now,
    )
    return {
        "done": sum(1 for card in cards if card.done_at and card.done_at > now - WEEK),
        "open": len(still_open),
        "unassigned": sum(1 for card in still_open if not card.assignees),
        "overdue": [
            {
                "label": card.label,
                "title": card.title,
                "due": f"{card.due:%d.%m}",
                "people": ", ".join(card.assignees),
            }
            for card in overdue
        ],
        "board": board,
    }


def send(week: dict[str, Any], url: str, key: str) -> None:
    headers = {"Content-Type": "application/json", "X-Audit-Key": key}
    with urlopen(Request(url, json.dumps(week).encode(), headers), timeout=30) as response:
        response.read()
