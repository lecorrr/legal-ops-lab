"""What the administrator reads, and what happens when it cannot be told."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

from watch.history import History, Letter
from watch.plan import read_checks
from watch.states import News, Outage, State
from watch.tell import TOO_OLD, deliver, letters

NOW = datetime(2026, 12, 24, 8, 30, tzinfo=UTC)
CHECKS = read_checks("")
RUNBOOK = "https://example.org/runbook.md"


def told(news: News, words: str = "") -> list[tuple[str, str]]:
    return letters(news, CHECKS, dict.fromkeys(CHECKS, State(words)), NOW, RUNBOOK)


def test_an_alert_says_what_it_means_and_where_to_begin() -> None:
    outage = Outage("edge", NOW - timedelta(minutes=3), ("site", "crm"))
    [(subject, text)] = told(News(began=[outage]), "Немає відповіді за 10 с.")
    assert subject == "Не працює: Вхід до всіх систем"
    assert text.splitlines() == [
        "🔴 Не працює: Вхід до всіх систем",
        "Через це також: Сайт, CRM.",
        "",
        "Немає відповіді за 10 с. Так з 10:27.",
        "Не відкривається нічого, що має адресу.",
        "",
        "З чого почати:",
        "docker compose logs --tail 50 edge ca",
        f"{RUNBOOK}#a-server-does-not-answer",
    ]


def test_what_goes_on_is_told_in_one_line() -> None:
    outage = Outage("crm", NOW - timedelta(hours=4))
    [(subject, text)] = told(News(goes_on=[outage]), "Відповідає помилкою 502.")
    assert subject == "Досі не працює: CRM"
    assert text.endswith("Уже 4 год. Відповідає помилкою 502.")


def test_what_comes_back_together_is_one_message() -> None:
    ended = [
        Outage("edge", NOW - timedelta(minutes=12)),
        Outage("site", NOW - timedelta(minutes=9)),
    ]
    assert told(News(ended=ended)) == [
        (
            "Знову працює: Вхід до всіх систем, Сайт",
            "🟢 Знову працює: Вхід до всіх систем, Сайт\n\nНе працювало 12 хв, з 10:18 до 10:30.",
        )
    ]


class Way:
    """A way to tell something that can be closed."""

    def __init__(self) -> None:
        self.is_open = True
        self.arrived: list[str] = []

    def __call__(self, letter: Letter) -> None:
        if not self.is_open:
            raise ConnectionRefusedError
        self.arrived.append(letter.subject)


def test_a_closed_way_does_not_keep_the_other_one_waiting(tmp_path: Path) -> None:
    history, telegram, mail = History(tmp_path / "watch.db"), Way(), Way()
    ways = {"telegram": telegram, "mail": mail}
    telegram.is_open = False
    for subject in ("перше", "друге"):
        for channel in ways:
            history.post(channel, subject, "текст", NOW)
    deliver(history, ways, NOW)
    assert (telegram.arrived, mail.arrived) == ([], ["перше", "друге"])

    telegram.is_open = True
    deliver(history, ways, NOW + timedelta(minutes=5))
    deliver(history, ways, NOW + timedelta(minutes=6))
    assert (telegram.arrived, mail.arrived) == (["перше", "друге"], ["перше", "друге"])


def test_old_news_is_not_told_any_more(tmp_path: Path) -> None:
    history, mail = History(tmp_path / "watch.db"), Way()
    history.post("mail", "учорашнє", "текст", NOW - TOO_OLD - timedelta(minutes=1))
    history.post("mail", "свіже", "текст", NOW)
    history.post("pager", "чуже", "текст", NOW)
    deliver(history, {"mail": mail}, NOW)
    assert mail.arrived == ["свіже"]
    assert history.outbox() == []
