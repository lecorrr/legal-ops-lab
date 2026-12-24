"""One round of the audit: looks at the site and brings the board up to date."""

import tomllib
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, fields, replace
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from tasks.audit import review
from tasks.audit.brief import Brief, Unreadable, addresses, is_brief, read_brief
from tasks.audit.cards import Attachment, Card, Cards
from tasks.audit.crawl import Site
from tasks.audit.rules import RULES, Limits

FIRM_TIME = ZoneInfo("Europe/Kyiv")
RULE_BOOK = Path(__file__).with_name("rules.toml")
END_OF_WORK = time(18, tzinfo=FIRM_TIME)
SATURDAY = 5


@dataclass(frozen=True)
class Rule:
    title: str
    team: str
    days: int
    text: str
    # Pages that are as they should be.
    exceptions: frozenset[str]


@dataclass(frozen=True)
class Book:
    """What rules.toml says."""

    limits: Limits
    rules: Mapping[str, Rule]


def read_rules(path: Path = RULE_BOOK) -> Book:
    sections = tomllib.loads(path.read_text(encoding="utf-8"))
    values = sections.pop("limits")
    limits = Limits(**{**values, "promises": tuple(values["promises"])})
    if sections.keys() != RULES.keys():
        different = ", ".join(sorted(sections.keys() ^ RULES.keys()))
        raise ValueError(f"{path}: only here or only in rules.py: {different}")
    numbers = {field.name: getattr(limits, field.name) for field in fields(Limits)}
    return Book(
        limits,
        {
            name: Rule(
                title=section["title"],
                team=section["team"],
                days=section["days"],
                text=_unwrapped(section["text"]).format(**numbers),
                exceptions=frozenset(section.get("except", ())),
            )
            for name, section in sections.items()
        },
    )


def _unwrapped(text: str) -> str:
    """With a line for each paragraph. The task manager would keep the ends of the lines."""
    return "\n\n".join(" ".join(paragraph.split()) for paragraph in text.split("\n\n"))


type Problems = Mapping[str, Mapping[str, str]]


def find_problems(site: Site, book: Book) -> Problems:
    """What is wrong, by rule and then by page."""
    found: dict[str, dict[str, str]] = {}
    for name, rule in book.rules.items():
        texts: dict[str, list[str]] = {}
        for url, text in RULES[name](site, book.limits):
            if site.path(url) not in rule.exceptions:
                texts.setdefault(url, []).append(text)
        found[name] = {url: f"{site.path(url)}: {'; '.join(lines)}" for url, lines in texts.items()}
    return found


