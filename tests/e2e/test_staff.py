"""Somebody comes, works, loses a password and leaves, and the accounts follow the list."""

import base64
import hmac
import imaplib
import smtplib
import struct
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest

from lab import (
    CRM,
    ROOT,
    Crm,
    Site,
    WebsiteKey,
    client,
    compose,
    mail_password,
    staff,
    wait_for,
    wp,
)
from post import (
    CLIENT,
    SMTP,
    Codes,
    Mailbox,
    give_code,
    give_password,
    letter,
    link_in,
    refusal,
    send_from_the_client,
    sign_in_to_the_site,
    tls,
)

LIST = ROOT / "tests/e2e/people.toml"
AS_LISTED = "The accounts are as the list says.\n"
NOVA = """
[people.nova]
name = "Нова Колега"
role = "intake-manager"
practices = ["personal-data"]
"""

OTHER_ROLE = """
[roles.lawyer-who-writes]
crm = "Lawyer"
site = "editor"
"""

# "Колеги/nova", where her successor reads what she had.
OLD_MAILBOX = '"&BBoEPgQ7BDUEMwQ4-/nova"'


@dataclass
class Colleague:
    """Nova Kolega, who has come today and has chosen her passwords."""

    people: Path
    login: str = "nova"
    crm_password: str = "ранок на березі 27"
    site_password: str = "вечір над містом 27"


def write_list(path: Path, more: str) -> Path:
    # Solomiia had this practice, and only one can have it.
    text = LIST.read_text().replace('["it-contracts", "personal-data"]', '["it-contracts"]')
    path.write_text(text + more)
    return path


def without(colleague: Colleague) -> Path:
    """The list on the day after her last one."""
    leaves = 'leaves = 2026-01-01\nsuccessor = "marta"\n'
    return write_list(colleague.people.with_name("without.toml"), NOVA + leaves)


def invitations(other_than: tuple[str, str] = ("", "")) -> tuple[str, str]:
    """The newest links to the CRM and to the website in the mailbox of Nova."""

    def links() -> tuple[str, str] | None:
        mailbox = Mailbox("nova")
        found = link_in(mailbox, "доступ до CRM"), link_in(mailbox, "доступ до сайту")
        return None if set(found) & set(other_than) else found

    return wait_for(links, "the invitations")


def choose_crm_password(link: str, password: str) -> int:
    request = httpx.URL(link).params["id"]
    fields = {"requestId": request, "password": password}
    return client(CRM).post("/api/v1/User/changePasswordByRequest", json=fields).status_code


def choose_site_password(link: str, password: str) -> bool:
    """Whether the site took the link and the password."""
    http = client("")
    form = http.get(link, follow_redirects=True)
    if form.url.params.get("error"):
        return False
    key = form.text.partition('name="rp_key" value="')[2].partition('"')[0]
    fields = {"rp_key": key, "pass1": password, "pass2": password}
    answer = http.post(str(form.url.copy_with(query=b"action=resetpass")), data=fields)
    return answer.status_code == 200 and "login_error" not in answer.text


def ask_the_crm(login: str, password: str, **headers: str) -> httpx.Response:
    credentials = base64.b64encode(f"{login}:{password}".encode()).decode()
    headers = {"Espo-Authorization": credentials} | {
        name.replace("_", "-"): value for name, value in headers.items()
    }
    return client(f"{CRM}/api/v1").get("/App/user", headers=headers)


def sign_in_to_the_crm(login: str, password: str) -> httpx.Client:
    """With the password and then with the code from the mailbox, as the page of the CRM does."""
    codes = Codes(login, "в CRM")
    question = ask_the_crm(login, password)
    assert question.status_code == 401
    assert question.headers["X-Status-Reason"] == "second-step-required"
    answer = ask_the_crm(login, password, Espo_Authorization_Code=codes.next())
    http = client(f"{CRM}/api/v1")
    credentials = base64.b64encode(f"{login}:{answer.json()['token']}".encode()).decode()
    http.headers.update({"Espo-Authorization": credentials, "Espo-Authorization-By-Token": "true"})
    assert http.get("/Inquiry").status_code == 200
    return http


