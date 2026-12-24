"""Stands in for Telegram: the part of its Bot API that the firm uses, and a page on which one
person plays everybody who has a phone.

It answers and refuses as https://core.telegram.org/bots/api says, so whatever works here works with
a real bot.
"""

import html
import json
import os
import re
import time
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from string import Template
from threading import Condition
from typing import Any
from urllib.parse import parse_qs, urlsplit

PORT = 8081
MEMORY = Path("/var/lib/telegram/chats.json")
BOT = {"id": 1, "is_bot": True, "first_name": "Fictio", "username": "fictio_bot"}
MESSAGES_A_SECOND = 30

# The tags that Telegram knows. Any other "<" in a text has to be written as "&lt;".
TAGS = re.compile(r'</?(b|strong|i|em|u|s|code|pre)>|<a href="[^"]*">|</a>')

type Json = dict[str, Any]


class Refusal(Exception):
    def __init__(self, code: int, reason: str, **parameters: int) -> None:
        super().__init__(reason)
        self.code = code
        self.answer: Json = {"ok": False, "error_code": code, "description": reason}
        if parameters:
            self.answer["parameters"] = parameters


@dataclass
class Button:
    text: str
    data: str


@dataclass
class Message:
    number: int
    sender: str
    text: str
    buttons: list[Button] = field(default_factory=list)


@dataclass
class Chat:
    id: int
    name: str
    is_group: bool = False
    has_written: bool = False
    has_blocked: bool = False
    messages: list[Message] = field(default_factory=list)

    def for_the_bot(self) -> Json:
        if self.is_group:
            return {"id": self.id, "title": self.name, "type": "supergroup"}
        return {"id": self.id, "first_name": self.name, "type": "private"}

    def person(self) -> Json:
        return {"id": self.id, "is_bot": False, "first_name": self.name, "language_code": "uk"}


def chat_from(saved: Json) -> Chat:
    messages = [
        Message(**{**message, "buttons": [Button(**button) for button in message["buttons"]]})
        for message in saved["messages"]
    ]
    return Chat(**{**saved, "messages": messages})


