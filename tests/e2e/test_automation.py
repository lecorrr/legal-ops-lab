"""What happens by itself: the office hears of requests, readers come and go in Telegram, and
somebody learns when it stops."""

import base64
import json
import os
import subprocess
import time
import uuid

import httpx
import pytest

from lab import (
    CRM,
    ROOT,
    Crm,
    Site,
    WebsiteKey,
    ask_the_crm,
    client,
    compose,
    run_job,
    secret,
    wait_for,
)
from newsletter import issue_for, new_address, send_issue, subscribe
from phones import Phone, messages, office_reads
from post import Mailbox, letters_to

EDITOR = f"http://127.0.0.1:{os.environ.get('AUTOMATION_PORT', '7678')}"
ROUND_SECONDS = int(os.environ.get("ROUND_SECONDS", "60"))


@pytest.fixture
def marta() -> Crm:
    return Crm(seen_by="marta")


@pytest.fixture
def automation_key() -> httpx.Client:
    """The CRM's API, called with the key that n8n has."""
    http = client(f"{CRM}/api/v1")
    http.headers["X-Api-Key"] = secret("automation_api_key")
    return http


def send_inquiry(website_key: WebsiteKey, crm: Crm) -> dict[str, str]:
    sent = {
        "externalId": str(uuid.uuid4()),
        "channel": "Website",
        "form": "request",
        "language": "uk",
        "name": "Ірина Мельник",
        "email": f"{uuid.uuid4().hex[:12]}@example.com",
        "phone": "+380501234567",
        "company": "ТОВ «Нічия»",
        "opposingParty": "Інша сторона",
        "practiceAreaCode": "trademarks",
        "message": "Таємна історія",
    }
    assert website_key.call("POST", "Inquiry", sent).status_code == 200
    return {**sent, **{name: crm.inquiry_of(sent["email"])[name] for name in ("id", "number")}}


def test_the_office_hears_of_a_request_but_not_whose_it_is(
    website_key: WebsiteKey, crm: Crm
) -> None:
    sent = send_inquiry(website_key, crm)
    run_job("ProcessWebhookQueue")
    [text] = wait_for(lambda: office_reads(sent["number"]), "the message in the office's group")
    assert text.startswith(f"Нове звернення {sent['number']}\nТоргові марки та авторське право\n")
    assert "Відповідає Остап Вербовий, до " in text
    assert text.endswith(f"{CRM}/#Inquiry/view/{sent['id']}")
    private = ("name", "email", "phone", "company", "opposingParty", "message")
    assert not [name for name in private if sent[name] in text]


def test_a_request_without_an_answer_is_told_once(website_key: WebsiteKey, crm: Crm) -> None:
    sent = send_inquiry(website_key, crm)
    ask_the_crm(
        "UPDATE inquiry SET response_due_at = UTC_TIMESTAMP() - INTERVAL 1 MINUTE"
        f" WHERE id = '{sent['id']}'"
    )
    text = f"Без відповіді в строк: {sent['number']}"
    wait_for(lambda: office_reads(text), "the reminder", seconds=ROUND_SECONDS + 20)
    time.sleep(2 * ROUND_SECONDS + 2)
    assert len(office_reads(text)) == 1


@pytest.mark.parametrize("signature", ["", "no base64", base64.b64encode(b"id:0000").decode()])
def test_only_the_crm_can_report_a_request(signature: str) -> None:
    number = f"R-{uuid.uuid4().hex[:8]}"
    answer = httpx.post(
        f"{EDITOR}/webhook/new-inquiry",
        json=[{"id": "x", "number": number, "responseDueAt": "2027-01-04 10:00:00"}],
        headers={"Signature": signature},
        trust_env=False,
    )
    assert answer.status_code == 401
    assert office_reads(number) == []


def test_only_the_one_who_asks_telegram_can_report_a_message() -> None:
    answer = httpx.post(f"{EDITOR}/webhook/telegram", json={"message": {}}, trust_env=False)
    assert answer.status_code == 403


@pytest.mark.parametrize(
    "path",
    [
        *("Lead", "Contact", "Account", "Matter", "MatterParty", "Email", "User", "Campaign"),
        *("TelegramReader", "TargetList", "Note", "Stream", "App/user", "GlobalSearch?q=a"),
        # EspoCRM searches fields that the caller may not read.
        *("Inquiry?q=Ірина", "Inquiry?where[0][type]=textFilter&where[0][value]=Ірина"),
    ],
)
def test_the_key_of_the_automation_finds_no_clients(
    automation_key: httpx.Client, path: str
) -> None:
    assert automation_key.get(f"/{path}").status_code == 403


