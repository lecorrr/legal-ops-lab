"""When something stops, the right people hear about it."""

import re

import httpx
import pytest

from lab import STATUS, client, compose, secret, wait_for
from phones import technicians_read
from post import Mailbox, body, letters_to

# To this address, which is not one of the firm's, alerts go as well.
ADMINISTRATOR_AT_HOME = "taras@privat.example"

# Three looks, one every five seconds, and some time for whatever has to start again.
A_WHILE = 60


def page() -> str:
    answer = client(STATUS).get("/")
    answer.raise_for_status()
    text = re.sub(r"<style>.*?</style>|<[^>]+>", " ", answer.text, flags=re.DOTALL)
    return " ".join(text.split())


def terminal() -> str:
    """What "make status" shows."""
    return compose("exec", "-T", "watch", "python3", "-m", "watch", "status")


@pytest.fixture(autouse=True)
def all_is_well() -> None:
    """Other tests stop things as well."""
    wait_for(lambda: "Усе працює" in page(), "that everything works", seconds=A_WHILE)


def test_colleagues_see_what_works() -> None:
    for name in ("Сайт", "CRM", "Пошта", "Пошта в браузері", "Дошка завдань"):
        assert f"{name} Працює" in page()
    for name in ("Резервні копії", "Сертифікати", "Місце на диску"):
        assert name not in page()


def test_the_administrator_sees_everything() -> None:
    wait_for(lambda: "✓ Автоматизація " in terminal(), "the first sign of the flows")
    for name in ("Сайт", "Домен", "Сертифікати", "Перевірка сайту", "Місце на диску"):
        assert re.search(rf"^✓ {name} ", terminal(), re.MULTILINE)


def test_an_outage_and_its_end_are_told() -> None:
    name = "Пошта в браузері"
    before, after = (
        len(technicians_read(f"{what}: {name}")) for what in ("Не працює", "Знову працює")
    )
    compose("stop", "webmail")
    try:
        [alert] = wait_for(
            lambda: technicians_read(f"Не працює: {name}")[before:], "the alert", seconds=A_WHILE
        )
        assert "Відповідає помилкою 502" in alert
        assert "docker compose logs --tail 50 webmail" in alert
        assert "runbook.md#a-server-does-not-answer" in alert
        assert f"Не працює: {name}" in page()
        assert "Адміністратор уже знає" in page()
    finally:
        compose("up", "--detach", "--wait", "--no-deps", "webmail")
    wait_for(
        lambda: technicians_read(f"Знову працює: {name}")[after:],
        "the news that it is over",
        seconds=A_WHILE,
    )
    letter = letters_to(ADMINISTRATOR_AT_HOME, f"Не працює: {name}")[0]
    assert body(letter).strip() == alert


def test_one_cause_is_one_message() -> None:
    """Without the edge nothing opens that has an address."""

    def written_down() -> int:
        """The phones of the lab are behind the edge themselves."""
        return compose("logs", "watch").count("Не працює: Вхід до всіх систем")

    before, noted = len(technicians_read("Не працює")), written_down()
    compose("stop", "edge")
    try:
        wait_for(lambda: written_down() > noted, "the alert", seconds=A_WHILE)
    finally:
        compose("up", "--detach", "--wait", "--no-deps", "edge")
    [alert] = technicians_read("Не працює")[before:]
    assert "Не працює: Вхід до всіх систем" in alert
    assert "Через це також: Сайт, CRM, Пошта в браузері, Дошка завдань." in alert


def test_nobody_else_can_say_that_all_is_well() -> None:
    door = client(STATUS)

    def sign(key: str) -> httpx.Response:
        said = {"is_well": True, "words": "Усе гаразд."}
        return door.post("/signs/audit", json=said, headers={"X-Watch-Key": key})

    assert sign("guessed").status_code == 403
    assert sign(secret("watch_key")).status_code == 204


def test_letters_that_only_try_the_mail_do_not_pile_up() -> None:
    subjects = [str(message["Subject"]) for message in Mailbox("watch").messages()]
    assert len(subjects) <= 1
    assert all(subject.startswith("Пробний лист") for subject in subjects)
