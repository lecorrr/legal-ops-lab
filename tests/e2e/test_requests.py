"""A request goes from the website to the CRM, whatever happens on the way."""

import re

import pytest

from lab import Crm, Page, Site, compose, new_request, submissions, wait_for, wp
from post import Mailbox


def test_a_request_reaches_the_crm_with_everything_it_said(site: Site, crm: Crm) -> None:
    path = "/en/contacts/?utm_source=google&utm_medium=cpc&utm_campaign=tm-2026"
    request = new_request(
        name="John Smith",
        phone="+48 22 123 45 67",
        company="Example Works Ltd",
        other_side="Somebody Else GmbH",
        message="First line\nsecond line",
    )
    response = site.send(site.open_form(path) | request)
    assert response.status_code == 201
    assert response.json()["message"].startswith("We have your request.")

    inquiry = crm.inquiry_of(request["email"])
    expected = {
        "name": "John Smith",
        "phone": "+48221234567",
        "company": "Example Works Ltd",
        "opposingParty": "Somebody Else GmbH",
        "message": "First line\nsecond line",
        "practiceAreaName": "Торгові марки та авторське право",
        "language": "en",
        "form": "request",
        "channel": "Website",
        "status": "New",
        "utmSource": "google",
        "utmMedium": "cpc",
        "utmCampaign": "tm-2026",
    }
    assert {name: inquiry[name] for name in expected} == expected
    assert inquiry["page"].endswith("/en/contacts/")
    assert re.fullmatch(r"en-[0-9a-f]{8}", inquiry["consentVersion"])
    assert inquiry["consentAt"] == inquiry["submittedAt"]


def test_the_form_works_without_its_script(site: Site, crm: Crm) -> None:
    request = new_request()
    response = site.post_page("/contacts/", site.open_form() | request)
    assert response.status_code == 303

    page = site.http.get(response.headers["location"])
    assert "Звернення отримано." in page.text
    assert crm.inquiry_of(request["email"])["language"] == "uk"


def test_a_mistake_without_the_script_keeps_what_was_typed(site: Site) -> None:
    request = new_request(email="olena@", message="Довгий текст, який шкода набирати ще раз")
    response = site.post_page("/contacts/", site.open_form() | request)
    assert response.status_code == 422
    assert "Перевірте адресу: вона має виглядати" in response.text
    assert request["message"] in response.text
    assert 'value="olena@"' in response.text


def test_a_call_back_needs_only_a_phone(site: Site, crm: Crm) -> None:
    fields = site.open_form(form="callback")
    phone = "+38050" + fields["token"][:7].translate(str.maketrans("abcdef", "123456"))
    request = {"name": "Олена", "phone": phone, "call_time": "morning", "consent": "yes"}
    assert site.send(fields | request).status_code == 201

    inquiry = wait_for(lambda: crm.find("Inquiry", phone=phone), "the call back")[0]
    assert inquiry["form"] == "callback"
    assert inquiry["leadId"]


def test_problems_come_back_by_field_in_the_language_of_the_page(site: Site) -> None:
    for path, text in (
        ("/contacts/", "Заповніть це поле."),
        ("/en/contacts/", "Fill in this field."),
    ):
        response = site.send(site.open_form(path) | new_request(name=""))
        assert response.status_code == 422
        assert response.json()["fields"] == {"name": text}


def test_requests_wait_for_a_crm_that_is_down(site: Site, crm: Crm) -> None:
    fields = site.open_form()
    request = new_request()
    before = site.queue()

    compose("stop", "crm")
    try:
        response = site.send(fields | request)
        assert response.status_code == 201
        assert site.queue()["pending"] == before["pending"] + 1
        [waiting] = submissions("SELECT id, payload FROM {table} WHERE status = 'pending'")
        assert request["email"] not in waiting["payload"]
        reason = f"Request {waiting['id']} (request) failed to reach the CRM: The CRM answered 502"
        assert reason in compose("logs", "--since", "1m", "site")

        # After a quarter of an hour somebody has to know.
        alert = "Звернення не доходять до CRM"
        administrator = Mailbox("taras")
        alerts = len(administrator.with_text(alert))
        submissions("UPDATE {table} SET created_at = '2026-01-01' WHERE status = 'pending'")
        wait_for(lambda: len(administrator.with_text(alert)) > alerts, "the alert", seconds=150)
    finally:
        compose("up", "--detach", "--wait", "--no-deps", "crm")

    # The site-cron container sends it within the next minutes, nobody has to do anything.
    wait_for(lambda: crm.find("Inquiry", email=request["email"]), "the late delivery", seconds=150)
    assert site.queue()["pending"] == before["pending"]


