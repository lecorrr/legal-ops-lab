"""Talks to the firm's domain and mail server the way colleagues, clients and forgers do."""

import email.policy
import imaplib
import re
import smtplib
import socket
import ssl
import subprocess
import time
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import formatdate
from typing import Any

from lab import MAIL_OUTSIDE, PORT, ROOT, Site, client, look_up, mail_password, wait_for

SMTP, IMAP = "smtp.fictio.test", "imap.fictio.test"
CLIENT = "anna@klient.test"

# One port of each program that has certificates.
TLS_PORTS = {"www.fictio.test": int(PORT), SMTP: 465, IMAP: 993}


def tls() -> ssl.SSLContext:
    """Trusts only the lab's own certificate authority."""
    return ssl.create_default_context(cafile=str(ROOT / "secrets" / "ca.crt"))


def text_record(name: str) -> str:
    """A text record, put together from its pieces of 255 characters."""
    [record] = look_up(name, "TXT")
    return "".join(piece for piece in record.split('"') if piece.strip())


def letter(sender: str, to: str, text: str = "Добрий день") -> EmailMessage:
    """A message with a subject that no other has."""
    message = EmailMessage()
    message["From"] = sender
    message["To"] = to
    message["Subject"] = f"Лист {uuid.uuid4().hex[:12]}"
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = f"<{uuid.uuid4()}@{sender.rpartition('@')[2]}>"
    message.set_content(text)
    return message


def send_as(account: str, message: EmailMessage, envelope: str = "") -> None:
    """Sends as a mail program does, signed in on port 465."""
    with smtplib.SMTP_SSL(SMTP, 465, context=tls(), timeout=30) as smtp:
        smtp.login(f"{account}@fictio.test", mail_password(account))
        smtp.send_message(message, from_addr=envelope or f"{account}@fictio.test")


def send_from_the_client(message: EmailMessage, envelope: str = CLIENT) -> str:
    """Hands a message in from the client's own mail server. Returns the refusal, if any."""
    sendmail = ["docker", "compose", "exec", "-T", "outside", "/mailpit", "sendmail"]
    result = subprocess.run(
        [*sendmail, "--smtp-addr", f"{SMTP}:25", "--from", envelope, message["To"]],
        cwd=ROOT,
        input=message.as_bytes(),
        capture_output=True,
        check=False,
    )
    # Mailpit prints the refusal with quotes inside quotes.
    output = (result.stdout + result.stderr).decode().replace("\\", "").replace('"', "")
    return output if result.returncode else ""


def send_from_a_stranger(message: EmailMessage, envelope: str) -> None:
    """Hands a message in from this computer, which no domain names as its mail server."""
    with smtplib.SMTP(SMTP, 25, local_hostname="mx.klient.test", timeout=30) as smtp:
        smtp.starttls(context=tls())
        smtp.send_message(message, from_addr=envelope)


def refusal(send: Callable[[], object]) -> str:
    """The code and the reason with which the server refuses, or nothing."""
    reason: bytes | str
    try:
        send()
    except smtplib.SMTPRecipientsRefused as error:
        [(code, reason)] = error.recipients.values()
    except smtplib.SMTPResponseException as error:
        code, reason = error.smtp_code, error.smtp_error
    else:
        return ""
    return f"{code} {reason.decode() if isinstance(reason, bytes) else reason}"


class Mailbox:
    """A mailbox as its owner's mail program sees it."""

    def __init__(self, account: str, password: str = "") -> None:
        self.user, self.password = f"{account}@fictio.test", password or mail_password(account)

    def _sign_in(self) -> imaplib.IMAP4_SSL:
        imap = imaplib.IMAP4_SSL(IMAP, 993, ssl_context=tls(), timeout=30)
        try:
            imap.login(self.user, self.password)
        except imaplib.IMAP4.error:
            imap.shutdown()
            raise
        return imap

    @contextmanager
    def open(self) -> Iterator[imaplib.IMAP4_SSL]:
        try:
            imap = self._sign_in()
        except (imaplib.IMAP4.abort, ConnectionError):
            # The server hangs up on whoever is signing in at the moment when it takes a new
            # certificate. Mail programs try again.
            time.sleep(1)
            imap = self._sign_in()
        try:
            yield imap
        finally:
            imap.shutdown()

    def messages(self, folder: str = "INBOX") -> list[EmailMessage]:
        with self.open() as imap:
            imap.select(folder, readonly=True)
            numbers = imap.search(None, "ALL")[1][0].split()
            parts = imap.fetch(b",".join(numbers).decode(), "(RFC822)")[1] if numbers else []
        parser = BytesParser(policy=email.policy.default)
        return [parser.parsebytes(part[1]) for part in parts if isinstance(part, tuple)]

    def with_text(self, text: str, folder: str = "INBOX") -> list[EmailMessage]:
        """The messages with this text in the subject or the body."""
        return [
            message
            for message in self.messages(folder)
            if text in str(message["Subject"]) or text in body(message)
        ]

    def received(self, sent: EmailMessage, folder: str = "INBOX") -> EmailMessage:
        return wait_for(lambda: self.with_text(sent["Subject"], folder), "the delivery")[0]