@pytest.fixture(scope="module")
def nova(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Colleague]:
    people = write_list(tmp_path_factory.mktemp("staff") / "people.toml", NOVA)
    done = staff("apply", "--yes", people=people)
    assert "Нова Колега: tell them the password in secrets/mail/nova" in done
    colleague = Colleague(people)

    # The password of the mailbox is told, and the invitations to the rest are inside.
    crm_link, site_link = invitations()
    assert choose_crm_password(crm_link, colleague.crm_password) == 200
    assert choose_site_password(site_link, colleague.site_password)
    yield colleague

    # Whoever is not on the list is closed when a person says so.
    staff("apply", answer="y\n")
    assert staff("plan") == AS_LISTED


def test_a_second_run_changes_nothing(nova: Colleague) -> None:
    assert staff("plan", people=nova.people) == AS_LISTED
    assert staff("apply", people=nova.people) == AS_LISTED


def test_a_link_works_once(nova: Colleague) -> None:
    crm_link, site_link = invitations()
    assert choose_crm_password(crm_link, "чужий пароль 27") == 404
    assert not choose_site_password(site_link, "чужий пароль 27")


@pytest.mark.parametrize("path", ["Inquiry", "User", "App/user"])
def test_the_password_alone_does_not_open_the_crm(nova: Colleague, path: str) -> None:
    codes = Codes(nova.login, "в CRM")
    http = client(f"{CRM}/api/v1")
    http.auth = httpx.BasicAuth(nova.login, nova.crm_password.encode())
    assert http.get(f"/{path}").status_code == 401
    assert codes.next()


def test_the_site_opens_with_the_code_and_not_with_the_password_alone(
    nova: Colleague, site: Site
) -> None:
    sign_in_to_the_site(site, nova.login, nova.site_password)
    assert site.http.get("/wp-admin/edit.php?post_type=page").status_code == 200


