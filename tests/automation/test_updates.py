"""What people write to the bot gets no further than the program that asks Telegram."""

from typing import Any

import pytest

from telegram.updates import for_the_automation

KNOWN = {"id": 1001, "type": "private", "first_name": "Анна"}
CHAT = {**KNOWN, "last_name": "Кравчук", "username": "anna_k"}
STORY = "Мене звільнили"


@pytest.mark.parametrize(
    ("message", "command"),
    [
        ({"text": "/start news"}, "/start"),
        ({"text": "/stop@fictio_news_bot"}, "/stop"),
        ({"text": f"/start {STORY}"}, "/start"),
        ({"text": f"{STORY} /start"}, ""),
        ({"text": ""}, ""),
        ({"photo": [{"file_id": "x"}], "caption": STORY}, ""),
    ],
)
def test_of_a_message_only_the_command_goes_on(message: dict[str, Any], command: str) -> None:
    update = {"update_id": 7, "message": {"message_id": 3, "chat": CHAT, "from": CHAT, **message}}
    assert for_the_automation(update) == {"message": {"chat": KNOWN, "text": command}}


def test_a_button_goes_on() -> None:
    query = {"id": "5", "from": CHAT, "message": {"chat": CHAT, "text": "…"}, "data": "news:yes"}
    assert for_the_automation({"update_id": 8, "callback_query": query}) == {
        "callback_query": {"id": "5", "data": "news:yes", "message": {"chat": KNOWN}}
    }


def test_a_block_goes_on() -> None:
    change = {"chat": CHAT, "from": CHAT, "new_chat_member": {"status": "kicked", "until_date": 0}}
    assert for_the_automation({"update_id": 9, "my_chat_member": change}) == {
        "my_chat_member": {"chat": KNOWN, "new_chat_member": {"status": "kicked"}}
    }


def test_nothing_else_goes_on() -> None:
    changed = {"message_id": 3, "chat": CHAT, "text": STORY}
    assert for_the_automation({"update_id": 10, "edited_message": changed}) == {}