def test_a_double_click_is_one_request(site: Site, crm: Crm) -> None:
    fields = site.open_form() | new_request()
    assert [site.send(fields).status_code for _ in range(2)] == [201, 201]
    assert len(crm.find("Inquiry", email=fields["email"])) == 1


def test_going_back_and_writing_something_else_is_a_second_request(site: Site, crm: Crm) -> None:
    fields = site.open_form() | new_request()
    site.send(fields)
    site.send(fields | {"message": "І ще одне питання."})
    messages = {inquiry["message"] for inquiry in crm.find("Inquiry", email=fields["email"])}
    assert messages == {fields["message"], "І ще одне питання."}


def test_a_repeated_delivery_does_not_make_a_second_record(site: Site, crm: Crm) -> None:
    fields = site.open_form() | new_request()
    site.send(fields)
    crm.inquiry_of(fields["email"])

    # As if the CRM's answer to the first delivery had been lost.
    submissions(
        "UPDATE {table} SET status = 'pending', next_attempt_at = '2100-01-01' "
        "ORDER BY created_at DESC LIMIT 1"
    )
    wp("intake", "deliver", "--now")
    assert len(crm.find("Inquiry", email=fields["email"])) == 1
    assert site.queue()["pending"] == 0


def test_a_filled_trap_is_kept_as_spam_and_can_be_released(site: Site, crm: Crm) -> None:
    fields = site.open_form() | new_request(website="https://spam.example")
    before = site.queue()["spam"]
    assert site.send(fields).status_code == 201
    assert site.queue()["spam"] == before + 1
    assert crm.find("Inquiry", email=fields["email"]) == []

    [spam] = submissions(
        "SELECT id FROM {table} WHERE status = 'spam' ORDER BY created_at DESC LIMIT 1"
    )
    assert wp("intake", "retry", spam["id"]).strip() == "delivered"
    assert len(crm.find("Inquiry", email=fields["email"])) == 1


def test_a_form_sent_at_once_is_asked_to_try_again(site: Site) -> None:
    fields = site.page("/contacts/").hidden["request"]
    response = site.send(fields | new_request())
    assert response.status_code == 422
    assert response.json()["token"] is None


def test_a_forged_token_gets_a_new_one_that_works(site: Site) -> None:
    fields = site.open_form() | new_request()
    refused = site.send(fields | {"token": "0" * 32 + ".1800000000." + "0" * 64})
    assert refused.status_code == 422
    new_token = refused.json()["token"]
    assert re.fullmatch(r"[0-9a-f]{32}\.\d+\.[0-9a-f]{64}", new_token)


def test_the_sixth_request_in_ten_minutes_has_to_wait(site: Site) -> None:
    fields = site.open_form()
    statuses = [site.send(fields | new_request()).status_code for _ in range(6)]
    assert statuses == [201] * 5 + [429]


@pytest.mark.parametrize(
    "body", [b"", b"[]", b'"text"', b"{", b'{"form": ["request"], "token": 1}']
)
def test_nonsense_is_refused_and_not_an_error(site: Site, body: bytes) -> None:
    response = site.http.post(
        "/wp-json/legal-intake/v1/submissions",
        content=body,
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code in {400, 422}


def test_personal_data_can_be_exported_and_erased(site: Site) -> None:
    fields = site.open_form() | new_request()
    site.send(fields)
    code = (
        "$e = apply_filters('wp_privacy_personal_data_exporters', [])['legal-intake']['callback'];"
        "$d = apply_filters('wp_privacy_personal_data_erasers', [])['legal-intake']['callback'];"
        f"$m = '{fields['email'].upper()}';"
        "echo json_encode([count($e($m)['data']), $d($m)['items_removed'], count($e($m)['data'])]);"
    )
    assert wp("eval", code).strip() == "[1,1,0]"


def test_the_page_after_sending_is_not_an_open_door(site: Site) -> None:
    page = Page(site.http.get('/contacts/?sent="><script>alert(1)</script>').text)
    assert "request" in page.hidden