def link_in(mailbox: Mailbox, text: str) -> str:
    """The link in the newest message with this text."""
    found = wait_for(lambda: mailbox.with_text(text), f"the mail with {text}")
    link = re.search(r"https://[^\s)>]+", body(found[-1]))
    assert link
    return link.group()


class Codes:
    """The codes for signing in that arrive in a mailbox from now on.

    Wait for every code that was asked for. One that is still on its way would be taken for the
    next one.
    """

    def __init__(self, account: str, system: str) -> None:
        self._mailbox = Mailbox(account)
        self._text = f"Код для входу {system}"
        self._seen = len(self._codes())

    def _codes(self) -> list[str]:
        return [
            code.group()
            for message in self._mailbox.with_text(self._text)
            if (code := re.search(r"\b\d{6,8}\b", f"{message['Subject']} {body(message)}"))
        ]

    def next(self) -> str:
        code = wait_for(lambda: self._codes()[self._seen :], "the code")[0]
        self._seen += 1
        return code


def give_password(site: Site, login: str, password: str) -> dict[str, str]:
    """The first step at the website. It opens nothing yet, and returns the fields of the second."""
    fields = {"log": login, "pwd": password, "wp-submit": "1"}
    question = site.http.post("/wp-login.php", data=fields).text
    assert "/wp-login.php" in site.http.get("/wp-admin/").headers["location"]
    return dict(re.findall(r'type="hidden"[^>]* name="([^"]+)"[^>]* value="([^"]*)"', question))


def give_code(site: Site, fields: dict[str, str]) -> None:
    """The second step at the website."""
    site.http.post("/wp-login.php?action=validate_2fa", data=fields)
    assert site.http.get("/wp-admin/").status_code == 200


def sign_in_to_the_site(site: Site, login: str, password: str) -> None:
    """With the password and then with the code from the mailbox."""
    codes = Codes(login, "на сайт")
    fields = give_password(site, login, password)
    give_code(site, fields | {"two-factor-email-code": codes.next()})


def body(message: EmailMessage) -> str:
    part = message.get_body(("plain", "html"))
    return "" if part is None else str(part.get_content())


def found_outside(query: str) -> list[bytes]:
    """The messages that came to somebody outside the firm, the newest first."""
    mailpit = client(f"{MAIL_OUTSIDE}/api/v1")
    answer = mailpit.get("/search", params={"query": query})
    answer.raise_for_status()
    return [
        mailpit.get(f"/message/{message['ID']}/raw").content
        for message in answer.json()["messages"]
    ]


def arrived_outside(sent: EmailMessage) -> bytes:
    """The message as the recipient outside the firm got it."""
    return wait_for(lambda: found_outside(f'subject:"{sent["Subject"]}"'), "the delivery outside")[
        0
    ]


def letters_to(address: str, about: str = "") -> list[EmailMessage]:
    """What somebody outside the firm has got, the newest first, not more than 50. With words of the
    subject, only the letters that have them."""
    query = f'to:"{address}"' + (f' subject:"{about}"' if about else "")
    parser = BytesParser(policy=email.policy.default)
    return [parser.parsebytes(message) for message in found_outside(query)]


def certificate(name: str, port: int, starttls: bool = False) -> dict[str, Any]:
    """The certificate that a server shows. Fails unless it is valid for the name today."""
    if starttls:
        with smtplib.SMTP(name, port, timeout=30) as smtp:
            smtp.starttls(context=tls())
            assert isinstance(smtp.sock, ssl.SSLSocket)
            return dict(smtp.sock.getpeercert() or {})
    with (
        socket.create_connection((name, port), timeout=30) as plain,
        tls().wrap_socket(plain, server_hostname=name) as secure,
    ):
        return dict(secure.getpeercert() or {})


def serial_numbers() -> set[str]:
    """The certificates that the programs show at this moment."""
    return {certificate(name, port)["serialNumber"] for name, port in TLS_PORTS.items()}
