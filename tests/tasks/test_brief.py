"""How a table with a brief is read and compared with the site."""

from io import BytesIO
from pathlib import Path

import openpyxl
import pytest

from sites import GOOD, HOME, html, moved, page, url, visit
from tasks.audit.brief import Brief, Unreadable, is_brief, missing, read_brief
from tasks.audit.work import read_rules

LIMITS = read_rules().limits
OPIS = "Опис, якого вистачає, щоб зрозуміти, про що ця сторінка."


def read(text: str, encoding: str = "utf-8") -> Brief:
    return read_brief("ТЗ.csv", text.encode(encoding), HOME, LIMITS)


def workbook(*rows: tuple[object, ...]) -> bytes:
    book, file = openpyxl.Workbook(), BytesIO()
    for row in rows:
        book.worksheets[0].append(list(row))
    book.save(file)
    return file.getvalue()


@pytest.mark.parametrize(
    ("name", "is_one"),
    [
        ("ТЗ.xlsx", True),
        ("тз на мета-теги (2).csv", True),
        ("site_TZ_v2.xlsx", True),
        ("ТЗ.docx", False),
        ("відТЗвітувати.xlsx", False),
        ("Звіт за грудень.xlsx", False),
    ],
)
def test_the_name_of_a_file_says_whether_it_is_a_brief(name: str, is_one: bool) -> None:
    assert is_brief(name) is is_one


@pytest.mark.parametrize(
    "file",
    [
        ("ТЗ.csv", "Сторінка;Title;H1\n/contacts/;Нова назва;Новий заголовок\n".encode()),
        ("ТЗ.csv", "Сторінка;Title;H1\n/contacts/;Нова назва;Новий заголовок\n".encode("cp1251")),
        ("ТЗ.csv", '\ufeffurl,title,Н1\n/contacts/,"Нова  назва",Новий заголовок\n'.encode()),
        ("ТЗ.csv", "№\tURL\tTitle\tH1\n1\t/contacts/\tНова назва\tНовий заголовок\n".encode()),
        (
            "ТЗ.xlsx",
            workbook(
                ("Сторінка", None, "TITLE", "H1", "Коментар"),
                ("/contacts/", 7, "Нова назва", "Новий заголовок"),
                (None, None, None),
            ),
        ),
    ],
)
def test_a_table_is_read_from_wherever_it_comes(file: tuple[str, bytes]) -> None:
    [row] = read_brief(*file, HOME, LIMITS).rows
    assert (row.number, row.page) == (2, url("/contacts/"))
    assert (row.title, row.heading, row.description) == ("Нова назва", "Новий заголовок", "")
    assert row.wants == "Title, H1"


@pytest.mark.parametrize(
    "address",
    [
        "/contacts/",
        "contacts",
        "/contacts#form",
        "fictio.test/contacts/",
        "www.fictio.test/contacts",
        "https://www.fictio.test:7443/contacts/",
        "http://fictio.test/contacts/",
    ],
)
def test_an_address_can_be_written_in_many_ways(address: str) -> None:
    [row] = read(f"Сторінка;Title\n{address};Нова назва").rows
    assert row.page == url("/contacts/")


def test_addresses_of_files_and_queries_stay_as_they_are() -> None:
    rows = read("Сторінка;Переадресація на\n/a.html;/\n/?p=12;fictio.test").rows
    assert [(row.page, row.target) for row in rows] == [
        (url("/a.html"), HOME),
        (url("/?p=12"), HOME),
    ]


@pytest.mark.parametrize(
    ("file", "reason"),
    [
        (("ТЗ.csv", b""), "таблиця порожня"),
        (("ТЗ.csv", b"Page;Title\n/a/;A"), "немає стовпця «Сторінка»"),
        (("ТЗ.csv", "Сторінка;Тайтл\n/a/;A".encode()), "немає жодного зі стовпців «Title»"),
        (("ТЗ.csv", "Сторінка;Title\n;\n".encode()), "немає жодного рядка"),
        (("ТЗ.csv", "Сторінка;Title\n;A".encode()), "рядок 2 пропущено: немає адреси сторінки"),
        (("ТЗ.xlsx", b"PK not a table"), "файл пошкоджений або це не таблиця"),
        (("ТЗ.csv", b"\x98\x00\xff"), "файл пошкоджений або це не таблиця"),
    ],
)
def test_what_is_no_brief_is_refused_with_a_reason(file: tuple[str, bytes], reason: str) -> None:
    with pytest.raises(Unreadable, match=reason):
        read_brief(*file, HOME, LIMITS)


