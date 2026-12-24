"""The work on the website: who sees the board, what the audit writes there, and when it is
satisfied."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from board import (
    DONE,
    IN_REVIEW,
    IN_WORK,
    QUEUE,
    Person,
    choose_password,
    invitation,
    opens_with,
)
from lab import BOARD, ROOT, Site, client, compose, staff, wait_for, wp
from phones import office_reads
from post import letters_to

PEOPLE = (ROOT / "tests/e2e/people.toml").read_text()
OLENA, MAKSYM = "olena@seo.example", "maksym@code.example"
PASSWORD = "ранок на березі 27"

AUDIT = ("exec", "-T", "audit", "python3", "-m", "tasks.audit")
MISTAKES = "/zrazok-z-pomylkamy/"

BROKEN_LINKS = "Посилання ведуть на сторінки, яких немає"


def look_at_everything() -> list[str]:
    return compose(*AUDIT, "now").splitlines()


def signed_in(login: str, address: str) -> Person:
    """With a password chosen by the link from a letter."""
    used = invitation(address)
    staff("new-password", login)
    assert choose_password(invitation(address, other_than=used), PASSWORD) == 200
    return Person(login, PASSWORD)


@pytest.fixture(scope="module")
def olena() -> Person:
    """From the SEO team."""
    return signed_in("olena", OLENA)


@pytest.fixture(scope="module")
def maksym() -> Person:
    """The developer from outside."""
    return signed_in("maksym", MAKSYM)


def test_a_new_site_has_nothing_to_repair() -> None:
    """The audit looks at everything when it starts, before any test has changed the site."""
    log = compose("logs", "--no-log-prefix", "audit")
    assert "is new" not in log
    assert "trouble" not in log


def test_somebody_from_outside_sees_the_board_and_nothing_else(maksym: Person) -> None:
    assert maksym.get("/user")["name"] == "Максим Байда"
    project, _, columns = maksym.board()
    assert list(columns) == [QUEUE, IN_WORK, IN_REVIEW, DONE]
    # The other one is an own list, which everybody has.
    others = [each["title"] for each in maksym.get("/projects")["items"] if each["id"] != project]
    assert others == ["Inbox"]
    assert [team["name"] for team in maksym.get("/teams")["items"]] == ["Розробка"]
    # He finds only whose login he knows.
    assert not maksym.get("/users", q="Ліщина")["items"]

    share = maksym.ask("POST", f"/projects/{project}/users", json={"username": "olena"})
    delete = maksym.ask("DELETE", f"/projects/{project}")
    assert (share.status_code, delete.status_code) == (403, 403)


def test_a_board_with_another_name_is_found_and_gets_its_own_back(maksym: Person) -> None:
    """Everybody who may write cards may do this too."""
    project, view, columns = maksym.board()
    name = {"title": "Моє", "identifier": "MY"}
    maksym.ask("PUT", f"/projects/{project}", json=name).raise_for_status()
    column = f"/projects/{project}/views/{view}/buckets/{columns[IN_REVIEW]}"
    maksym.ask("PUT", column, json={"title": "Review"}).raise_for_status()
    try:
        with pytest.raises(RuntimeError, match=f"The board has no {IN_REVIEW}. To bring it back"):
            look_at_everything()
        compose("run", "--rm", "--no-deps", "-T", "tasks-setup")
        assert look_at_everything() == []
    finally:
        maksym.ask("DELETE", column).raise_for_status()
    after = maksym.board()
    assert (after[0], list(after[2])) == (project, [QUEUE, IN_WORK, IN_REVIEW, DONE])


def test_nobody_gets_an_account_or_a_key_by_themselves(maksym: Person) -> None:
    """Such a key would go on working with a new password, and no list would know it."""
    account = {"username": "petro", "password": PASSWORD, "email": "petro@example.com"}
    assert client(f"{BOARD}/api/v2").post("/register", json=account).status_code == 404
    key = {
        "title": "x",
        "permissions": {"tasks": ["read_all"]},
        "expires_at": "2099-01-01T00:00:00Z",
    }
    assert maksym.ask("POST", "/tokens", json=key).status_code == 403
    old_api = maksym.http.put(f"{BOARD}/api/v1/tokens", json=key)
    assert old_api.status_code == 403
    assert maksym.ask("GET", "/user/bots").status_code == 403


@pytest.fixture(scope="module")
def page_with_mistakes(olena: Person) -> Iterator[str]:
    """The number of the page. The audit has seen it."""
    wp("fictio", "content", "mistakes")
    number = wp("post", "list", "--post_type=page", "--name=zrazok-z-pomylkamy", "--field=ID")
    look_at_everything()
    yield number.strip()
    wp("post", "delete", number.strip(), "--force")
    look_at_everything()
    cards = [card for card in olena.cards() if MISTAKES in str(olena.pages(card))]
    assert all(card.is_done for card in cards)
    for card in cards:
        # The audit would remember them.
        olena.ask("DELETE", f"/tasks/{card.number}").raise_for_status()


def test_mistakes_become_cards_for_the_teams_that_can_repair_them(
    page_with_mistakes: str, olena: Person
) -> None:
    cards = {card.title: card for card in olena.cards() if MISTAKES in str(olena.pages(card))}
    assert {title: card.assignees for title, card in cards.items()} == {
        BROKEN_LINKS: ("olena",),
        "Title: немає, задовгий або повторюється": ("olena",),
        "Description: немає, не та довжина або повторюється": ("olena",),
        "Немає H1, або їх кілька": ("olena",),
        "Зображення без тексту": ("olena",),
        "На сторінку не веде жодне посилання": ("olena",),
        "На сторінці майже немає тексту": ("olena",),
        "Адвокатові не можна так писати про себе": ("olena",),
        "Зображення без ширини й висоти": ("maksym",),
    }
    assert {card.column for card in cards.values()} == {QUEUE}
    assert olena.pages(cards[BROKEN_LINKS]) == {
        f"{MISTAKES}: веде на /posluhy-ta-tsiny-2019/, а там помилка 404": "Виправити"
    }
    # A second look writes nothing twice.
    assert look_at_everything() == []


def test_whoever_gets_a_card_gets_one_letter(page_with_mistakes: str, olena: Person) -> None:
    card = olena.card("Зображення без ширини й висоти")
    [letter] = wait_for(lambda: letters_to(MAKSYM, f"({card.label})"), "the letter about the card")
    assert "Вас призначено на" in str(letter["Subject"])
    assert letter["From"].addresses[0].addr_spec == "tasks@fictio.test"


def test_a_busy_board_loses_no_letter() -> None:
    """The task manager does not send again what the mail server has refused, and a colleague may
    send 30 messages in a minute."""
    script = """
