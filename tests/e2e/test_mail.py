"""Mail comes in, goes out and cannot be forged."""

import imaplib
import smtplib
import time
from collections.abc import Callable
from contextlib import suppress
from email import message_from_bytes, policy

import dkim
import pytest

from lab import compose, mail_password
from post import (
    CLIENT,
    SMTP,
    Mailbox,
    arrived_outside,
    letter,
    refusal,
    send_as,
    send_from_a_stranger,
    send_from_the_client,
    text_record,
    tls,
)

FORGED = "554 5.7.1 This mail does not come from the domain in its From line (DMARC)"


def signature_holds(message: bytes) -> bool:
    """Checks the signature as the recipient's server does, with the key from the DNS."""

    def key(name: bytes, timeout: int = 5) -> bytes:
        return text_record(name.decode()).encode()

    return bool(dkim.verify(message, dnsfunc=key))


def test_mail_to_a_client_leaves_with_the_signature_of_the_firm() -> None:
    sent = letter("ostap@fictio.test", CLIENT, "Рахунок UA00 0000 0000")
    send_as("ostap", sent)
    received = arrived_outside(sent)
    assert b"DKIM-Signature: v=1; a=rsa-sha256; c=relaxed/relaxed; d=fictio.test; s=s1;" in received
    assert signature_holds(received)
    assert not signature_holds(received.replace(b"UA00", b"UA99"))


def test_a_letter_does_not_tell_where_its_author_was() -> None:
    forwarded = letter(CLIENT, "ostap@fictio.test")
    forwarded["Received"] = "from klient.test by smtp.fictio.test"
    sent = letter("ostap@fictio.test", CLIENT)
    sent.add_attachment(forwarded)
    send_as("ostap", sent)

    received = message_from_bytes(arrived_outside(sent), policy=policy.default)
    # The one that is left comes from the client's server and names the firm's.
    [hop] = received.get_all("Received", [])
    assert hop.startswith(f"from {SMTP} ")
    [attached] = received.iter_attachments()
    assert attached.get_content()["Received"] == forwarded["Received"]


def test_mail_from_a_client_reaches_the_office_with_the_result_of_the_checks() -> None:
    sent = letter(CLIENT, "office@fictio.test")
    # What the sender claims about the checks must not survive.
    sent["Authentication-Results"] = "smtp.fictio.test; dkim=pass header.d=bank.test"
    assert send_from_the_client(sent) == ""

    results = Mailbox("marta").received(sent).get_all("Authentication-Results")
    assert results is not None
    assert len(results) == 1
    assert "spf=pass" in results[0]
    assert "dmarc=pass" in results[0]
    assert "bank.test" not in results[0]


@pytest.mark.parametrize(
    ("sender", "envelope"),
    [
        (CLIENT, CLIENT),
        ("marta@fictio.test", "marta@fictio.test"),
        ("marta@mail.fictio.test", "marta@mail.fictio.test"),
        ("marta@fictio.test", CLIENT),
    ],
)
def test_forged_mail_is_refused(sender: str, envelope: str) -> None:
    message = letter(sender, "ostap@fictio.test")
    assert refusal(lambda: send_from_a_stranger(message, envelope)) == FORGED


def test_a_real_server_cannot_write_in_the_name_of_a_colleague() -> None:
    assert FORGED in send_from_the_client(letter("marta@fictio.test", "ostap@fictio.test"))


def test_mail_is_marked_when_the_owner_of_the_domain_asks_for_that() -> None:
    message = letter("news@rozsylka.klient.test", "office@fictio.test")
    send_from_a_stranger(message, CLIENT)
    assert Mailbox("marta").received(message, "Junk")["X-Spam"] == "Yes"


@pytest.mark.parametrize("envelope", ["marta@fictio.test", "site@fictio.test"])
def test_a_stolen_password_is_no_use_for_writing_as_somebody_else(envelope: str) -> None:
    message = letter("marta@fictio.test", "ostap@fictio.test", "Переказ на новий рахунок")
    reason = refusal(lambda: send_as("site", message, envelope))
    assert (
        "not owned by user site@fictio.test" in reason or "not the one you signed in for" in reason
    )


@pytest.mark.last
def test_a_stolen_password_does_not_send_thousands_of_messages() -> None:
    spam = letter("ostap@fictio.test", "ostap@fictio.test")
    with smtplib.SMTP_SSL(SMTP, 465, context=tls(), timeout=30) as smtp:
        smtp.login("ostap@fictio.test", mail_password("ostap"))
        answers = [refusal(lambda: smtp.send_message(spam)) for _ in range(31)]
    assert answers[0] == ""
    assert "Error: too much mail from" in answers[-1]