class Telegram:
    def __init__(self, memory: Path, groups: Mapping[int, str]) -> None:
        self.chats: dict[int, Chat] = {}
        self.updates: list[Json] = []
        self.changed = Condition()
        self._memory = memory
        self._last_number = 1000
        self._sent: deque[float] = deque(maxlen=MESSAGES_A_SECOND)
        if memory.exists():
            saved = json.loads(memory.read_text())
            self.chats = {chat["id"]: chat_from(chat) for chat in saved["chats"]}
            self.updates, self._last_number = saved["updates"], saved["last_number"]
        else:
            self.add_person("Анна")
            self.add_person("Богдан")
        for number, name in groups.items():
            if number not in self.chats:
                self.chats[number] = Chat(number, name, is_group=True)

    def _number(self) -> int:
        self._last_number += 1
        return self._last_number

    def _save(self) -> None:
        """Without it a restart of the lab would look like everybody blocking the bot at once."""
        chats = [asdict(chat) for chat in self.chats.values()]
        state = {"chats": chats, "updates": self.updates, "last_number": self._last_number}
        new = self._memory.with_suffix(".new")
        new.write_text(json.dumps(state))
        new.replace(self._memory)

    # What a bot may ask.

    def answer(self, method: str, data: Json) -> Any:
        methods: dict[str, Callable[[Json], Any]] = {
            "getMe": lambda _: BOT,
            "getUpdates": self._get_updates,
            "getChat": lambda data: self._known(data).for_the_bot(),
            "sendMessage": self._send_message,
            "answerCallbackQuery": lambda _: True,
        }
        if method not in methods:
            raise Refusal(404, "Not Found")
        return methods[method](data)

    def _known(self, data: Json) -> Chat:
        chat = self.chats.get(int(data.get("chat_id", 0)))
        if chat is None:
            raise Refusal(400, "Bad Request: chat not found")
        return chat

    def _get_updates(self, data: Json) -> list[Json]:
        offset = int(data.get("offset", 0))
        with self.changed:
            waiting = [update for update in self.updates if update["update_id"] >= offset]
            if waiting != self.updates:
                self.updates = waiting
                self._save()
            self.changed.wait_for(
                lambda: self.updates, timeout=min(int(data.get("timeout", 0)), 50)
            )
            return self.updates[:100]

    def _send_message(self, data: Json) -> Json:
        text = str(data.get("text", ""))
        if data.get("parse_mode") == "HTML":
            if "<" in TAGS.sub("", text):
                raise Refusal(400, "Bad Request: can't parse entities: Unsupported start tag")
            text = html.unescape(TAGS.sub("", text))
        if not text.strip():
            raise Refusal(400, "Bad Request: message text is empty")
        if len(text) > 4096:
            raise Refusal(400, "Bad Request: message is too long")

        with self.changed:
            chat = self._known(data)
            if chat.has_blocked:
                raise Refusal(403, "Forbidden: bot was blocked by the user")
            if not chat.is_group and not chat.has_written:
                raise Refusal(403, "Forbidden: bot can't initiate conversation with a user")
            now = time.monotonic()
            if len(self._sent) == MESSAGES_A_SECOND and now - self._sent[0] < 1:
                raise Refusal(429, "Too Many Requests: retry after 1", retry_after=1)
            self._sent.append(now)

            rows = (data.get("reply_markup") or {}).get("inline_keyboard", [])
            buttons = [Button(b["text"], b["callback_data"]) for row in rows for b in row]
            message = Message(self._number(), "bot", text, buttons)
            chat.messages.append(message)
            self._save()
            return self._for_the_bot(chat, message)

    # What people do with their phones.

    def add_person(self, name: str) -> Chat:
        with self.changed:
            chat = Chat(self._number(), name)
            self.chats[chat.id] = chat
            self._save()
            return chat

    def say(self, chat: Chat, text: str) -> None:
        with self.changed:
            chat.has_written, chat.has_blocked = True, False
            message = Message(self._number(), chat.name, text)
            chat.messages.append(message)
            self._tell({"message": self._for_the_bot(chat, message)})

    def press(self, chat: Chat, number: int, data: str) -> None:
        with self.changed:
            message = next(m for m in chat.messages if m.number == number)
            query = {
                "id": str(self._number()),
                "from": chat.person(),
                "message": self._for_the_bot(chat, message),
                "data": data,
            }
            self._tell({"callback_query": query})

    def block(self, chat: Chat) -> None:
        with self.changed:
            chat.has_blocked = True
            change = {
                "chat": chat.for_the_bot(),
                "from": chat.person(),
                "date": int(time.time()),
                "old_chat_member": {"user": BOT, "status": "member"},
                "new_chat_member": {"user": BOT, "status": "kicked", "until_date": 0},
            }
            self._tell({"my_chat_member": change})

    def _tell(self, update: Json) -> None:
        self.updates.append({"update_id": self._number(), **update})
        self._save()
        self.changed.notify_all()

    @staticmethod
    def _for_the_bot(chat: Chat, message: Message) -> Json:
        return {
            "message_id": message.number,
            "from": BOT if message.sender == "bot" else chat.person(),
            "chat": chat.for_the_bot(),
            "date": int(time.time()),
            "text": message.text,
        }


