"""The webmail as a lawyer uses it."""

import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Browser, Page, expect

from lab import NETWORK, WEBMAIL, compose, mail_password
from post import CLIENT, Mailbox, arrived_outside, letter, send_from_the_client


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    context = browser.new_context(ignore_https_errors=True, viewport={"width": 1280, "height": 900})
    yield context.new_page()
    context.close()


def sign_in(page: Page, account: str, password: str) -> None:
    page.goto(WEBMAIL)
    page.locator("#rcmloginuser").fill(account)
    page.locator("#rcmloginpwd").fill(password)
    page.locator("#rcmloginsubmit").click()


def test_a_lawyer_answers_a_client_with_a_large_scan(page: Page, tmp_path: Path) -> None:
    sent = letter(CLIENT, "ostap@fictio.test", "Чи можна назвати застосунок «Уявна Сова»?")
    assert send_from_the_client(sent) == ""

    sign_in(page, "ostap@fictio.test", mail_password("ostap"))
    page.get_by_role("link", name=sent["Subject"]).first.dblclick()
    expect(page.locator("#messagebody")).to_contain_text("Уявна Сова")

    page.locator("#toolbar-menu a.reply").click()
    page.locator("#composebody").fill("Спершу перевіримо, чи така марка вже є.")
    scan = tmp_path / "скан.pdf"
    scan.write_bytes(b"%PDF-1.7\n" + os.urandom(20_000_000))
    page.locator("#uploadformInput").set_input_files(scan)
    uploaded = page.locator("#attachment-list li:not(.uploading)")
    expect(uploaded).to_contain_text("скан.pdf", timeout=30_000)
    page.locator("button.send").click()
    # Back to the list, which happens only when the mail server has taken the letter.
    page.wait_for_url("**_refresh=1**", timeout=30_000)

    sent.replace_header("Subject", f"Re: {sent['Subject']}")
    assert b"DKIM-Signature" in arrived_outside(sent)
    assert Mailbox("ostap").received(sent, "Sent")


def test_a_wrong_password_opens_nothing(page: Page) -> None:
    sign_in(page, "ostap@fictio.test", "wrong")
    expect(page.locator("#messagestack .error, #messagestack .warning")).to_be_visible()
    expect(page.locator("#rcmloginpwd")).to_be_visible()


def test_only_the_one_who_guesses_passwords_has_to_wait(page: Page) -> None:
    """Dovecot slows an address down, so it has to see the visitor's and not the webmail's."""
    sign_in(page, "marta@fictio.test", "wrong")
    expect(page.locator("#messagestack .error, #messagestack .warning")).to_be_visible(
        timeout=30_000
    )
    log = compose("logs", "--no-log-prefix", "mailboxes").splitlines()
    [guess] = [line for line in log if "auth_failed" in line and "marta@fictio.test" in line]
    assert f"rip={NETWORK}.1," in guess
