"""Looks at one thing the way the people who use it do. The answers are for people, in Ukrainian."""

import errno
import imaplib
import os
import smtplib
import socket
import ssl
import time
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlsplit

import dns.exception
import dns.resolver

from watch.plan import Check

TIMEOUT_SECONDS = 10

# A letter normally takes a second or two.
LETTER_SECONDS = 60

# Written from outside, to a mailbox that only this program reads.
SENDER = "watch@status.fictio.test"
RECIPIENT = "watch@fictio.test"


@dataclass(frozen=True)
class Seen:
    """What there was to see: whether all is well, and in a few words why or how."""

    is_well: bool
    words: str


def page(check: Check) -> Seen:
    address = urlsplit(check.url)
    connection = HTTPSConnection(
        address.hostname or "", address.port, timeout=TIMEOUT_SECONDS, context=_tls()
    )
    began = time.monotonic()
    try:
        headers = {"User-Agent": "legal-ops-lab watch", "Accept-Language": "uk"}
        connection.request("GET", address.path or "/", headers=headers)
        response = connection.getresponse()
        body = response.read().decode("utf-8", "replace")
    except (OSError, HTTPException) as error:
        return Seen(False, _in_words(error))
    finally:
        connection.close()
    if response.status != 200:
        return Seen(False, f"Відповідає помилкою {response.status}.")
    if check.has not in body:
        return Seen(False, f"Відкривається, але на сторінці немає «{check.has}».")
    return Seen(True, f"Відкривається за {round((time.monotonic() - began) * 1000)} мс.")


def name(check: Check) -> Seen:
    """Asks the server that knows, and not one that still remembers an hour later."""
    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers = [os.environ["DNS_SERVER"]]
    try:
        answers = resolver.resolve(check.query, check.record, lifetime=TIMEOUT_SECONDS)
    except dns.exception.DNSException as error:
        return Seen(False, f"DNS не знає {check.record} для {check.query}: {error}.")
    found = " ".join(answer.to_text() for answer in answers)
    if check.answer not in found:
        return Seen(False, f"{check.record} для {check.query} тепер {found}, а має {check.answer}.")
    return Seen(True, f"{check.query} веде куди слід.")


def certificate(check: Check) -> Seen:
    """Only what is shown. Other checks tell about a server that does not answer."""
    parts = []
    for server in check.servers:
        host, _, port = server.partition(":")
        try:
            address = (host, int(port or 443))
            with (
                socket.create_connection(address, TIMEOUT_SECONDS) as plain,
                _tls().wrap_socket(plain, server_hostname=host) as secure,
            ):
                shown = secure.getpeercert() or {}
        except ssl.SSLError as error:
            return Seen(False, f"{host}: {_in_words(error)}")
        except OSError:
            continue
        left = _part_left(shown, time.time())
        if left < check.at_least_left:
            until = datetime.fromtimestamp(_seconds(shown, "notAfter"), UTC)
            return Seen(False, f"{host}: діє до {until:%d.%m %H:%M} UTC, а мав уже поновитися.")
        parts.append(left)
    if not parts:
        return Seen(True, "Жоден сервер зараз не показує сертифіката.")
    return Seen(True, f"Найстарішому лишилося {min(parts):.0%} строку.")


def _part_left(shown: Mapping[str, object], now: float) -> float:
    begins, ends = _seconds(shown, "notBefore"), _seconds(shown, "notAfter")
    return (ends - now) / (ends - begins)


def _seconds(shown: Mapping[str, object], end: str) -> float:
    return ssl.cert_time_to_seconds(str(shown[end]))


def letter(_: Check, password: str) -> Seen:
    """Sends one from outside, waits for it in the mailbox, and throws it away."""
    subject = f"Пробний лист {uuid.uuid4().hex}"
    began = time.monotonic()
    try:
        _send(subject)
    except (OSError, smtplib.SMTPException) as error:
        return Seen(False, f"Поштовий сервер не приймає листів. {_in_words(error)}")
    try:
        with imaplib.IMAP4_SSL(
            "imap.fictio.test", ssl_context=_tls(), timeout=TIMEOUT_SECONDS
        ) as mailbox:
            mailbox.login(RECIPIENT, password)
            while time.monotonic() - began < LETTER_SECONDS:
                if _take(mailbox, subject):
                    return Seen(
                        True,
                        f"Лист доходить за {time.monotonic() - began:.1f} с.".replace(".", ",", 1),
                    )
                time.sleep(1)
    except (OSError, imaplib.IMAP4.error) as error:
        return Seen(False, f"Листи приймають, але скриньки не відкриваються. {_in_words(error)}")
    return Seen(False, f"Лист прийнято, але за {LETTER_SECONDS} с він не дійшов до скриньки.")


def _send(subject: str) -> None:
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = SENDER, RECIPIENT, subject
    message["Date"], message["Message-ID"] = formatdate(), make_msgid(domain="status.fictio.test")
    message.set_content("Цей лист перевіряє, чи доходить пошта.")
    with smtplib.SMTP(
        "smtp.fictio.test", 25, local_hostname="status.fictio.test", timeout=TIMEOUT_SECONDS
    ) as smtp:
        smtp.starttls(context=_tls())
        smtp.send_message(message)


def _take(mailbox: imaplib.IMAP4_SSL, subject: str) -> bool:
    """Whether the letter is there. Older ones, whose time was over, go with it."""
    mailbox.select()
    _, [numbers] = mailbox.search(None, "ALL")
    is_there = False
    for number in numbers.split():
        _, parts = mailbox.fetch(number, "(BODY.PEEK[HEADER.FIELDS (SUBJECT)])")
        header = parts[0][1] if isinstance(parts[0], tuple) else b""
        found = message_from_bytes(header, policy=policy.default)["Subject"]
        is_there = is_there or str(found) == subject
        mailbox.store(number, "+FLAGS", r"(\Deleted)")
    mailbox.expunge()
    return is_there


def _tls() -> ssl.SSLContext:
    """Trusts whom everybody trusts, and the authority of the lab."""
    context = ssl.create_default_context()
    context.load_verify_locations("/run/secrets/ca.crt")
    return context


def _in_words(error: Exception) -> str:
    match error:
        case ssl.SSLCertVerificationError():
            return f"Сертифікат недійсний: {error.verify_message}."
        case ssl.SSLError():
            return f"Захищене з'єднання не встановлюється: {error.reason}."
        case ConnectionRefusedError() | OSError(errno=errno.EHOSTUNREACH):
            return "Ніхто не відповідає: сервер зупинено."
        case TimeoutError():
            return f"Немає відповіді за {TIMEOUT_SECONDS} с."
        case socket.gaierror():
            return "Адреси не знайдено в DNS."
    return f"{type(error).__name__}: {error}."


KINDS: Mapping[str, Callable[[Check], Seen]] = {
    "page": page,
    "name": name,
    "certificate": certificate,
}