def app_code(key: str) -> str:
    """What an authenticator app shows for this key at this moment (RFC 6238)."""
    counter = struct.pack(">Q", int(time.time()) // 30)
    digest = hmac.digest(base64.b32decode(key), counter, "sha1")
    offset = digest[-1] & 15
    [number] = struct.unpack(">I", digest[offset : offset + 4])
    return f"{(number & 0x7FFFFFFF) % 1_000_000:06}"


def test_whoever_has_an_app_is_asked_for_its_code(nova: Colleague, site: Site) -> None:
    key = "JBSWY3DPEHPK3PXPJBSWY3DPEHPK3PXP"
    ways = '["Two_Factor_Email", "Two_Factor_Totp"]'
    user_meta = ("user", "meta", "update", nova.login)
    wp(*user_meta, "_two_factor_totp_key", key)
    wp(*user_meta, "_two_factor_enabled_providers", ways, "--format=json")
    try:
        fields = give_password(site, nova.login, nova.site_password)
        assert fields["provider"] == "Two_Factor_Totp"
        give_code(site, fields | {"authcode": app_code(key)})
    finally:
        for name in ("_two_factor_totp_key", "_two_factor_enabled_providers"):
            wp("user", "meta", "delete", nova.login, name)


def test_the_report_shows_who_can_open_what(nova: Colleague) -> None:
    report = staff("access", people=nova.people)
    person = report.partition("Нова Колега (nova), intake-manager\n")[2].partition("\n\n")[0]
    lines = [line.split(";")[0] for line in person.splitlines()]
    assert lines == [
        "  mail     nova@",
        "  CRM      Intake manager, personal-data",
        "  website  editor",
        "  board    Офіс, a password alone opens it",
    ]


def test_a_second_step_that_was_switched_off_comes_back(nova: Colleague) -> None:
    http = sign_in_to_the_crm(nova.login, nova.crm_password)
    user = http.get("/App/user").json()["user"]["id"]
    without = {"auth2FA": False, "password": nova.crm_password}
    assert http.put(f"/UserSecurity/{user}", json=without).status_code == 200

    assert "~ CRM      a second step at sign-in" in staff("plan", people=nova.people)
    staff("apply", "--yes", people=nova.people)
    codes = Codes(nova.login, "в CRM")
    assert ask_the_crm(nova.login, nova.crm_password).status_code == 401
    assert codes.next()


def test_another_role_counts_at_once(nova: Colleague) -> None:
    http = sign_in_to_the_crm(nova.login, nova.crm_password)
    assert http.get("/Campaign").status_code == 200
    changed = NOVA.replace("intake-manager", "lawyer-who-writes") + OTHER_ROLE
    try:
        staff("apply", "--yes", people=write_list(nova.people.with_name("role.toml"), changed))
        assert http.get("/Campaign").status_code == 403
    finally:
        staff("apply", "--yes", people=nova.people)
    assert http.get("/Campaign").status_code == 200


def test_a_stranger_is_found_and_only_a_person_closes_the_account(
    nova: Colleague, crm: Crm
) -> None:
    fields = {"userName": "petro", "lastName": "Чужий", "type": "regular", "password": "x" * 12}
    crm.http.post("/User", json=fields | {"passwordConfirm": "x" * 12}).raise_for_status()

    assert "petro, who is not on the list" in staff("plan", people=nova.people)
    without_asking = staff("apply", "--yes", people=nova.people)
    assert "Who is not on the list was left alone" in without_asking
    assert "Nothing was changed" in staff("apply", people=nova.people, answer="n\n")
    assert crm.find("User", userName="petro")[0]["isActive"]
    staff("apply", people=nova.people, answer="y\n")
    assert not crm.find("User", userName="petro")[0]["isActive"]


def test_after_a_lost_password_nothing_old_works(nova: Colleague) -> None:
    old, used = mail_password("nova"), invitations()
    crm_session = sign_in_to_the_crm(nova.login, nova.crm_password)
    site_session = Site()
    sign_in_to_the_site(site_session, nova.login, nova.site_password)
    # Somebody stopped at the second step. The site sends no new code while this one is good.
    codes = Codes(nova.login, "на сайт")
    give_password(Site(), nova.login, nova.site_password)
    assert codes.next()
    # The key that her phone has as well.
    wp("user", "meta", "update", nova.login, "_two_factor_totp_key", "JBSWY3DPEHPK3PXP")

    staff("new-password", "nova", people=nova.people)
    assert "_two_factor_" not in wp("user", "meta", "list", nova.login)

    with (
        pytest.raises(imaplib.IMAP4.error, match="AUTHENTICATIONFAILED"),
        Mailbox("nova", old).open(),
    ):
        pass
    assert crm_session.get("/Inquiry").status_code == 401
    assert ask_the_crm(nova.login, nova.crm_password).headers.get("X-Status-Reason") is None
    assert "/wp-login.php" in site_session.http.get("/wp-admin/").headers["location"]

    # The links end as well when there are newer ones.
    unused = invitations(other_than=used)
    staff("new-password", "nova", people=nova.people)
    crm_link, site_link = invitations(other_than=unused)
    assert choose_crm_password(unused[0], nova.crm_password) == 404
    assert not choose_site_password(unused[1], nova.site_password)

    assert choose_crm_password(crm_link, "коротко") == 403
    assert not choose_site_password(site_link, "коротко")
    assert choose_crm_password(crm_link, nova.crm_password) == 200
    assert choose_site_password(site_link, nova.site_password)
    sign_in_to_the_site(Site(), nova.login, nova.site_password)


@pytest.fixture
def page_of_nova(nova: Colleague) -> Iterator[str]:
    options = ["--post_title=Чернетка", "--post_status=draft", "--porcelain"]
    page = wp("post", "create", "--post_type=page", *options, f"--user={nova.login}").strip()
    yield page
    wp("post", "delete", page, "--force")


def test_whoever_leaves_is_out_at_once_and_a_colleague_takes_over(
    nova: Colleague, website_key: WebsiteKey, crm: Crm, page_of_nova: str
) -> None:
    earlier = letter(CLIENT, "nova@fictio.test", "Домовленості з клієнтом")
    assert send_from_the_client(earlier) == ""
    assert Mailbox("nova").received(earlier)
    address = f"{uuid.uuid4().hex[:12]}@example.com"
    inquiry = {"externalId": str(uuid.uuid4()), "channel": "Website", "name": "Ірина Мельник"}
    website_key.call(
        "POST", "Inquiry", inquiry | {"email": address, "practiceAreaCode": "personal-data"}
    )
    assert crm.inquiry_of(address)["assignedUserName"] == "Нова Колега"

    crm_session = sign_in_to_the_crm(nova.login, nova.crm_password)
    site_session = Site()
    sign_in_to_the_site(site_session, nova.login, nova.site_password)
    with (
        Mailbox("nova").open() as imap,
        smtplib.SMTP_SSL(SMTP, 465, context=tls(), timeout=30) as smtp,
    ):
        smtp.login("nova@fictio.test", mail_password("nova"))
        # A new certificate leaves the open sessions alone. This one has to end all the same.
        compose("exec", "-T", "mailboxes", "doveadm", "reload")

        people = without(nova)
        assert "marta gets the mailbox" in staff("apply", "--yes", people=people)

        assert "This account is closed" in refusal(
            lambda: smtp.send_message(letter("nova@fictio.test", CLIENT))
        )
        with pytest.raises(imaplib.IMAP4.abort):
            imap.noop()
    assert crm_session.get("/Inquiry").status_code == 401
    assert "/wp-login.php" in site_session.http.get("/wp-admin/").headers["location"]
    assert staff("plan", people=people) == AS_LISTED

    # What comes for her goes to Marta, who also has what was there before.
    later = letter(CLIENT, "nova@fictio.test", "Є ще одне питання")
    assert send_from_the_client(later) == ""
    marta = Mailbox("marta")
    assert marta.received(later)
    assert marta.received(earlier, OLD_MAILBOX)
    assert crm.inquiry_of(address)["assignedUserName"] == "Марта Гнатюк"
    [area] = crm.find("PracticeArea", code="personal-data")
    assert area["assignedUserName"] == "Марта Гнатюк"
    assert (
        wp("post", "get", page_of_nova, "--field=post_author").strip()
        == wp("user", "get", "marta", "--field=ID").strip()
    )

    with marta.open() as imap:
        status, [reason] = imap.append(OLD_MAILBOX, "", "", b"Subject: x\r\n\r\nx")
        assert (status, b"Permission denied" in reason) == ("NO", True)


def test_whoever_comes_back_has_the_old_mailbox_and_new_passwords(nova: Colleague) -> None:
    staff("apply", "--yes", people=nova.people)
    earlier = letter(CLIENT, "nova@fictio.test", "Домовленості з клієнтом")
    assert send_from_the_client(earlier) == ""
    assert Mailbox("nova").received(earlier)
    used = invitations()

    staff("apply", "--yes", people=without(nova))
    assert Mailbox("marta").received(earlier, OLD_MAILBOX)
    staff("apply", "--yes", people=nova.people)

    assert Mailbox("nova").received(earlier)
    crm_link, _ = invitations(other_than=used)
    assert choose_crm_password(crm_link, nova.crm_password) == 200
    with pytest.raises(imaplib.IMAP4.error, match="SEARCH illegal"):
        Mailbox("marta").messages(OLD_MAILBOX)
