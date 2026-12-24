"""The board as its people use it, each with an account of their own."""

import re
import time
from collections.abc import Mapping
from dataclasses import dataclass
from email.message import EmailMessage
from typing import Any

import httpx

from lab import BOARD, client, wait_for
from post import body, letters_to

QUEUE, IN_WORK, IN_REVIEW, DONE = "Черга", "У роботі", "На перевірці", "Зроблено"

# In the letter with which somebody chooses a password.
INVITATION = "Скиньте свій пароль у Vikunja"


@dataclass(frozen=True)
class Card:
    number: int
    label: str
    title: str
    column: str
    is_done: bool
    due: str
    assignees: tuple[str, ...]
    text: str


class Person:
    def __init__(self, login: str, password: str) -> None:
        self.http = client(f"{BOARD}/api/v2")
        self._account = {"username": login, "password": password}
        self._signed_in = 0.0

    def ask(self, method: str, path: str, **options: Any) -> httpx.Response:
        """Signs in again when the last time was a while ago, as an open page does, and in every
        test."""
        if self.http.is_closed or time.monotonic() - self._signed_in > 40:
            self.http = client(f"{BOARD}/api/v2")
            answer = self.http.post("/login", json=self._account)
            answer.raise_for_status()
            self.http.headers["Authorization"] = f"Bearer {answer.json()['token']}"
            self._signed_in = time.monotonic()
        return self.http.request(method, path, **options)

    def get(self, path: str, **query: str | int) -> Any:
        answer = self.ask("GET", path, params=query)
        answer.raise_for_status()
        return answer.json()

    def board(self) -> tuple[int, int, dict[str, int]]:
        """The numbers of the project, of its board and of the columns."""
        [project] = [each for each in self.get("/projects")["items"] if each["title"] == "Сайт"]
        [view] = [each for each in project["views"] if each["view_kind"] == "kanban"]
        columns = self.get(f"/projects/{project['id']}/views/{view['id']}/buckets")["items"]
        return project["id"], view["id"], {each["title"]: each["id"] for each in columns}

    def cards(self) -> list[Card]:
        project, view, _ = self.board()
        answer = self.get(f"/projects/{project}/tasks", expand="buckets", per_page=50)
        return [
            Card(
                number=task["id"],
                label=task["identifier"],
                title=task["title"],
                column=next(
                    each["title"] for each in task["buckets"] if each["project_view_id"] == view
                ),
                is_done=task["done"],
                due=task["due_date"],
                assignees=tuple(each["username"] for each in task["assignees"] or []),
                text=task["description"],
            )
            for task in answer["items"] or []
        ]

    def card(self, title: str) -> Card:
        """The newest one with these words in the title."""
        return next(card for card in reversed(self.cards()) if title in card.title)

    def write(self, title: str) -> Card:
        project, _, _ = self.board()
        self.ask("POST", f"/projects/{project}/tasks", json={"title": title}).raise_for_status()
        return self.card(title)

    def moves(self, card: Card, column: str) -> None:
        project, view, columns = self.board()
        path = f"/projects/{project}/views/{view}/buckets/{columns[column]}/tasks"
        self.ask("PUT", path, json={"task_id": card.number}).raise_for_status()

    def attaches(self, card: Card, name: str, data: bytes) -> None:
        files = {"files": (name, data)}
        answer = self.ask("POST", f"/tasks/{card.number}/attachments", files=files)
        answer.raise_for_status()

    def pages(self, card: Card) -> Mapping[str, str]:
        """What the card says about each page, and the state of it."""
        items = self.get(f"/tasks/{card.number}/references")["items"] or []
        return {item["title"]: item["status"]["label"] for item in items}

    def comments(self, card: Card) -> list[str]:
        items = self.get(f"/tasks/{card.number}/comments")["items"] or []
        return [re.sub(r"<[^>]+>|\s+", " ", item["comment"]).strip() for item in items]

    def waits_for(self, card: Card, column: str) -> Card:
        """Until the audit has moved the card there."""

        def found() -> Card | None:
            now = next(each for each in self.cards() if each.number == card.number)
            return now if now.column == column else None

        return wait_for(found, f"{card.label} in {column}", seconds=60)


def opens_with(login: str, password: str) -> bool:
    account = {"username": login, "password": password}
    return client(f"{BOARD}/api/v2").post("/login", json=account).status_code == 200


def choose_password(link: str, password: str) -> int:
    token = link.partition("userPasswordReset=")[2]
    answer = client(f"{BOARD}/api/v2").post(
        "/user/password/reset", json={"token": token, "new_password": password}
    )
    return answer.status_code


def invitation(address: str, other_than: str = "") -> str:
    """The newest link for somebody who has a mailbox outside the firm."""

    def link() -> str | None:
        letters = letters_to(address, INVITATION)
        found = link_of(letters[0]) if letters else ""
        return found if found != other_than else None

    return wait_for(link, f"the invitation for {address}")


def link_of(message: EmailMessage) -> str:
    found = re.search(r"https://[^\s)>\"]+userPasswordReset=[^\s)>\"]+", body(message))
    assert found
    return found.group()
