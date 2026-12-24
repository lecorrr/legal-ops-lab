"""The cards on the board: reads what the audit has to know, and writes what it has decided."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from tasks.api import Api
from tasks.board import Board, Plan

# The state of an item, as the card shows it.
OPEN = {"label": "Виправити", "tone": "danger"}
DONE = {"label": "Готово", "tone": "success"}

# How long the audit remembers a closed card. What comes back later is a new problem.
MEMORY = "30d"


@dataclass(frozen=True)
class Item:
    """A line on the list of a card, about one address."""

    text: str
    is_open: bool


@dataclass(frozen=True)
class Attachment:
    number: int
    name: str


@dataclass(frozen=True)
class Card:
    number: int
    label: str
    title: str
    url: str
    column: str
    is_done: bool = False
    due: datetime | None = None
    done_at: datetime | None = None
    # Their names, for people to read.
    assignees: tuple[str, ...] = ()
    attachments: tuple[Attachment, ...] = ()
    # What its list is about: "rule:titles", "brief:17" with the number of the table, or nothing
    # for the cards that people write for each other.
    source: str = ""
    # By address.
    items: Mapping[str, Item] = field(default_factory=dict)


class Cards:
    def __init__(self, api: Api, board: Board, plan: Plan, url: str) -> None:
        """The url is that of the task manager in a browser."""
        self._api, self._board, self._url = api, board, url
        self.address = f"{url}/projects/{board.project}/{board.view}"
        self.queue, self.in_work, self.in_review, self.done = plan.columns
        # The lists, as long as nothing on their cards changes. Each one costs a call.
        self._known: dict[int, tuple[object, str, dict[str, Item]]] = {}

    def load(self) -> list[Card]:
        """All open cards and those that were closed not long ago, the newest first."""
        records = self._api.every(
            f"/projects/{self._board.project}/tasks",
            filter=f"done = false || done_at > now-{MEMORY}",
            expand="buckets",
            sort_by="id",
            order_by="desc",
        )
        return [self._read(record) for record in records]

    def _read(self, record: dict[str, Any]) -> Card:
        column = next(
            bucket["title"]
            for bucket in record["buckets"]
            if bucket["project_view_id"] == self._board.view
        )
        source, items = self._list_of(record, column)
        return Card(
            number=record["id"],
            label=record["identifier"],
            title=record["title"],
            url=self._url_of(record),
            column=column,
            is_done=record["done"],
            due=_time(record["due_date"]),
            done_at=_time(record["done_at"]),
            assignees=tuple(
                person["name"] or person["username"] for person in record["assignees"] or []
            ),
            attachments=tuple(
                Attachment(attachment["id"], attachment["file"]["name"])
                for attachment in record["attachments"] or []
            ),
            source=source,
            items=items,
        )

    def _list_of(self, record: dict[str, Any], column: str) -> tuple[str, dict[str, Item]]:
        number, state = record["id"], (record["updated"], record["done"], column)
        if number not in self._known or self._known[number][0] != state:
            source, items = "", {}
            for entry in self._api.every(f"/tasks/{number}/references"):
                if entry["provider"].startswith(("rule:", "brief:")):
                    source = entry["provider"]
                    is_open = entry["status"]["tone"] != DONE["tone"]
                    items[entry["url"]] = Item(entry["title"], is_open)
            self._known[number] = state, source, items
        return self._known[number][1:]

    def create(
        self, title: str, text: str, due: datetime, assignees: Iterable[int], source: str
    ) -> Card:
        record = self._api.post(
            f"/projects/{self._board.project}/tasks",
            {"title": title, "description": text, "due_date": due.isoformat()},
            format="markdown",
        )
        number, label, url = record["id"], record["identifier"], self._url_of(record)
        card = Card(number, label, title, url, self.queue, source=source)
        # Afterwards, or everybody gets two letters: that there is a card, and that it is theirs.
        self.assign(card, assignees)
        return card

    def _url_of(self, record: dict[str, Any]) -> str:
        return f"{self._url}/tasks/{record['id']}"

    def write_items(self, card: Card, items: Mapping[str, Item]) -> None:
        for url, item in items.items():
            if card.items.get(url) != item:
                status = OPEN if item.is_open else DONE
                entry = {"url": url, "title": item.text, "provider": card.source, "status": status}
                self._api.put(f"/tasks/{card.number}/references", entry)
        self._known.pop(card.number, None)

    def forget_items(self, card: Card) -> None:
        """When another table replaces the one that the list was made of."""
        for entry in list(self._api.every(f"/tasks/{card.number}/references")):
            if entry["provider"] == card.source:
                self._api.delete(f"/tasks/{card.number}/references/{entry['id']}")
        self._known.pop(card.number, None)

    def comment(self, card: Card, text: str) -> None:
        self._api.post(f"/tasks/{card.number}/comments", {"comment": text}, format="markdown")

    def move(self, card: Card, column: str) -> None:
        """Into the last column means done, and out of it means open again."""
        view = f"/projects/{self._board.project}/views/{self._board.view}"
        number = self._board.columns[column]
        self._api.put(f"{view}/buckets/{number}/tasks", {"task_id": card.number})

    def set_due(self, card: Card, due: datetime) -> None:
        self._api.patch(f"/tasks/{card.number}", {"due_date": due.isoformat()})

    def assign(self, card: Card, assignees: Iterable[int]) -> None:
        for number in assignees:
            self._api.post(f"/tasks/{card.number}/assignees", {"user_id": number})

    def fetch(self, card: Card, attachment: Attachment) -> bytes:
        return self._api.file(f"/tasks/{card.number}/attachments/{attachment.number}")


def _time(text: str) -> datetime | None:
    """The task manager writes the year 1 when there is none."""
    return None if text.startswith("0001-") else datetime.fromisoformat(text)
