"""When something is down, and what the administrator hears about it."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest

from watch.look import Seen
from watch.plan import Check
from watch.states import News, Outage, State, after, news

WELL, ILL = Seen(True, "Гаразд."), Seen(False, "Не гаразд.")
BEGIN = datetime(2026, 12, 24, 10, 0, tzinfo=UTC)
MINUTE = timedelta(minutes=1)


def check(id_: str, needs: str = "", kind: str = "page") -> Check:
    return Check(id_, id_.title(), kind, "", "", "", needs=needs)


@dataclass
class Morning:
    """One round a minute. Everything is well unless it is told to be ill."""

    checks: dict[str, Check]
    now: datetime = BEGIN
    states: dict[str, State] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.states = {id_: State() for id_ in self.checks}

    def round(self, *ill: str, looked_at: set[str] | None = None) -> News:
        self.now += MINUTE
        before, seen = dict(self.states), dict(self.states)
        for id_ in looked_at if looked_at is not None else self.checks:
            how = ILL if id_ in ill else WELL
            seen[id_] = after(self.states[id_], how, self.checks[id_], self.now)
        told, self.states = news(self.checks, before, seen, self.now)
        return told

    def rounds(self, number: int, *ill: str) -> list[News]:
        """Only the rounds that brought news."""
        return [
            told for told in (self.round(*ill) for _ in range(number)) if told != News([], [], [])
        ]


@pytest.fixture
def morning() -> Morning:
    """The site needs the edge, and the edge needs the domain."""
    chain = [check("domain"), check("edge", "domain"), check("site", "edge"), check("crm", "edge")]
    return Morning({each.id: each for each in [*chain, check("mail")]})


def test_the_third_failure_in_a_row_counts(morning: Morning) -> None:
    assert morning.rounds(2, "site") == []
    assert morning.rounds(5) == []
    first = morning.now + MINUTE
    assert morning.rounds(3, "site") == [News([Outage("site", first)], [], [])]
    assert morning.states["site"].is_down
    assert morning.rounds(10, "site") == []


def test_the_end_is_told_as_well(morning: Morning) -> None:
    morning.rounds(5, "site")
    began = morning.states["site"].failing_since
    assert morning.rounds(3) == [News([], [], [Outage("site", began or BEGIN)])]
    assert morning.states["site"] == State("Гаразд.")


def test_a_cause_is_told_once_with_all_that_it_takes_along(morning: Morning) -> None:
    [told] = morning.rounds(20, "edge", "site", "crm", "mail")
    assert [(outage.cause, outage.also) for outage in told.began] == [
        ("edge", ("site", "crm")),
        ("mail", ()),
    ]
    [end] = morning.rounds(2)
    assert [outage.cause for outage in end.ended] == ["edge", "site", "crm", "mail"]


def test_the_cause_may_be_noticed_later_than_the_rest(morning: Morning) -> None:
    morning.rounds(1, "site")
    [told] = morning.rounds(5, "edge", "site", "crm")
    assert [(outage.cause, outage.also) for outage in told.began] == [("edge", ("site", "crm"))]


def test_what_only_failed_as_a_consequence_is_told_when_it_stays_down(morning: Morning) -> None:
    morning.rounds(4, "edge", "site", "crm")
    [end, own] = morning.rounds(15, "crm")
    assert [outage.cause for outage in end.ended] == ["edge", "site"]
    assert [outage.cause for outage in own.began] == ["crm"]


def test_a_cause_that_was_none_does_not_hide_an_outage(morning: Morning) -> None:
    morning.rounds(2, "site")
    # A lost packet on the way to the edge, in the very round in which the site counts as down.
    assert morning.rounds(1, "site", "edge") == []
    [told] = morning.rounds(1, "site")
    assert [outage.cause for outage in told.began] == ["site"]


def test_somebody_is_reminded_every_four_hours(morning: Morning) -> None:
    told = morning.rounds(9 * 60, "edge", "site")
    assert [len(each.goes_on) for each in told] == [0, 1, 1]
    assert told[1].goes_on[0].cause == "edge"


def test_a_program_that_reports_a_fault_is_believed_at_once() -> None:
    morning = Morning({"backup": check("backup", kind="sign")})
    assert len(morning.round("backup").began) == 1


def test_what_was_not_looked_at_stays_as_it_was(morning: Morning) -> None:
    morning.rounds(3, "mail")
    before = morning.states["mail"]
    assert morning.round(looked_at={"site"}) == News([], [], [])
    assert morning.states["mail"] == before