import smtplib
from tasks.api import secret

with smtplib.SMTP_SSL("smtp.fictio.test", 465) as smtp:
    smtp.login("tasks@fictio.test", secret("tasks_mail_password"))
    for number in range(35):
        text = f"From: tasks@fictio.test\\nTo: team@code.example\\nSubject: {number}\\n\\n"
        smtp.sendmail("tasks@fictio.test", "team@code.example", text)
print("sent")
"""
    assert compose("exec", "-T", "tasks", "python3", "-c", script) == "sent\n"


def test_a_card_is_accepted_only_when_the_page_is_repaired(
    page_with_mistakes: str, olena: Person
) -> None:
    card = olena.card(BROKEN_LINKS)
    olena.moves(card, IN_REVIEW)
    olena.waits_for(card, IN_WORK)
    assert olena.comments(card)[-1].startswith("Ще не все:")
    letters = wait_for(lambda: letters_to(OLENA, "Щодо:"), "the letter with the comment")
    assert BROKEN_LINKS in str(letters[0]["Subject"])

    text = wp("post", "get", page_with_mistakes, "--field=content")
    repaired = text.replace("/posluhy-ta-tsiny-2019/", "/trademarks/")
    wp("post", "update", page_with_mistakes, f"--post_content={repaired}")
    # She closes it herself, and the audit looks all the same.
    olena.moves(card, DONE)
    wait_for(lambda: "Готово" in olena.pages(card).values(), "the look of the audit", seconds=60)
    assert olena.waits_for(card, DONE).is_done
    assert olena.comments(card)[-1] == "Перевірено, усе гаразд. Картку закрито."


BRIEF = (
    "Сторінка;Title;Description;Переадресація на\n"
    "/contacts/;Контакти юридичної фірми для IT;"
    "Напишіть нам або залиште номер, і юрист передзвонить протягом робочого дня.;\n"
    "/subscribe/;;;/pidpyska/\n"
)


@pytest.fixture
def contacts() -> Iterator[str]:
    """The number of the Ukrainian page, which becomes what it was."""
    page = ("--post_type=page", "--name=contacts", "--post_parent=0")
    [number] = wp("post", "list", *page, "--field=ID").split()
    description = wp("post", "get", number, "--field=excerpt").strip()
    yield number
    wp("post", "meta", "delete", number, "fictio_search_title")
    wp("post", "update", number, f"--post_excerpt={description}")


def test_a_brief_is_accepted_when_the_site_is_as_it_says(
    contacts: str, olena: Person, maksym: Person
) -> None:
    card = olena.write("Title і Description для контактів")
    olena.attaches(card, "ТЗ контакти.csv", BRIEF.encode("cp1251"))
    wait_for(lambda: olena.comments(card), "the answer to the table", seconds=60)
    assert olena.comments(card)[0].startswith("Прочитано «ТЗ контакти.csv», сторінок: 2.")
    assert olena.pages(card) == {
        "ТЗ контакти.csv": "Готово",
        "/contacts/: Title, Description": "Виправити",
        # The redirect is there already.
        "/subscribe/: переадресація": "Готово",
    }

    maksym.moves(card, IN_REVIEW)
    maksym.waits_for(card, IN_WORK)
    assert "/contacts/: Title зараз" in olena.comments(card)[-1]

    [row] = [line.split(";") for line in BRIEF.splitlines() if line.startswith("/contacts/")]
    wp("post", "meta", "update", contacts, "fictio_search_title", row[1])
    wp("post", "update", contacts, f"--post_excerpt={row[2]}")
    maksym.moves(card, IN_REVIEW)
    maksym.waits_for(card, DONE)
    assert set(olena.pages(card).values()) == {"Готово"}


def test_a_table_that_is_no_brief_is_refused_with_a_reason(olena: Person) -> None:
    card = olena.write("Щось не те")
    olena.attaches(card, "ТЗ.xlsx", b"not a table")
    wait_for(lambda: olena.comments(card), "the answer to the table", seconds=60)
    [comment] = olena.comments(card)
    assert comment.startswith("Не можу прочитати «ТЗ.xlsx»: файл пошкоджений")
    olena.moves(card, DONE)
    olena.waits_for(card, IN_WORK)


def test_the_office_reads_about_the_week(olena: Person) -> None:
    compose(*AUDIT, "week")
    message = office_reads("Сайт за тиждень")[-1]
    assert "Відкрито: " in message
    assert f"{BOARD}/projects/" in message


@pytest.fixture
def without_maksym(tmp_path: Path) -> Iterator[Path]:
    """The list on the day after his last one. Olena takes over what he has not finished."""
    before, name, after = PEOPLE.partition('email = "maksym@code.example"\n')
    end = after.partition("\n")[0]
    people = tmp_path / "people.toml"
    text = before + name + after.replace(end, 'leaves = 2026-01-01\nsuccessor = "olena"', 1)
    people.write_text(text)
    yield people
    staff("apply", "--yes")


def test_whoever_leaves_is_out_at_once_and_the_open_cards_are_handed_over(
    maksym: Person, olena: Person, without_maksym: Path
) -> None:
    card = olena.write("Прискорити головну")
    number = maksym.get("/user")["id"]
    olena.ask(
        "POST", f"/tasks/{card.number}/assignees", json={"user_id": number}
    ).raise_for_status()
    used = invitation(MAKSYM)

    done = staff("apply", "--yes", people=without_maksym)
    assert "board: maksym handed over open tasks: " in done
    assert olena.card("Прискорити головну").assignees == ("olena",)
    # The page that he has open goes on for a minute at most.
    wait_for(lambda: maksym.http.get("/projects").status_code == 401, "the end", seconds=70)
    assert not opens_with("maksym", PASSWORD)
    assert choose_password(used, PASSWORD) != 200

    # When he comes back, the old password stays behind.
    staff("apply", "--yes")
    assert not opens_with("maksym", PASSWORD)
    assert choose_password(invitation(MAKSYM, other_than=used), PASSWORD) == 200
    assert opens_with("maksym", PASSWORD)


def test_after_a_lost_password_nothing_old_works(olena: Person) -> None:
    assert olena.get("/user")["email"] == OLENA
    used = invitation(OLENA)
    staff("new-password", "olena")
    assert not opens_with("olena", PASSWORD)
    # The page that is open goes on for a minute at most.
    wait_for(lambda: olena.http.get("/user").status_code == 401, "the end", seconds=70)
    assert choose_password(invitation(OLENA, other_than=used), PASSWORD) == 200
    assert opens_with("olena", PASSWORD)


def test_old_addresses_lead_to_the_new_ones(site: Site) -> None:
    lines = (ROOT / "site/content/redirects.txt").read_text().splitlines()
    redirects = [line.split() for line in lines if line and not line.startswith("#")]
    assert redirects
    for old, new in redirects:
        answer = site.http.get(f"{old}?utm_source=x")
        assert answer.status_code == 301
        assert answer.headers["location"].endswith(f"{new}?utm_source=x")
        assert site.http.get(new).status_code == 200


def test_nobody_can_open_the_board_without_an_account() -> None:
    """Neither with one of their own making nor with a link that somebody has shared."""
    info = client(f"{BOARD}/api/v2").get("/info").json()
    assert not info["auth"]["local"]["registration_enabled"]
    assert not info["link_sharing_enabled"]
    assert not info["caldav_enabled"]
    # Nobody but its owner could take it away again, and the phone gets lost.
    assert not info["totp_enabled"]
