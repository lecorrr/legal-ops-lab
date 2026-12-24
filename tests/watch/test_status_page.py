"""What colleagues see on the status page."""

import re
from datetime import UTC, datetime, timedelta

from watch.page import render
from watch.plan import read_checks
from watch.states import State
from watch.words import day

NOW = datetime(2026, 12, 24, 8, 30, tzinfo=UTC)
CHECKS = read_checks("")
WELL = dict.fromkeys(CHECKS, State("Гаразд."))
DOWN = State("Відповідає помилкою 502.", 5, NOW - timedelta(minutes=8), is_down=True)


def words(page: str) -> str:
    text = re.sub(r"<style>.*?</style>|<[^>]+>", " ", page, flags=re.DOTALL)
    return " ".join(text.split())


def test_all_is_well() -> None:
    page = words(render(CHECKS, WELL, {}, NOW))
    assert page.startswith("Усе працює | Fictio Усе працює Сайт Працює CRM Працює")
    assert "Оновлено о 10:30" in page


def test_what_is_down_is_the_heading() -> None:
    page = words(render(CHECKS, WELL | {"crm": DOWN}, {}, NOW))
    assert page.startswith("Не працює: CRM | Fictio Не працює: CRM")
    assert "Адміністратор уже знає." in page
    assert "CRM Не працює з 10:22" in page


def test_colleagues_do_not_see_what_is_only_for_the_administrator() -> None:
    page = words(render(CHECKS, WELL | {"backup": DOWN, "certificates": DOWN}, {}, NOW))
    assert "Усе працює" in page
    assert "копії" not in page
    assert "Сертифікати" not in page
    assert "502" not in words(render(CHECKS, WELL | {"crm": DOWN}, {}, NOW))


def test_an_outage_since_yesterday_has_a_date() -> None:
    yesterday = State("", 900, NOW - timedelta(hours=15), is_down=True)
    page = words(render(CHECKS, WELL | {"mail": yesterday}, {}, NOW))
    assert "Пошта Не працює з 23.12, 19:30" in page


def test_a_bad_day_is_red_and_never_rounded_to_a_hundred() -> None:
    today = day(NOW)
    days = {"site": {today: 1.0, today - timedelta(days=1): 0.9999}}
    page = render(CHECKS, WELL, days, NOW)
    assert page.count('class="some"') == 1
    assert '<span class="some" title="23.12: 99,9 %">' in page
    assert '<span title="24.12: 100 %">' in page
    assert 'aria-label="За останні 30 днів працювало 99,9 %"' in page
    assert page.count('class="none"') == 28 + 4 * 30
