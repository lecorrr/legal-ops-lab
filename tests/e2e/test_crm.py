"""What the CRM makes of an inquiry, and who may see it."""

import json
import uuid
from pathlib import Path
from typing import Any

import pytest

from lab import CRM, ROOT, Crm, Site, WebsiteKey, client, new_request, wait_for
from post import Mailbox, body


def inquiry(**changes: str) -> dict[str, Any]:
    return {
        "externalId": str(uuid.uuid4()),
        "channel": "Website",
        "form": "request",
        "language": "uk",
        "name": "Ірина Мельник",
        "email": f"{uuid.uuid4().hex[:12]}@example.com",
        "practiceAreaCode": "trademarks",
        "message": "Текст",
        **changes,
    }


def test_the_website_key_cannot_touch_what_it_sent(website_key: WebsiteKey) -> None:
    created = website_key.call("POST", "Inquiry", inquiry())
    assert created.status_code == 200
    path = f"Inquiry/{created.json()['id']}"
    assert website_key.call("GET", path).status_code == 403
    assert website_key.call("PUT", path, {"message": "x"}).status_code == 403
    assert website_key.call("DELETE", path).status_code == 403


@pytest.mark.parametrize(
    "path",
    [
        *("Inquiry", "Lead", "Account", "Contact", "Matter", "MatterParty", "PracticeArea"),
        *("Email", "Attachment", "User", "Team", "GlobalSearch", "Activities/upcoming"),
        # EspoCRM answers these to every user, whatever the role says.
        *("Note", "Stream", "Notification", "LastViewed", "ActionHistoryRecord"),
        *("App/user", "Metadata", "Settings", "I18n"),
    ],
)
def test_the_website_key_reads_nothing(website_key: WebsiteKey, path: str) -> None:
    assert website_key.call("GET", path).status_code == 403


def test_the_website_key_adds_nothing_but_inquiries(website_key: WebsiteKey) -> None:
    assert website_key.call("POST", "Lead", {"lastName": "x"}).status_code == 403
    assert website_key.call("POST", "Note", {"type": "Post", "post": "x"}).status_code == 403


def test_the_answer_does_not_tell_whom_the_firm_works_for(website_key: WebsiteKey) -> None:
    sent = inquiry(opposingParty="ТОВ «Вигаданий Лис»")
    answer = website_key.call("POST", "Inquiry", sent).json()
    technical = {
        "id",
        "number",
        "deleted",
        "createdAt",
        "modifiedAt",
        "streamUpdatedAt",
        "isFollowed",
    }
    assert set(answer) - technical == set(sent)


def test_the_website_cannot_decide_what_only_the_firm_decides(
    website_key: WebsiteKey, crm: Crm
) -> None:
    sent = inquiry(opposingParty="ТОВ «Вигаданий Лис»")
    forged = {
        "status": "Answered",
        "conflictStatus": "Clear",
        "responseDueAt": "2030-01-01 00:00:00",
    }
    website_key.call("POST", "Inquiry", sent | forged)
    record = crm.inquiry_of(sent["email"])
    assert (record["status"], record["conflictStatus"]) == ("New", "Review")
    assert not record["responseDueAt"].startswith("2030")


def test_a_repeated_inquiry_is_told_so(website_key: WebsiteKey) -> None:
    sent = inquiry()
    assert website_key.call("POST", "Inquiry", sent).status_code == 200
    assert website_key.call("POST", "Inquiry", sent).status_code == 409


@pytest.mark.parametrize(
    ("changes", "status", "owner"),
    [
        ({}, "Clear", "Остап Вербовий"),
        ({"practiceAreaCode": "it-contracts"}, "Clear", "Соломія Дутка"),
        ({"practiceAreaCode": "no-such-code"}, "Clear", "Марта Гнатюк"),
        ({"name": "Олена"}, "Not Checked", "Остап Вербовий"),
        ({"opposingParty": "Vyhadanyi Lys LLC"}, "Review", "Марта Гнатюк"),
        ({"opposingParty": "Kite Example"}, "Review", "Марта Гнатюк"),
        ({"name": "Ihor Savchuk", "language": "en"}, "Review", "Марта Гнатюк"),
        ({"company": "Уявна сова"}, "Review", "Марта Гнатюк"),
    ],
    ids=[
        "clear",
        "other practice",
        "unknown practice",
        "first name only",
        "against a client",
        "against a foreign client",
        "opposing person",
        "opposing company",
    ],
)
def test_checks_for_a_conflict_before_a_lawyer_sees_it(
    website_key: WebsiteKey, crm: Crm, changes: dict[str, str], status: str, owner: str
) -> None:
    sent = inquiry(**changes)
    website_key.call("POST", "Inquiry", sent)
    record = crm.inquiry_of(sent["email"])
    assert (record["conflictStatus"], record["assignedUserName"]) == (status, owner)
    assert record["leadId"]


def test_a_person_who_writes_twice_is_one_lead(website_key: WebsiteKey, crm: Crm) -> None:
    first = inquiry()
    website_key.call("POST", "Inquiry", first)
    second = inquiry(email=first["email"], practiceAreaCode="it-contracts")
    website_key.call("POST", "Inquiry", second)
    records = crm.find("Inquiry", email=first["email"])
    assert len(records) == 2
    assert len({record["leadId"] for record in records}) == 1
    # Whoever already talks to the person gets the second request too.
    assert {record["assignedUserName"] for record in records} == {"Остап Вербовий"}


