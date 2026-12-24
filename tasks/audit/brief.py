"""Reads a brief: a table that says which page should get which title, description, heading or a
new address. The SEO team attaches it to a card, and the audit compares the site with it."""

import csv
import re
import zipfile
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from io import BytesIO, StringIO
from itertools import islice
from urllib.parse import urldefrag, urljoin, urlsplit

import openpyxl

from tasks.audit.crawl import Site
from tasks.audit.rules import Limits, forbidden_words

# What the columns can be called. The first name is the one from the guide.
COLUMNS = {
    "page": ("сторінка", "адреса", "url"),
    "title": ("title",),
    "description": ("description",),
    # The second one has a Cyrillic letter, which looks the same.
    "heading": ("h1", "н1"),
    "target": ("переадресація на", "переадресація", "редирект", "redirect"),
}

# More than a site of this size could need, and little enough to read at once.
MOST_ROWS = 1000
MOST_BYTES = 50_000_000

# WordPress prints these its own way, so they do not make a difference.
_SAME = str.maketrans(
    {"«": '"', "»": '"', "“": '"', "”": '"', "„": '"', "’": "'", "ʼ": "'", "‘": "'"}
    | {"–": "-", "—": "-", "\u00a0": " ", "…": "..."}
)


class Unreadable(Exception):
    """This is not a brief. The text says why, for the person who has attached it."""


class _Skipped(Exception):
    """A row that says nothing that could be done, and why."""


@dataclass(frozen=True)
class Row:
    # As the table counts it.
    number: int
    page: str
    title: str = ""
    description: str = ""
    heading: str = ""
    target: str = ""

    @property
    def wants(self) -> str:
        """In a few words, for the list on the card."""
        if self.target:
            return "переадресація"
        fields = (("Title", self.title), ("Description", self.description), ("H1", self.heading))
        return ", ".join(name for name, value in fields if value)


@dataclass(frozen=True)
class Brief:
    rows: tuple[Row, ...]
    # What its author should look at again.
    remarks: tuple[str, ...]


def is_brief(file_name: str) -> bool:
    """A file with "ТЗ" in its name. Other tables on a card are nobody's business here."""
    name = file_name.lower()
    has_word = re.search(r"(?<![^\W_])(тз|tz)(?![^\W_])", name)
    return bool(has_word) and name.endswith((".xlsx", ".csv"))


def read_brief(file_name: str, data: bytes, home: str, limits: Limits) -> Brief:
    table = [[_tidy(cell) for cell in row] for row in _read_table(file_name, data)]
    if not table:
        raise Unreadable("таблиця порожня")
    columns = _find_columns(table[0])
    rows: dict[str, Row] = {}
    remarks: list[str] = []

    for number, cells in enumerate(table[1:], start=2):
        if not any(cells):
            continue
        values = {
            name: cells[place] if place < len(cells) else "" for name, place in columns.items()
        }
        try:
            row = _read_row(number, values, home)
            if row.page in rows:
                raise _Skipped(f"ця сторінка вже є в рядку {rows[row.page].number}")
            rows[row.page] = row
        except _Skipped as reason:
            remarks.append(f"рядок {number} пропущено: {reason}")

    if not rows:
        raise Unreadable("; ".join(remarks) or "під назвами стовпців немає жодного рядка")
    remarks += _doubts(tuple(rows.values()), limits)
    return Brief(tuple(rows.values()), tuple(remarks))


def _read_table(file_name: str, data: bytes) -> list[list[str]]:
    try:
        if file_name.lower().endswith(".csv"):
            return _read_csv(data)
        return _read_xlsx(data)
    except (ValueError, KeyError, OSError, zipfile.BadZipFile, csv.Error) as error:
        raise Unreadable("файл пошкоджений або це не таблиця") from error


def _read_csv(data: bytes) -> list[list[str]]:
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        # Excel saves a CSV this way on a computer with Ukrainian settings.
        text = data.decode("cp1251")
    first_line = text.partition("\n")[0]
    delimiter = max(";\t,", key=first_line.count)
    return list(islice(csv.reader(StringIO(text), delimiter=delimiter), MOST_ROWS))


def _read_xlsx(data: bytes) -> list[list[str]]:
    with zipfile.ZipFile(BytesIO(data)) as archive:
        # A small file can hold gigabytes of nothing.
        if sum(file.file_size for file in archive.infolist()) > MOST_BYTES:
            raise ValueError("too large")
    workbook = openpyxl.load_workbook(BytesIO(data), read_only=True, data_only=True)
    try:
        rows = workbook.worksheets[0].iter_rows(max_row=MOST_ROWS, values_only=True)
        return [["" if cell is None else str(cell) for cell in row] for row in rows]
    finally:
        workbook.close()


