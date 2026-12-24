"""What happens to the cards when the audit has looked at the site."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta

import pytest

from sites import GOOD, HOME, html, page, url, visit
from tasks.audit.cards import Attachment, Card, Cards, Item
from tasks.audit.crawl import Answer, Site
from tasks.audit.work import FIRM_TIME, Work, read_rules

NOW = datetime(2026, 12, 24, 3, tzinfo=FIRM_TIME)
QUEUE, IN_WORK, IN_REVIEW, DONE = "Черга", "У роботі", "На перевірці", "Зроблено"
SHORT = page(html("/contacts/", "Контакти фірми", words="Пишіть нам."))
WITH_A_LINK = page(
    html("/contacts/", "Контакти фірми").replace("</main>", '<a href="/old/">Сюди</a></main>')
)


@dataclass
class FakeBoard(Cards):
    """Keeps the cards in memory and moves them as the task manager does."""

    queue: str = QUEUE
    in_work: str = IN_WORK
    in_review: str = IN_REVIEW
    done: str = DONE
    cards: dict[int, Card] = field(default_factory=dict)
    comments: list[str] = field(default_factory=list)
    files: dict[int, bytes] = field(default_factory=dict)

    def load(self) -> list[Card]:
        return sorted(self.cards.values(), key=lambda card: -card.number)

    def put(self, **values: object) -> Card:
        """A card that somebody has written."""
        number = len(self.cards) + 1
        start = Card(number, f"WEB-{number}", "Картка", f"https://tasks/{number}", QUEUE)
        self.cards[number] = replace(start, **values)  # type: ignore[arg-type]
        return self.cards[number]

    def create(
        self, title: str, text: str, due: datetime, assignees: Iterable[int], source: str
    ) -> Card:
        assert text
        assert "\n" not in text.replace("\n\n", "")
        people = tuple(str(number) for number in assignees)
        return self.put(title=title, due=due, assignees=people, source=source)

    def write_items(self, card: Card, items: Mapping[str, Item]) -> None:
        now = self.cards[card.number]
        self.cards[card.number] = replace(now, source=card.source, items={**now.items, **items})

    def forget_items(self, card: Card) -> None:
        self.cards[card.number] = replace(self.cards[card.number], source="", items={})

    def comment(self, card: Card, text: str) -> None:
        self.comments.append(f"{card.label}: {text}")

    def move(self, card: Card, column: str) -> None:
        is_done = column == DONE
        self.cards[card.number] = replace(
            self.cards[card.number],
            column=column,
            is_done=is_done,
            done_at=NOW if is_done else None,
        )

    def set_due(self, card: Card, due: datetime) -> None:
        self.cards[card.number] = replace(self.cards[card.number], due=due)

    def assign(self, card: Card, assignees: Iterable[int]) -> None:
        people = tuple(str(number) for number in assignees)
        self.cards[card.number] = replace(self.cards[card.number], assignees=people)

    def fetch(self, card: Card, attachment: Attachment) -> bytes:
        assert attachment in card.attachments
        return self.files[attachment.number]


class Lab:
    """The board, and a site that can be changed."""

    def __init__(self) -> None:
        self.board = FakeBoard()
        self.site: dict[str, Answer] = dict(GOOD)
        self.visits = 0
        self.teams = {"SEO": [7], "Розробка": [8]}
        self._work = Work(
            self.board,
            read_rules(),
            HOME,
            self._visit,
            lambda team: self.teams.get(team, []),
            lambda: NOW,
        )

    def _visit(self, also: Iterable[str]) -> Site:
        self.visits += 1
        return visit(self.site, *(address.removeprefix(HOME[:-1]) for address in also))

    def by_night(self) -> list[str]:
        return self._work.look(at_everything=True)

    def by_day(self) -> list[str]:
        return self._work.look(at_everything=False)

    def card(self, number: int = 1) -> Card:
        return self.board.cards[number]


@pytest.fixture
def lab() -> Lab:
    return Lab()


@pytest.fixture
def broken(lab: Lab) -> Lab:
    """The audit has found a broken link and written a card."""
    lab.site["/contacts/"] = WITH_A_LINK
    lab.by_night()
    return lab


def test_a_problem_becomes_a_card_for_its_team(broken: Lab) -> None:
    card = broken.card()
    assert (card.column, card.source, card.assignees) == (QUEUE, "rule:broken-links", ("7",))
    assert card.items == {
        url("/contacts/"): Item("/contacts/: веде на /old/, а там помилка 404", is_open=True)
    }
    # Three days after Thursday is Sunday.
    assert card.due == datetime(2026, 12, 28, 18, tzinfo=FIRM_TIME)
    assert broken.by_night() == []
    assert len(broken.board.cards) == 1


def test_by_day_the_site_is_left_alone_when_nobody_waits(broken: Lab) -> None:
    visits = broken.visits
    assert broken.by_day() == []
    assert broken.visits == visits


def test_what_is_done_is_accepted(broken: Lab) -> None:
    broken.site["/contacts/"] = GOOD["/contacts/"]
    broken.board.move(broken.card(), IN_REVIEW)
    assert broken.by_day() == ["WEB-1 is accepted: Посилання ведуть на сторінки, яких немає"]
    assert broken.card().column == DONE
    assert [item.is_open for item in broken.card().items.values()] == [False]
    assert broken.board.comments == ["WEB-1: Перевірено, усе гаразд. Картку закрито."]
    assert broken.by_day() == broken.by_night() == []


@pytest.mark.parametrize("column", [IN_REVIEW, DONE])
def test_what_is_not_done_goes_back_with_the_reason(broken: Lab, column: str) -> None:
    """Also when somebody closes the card by hand."""
    broken.board.move(broken.card(), column)
    assert broken.by_day() == ["WEB-1 is not done yet: Посилання ведуть на сторінки, яких немає"]
    assert (broken.card().column, broken.card().is_done) == (IN_WORK, False)
    reason = "WEB-1: Ще не все:\n\n- /contacts/: веде на /old/, а там помилка 404"
    assert broken.board.comments == [reason]
    assert broken.by_day() == []


def test_a_closed_card_that_is_not_done_is_opened_only_once_a_night(broken: Lab) -> None:
    broken.board.move(broken.card(), DONE)
    broken.by_night()
    assert broken.card().column == IN_WORK
    assert len(broken.board.comments) == 1


def test_a_card_whose_problem_is_gone_is_closed_without_a_word_from_anybody(broken: Lab) -> None:
    broken.site["/contacts/"] = GOOD["/contacts/"]
    broken.by_night()
    assert broken.card().column == DONE
    assert broken.board.comments == ["WEB-1: Перевірка цього більше не бачить. Картку закрито."]


def test_the_list_of_a_card_follows_the_site(broken: Lab) -> None:
    broken.site["/contacts/"] = GOOD["/contacts/"]
    broken.site["/"] = page(
        html("/", "Юридична фірма").replace("</main>", '<a href="/x/">Ні</a></main>')
    )
    broken.by_night()
    assert broken.card().column == QUEUE
    states = {address: item.is_open for address, item in broken.card().items.items()}
    assert states == {url("/contacts/"): False, HOME: True}


def test_a_problem_that_comes_back_opens_its_card_again(broken: Lab) -> None:
    broken.site["/contacts/"] = GOOD["/contacts/"]
    broken.by_night()
    broken.site["/contacts/"] = WITH_A_LINK
    broken.board.set_due(broken.card(), NOW - timedelta(days=9))
    assert broken.by_night() == ["WEB-1 is open again: Посилання ведуть на сторінки, яких немає"]
    assert (len(broken.board.cards), broken.card().column) == (1, QUEUE)
    assert broken.card().due == datetime(2026, 12, 28, 18, tzinfo=FIRM_TIME)
    assert broken.board.comments[-1].startswith("WEB-1: Знову те саме:")


def test_a_card_that_nobody_had_gets_the_next_one_who_joins(lab: Lab) -> None:
    lab.teams["SEO"] = []
    lab.site["/contacts/"] = SHORT
    lab.by_night()
    cards = lab.board.load()
    assert {card.assignees for card in cards} == {()}
    lab.teams["SEO"] = [9]
    lab.by_night()
    assert {card.assignees for card in lab.board.load()} == {("9",)}


def test_a_card_of_a_rule_that_is_gone_is_closed(lab: Lab) -> None:
    lab.board.put(source="rule:from-long-ago", items={HOME: Item("щось", is_open=True)})
    lab.by_night()
    assert lab.card().is_done


def test_cards_that_people_write_for_each_other_are_theirs(lab: Lab) -> None:
    for column in (QUEUE, IN_REVIEW):
        lab.board.put(column=column)
    lab.board.put(column=DONE, is_done=True)
    before = dict(lab.board.cards)
    assert lab.by_day() == lab.by_night() == []
    assert lab.board.cards == before
    assert lab.board.comments == []


TABLE = "Сторінка;Title\n/contacts/;Де нас знайти\n/en/;Law firm\n"


@pytest.fixture
def with_a_table(lab: Lab) -> Lab:
    lab.board.files[17] = TABLE.encode()
    lab.board.put(attachments=(Attachment(17, "ТЗ.csv"), Attachment(12, "ТЗ старе.csv")))
    lab.by_day()
    return lab


def test_a_table_becomes_the_list_of_its_card(with_a_table: Lab) -> None:
    card = with_a_table.card()
    assert (card.source, card.column) == ("brief:17", QUEUE)
    assert card.items == {
        card.url: Item("ТЗ.csv", is_open=False),
        url("/contacts/"): Item("/contacts/: Title", is_open=True),
        url("/en/"): Item("/en/: Title", is_open=False),
    }
    assert with_a_table.board.comments == [
        "WEB-1: Прочитано «ТЗ.csv», сторінок: 2. Коли все буде на сайті, перетягніть картку в "
        "«На перевірці»."
    ]
    assert with_a_table.by_day() == []


def test_a_brief_is_accepted_when_the_site_is_as_it_says(with_a_table: Lab) -> None:
    lab = with_a_table
    lab.board.move(lab.card(), IN_REVIEW)
    lab.by_day()
    assert lab.card().column == IN_WORK
    reason = "WEB-1: Ще не все:\n\n- /contacts/: Title зараз «Контакти фірми»"
    assert lab.board.comments[-1] == reason
    lab.site["/contacts/"] = page(html("/contacts/", "Де нас знайти"))
    lab.board.move(lab.card(), IN_REVIEW)
    lab.by_day()
    assert lab.card().column == DONE
    # What happens to the pages after that is the business of another brief.
    lab.site["/contacts/"] = page(html("/contacts/", "Контакти фірми"))
    assert lab.by_night() == []


def test_a_new_table_takes_the_place_of_the_old_one(with_a_table: Lab) -> None:
    lab = with_a_table
    lab.board.files[18] = "Сторінка;H1\n/;Юридична фірма\n".encode()
    attachments = (*lab.card().attachments, Attachment(18, "ТЗ 2.csv"))
    lab.board.cards[1] = replace(lab.card(), attachments=attachments, column=IN_REVIEW)
    assert lab.by_day() == ["WEB-1 has a table: ТЗ 2.csv"]
    assert (lab.card().source, len(lab.card().items)) == ("brief:18", 2)
    assert lab.by_day() == ["WEB-1 is accepted: Картка"]


def test_a_table_that_cannot_be_read_is_said_once(lab: Lab) -> None:
    lab.board.files[17] = "Page;Title\n/contacts/;Де нас знайти\n".encode()
    lab.board.put(attachments=(Attachment(17, "ТЗ.csv"),))
    lab.by_day()
    assert lab.by_day() == []
    [comment] = lab.board.comments
    assert comment.startswith("WEB-1: Не можу прочитати «ТЗ.csv»: у першому рядку немає стовпця")
    lab.board.move(lab.card(), IN_REVIEW)
    lab.by_day()
    assert lab.card().column == IN_WORK


def test_a_table_on_a_card_of_the_audit_is_only_an_attachment(broken: Lab) -> None:
    broken.board.files[17] = TABLE.encode()
    attachments = (Attachment(17, "ТЗ.csv"),)
    broken.board.cards[1] = replace(broken.card(), attachments=attachments)
    assert broken.by_day() == broken.by_night() == []
    assert broken.card().source == "rule:broken-links"