def test_whoever_reads_an_address_may_write_from_it() -> None:
    answer = letter("Fictio <office@fictio.test>", CLIENT)
    send_as("marta", answer, "office@fictio.test")
    assert b"From: Fictio <office@fictio.test>" in arrived_outside(answer)
    assert "not owned by user ostap@fictio.test" in refusal(
        lambda: send_as("ostap", letter("office@fictio.test", CLIENT), "office@fictio.test")
    )


@pytest.mark.parametrize(
    ("recipient", "code"), [("x@example.com", "554 5.7.1"), ("nobody@fictio.test", "550 5.1.1")]
)
def test_strangers_reach_only_addresses_of_the_firm(recipient: str, code: str) -> None:
    message = letter(CLIENT, recipient)
    assert refusal(lambda: send_from_a_stranger(message, CLIENT)).startswith(code)


def test_sending_needs_a_password() -> None:
    message = letter("ostap@fictio.test", CLIENT)
    with smtplib.SMTP_SSL(SMTP, 465, context=tls(), timeout=30) as smtp:
        assert "554 5.7.1" in refusal(lambda: smtp.send_message(message))
    with smtplib.SMTP(SMTP, 25, timeout=30) as smtp:
        smtp.starttls(context=tls())
        smtp.ehlo()
        assert not smtp.has_extn("auth")


@pytest.mark.parametrize("account", ["site", "crm"])
def test_programs_that_send_mail_cannot_read_any(account: str) -> None:
    with (
        pytest.raises(imaplib.IMAP4.error, match="AUTHENTICATIONFAILED"),
        Mailbox(account).open(),
    ):
        pass


def test_an_open_mailbox_stays_open_when_the_server_takes_a_new_certificate() -> None:
    with Mailbox("ostap").open() as imap:
        compose("exec", "-T", "mailboxes", "doveadm", "reload")
        # Dovecot would give the old connections five seconds to end by themselves.
        time.sleep(8)
        assert imap.noop()[0] == "OK"


def with_attachment(name: str) -> tuple[str, Callable[[str], bool]]:
    message = letter(CLIENT, "office@fictio.test")
    message.add_attachment(
        b"MZ\x90\x00" + bytes(300), maintype="application", subtype="octet-stream", filename=name
    )
    answer = send_from_the_client(message)
    return answer, lambda folder: bool(Mailbox("marta").with_text(message["Subject"], folder))


def test_a_program_that_looks_like_a_document_is_refused() -> None:
    answer, _ = with_attachment("договір.pdf.exe")
    assert "An attachment is a program that looks like a document" in answer


def test_a_program_goes_to_the_junk_folder() -> None:
    answer, is_in = with_attachment("setup.exe")
    assert answer == ""
    assert is_in("Junk")
    assert not is_in("INBOX")


def test_mail_waits_while_the_mailboxes_are_away() -> None:
    message = letter(CLIENT, "office@fictio.test")
    compose("stop", "mailboxes")
    try:
        assert send_from_the_client(message) == ""
    finally:
        compose("up", "--detach", "--wait", "--no-deps", "mailboxes")
    compose("exec", "-T", "smtp", "postqueue", "-f")
    assert Mailbox("marta").received(message)


def test_sending_works_as_soon_as_the_mailboxes_are_back() -> None:
    message = letter("ostap@fictio.test", CLIENT)
    compose("stop", "mailboxes")
    try:
        # Only a process that starts now has to ask Dovecot who may sign in, and ends without it.
        compose("exec", "-T", "smtp", "postfix", "reload")
        with suppress(OSError):
            send_as("ostap", message)
    finally:
        compose("up", "--detach", "--wait", "--no-deps", "mailboxes")
    send_as("ostap", message)
    assert arrived_outside(message)


def test_nothing_gets_in_unchecked_while_the_filter_is_away() -> None:
    message = letter(CLIENT, "office@fictio.test")
    compose("stop", "filter")
    try:
        # A code that begins with 4 asks the sender's server to come back, and every one does.
        assert "454 4.3.0 Try again later" in send_from_the_client(message)
    finally:
        compose("up", "--detach", "--wait", "--no-deps", "filter")
    assert send_from_the_client(message) == ""
