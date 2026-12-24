"""The phones of the lab: what people see and do in the stand-in for Telegram."""

import uuid
from typing import Any

from lab import MAIL_OUTSIDE, client, wait_for

# The groups of the office and of those who repair things, as in compose.yaml.
OFFICE = -1000000000001
TECHNICIANS = -1000000000002

type Message = dict[str, Any]


def messages(chat: int) -> list[Message]:
    answer = client(f"{MAIL_OUTSIDE}/telegram").get("/chats.json")
    answer.raise_for_status()
    [found] = [each["messages"] for each in answer.json() if each["id"] == chat]
    return list(found)


def office_reads(text: str) -> list[str]:
    """The messages in the group of the office with this text."""
    return [message["text"] for message in messages(OFFICE) if text in message["text"]]


def technicians_read(text: str) -> list[str]:
    """The messages in the group of those who repair things, with this text."""
    return [message["text"] for message in messages(TECHNICIANS) if text in message["text"]]


class Phone:
    """The phone of somebody who has not met the bot yet."""

    def __init__(self) -> None:
        self.name = f"Олена {uuid.uuid4().hex[:6]}"
        self.http = client(f"{MAIL_OUTSIDE}/telegram")
        answer = self.http.post("/people", data={"name": self.name})
        self.chat = int(answer.headers["location"].rpartition("/")[2])

    def says(self, text: str) -> None:
        self._do("say", text=text)

    def presses(self, button: str) -> None:
        """Presses the newest button with this text."""
        number, data = next(
            (message["number"], each["data"])
            for message in reversed(messages(self.chat))
            for each in message["buttons"]
            if each["text"] == button
        )
        self._do("press", message=number, data=data)

    def blocks_the_bot(self) -> None:
        self._do("block")

    def got(self, text: str) -> list[Message]:
        """The messages of the bot with this text."""
        return [
            message
            for message in messages(self.chat)
            if message["sender"] == "bot" and text in message["text"]
        ]

    def gets(self, text: str) -> Message:
        return wait_for(lambda: self.got(text), f"the message with '{text}'", seconds=30)[-1]

    def subscribes(self) -> None:
        self.says("/start news")
        self.gets("Раз на місяць")
        self.presses("Так, надсилайте новини")
        self.gets("Готово, ви підписані")

    def _do(self, action: str, **data: str | int) -> None:
        answer = self.http.post(f"/chats/{self.chat}/{action}", data=data)
        assert answer.status_code == 303
