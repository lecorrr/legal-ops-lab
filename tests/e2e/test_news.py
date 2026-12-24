"""The news by mail: only for those who confirmed, and with a way out that always works."""

import re
import uuid

import pytest

from lab import SITE, Crm, Site, ask_the_crm, client, compose, run_job, wait_for, wp
from newsletter import (
    LIST,
    is_reader,
    issue_for,
    link_in_letter,
    link_to_confirm,
    new_address,
    press_the_button,
    send_issue,
    sign_up,
    subscribe,
)
from post import letters_to


@pytest.fixture
def marta() -> Crm:
    """The colleague who writes the news. She is no administrator."""
    return Crm(seen_by="marta")


def test_only_whoever_confirmed_gets_the_news(site: Site, crm: Crm, marta: Crm) -> None:
    reader, somebody = new_address(), new_address()
    sign_up(site, reader)
    sign_up(site, somebody)
    link_to_confirm(somebody)

    link = link_to_confirm(reader)
    page = site.http.get(link, follow_redirects=True)
    assert "Залишився один крок" in page.text
    assert not is_reader(crm, reader), "a mail filter that opens the link must not confirm it"
    assert "Готово, ви підписані" in press_the_button(site, link)
    [card] = crm.find("Lead", emailAddress=reader)
    assert re.fullmatch(r"uk-[0-9a-f]{8}", card["newsConsent"])

    subject = send_issue(marta)
    letter = issue_for(reader, subject)
    assert letter["From"].addresses[0].addr_spec == "news@fictio.test"
    assert letter["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click"
    assert link_in_letter(letter, "unsubscribe").startswith(SITE)
    assert len(letters_to(somebody)) == 1, "only the letter that asks, which was not answered"


def test_the_button_of_a_mail_service_unsubscribes(site: Site, crm: Crm, marta: Crm) -> None:
    reader = new_address()
    subscribe(site, reader)
    letter = issue_for(reader, send_issue(marta))
    address = letter["List-Unsubscribe"].strip("<>")
    assert address.startswith(f"{SITE}/")
    answer = client(SITE).post(address, data={"List-Unsubscribe": "One-Click"})
    assert answer.status_code == 200
    assert not is_reader(crm, reader)


def test_the_link_in_the_letter_unsubscribes_and_leads_back(
    site: Site, crm: Crm, marta: Crm
) -> None:
    reader = new_address()
    subscribe(site, reader)
    link = link_in_letter(issue_for(reader, send_issue(marta)), "unsubscribe")

    assert "Більше не хочете" in site.http.get(link, follow_redirects=True).text
    assert is_reader(crm, reader), "a mail filter that opens the link must not unsubscribe anybody"

    page = press_the_button(site, link)
    assert "Ви відписалися" in page
    assert not is_reader(crm, reader)
    assert "Ви відписалися" in press_the_button(site, link), "a second time is no error"

    fields = dict(re.findall(r'name="(news\[\w+\])" value="([^"]+)"', page))
    back = site.http.post("/pidpyska/", data=fields, follow_redirects=True)
    assert "Підписку повернуто" in back.text
    assert is_reader(crm, reader)


def test_whoever_left_can_subscribe_again(site: Site, crm: Crm, marta: Crm) -> None:
    reader = new_address()
    subscribe(site, reader)
    press_the_button(site, link_in_letter(issue_for(reader, send_issue(marta)), "unsubscribe"))
    before = len(letters_to(reader))
    sign_up(site, reader)
    wait_for(lambda: len(letters_to(reader)) > before, "a new letter with a link", seconds=40)
    press_the_button(site, link_to_confirm(reader))
    assert is_reader(crm, reader)
    assert len(crm.find("Lead", emailAddress=reader)) == 1


def test_an_address_leaves_with_all_its_cards(site: Site, crm: Crm, marta: Crm) -> None:
    reader = new_address()
    subscribe(site, reader)
    [news] = crm.find("TargetList", name=LIST)
    contact = crm.add("Contact", lastName=f"Клієнтка {reader}", emailAddress=reader)
    crm.http.post(f"/TargetList/{news['id']}/contacts", json={"id": contact}).raise_for_status()
    link = link_in_letter(issue_for(reader, send_issue(marta)), "unsubscribe")
    press_the_button(site, link)
    assert not is_reader(crm, reader)


def test_nobody_has_to_come_back_because_the_crm_is_down(site: Site, crm: Crm, marta: Crm) -> None:
    reader = new_address()
    subscribe(site, reader)
    link = link_in_letter(issue_for(reader, send_issue(marta)), "unsubscribe")
    compose("stop", "crm")
    try:
        assert "Прийнято" in press_the_button(site, link)
    finally:
        compose("up", "--detach", "--wait", "--no-recreate", "crm")
    wp("intake", "deliver", "--now")
    assert not is_reader(crm, reader)


def test_a_letter_that_could_not_be_sent_is_sent_later(site: Site) -> None:
    def failed_twice() -> str:
        """The letters that EspoCRM would not try again by itself."""
        where = "queue = 'e0' AND attempts = 0 AND (status = 'Failed' OR failed_attempts > 1)"
        return ask_the_crm(f"SELECT id FROM job WHERE {where}")

    reader, before = new_address(), failed_twice()
    compose("stop", "mailboxes")
    try:
        sign_up(site, reader)
        wait_for(lambda: failed_twice() != before, "the second failure", seconds=60)
    finally:
        compose("up", "--detach", "--wait", "--no-deps", "mailboxes")
    run_job("RetryLetters")
    due = "queue = 'e0' AND status = 'Pending'"
    ask_the_crm(f"UPDATE job SET execute_time = created_at WHERE {due}")
    assert link_to_confirm(reader)


def test_a_link_that_has_run_out_says_what_to_do(site: Site) -> None:
    nowhere = uuid.uuid4().hex
    page = press_the_button(site, f"{SITE}/?entryPoint=confirmOptIn&id={nowhere}")
    assert "Це посилання вже не діє. Підпишіться ще раз" in page
    page = press_the_button(site, f"{SITE}/?entryPoint=unsubscribe&id={nowhere[:17]}")
    assert "Це посилання вже не діє. Дайте відповідь" in page
    assert not wp("intake", "status").count("refused    1"), (
        "it is no fault that waits for somebody"
    )


def test_a_stranger_cannot_fill_a_mailbox(site: Site) -> None:
    victim = new_address()
    answers = {sign_up(site, victim) for _ in range(5)}
    assert len(answers) == 1
    # One more letter would be here before the letter that was asked for after it.
    other = new_address()
    wp("transient", "delete", "--all")
    sign_up(site, other)
    link_to_confirm(other)
    assert len(letters_to(victim)) == 3


def test_the_form_does_not_tell_who_reads_the_news(site: Site) -> None:
    reader = new_address()
    subscribe(site, reader)
    known, other = sign_up(site, reader), new_address()
    assert known == sign_up(site, other)
    link_to_confirm(other)
    assert len(letters_to(reader)) == 1


def test_a_mailing_stays_while_its_letters_have_links(site: Site, marta: Crm) -> None:
    subject = send_issue(marta)
    [sent] = marta.find("MassEmail", name=subject)
    refused = marta.http.delete(f"/MassEmail/{sent['id']}")
    assert refused.status_code == 403
    assert "sentMailingStays" in refused.text
    marta.http.put(f"/MassEmail/{sent['id']}", json={"status": "Draft"})
    assert marta.http.delete(f"/MassEmail/{sent['id']}").status_code == 403


def test_the_website_lets_nothing_else_of_the_crm_through() -> None:
    website = client(SITE)
    for method, path in (
        ("GET", "/api/v1/Campaign/unsubscribe/0123456789abcdef0"),
        ("DELETE", "/api/v1/Campaign/unsubscribe/0123456789abcdef0"),
        ("POST", "/api/v1/Campaign/unsubscribe/a/b"),
        ("POST", "/api/v1/Inquiry"),
        ("GET", "/api/v1/Settings"),
    ):
        assert website.request(method, path).status_code == 404