class Handler(BaseHTTPRequestHandler):
    telegram: Telegram
    token: str
    home: str
    page = Template((Path(__file__).parent / "page.html").read_text(encoding="utf-8"))

    def do_GET(self) -> None:
        self._route({})

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.headers.get_content_type() == "application/json":
            self._route(json.loads(body or b"{}"))
        else:
            self._route({name: values[0] for name, values in parse_qs(body.decode()).items()})

    def _route(self, data: Json) -> None:
        # The web server puts these pages into a folder of another site and says which one.
        self.home = self.headers.get("X-Forwarded-Prefix", "")
        url = urlsplit(self.path)
        data = {name: values[0] for name, values in parse_qs(url.query).items()} | data
        match [self.command, *url.path.strip("/").split("/")]:
            case [_, bot, method] if bot.startswith("bot"):
                self._answer_the_bot(bot.removeprefix("bot"), method, data)
            case ["GET", ""]:
                self._show("Телефони", self._phones(data.get("start", "")))
            case ["GET", "chats.json"]:
                self._send(200, "application/json", json.dumps(self._everything()))
            case ["POST", "people"]:
                self._go(self.telegram.add_person(data["name"]), data.get("start", ""))
            case ["GET", "chats", id_] if chat := self.telegram.chats.get(int(id_)):
                self._show(chat.name, self._conversation(chat))
            case ["POST", "chats", id_, action] if chat := self.telegram.chats.get(int(id_)):
                self._use(chat, action, data)
            case _:
                self._send(404, "text/plain", "Not Found")

    def _answer_the_bot(self, token: str, method: str, data: Json) -> None:
        try:
            if token != self.token:
                raise Refusal(401, "Unauthorized")
            code, answer = 200, {"ok": True, "result": self.telegram.answer(method, data)}
        except Refusal as refusal:
            code, answer = refusal.code, refusal.answer
        self._send(code, "application/json", json.dumps(answer))

    def _use(self, chat: Chat, action: str, data: Json) -> None:
        match action:
            case "say":
                self.telegram.say(chat, data["text"])
            case "press":
                self.telegram.press(chat, int(data["message"]), data["data"])
            case "block":
                self.telegram.block(chat)
        self._go(chat, data.get("start", ""))

    def _go(self, chat: Chat, start: str) -> None:
        """Shows the chat, after what a link like https://t.me/fictio_bot?start=news does there."""
        if start:
            self.telegram.say(chat, f"/start {start}")
        self.send_response(303)
        self.send_header("Location", f"{self.home}/chats/{chat.id}")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _everything(self) -> list[Json]:
        with self.telegram.changed:
            return [asdict(chat) for chat in self.telegram.chats.values()]

    def _phones(self, start: str) -> str:
        phones = "".join(
            self._form(f"chats/{chat.id}/open", _button(chat.name, "start", start))
            for chat in self.telegram.chats.values()
            if not (start and chat.is_group)
        )
        new = self._form(
            "people",
            f'<input type="hidden" name="start" value="{html.escape(start)}">'
            '<input name="name" required maxlength="60" placeholder="Ще одна людина">',
            _button("Додати"),
            kind="say",
        )
        question = "Хто відкриває бота?" if start else "Чий телефон узяти в руки?"
        return f'<h1>{question}</h1><div class="phones">{phones}</div>{new}'

    def _conversation(self, chat: Chat) -> str:
        messages = "".join(self._message(chat, message) for message in chat.messages)
        field_ = '<input name="text" required maxlength="4096" autofocus aria-label="Повідомлення">'
        controls = [
            self._form(f"chats/{chat.id}/say", field_, _button("Надіслати"), kind="say"),
            self._form(f"chats/{chat.id}/block", _button("Заблокувати бота"), kind="quiet"),
        ]
        return (
            f'<p><a href="{self.home}/">Усі телефони</a></p><h1>{html.escape(chat.name)}</h1>'
            f'<ol class="chat" data-count="{len(chat.messages)}">{messages}</ol>'
            f"{'' if chat.is_group else ''.join(controls)}"
        )

    def _message(self, chat: Chat, message: Message) -> str:
        number = f'<input type="hidden" name="message" value="{message.number}">'
        buttons = "".join(
            self._form(f"chats/{chat.id}/press", number, _button(button.text, "data", button.data))
            for button in message.buttons
        )
        text = re.sub(r"(https?://\S+)", r'<a href="\1">\1</a>', html.escape(message.text))
        side = "bot" if message.sender == "bot" else "person"
        return f'<li class="{side}"><p>{text}</p>{buttons}</li>'

    def _form(self, action: str, *content: str, kind: str = "") -> str:
        return (
            f'<form method="post" action="{self.home}/{action}" class="{kind}">'
            f"{''.join(content)}</form>"
        )

    def _show(self, title: str, content: str) -> None:
        page = self.page.substitute(title=html.escape(title), content=content)
        self._send(200, "text/html; charset=utf-8", page)

    def _send(self, code: int, kind: str, text: str) -> None:
        body = text.encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: Any) -> None:
        """Silent, because the address of every call from a bot has its token in it."""


def _button(text: str, name: str = "", value: str = "") -> str:
    data = f' name="{name}" value="{html.escape(value)}"' if name else ""
    return f"<button{data}>{html.escape(text)}</button>"


def main() -> None:
    Handler.token = Path("/run/secrets/telegram_token").read_text(encoding="utf-8").strip()
    groups = {
        int(os.environ["TELEGRAM_OFFICE_CHAT"]): "Fictio: звернення",
        int(os.environ["TELEGRAM_ALERT_CHAT"]): "Fictio: техніка",
    }
    Handler.telegram = Telegram(MEMORY, groups)
    print(f"standing in for Telegram on port {PORT}", flush=True)
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
