"""What each rule finds, and that it finds nothing on a site that is as it should be."""

from collections.abc import Mapping
from dataclasses import replace

import pytest

from sites import GOOD, WORDS, html, moved, page, sitemap, url, visit
from tasks.audit.crawl import Answer
from tasks.audit.work import find_problems, read_rules
from tasks.board import read_plan

BOOK = read_rules()


def contacts(old: str = "", new: str = "", **parts: str) -> Mapping[str, Answer]:
    """The page of the contacts, with one thing changed."""
    text = html("/contacts/", parts.pop("title", "Контакти фірми"), **parts)
    assert old in text
    return {"/contacts/": page(text.replace(old, new) if old else text)}


def find(rule: str, changed: Mapping[str, Answer]) -> dict[str, str]:
    """The problems of this rule, by path."""
    site = visit({**GOOD, **changed})
    return {site.path(address): text for address, text in find_problems(site, BOOK)[rule].items()}


def test_a_good_site_has_no_problems() -> None:
    assert find_problems(visit(GOOD), BOOK) == {name: {} for name in BOOK.rules}


def test_every_task_goes_to_a_team_of_the_board() -> None:
    assert {rule.team for rule in BOOK.rules.values()} <= read_plan().teams.keys()
    assert not any("{" in rule.text for rule in BOOK.rules.values())


LINK = '<a href="/old/">сюди</a></main>'
BROKEN = '<img src="/a.png"></main>'
PROMISE = "Гарантуємо результат, бо ми найкращі юристи"

FOUND = [
    ("broken-links", contacts("</main>", LINK), "веде на /old/, а там помилка 404"),
    (
        "moved-links",
        {**contacts("</main>", LINK), "/old/": moved("/en/")},
        "веде на /old/, нова адреса /en/",
    ),
    ("titles", contacts("<title>Контакти фірми</title>"), "немає Title"),
    ("titles", contacts(title="Дуже довга назва " * 5), "Title задовгий, знаків: 84"),
    ("titles", contacts(title="Юридична фірма"), "такий самий Title, як на /"),
    ("descriptions", contacts('name="description"', 'name="other"'), "немає Description"),
    (
        "descriptions",
        contacts("Опис, якого вистачає, щоб зрозуміти, про що сторінка."),
        "Description закороткий, знаків: 15",
    ),
    (
        "descriptions",
        contacts("Опис, якого вистачає", "Опис, якого вистачає" * 9),
        "Description задовгий, знаків: 229",
    ),
    ("headings", contacts("<h1>Контакти фірми</h1>"), "немає H1"),
    (
        "headings",
        contacts("</main>", "<h1>Ще один</h1></main>"),
        "H1 тут 2: «Контакти фірми», «Ще один»",
    ),
    ("image-texts", contacts("</main>", BROKEN), "без тексту: a.png"),
    ("thin-pages", contacts(words="Пишіть нам."), "слів: 4"),
    ("promises", contacts(WORDS, PROMISE), "«гарантуємо», «найкращі юристи»"),
    ("canonical", contacts('rel="canonical"', 'rel="x"'), "немає canonical"),
    (
        "canonical",
        contacts(f'"canonical" href="{url("/contacts/")}"', '"canonical" href="/en/"'),
        "canonical веде на /en/",
    ),
    ("structured-data", contacts('"@type": ', '"kind": '), "у розмітці немає @type"),
    ("image-sizes", contacts("</main>", BROKEN), "без ширини й висоти: a.png"),
    (
        "heavy-pages",
        {**contacts("</main>", BROKEN), "/a.png": Answer(200, "image/png", size=400_000)},
        "важкі зображення: a.png (400 КБ)",
    ),
    (
        "strangers",
        contacts("</main>", '<script src="https://maps.test/a.js"></script></main>'),
        "завантажує файли з maps.test",
    ),
    (
        "closed-pages",
        contacts("<head>", '<head><meta name="robots" content="noindex">'),
        "є в карті сайту, а пошуку заборонено її показувати",
    ),
]


