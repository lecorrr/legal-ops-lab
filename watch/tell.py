"""Tells the administrator: what does not work, what it means, and where to begin."""

import json
import smtplib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from urllib.request import Request, urlopen

from watch.history import History, Letter
from watch.look import SENDER
from watch.plan import Check
from watch.states import News, State
from watch.words import clock, duration

TIMEOUT_SECONDS = 15

# What could not be told for so long is no news any more.
TOO_OLD = timedelta(days=1)


def letters(
    news: News,
    checks: Mapping[str, Check],
    states: Mapping[str, State],
    now: datetime,
    runbook: str,
) -> list[tuple[str, str]]:
    """The subject and the text of each."""
    written = []
    for outage in news.began:
        check = checks[outage.cause]
        subject = f"Не працює: {check.name}"
        also = ", ".join(checks[id_].name for id_ in outage.also)
        lines = [f"🔴 {subject}"]
        if also:
            lines.append(f"Через це також: {also}.")
        lines += [
            "",
            f"{states[outage.cause].words} Так з {clock(outage.since, now)}.",
            check.means,
            "",
            "З чого почати:",
            check.first,
            f"{runbook}#{check.runbook}",
        ]
        written.append((subject, "\n".join(lines)))
    for outage in news.goes_on:
        subject = f"Досі не працює: {checks[outage.cause].name}"
        words = states[outage.cause].words
        lines = [f"🔴 {subject}", "", f"Уже {duration(now - outage.since)}. {words}"]
        written.append((subject, "\n".join(lines)))
    if news.ended:
        subject = f"Знову працює: {', '.join(checks[outage.cause].name for outage in news.ended)}"
        since = min(outage.since for outage in news.ended)
        how_long = f"{duration(now - since)}, з {clock(since, now)} до {clock(now, now)}"
        written.append((subject, f"🟢 {subject}\n\nНе працювало {how_long}."))
    return written


@dataclass(frozen=True)
class Telegram:
    api: str
    token: str
    chat: str

    def __call__(self, letter: Letter) -> None:
        data = {"chat_id": self.chat, "text": letter.text}
        data["link_preview_options"] = json.dumps({"is_disabled": True})
        request = Request(
            f"{self.api}/bot{self.token}/sendMessage",
            json.dumps(data).encode(),
            {"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            response.read()


@dataclass(frozen=True)
class Mail:
    """Over a server that is not the firm's, because that one may be what is down."""

    server: str
    recipient: str

    def __call__(self, letter: Letter) -> None:
        message = EmailMessage()
        message["From"] = Address("Fictio, техніка", addr_spec=SENDER)
        message["To"], message["Subject"] = self.recipient, letter.subject
        message["Date"], message["Message-ID"] = formatdate(), make_msgid(domain="fictio.test")
        message.set_content(letter.text)
        host, _, port = self.server.partition(":")
        with smtplib.SMTP(host, int(port or 25), timeout=TIMEOUT_SECONDS) as smtp:
            smtp.ehlo()
            # As servers do it among themselves: encrypted when the other one can.
            if smtp.has_extn("starttls"):
                smtp.starttls()
            smtp.send_message(message)


type Channel = Callable[[Letter], None]


def deliver(history: History, channels: Mapping[str, Channel], now: datetime) -> None:
    """What does not get out stays for the next round. One way that is closed does not keep the
    other one waiting."""
    closed = set()
    for letter in history.outbox():
        if letter.channel not in channels or now - letter.at > TOO_OLD:
            history.drop(letter)
        elif letter.channel not in closed:
            try:
                channels[letter.channel](letter)
                history.drop(letter)
            except (OSError, smtplib.SMTPException) as error:
                closed.add(letter.channel)
                print(f"{letter.channel}: {error}", flush=True)