def test_the_key_of_the_automation_sees_deadlines_and_no_names(
    website_key: WebsiteKey, crm: Crm, automation_key: httpx.Client
) -> None:
    sent = send_inquiry(website_key, crm)
    answer = automation_key.get("/Inquiry", params={"orderBy": "createdAt", "maxSize": "200"})
    [seen] = [record for record in answer.json()["list"] if record["id"] == sent["id"]]
    assert seen["number"] == sent["number"]
    assert seen["responseDueAt"]
    technical = {"id", "deleted", "createdAt", "modifiedAt", "streamUpdatedAt"}
    known = {"number", "status", "responseDueAt"}
    known |= {
        f"{link}{part}" for link in ("practiceArea", "assignedUser") for part in ("Id", "Name")
    }
    assert set(seen) <= technical | known


def test_a_reader_in_telegram_agrees_reads_and_leaves(crm: Crm, marta: Crm) -> None:
    reader = Phone()
    reader.says("/start news")
    reader.gets("Раз на місяць")
    assert crm.find("TelegramReader", chat=str(reader.chat)) == [], "asking is not agreeing"
    reader.presses("Так, надсилайте новини")
    reader.gets("Готово, ви підписані")
    [record] = crm.find("TelegramReader", chat=str(reader.chat))
    assert (record["name"], record["status"]) == (reader.name, "Reading")

    text = f"Новий закон <про все> & ще щось {uuid.uuid4().hex[:8]}"
    send_issue(marta, telegram=text)
    reader.gets(text)
    reader.presses("Відписатися")
    reader.gets("Ви відписалися")
    [record] = crm.find("TelegramReader", chat=str(reader.chat))
    assert record["status"] == "Left"

    other = Phone()
    other.subscribes()
    text = f"Наступний випуск {uuid.uuid4().hex[:8]}"
    send_issue(marta, telegram=text)
    other.gets(text)
    assert reader.got(text) == []


def test_a_reader_who_is_gone_does_not_double_the_news_for_the_others(
    crm: Crm, marta: Crm, automation_key: httpx.Client
) -> None:
    # Before the others in the queue. Telegram sends nothing to somebody who never wrote to the bot.
    gone, readers = Phone(), [Phone() for _ in range(3)]
    reader_data = {"chat": str(gone.chat), "name": gone.name}
    automation_key.post("/News/telegram/readers", json=reader_data).raise_for_status()
    for reader in readers:
        reader.subscribes()
    text = f"Один раз кожному {uuid.uuid4().hex[:8]}"
    send_issue(marta, telegram=text)
    for reader in readers:
        reader.gets(text)

    def status() -> bool:
        return bool(crm.find("TelegramReader", chat=str(gone.chat), status="Blocked"))

    wait_for(status, "the note that a reader is gone")
    time.sleep(ROUND_SECONDS + 2)
    assert [len(reader.got(text)) for reader in readers] == [1, 1, 1]


def test_an_issue_reaches_more_readers_than_one_round_takes(
    crm: Crm, marta: Crm, automation_key: httpx.Client
) -> None:
    for phone in [Phone() for _ in range(26)]:
        reader_data = {"chat": str(phone.chat), "name": phone.name}
        automation_key.post("/News/telegram/readers", json=reader_data).raise_for_status()
    last = Phone()
    last.subscribes()
    text = f"Дійде до всіх {uuid.uuid4().hex[:8]}"
    subject = send_issue(marta, telegram=text)
    # Whoever agreed in the same second comes in any order, so the last one may be among the first.
    [issue] = wait_for(
        lambda: crm.find("Campaign", name=subject, telegramStatus="Sent"), "the end of the issue"
    )
    assert issue["telegramSentCount"] >= 27
    last.gets(text)


def test_a_stopped_issue_goes_to_nobody(site: Site, marta: Crm) -> None:
    phone, address = Phone(), new_address()
    phone.subscribes()
    subscribe(site, address)
    text = f"Зупинений випуск {uuid.uuid4().hex[:8]}"
    subject = send_issue(marta, telegram=text, status="Inactive")
    later = f"Випуск після нього {uuid.uuid4().hex[:8]}"
    issue_for(address, send_issue(marta, telegram=later))
    phone.gets(later)
    assert phone.got(text) == []
    assert subject not in {letter["Subject"] for letter in letters_to(address)}


