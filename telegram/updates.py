"""Asks Telegram what people have written to the bot, and hands it to the automation.

n8n has a trigger of its own for this, but there Telegram calls, and that takes an address on the
internet. Asking takes none. What was not handed over is asked for again, so nothing is lost while
the automation restarts; Telegram keeps it for a day.
"""

import json
import os
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

WAIT_SECONDS = 50
PAUSE_SECONDS = 5

# Telegram has more kinds, such as a message that somebody has changed.
KINDS = ("message", "callback_query", "my_chat_member")

# For the health check of the container.
LAST_ROUND = Path("/tmp/last-round")


def secret(name: str) -> str:
    return Path("/run/secrets", name).read_text(encoding="utf-8").strip()


def post(url: str, data: dict[str, Any], **headers: str) -> bytes:
    names = {name.replace("_", "-"): value for name, value in headers.items()}
    request = Request(url, json.dumps(data).encode(), {"Content-Type": "application/json", **names})
    with urlopen(request, timeout=WAIT_SECONDS + 10) as response:
        body: bytes = response.read()
        return body


def for_the_automation(update: dict[str, Any]) -> dict[str, Any]:
    """Who it is, and the command, the button or the block. What people write stays behind, photos
    and all: a chat with a bot is no place for the story of a client, and what does not get any
    further is kept nowhere. Empty for a kind of update that the automation does not know."""
    match update:
        case {"message": message}:
            return {"message": {"chat": who(message), "text": command(message.get("text") or "")}}
        case {"callback_query": query}:
            chat = who(query.get("message", {}))
            pressed = {"id": query["id"], "data": query.get("data", "")}
            return {"callback_query": {**pressed, "message": {"chat": chat}}}
        case {"my_chat_member": change}:
            status = {"status": change["new_chat_member"]["status"]}
            return {"my_chat_member": {"chat": who(change), "new_chat_member": status}}
    return {}


def who(event: dict[str, Any]) -> dict[str, Any]:
    chat = event.get("chat", {})
    return {name: chat[name] for name in ("id", "type", "first_name") if name in chat}


def command(text: str) -> str:
    """The command at the beginning, without the name of the bot: "/start@fictio_bot news"."""
    first_word = text.partition(" ")[0]
    return first_word.partition("@")[0] if first_word.startswith("/") else ""


def main() -> None:
    telegram = f"{os.environ['TELEGRAM_API']}/bot{secret('telegram_token')}"
    automation, key = os.environ["AUTOMATION_URL"], secret("telegram_updates_key")
    # The first answer comes at once, so that nobody waits a minute to see whether this works.
    offset, patience = 0, 0
    print(f"asking {os.environ['TELEGRAM_API']}", flush=True)

    while True:
        try:
            question = {"offset": offset, "timeout": patience, "allowed_updates": KINDS}
            for update in json.loads(post(f"{telegram}/getUpdates", question))["result"]:
                if known := for_the_automation(update):
                    post(automation, known, X_Telegram_Bot_Api_Secret_Token=key)
                offset = update["update_id"] + 1
            LAST_ROUND.touch()
            patience = WAIT_SECONDS
        except HTTPError as error:
            # Its address has the token in it, so only the answer goes into the log.
            server = "Telegram" if "/bot" in error.url else "the automation"
            print(f"{server} answered {error.code} {error.reason}", flush=True)
            time.sleep(PAUSE_SECONDS)
        except OSError as error:
            print(f"no connection: {error}", flush=True)
            time.sleep(PAUSE_SECONDS)


if __name__ == "__main__":
    main()