@pytest.mark.parametrize(("rule", "changed", "text"), FOUND)
def test_a_rule_finds_the_page_and_says_what_is_wrong(
    rule: str, changed: Mapping[str, Answer], text: str
) -> None:
    assert find(rule, changed) == {"/contacts/": f"/contacts/: {text}"}


def test_a_broken_link_of_the_menu_is_one_problem() -> None:
    changed = {
        path: page(answer.text.replace("</nav>", '<a href="/old/">Старе</a></nav>'))
        for path, answer in GOOD.items()
        if answer.kind == "text/html"
    }
    assert find("broken-links", changed) == {
        "/": "/: у меню або внизу сторінки: веде на /old/, а там помилка 404"
    }


def test_a_page_that_only_the_sitemap_knows_is_lonely() -> None:
    changed = {
        "/new/": page(html("/new/", "Нова сторінка")),
        "/en/new/": page(html("/en/new/", "New page", "en")),
        "/sitemap.xml": sitemap("/", "/contacts/", "/en/", "/en/contacts/", "/new/", "/en/new/"),
    }
    assert find("lonely-pages", changed).keys() == {"/new/", "/en/new/"}


def test_the_sitemap_has_every_page_and_no_other() -> None:
    changed = {"/sitemap.xml": sitemap("/", "/en/", "/en/contacts/", "/gone/")}
    assert find("sitemap", changed) == {
        "/gone/": "/gone/: є в карті сайту, а відповідає 404",
        "/contacts/": "/contacts/: немає в карті сайту",
    }


def test_the_ukrainian_version_is_there_and_is_not_smaller() -> None:
    [text] = find("ukrainian-version", contacts(words="Пишіть нам.")).values()
    assert text == "/contacts/: слів: 4, а в іншій мовній версії 100"
    without = GOOD["/en/contacts/"].text.replace('hreflang="uk"', 'hreflang="x-default"')
    problems = find("ukrainian-version", {"/en/contacts/": page(without)})
    assert problems == {"/en/contacts/": "/en/contacts/: немає української версії"}


@pytest.mark.parametrize(
    ("target", "text"),
    [
        ("/en/", "/en/ не посилається назад"),
        ("/en/x/", "hreflang en веде туди, де немає сторінки: /en/x/"),
    ],
)
def test_two_versions_have_to_name_each_other(target: str, text: str) -> None:
    right = f'hreflang="en" href="{url("/en/contacts/")}"'
    problems = find("translations", contacts(right, f'hreflang="en" href="{target}"'))
    assert problems == {
        "/contacts/": f"/contacts/: {text}",
        "/en/contacts/": "/en/contacts/: /contacts/ не посилається назад",
    }


def test_an_address_that_does_not_exist_has_to_say_so() -> None:
    nowhere = {"/such-a-page-does-not-exist/": page(html("/", "Юридична фірма"))}
    assert find("error-page", nowhere)["/"].endswith("відповідає 200, а має 404")


def test_fonts_of_another_server_and_cookies_are_strangers() -> None:
    style = Answer(200, "text/css", text="@import 'https://fonts.test/a.css';")
    assert find("strangers", {"/style.css": style})["/"] == "/: завантажує файли з fonts.test"
    first = GOOD["/contacts/"]
    counted = Answer(200, "text/html", cookies=("_ga",), text=first.text)
    assert find("strangers", {"/contacts/": counted}) == {
        "/contacts/": "/contacts/: ставить cookie: _ga"
    }


def test_a_page_that_is_an_exception_is_no_problem() -> None:
    site = visit({**GOOD, **contacts(words="Пишіть нам.")})
    allowed = replace(BOOK.rules["thin-pages"], exceptions=frozenset({"/contacts/"}))
    book = replace(BOOK, rules={**BOOK.rules, "thin-pages": allowed})
    assert find_problems(site, BOOK)["thin-pages"]
    assert not find_problems(site, book)["thin-pages"]