@dataclass
class Work:
    cards: Cards
    book: Book
    home: str
    # Looks at the site, and at some addresses more that nothing may lead to.
    visit: Callable[[Iterable[str]], Site]
    # The people of a team, by the number of their account.
    members: Callable[[str], Sequence[int]]
    now: Callable[[], datetime] = lambda: datetime.now(FIRM_TIME)

    def look(self, *, at_everything: bool) -> list[str]:
        """Does what there is to do and tells about it, a line for each card.

        At everything means the whole site and all cards, once a night. In between, somebody
        waits for an answer: a card is said to be done, or a new table lies on one."""
        cards = self.cards.load()
        new = [card for card in cards if self._has_new_table(card)]
        said_done = [card for card in cards if self._is_said_done(card) and card not in new]
        if not (at_everything or new or said_done):
            return []

        others = (
            [card for card in cards if card.source and not card.is_done] if at_everything else []
        )
        others = [card for card in others if card not in new and card not in said_done]
        briefs = {
            card.number: self._read(card)
            for card in (*new, *said_done, *others)
            if card in new or card.source.startswith("brief:")
        }
        site = self.visit(
            url for brief in briefs.values() if isinstance(brief, Brief) for url in addresses(brief)
        )
        problems = find_problems(site, self.book)

        def state_of(card: Card) -> review.State:
            if card.number not in briefs:
                pages = problems.get(card.source.removeprefix("rule:"), {})
                return review.of_a_rule(card.items, pages)
            return review.of_a_brief(card.url, _table(card).name, briefs[card.number], site)

        lines = [self._take(card, briefs[card.number], state_of(card)) for card in new]
        lines += [self._accept(card, state_of(card)) for card in said_done]
        lines += [self._notice(card, state_of(card)) for card in others]
        if at_everything:
            open_now = {card.source for card in (*said_done, *others)}
            closed = {card.source: card for card in reversed(cards) if card.is_done}
            for name, pages in problems.items():
                source = f"rule:{name}"
                if pages and source not in open_now:
                    lines.append(
                        self._begin(source, self.book.rules[name], pages, closed.get(source))
                    )
        return [line for line in lines if line]

    def _is_said_done(self, card: Card) -> bool:
        """In the column for it, or closed by somebody although nobody has seen that it is done."""
        is_unseen = card.is_done and any(item.is_open for item in card.items.values())
        return bool(card.source) and (card.column == self.cards.in_review or is_unseen)

    def _has_new_table(self, card: Card) -> bool:
        if card.is_done or card.source.startswith("rule:"):
            return False
        return is_with_table(card) and card.source != f"brief:{_table(card).number}"

    def _read(self, card: Card) -> Brief | Unreadable:
        table = _table(card)
        try:
            return read_brief(
                table.name, self.cards.fetch(card, table), self.home, self.book.limits
            )
        except Unreadable as reason:
            return reason

    def _take(self, card: Card, brief: Brief | Unreadable, state: review.State) -> str:
        """A new table: it becomes the list of the card."""
        if card.source:
            self.cards.forget_items(card)
        table = _table(card)
        card = replace(card, source=f"brief:{table.number}", items={})
        self.cards.write_items(card, state.items)
        self.cards.comment(card, review.about_the_table(table.name, brief))
        return f"{card.label} has a table: {table.name}"

    def _accept(self, card: Card, state: review.State) -> str:
        self.cards.write_items(card, state.items)
        if state.wrong:
            self.cards.comment(card, review.not_yet(state.wrong))
            self.cards.move(card, self.cards.in_work)
            return f"{card.label} is not done yet: {card.title}"
        self.cards.comment(card, review.ACCEPTED)
        self.cards.move(card, self.cards.done)
        return f"{card.label} is accepted: {card.title}"

    def _notice(self, card: Card, state: review.State) -> str:
        """Nobody has said anything about this card."""
        self.cards.write_items(card, state.items)
        if not state.wrong:
            self.cards.comment(card, review.GONE)
            self.cards.move(card, self.cards.done)
            return f"{card.label} is done without a word: {card.title}"
        rule = self.book.rules.get(card.source.removeprefix("rule:"))
        if rule and not card.assignees:
            self.cards.assign(card, self.members(rule.team))
        return ""

    def _begin(self, source: str, rule: Rule, pages: Mapping[str, str], closed: Card | None) -> str:
        """A problem that has no open card. If it had one not long ago, that one opens again."""
        state = review.of_a_rule(closed.items if closed else {}, pages)
        if closed:
            self.cards.write_items(closed, state.items)
            self.cards.comment(closed, review.again(state.wrong))
            self.cards.set_due(closed, self._due(rule.days))
            self.cards.move(closed, self.cards.queue)
            return f"{closed.label} is open again: {rule.title}"
        due, people = self._due(rule.days), self.members(rule.team)
        card = self.cards.create(rule.title, rule.text, due, people, source)
        self.cards.write_items(card, state.items)
        return f"{card.label} is new, for {rule.team}: {rule.title}"

    def _due(self, days: int) -> datetime:
        """The evening of that day, or of the Monday after it."""
        day = self.now().date() + timedelta(days=days)
        while day.weekday() >= SATURDAY:
            day += timedelta(days=1)
        return datetime.combine(day, END_OF_WORK)


def is_with_table(card: Card) -> bool:
    return any(is_brief(attachment.name) for attachment in card.attachments)


def _table(card: Card) -> Attachment:
    """The newest one counts."""
    return max(
        (attachment for attachment in card.attachments if is_brief(attachment.name)),
        key=lambda attachment: attachment.number,
    )