def test_whoever_blocks_the_bot_has_left(crm: Crm) -> None:
    reader = Phone()
    reader.subscribes()
    reader.blocks_the_bot()
    wait_for(
        lambda: crm.find("TelegramReader", chat=str(reader.chat), status="Blocked"),
        "the note about the block",
    )


def test_what_somebody_tells_the_bot_is_kept_nowhere() -> None:
    story, person = f"Мене звільнили {uuid.uuid4().hex}", Phone()
    person.says(story)
    assert "/#intake-request" in person.gets("надішліть звернення на сайті")["text"]
    search = ["docker", "compose", "exec", "-T", "automation", "grep", "-r", "-c", story[-32:]]
    found = subprocess.run([*search, "/home/node/.n8n"], cwd=ROOT, capture_output=True, check=False)
    assert found.returncode == 1, found.stdout
    assert story[-32:] not in compose("logs", "automation", "telegram-updates")


def test_messages_wait_while_the_automation_restarts() -> None:
    reader = Phone()
    compose("stop", "automation")
    try:
        reader.says("/start")
    finally:
        compose("up", "--detach", "--wait", "--no-recreate", "automation")
    reader.gets("Раз на місяць")
    assert len(messages(reader.chat)) == 2


def test_somebody_learns_that_it_has_stopped() -> None:
    subject = "Автоматизація зупинилася: News in Telegram"
    compose("stop", "telegram")
    try:
        [letter, *_] = wait_for(
            lambda: Mailbox("taras").with_text(subject), "the letter to the administrator", 60
        )
        time.sleep(3 * ROUND_SECONDS)
        # Two when the hour has just changed.
        assert len(Mailbox("taras").with_text(subject)) <= 2
    finally:
        compose("up", "--detach", "--wait", "--no-recreate", "telegram")
    assert letter["From"].addresses[0].addr_spec == "automation@fictio.test"


def test_the_flows_can_be_changed_only_from_this_computer_and_with_the_password() -> None:
    ports = json.loads(compose("config", "--format", "json"))["services"]["automation"]["ports"]
    assert [port["host_ip"] for port in ports] == ["127.0.0.1"]
    with httpx.Client(base_url=EDITOR, trust_env=False, timeout=30) as editor:
        owner = {"emailOrLdapLoginId": "it@fictio.test", "password": secret("automation_password")}
        assert editor.get("/rest/workflows").status_code == 401
        assert editor.post("/rest/login", json=owner | {"password": "x"}).status_code == 401
        signed_in = editor.post("/rest/login", json=owner)
        assert signed_in.status_code == 200
        # A browser sends this cookie to "localhost" without TLS too, and httpx does not.
        editor.headers["Cookie"] = signed_in.headers["Set-Cookie"].partition(";")[0]
        flows = editor.get("/rest/workflows").json()["data"]
        assert len(flows) == 6
        nodes = {node["name"] for node in editor.get("/types/nodes.json").json()}
    assert "n8n-nodes-base.telegram" in nodes
    programs = {f"n8n-nodes-base.{name}" for name in ("code", "executeCommand", "ssh", "git")}
    assert not nodes & programs


def test_a_report_waits_for_an_automation_that_is_down(website_key: WebsiteKey, crm: Crm) -> None:
    compose("stop", "automation")
    try:
        sent = send_inquiry(website_key, crm)
        run_job("ProcessWebhookQueue")
    finally:
        compose("up", "--detach", "--wait", "--no-recreate", "automation")
    run_job("RetryHooks")
    ask_the_crm(f"UPDATE webhook_queue_item SET process_at = NULL WHERE target_id = '{sent['id']}'")
    run_job("ProcessWebhookQueue")
    wait_for(lambda: office_reads(sent["number"]), "the message in the office's group")


def test_another_service_can_be_told_too() -> None:
    def hook(*arguments: str) -> str:
        command = ("exec", "-T", "--user", "www-data", "crm", "bin/command", "legal:hook")
        return compose(*command, *arguments)

    address = f"https://hook.example.com/{uuid.uuid4().hex}"
    key = hook("add", address).partition("signed with this key: ")[2].strip()
    assert key == ask_the_crm(f"SELECT secret_key FROM webhook WHERE url = '{address}'").strip()
    assert key in hook("add", address), "whoever asks again gets the same key"
    assert address in hook("list").split()
    hook("remove", address)
    assert address not in hook("list").split()
    with pytest.raises(RuntimeError, match="not an address that begins with https"):
        hook("add", "http://hook.example.com/")