def test_a_known_number_is_the_same_person_only_without_another_address(
    website_key: WebsiteKey, crm: Crm
) -> None:
    phone = f"+38050{uuid.uuid4().int % 10**7:07}"
    for sent in (inquiry(phone=phone), inquiry(phone=phone, email=""), inquiry(phone=phone)):
        website_key.call("POST", "Inquiry", sent)
    known, called_back, stranger = sorted(
        crm.find("Inquiry", phone=phone), key=lambda record: int(record["number"][2:])
    )
    assert called_back["leadId"] == known["leadId"]
    assert stranger["leadId"] != known["leadId"]


def test_a_practice_without_a_lawyer_goes_to_the_intake_manager(
    website_key: WebsiteKey, crm: Crm
) -> None:
    [area] = crm.find("PracticeArea", code="companies-abroad")
    crm.http.put(f"/PracticeArea/{area['id']}", json={"assignedUserId": None}).raise_for_status()
    try:
        sent = inquiry(practiceAreaCode="companies-abroad")
        website_key.call("POST", "Inquiry", sent)
        assert crm.inquiry_of(sent["email"])["assignedUserName"] == "Марта Гнатюк"
    finally:
        changes = {"assignedUserId": area["assignedUserId"]}
        crm.http.put(f"/PracticeArea/{area['id']}", json=changes).raise_for_status()


def test_the_time_to_answer_is_counted_in_working_hours(website_key: WebsiteKey, crm: Crm) -> None:
    sent = inquiry()
    website_key.call("POST", "Inquiry", sent)
    due = crm.inquiry_of(sent["email"])["responseDueAt"]
    # 9:00 to 18:00 in Kyiv is 6:00 to 16:00 in UTC over the year.
    assert "06:00" <= due[11:16] <= "16:00"


def test_the_first_answer_is_noted(website_key: WebsiteKey, crm: Crm) -> None:
    sent = inquiry()
    website_key.call("POST", "Inquiry", sent)
    record = crm.inquiry_of(sent["email"])
    assert record["firstResponseAt"] is None
    changed = crm.http.put(f"/Inquiry/{record['id']}", json={"status": "In Progress"})
    assert changed.json()["firstResponseAt"]


def test_a_lawyer_sees_only_their_own_inquiries(website_key: WebsiteKey, crm: Crm) -> None:
    own, foreign = inquiry(), inquiry(opposingParty="ТОВ «Вигаданий Лис»")
    for sent in (own, foreign):
        website_key.call("POST", "Inquiry", sent)
    lawyer = Crm(seen_by="ostap")
    assert len(lawyer.find("Inquiry", email=own["email"])) == 1
    assert lawyer.find("Inquiry", email=foreign["email"]) == []

    hidden = crm.inquiry_of(foreign["email"])
    for path in (f"/Inquiry/{hidden['id']}", f"/Lead/{hidden['leadId']}"):
        assert lawyer.http.get(path).status_code == 403


def test_a_lawyer_sees_the_parties_of_their_own_matters_only() -> None:
    parties = Crm(seen_by="ostap").find("MatterParty")
    assert {party["name"] for party in parties} == {"ТОВ «Вигаданий Лис»", "ТОВ «Уявна Сова»"}


def test_the_owner_gets_a_mail_that_names_nobody(website_key: WebsiteKey, crm: Crm) -> None:
    sent = inquiry(name="Незвичне Прізвище")
    website_key.call("POST", "Inquiry", sent)
    number = crm.inquiry_of(sent["email"])["number"]
    message = wait_for(lambda: Mailbox("ostap").with_text(number), "the mail", seconds=150)[0]
    assert message["Subject"].startswith(f"{number}: нове звернення")
    assert "Прізвище" not in message["Subject"] + body(message)


@pytest.mark.parametrize(
    "page",
    sorted((ROOT / "crm/module/Resources/layouts").glob("*/*.json")),
    ids=lambda page: f"{page.parent.name} {page.stem}",
)
def test_cards_look_as_the_module_says(crm: Crm, page: Path) -> None:
    """EspoCRM keeps its own page of a client or a lead until metadata/app/layouts.json says so."""
    shown = crm.http.get(f"/{page.parent.name}/layout/{page.stem}").json()
    assert shown == json.loads(page.read_text())


def test_signing_in_is_required() -> None:
    assert client(CRM).get("/api/v1/Inquiry").status_code == 401


def test_nobody_learns_from_the_crm_who_works_here() -> None:
    http = client(f"{CRM}/api/v1")
    answers = [
        http.post(
            "/User/passwordChangeRequest",
            json={"userName": name, "emailAddress": f"{name}@fictio.test", "url": f"{CRM}/"},
        )
        for name in ("marta", "nobody")
    ]
    assert len({(answer.status_code, answer.text) for answer in answers}) == 1


def test_only_the_one_who_guesses_passwords_is_locked_out(crm: Crm, site: Site) -> None:
    crm.http.auth = ("admin", "wrong")
    statuses = [crm.http.get("/Inquiry").status_code for _ in range(12)]
    assert statuses[0] == 401
    assert statuses[-1] == 403

    site.send(site.open_form() | new_request())
    assert site.queue()["pending"] == 0
