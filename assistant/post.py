"""The mailbox of the assistant. What it has answered is marked as read, so nothing is answered
twice, and nothing is lost when it stops in between."""

import imaplib
import os
import smtplib
import ssl
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import date, timedelta
from email import message_from_bytes, policy
from email.message import EmailMessage
from pathlib import Path

ADDRESS = "help@fictio.test"
TIMEOUT_SECONDS = 30

# Long enough to learn from what was asked, and no longer.
KEEP = timedelta(days=90)


class Mailbox:
    def __init__(self, imap: imaplib.IMAP4_SSL) -> None:
        self._imap = imap

    def unread(self) -> list[tuple[str, EmailMessage]]:
        """New ones, each with its number."""
        found = []
        for number in self._search("UNSEEN"):
            _, parts = self._imap.fetch(number, "(BODY.PEEK[])")
            if isinstance(parts[0], tuple):
                message = message_from_bytes(parts[0][1], policy=policy.default)
                assert isinstance(message, EmailMessage)  # noqa: S101 - what the policy makes
                found.append((number, message))
        return found

    def is_done(self, number: str) -> None:
        self._imap.store(number, "+FLAGS", r"(\Seen \Answered)")

    def forget_old(self, today: date) -> None:
        for number in self._search("BEFORE", f"{today - KEEP:%d-%b-%Y}"):
            self._imap.store(number, "+FLAGS", r"(\Deleted)")
        self._imap.expunge()

    def _search(self, *criteria: str) -> list[str]:
        # Without this the server keeps to what it said about the mailbox before.
        self._imap.noop()
        _, [numbers] = self._imap.search(None, *criteria)
        return (numbers or b"").decode().split()


@contextmanager
def open_mailbox() -> Iterator[Mailbox]:
    imap = imaplib.IMAP4_SSL("imap.fictio.test", ssl_context=_tls(), timeout=TIMEOUT_SECONDS)
    with imap:
        imap.login(ADDRESS, _password())
        imap.select()
        yield Mailbox(imap)


def send(*messages: EmailMessage) -> None:
    with smtplib.SMTP_SSL(
        os.environ["SMTP_HOST"], 465, context=_tls(), timeout=TIMEOUT_SECONDS
    ) as smtp:
        smtp.login(ADDRESS, _password())
        for message in messages:
            smtp.send_message(message)


def _tls() -> ssl.SSLContext:
    return ssl.create_default_context(cafile="/run/secrets/ca.crt")


def _password() -> str:
    return Path("/run/secrets/help_mail_password").read_text(encoding="utf-8").strip()