def test_a_small_file_with_too_much_in_it_is_not_unpacked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("tasks.audit.brief.MOST_BYTES", 1000)
    with pytest.raises(Unreadable, match="файл пошкоджений"):
        read_brief("ТЗ.xlsx", workbook(("Сторінка", "Title"), ("/a/", "A")), HOME, LIMITS)


def test_the_sample_of_the_guide_is_as_it_should_be() -> None:
    sample = Path(__file__).parents[2] / "docs/uk/tz-zrazok.csv"
    assert is_brief(sample.name)
    brief = read_brief(sample.name, sample.read_bytes(), HOME, LIMITS)
    assert (len(brief.rows), brief.remarks) == (4, ())


def test_rows_that_say_nothing_are_left_out_and_named() -> None:
    brief = read(
        "Сторінка;Title;Переадресація на\n"
        "/contacts/;Нова назва;\n"
        ";Без адреси;\n"
        "https://bank.test/;Чужа;\n"
        "/en/;;\n"
        "/contacts;Ще одна назва;\n"
        "/old/;;/old/\n"
    )
    assert [row.page for row in brief.rows] == [url("/contacts/")]
    assert brief.remarks == (
        "рядок 3 пропущено: немає адреси сторінки",
        "рядок 4 пропущено: адреса веде на інший сайт",
        "рядок 5 пропущено: не сказано, що змінити",
        "рядок 6 пропущено: ця сторінка вже є в рядку 2",
        "рядок 7 пропущено: переадресація веде на ту саму сторінку",
    )


def test_the_author_hears_what_the_audit_or_the_law_would_not_like() -> None:
    remarks = read(
        "Сторінка;Title;Description\n"
        f"/a/;{'Дуже довга назва ' * 5};Закоротко\n"
        f"/b/;Найкращі адвокати Києва;{OPIS}\n"
        f"/c/;Нова назва;{OPIS}\n"
        "/d/;нова назва;\n"
    ).remarks
    assert remarks == (
        "рядок 2: у Title знаків 84, а в пошуку здебільшого видно до 65",
        "рядок 2: у Description знаків 9, а треба від 50 до 160",
        "рядок 3: «найкращі адвокати» адвокатові не можна писати про себе",
        "рядки 4 і 5: однаковий Title",
        "рядки 3 і 4: однаковий Description",
    )


@pytest.mark.parametrize(
    ("row", "lacks"),
    [
        ("/contacts/;Контакти фірми;;Контакти фірми;", []),
        ("/contacts/;Нова;;Нова;", ["Title зараз «Контакти фірми»", "H1 зараз «Контакти фірми»"]),
        ("/new/;Нова;;;", ["сторінки ще немає"]),
        ("/quote/;Що таке 'ФОП' - коротко;;;", []),
        ("/bare/;;Опис;Заголовок;", ["немає Description", "немає H1"]),
        ("/old/;;;;/contacts/", []),
        ("/old/;;;;/en/", ["переадресація веде на /contacts/"]),
        ("/soon/;;;;/contacts/", ["переадресація тимчасова (302), а потрібна постійна (301)"]),
        ("/lost/;;;;/gone/", ["сторінки /gone/ немає"]),
        ("/en/;;;;/contacts/", ["немає переадресації"]),
    ],
)
def test_the_site_is_compared_with_the_brief(row: str, lacks: list[str]) -> None:
    more = {
        "/quote/": page(html("/quote/", "Що таке ’ФОП’\u00a0— коротко")),
        "/bare/": page("<title>Пусто</title><main>Нічого</main>"),
        "/old/": moved("/contacts/"),
        "/soon/": moved("/contacts/", 302),
        "/lost/": moved("/gone/"),
    }
    [wanted] = read(f"Сторінка;Title;Description;H1;Переадресація на\n{row}").rows
    also = [address.removeprefix(HOME[:-1]) for address in (wanted.page, wanted.target) if address]
    assert missing(wanted, visit({**GOOD, **more}, *also)) == lacks
