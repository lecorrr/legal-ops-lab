"""How things are with a card, and what the audit says about it."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from tasks.audit.brief import Brief, Unreadable, missing
from tasks.audit.cards import Item
from tasks.audit.crawl import Site

# A card with more pages than that helps nobody. The rest comes when these are done.
MOST_ITEMS = 50

# So many lines of a comment people still read.
MOST_LINES = 10

ACCEPTED = "Перевірено, усе гаразд. Картку закрито."
GONE = "Перевірка цього більше не бачить. Картку закрито."


@dataclass(frozen=True)
class State:
    # The list of the card as it should be now, by address.
    items: Mapping[str, Item]
    # What is not done yet, a line for each page.
    wrong: Sequence[str]


def of_a_rule(before: Mapping[str, Item], problems: Mapping[str, str]) -> State:
    """What was repaired stays on the list as done."""
    repaired = {
        url: Item(item.text, is_open=False) for url, item in before.items() if url not in problems
    }
    found = {url: Item(text, is_open=True) for url, text in list(problems.items())[:MOST_ITEMS]}
    return State({**repaired, **found}, list(problems.values()))


def of_a_brief(card_url: str, name: str, brief: Brief | Unreadable, site: Site) -> State:
    """The list begins with the table itself, so that everybody sees which one counts."""
    if isinstance(brief, Unreadable):
        text = f"{name}: {brief}"
        return State({card_url: Item(text, is_open=True)}, [text])

    items = {card_url: Item(name, is_open=False)}
    wrong = []
    for row in brief.rows:
        lacks = missing(row, site)
        items[row.page] = Item(f"{site.path(row.page)}: {row.wants}", is_open=bool(lacks))
        if lacks:
            wrong.append(f"{site.path(row.page)}: {'; '.join(lacks)}")
    return State(items, wrong)


def not_yet(wrong: Sequence[str]) -> str:
    return f"Ще не все:\n\n{_lines(wrong)}"


def again(wrong: Sequence[str]) -> str:
    return f"Знову те саме:\n\n{_lines(wrong)}"


def about_the_table(name: str, brief: Brief | Unreadable) -> str:
    """For whoever has attached it."""
    if isinstance(brief, Unreadable):
        return (
            f"Не можу прочитати «{name}»: {brief}.\n\nУ першому рядку мають бути назви стовпців: "
            "Сторінка, а далі ті, що потрібні: Title, Description, H1, Переадресація на."
        )
    text = (
        f"Прочитано «{name}», сторінок: {len(brief.rows)}. Коли все буде на сайті, перетягніть "
        "картку в «На перевірці»."
    )
    return f"{text}\n\nГляньте ще раз:\n\n{_lines(brief.remarks)}" if brief.remarks else text


def _lines(texts: Sequence[str]) -> str:
    lines = [f"- {text}" for text in texts[:MOST_LINES]]
    if len(texts) > MOST_LINES:
        lines.append(f"- і ще: {len(texts) - MOST_LINES}")
    return "\n".join(lines)