def _find_columns(header: list[str]) -> dict[str, int]:
    places = {name.lower(): place for place, name in reversed(list(enumerate(header)))}
    columns = {
        column: places[name]
        for column, names in COLUMNS.items()
        for name in names
        if name in places
    }
    if "page" not in columns:
        raise Unreadable("у першому рядку немає стовпця «Сторінка»")
    if len(columns) == 1:
        raise Unreadable(
            "немає жодного зі стовпців «Title», «Description», «H1», «Переадресація на»"
        )
    return columns


def _read_row(number: int, values: Mapping[str, str], home: str) -> Row:
    if not values["page"]:
        raise _Skipped("немає адреси сторінки")
    row = Row(
        number,
        page=_address(values["page"], home),
        title=values.get("title", ""),
        description=values.get("description", ""),
        heading=values.get("heading", ""),
        target=_address(values["target"], home) if values.get("target") else "",
    )
    if not all(url.startswith(home) for url in (row.page, row.target) if url):
        raise _Skipped("адреса веде на інший сайт")
    if row.target == row.page:
        raise _Skipped("переадресація веде на ту саму сторінку")
    if not row.wants:
        raise _Skipped("не сказано, що змінити")
    return row


def _address(text: str, home: str) -> str:
    """People write "/contacts" or "fictio.test/contacts/", or copy it from the browser."""
    name = re.escape(urlsplit(home).hostname or "").removeprefix(r"www\.")
    path = re.sub(rf"^(https?://)?(www\.)?{name}(:\d+)?(?=/|$)", "", text, flags=re.IGNORECASE)
    url = urldefrag(urljoin(home, path or "/"))[0]
    last = url.rpartition("/")[2]
    return url if not last or "." in last or "?" in last else f"{url}/"


def _doubts(rows: tuple[Row, ...], limits: Limits) -> Iterator[str]:
    lengths = f"від {limits.shortest_description} до {limits.longest_description}"
    for row in rows:
        if len(row.title) > limits.longest_title:
            yield (
                f"рядок {row.number}: у Title знаків {len(row.title)}, а в пошуку здебільшого "
                f"видно до {limits.longest_title}"
            )
        length = len(row.description)
        if length and not limits.shortest_description <= length <= limits.longest_description:
            yield f"рядок {row.number}: у Description знаків {length}, а треба {lengths}"
        texts = " ".join((row.title, row.description, row.heading))
        for word in forbidden_words(texts, limits):
            yield f"рядок {row.number}: «{word}» адвокатові не можна писати про себе"
    yield from _twice("Title", ((row.number, row.title) for row in rows))
    yield from _twice("Description", ((row.number, row.description) for row in rows))


def _twice(name: str, values: Iterable[tuple[int, str]]) -> Iterator[str]:
    first: dict[str, int] = {}
    for number, value in values:
        if value and first.setdefault(value.casefold(), number) != number:
            yield f"рядки {first[value.casefold()]} і {number}: однаковий {name}"


def addresses(brief: Brief) -> list[str]:
    """What has to be visited to compare the site with it. An old address is on no page."""
    return [url for row in brief.rows for url in (row.page, row.target) if url]


def missing(row: Row, site: Site) -> list[str]:
    """What the page does not have yet."""
    return list(_redirect(row, site) if row.target else _texts(row, site))


def _redirect(row: Row, site: Site) -> Iterator[str]:
    answer = site.answers[row.page]
    if not answer.moved_to:
        yield "немає переадресації"
    elif answer.moved_to != row.target:
        yield f"переадресація веде на {site.path(answer.moved_to)}"
    elif answer.status not in {301, 308}:
        yield f"переадресація тимчасова ({answer.status}), а потрібна постійна (301)"
    elif row.target not in site.pages:
        yield f"сторінки {site.path(row.target)} немає"


def _texts(row: Row, site: Site) -> Iterator[str]:
    page = site.pages.get(row.page)
    if page is None:
        yield "сторінки ще немає"
        return
    if row.title and not _is_same(row.title, page.title):
        yield f"Title зараз «{page.title}»"
    if row.description and not _is_same(row.description, page.description):
        yield f"Description зараз «{page.description}»" if page.description else "немає Description"
    if row.heading and not any(_is_same(row.heading, heading) for heading in page.headings):
        yield f"H1 зараз «{'», «'.join(page.headings)}»" if page.headings else "немає H1"


def _is_same(one: str, other: str) -> bool:
    return _tidy(one.translate(_SAME)) == _tidy(other.translate(_SAME))


def _tidy(text: str) -> str:
    return " ".join(text.split())
