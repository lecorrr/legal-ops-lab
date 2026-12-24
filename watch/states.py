"""When something counts as down, and what there is to tell about it. No clock, no network."""

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta

from watch.look import Seen
from watch.plan import Check

# One failure can be a restart or a lost packet. A program that says itself that something is wrong,
# or says nothing for too long, needs no second opinion.
FAILURES = 3
REMIND_AFTER = timedelta(hours=4)

# So much time has something to recover after its cause has gone, before it is a story of its own.
GRACE = timedelta(minutes=10)

# Nothing is known yet: nobody has looked, or the program has said nothing since it was installed.
NOT_SEEN, NOT_HEARD = "Ще не перевірено.", "Ще не озивалося."


@dataclass(frozen=True)
class State:
    words: str = NOT_SEEN
    failures: int = 0
    # Since the first failure in a row.
    failing_since: datetime | None = None
    is_down: bool = False
    # The first thing in the row of needs that fails as well, or itself, and since when it is that.
    cause: str = ""
    cause_since: datetime | None = None
    # When somebody has heard of it for the last time, by itself or as a consequence.
    told_at: datetime | None = None
    told_alone: bool = False


@dataclass(frozen=True)
class Outage:
    """One cause, and what does not work because of it."""

    cause: str
    since: datetime
    also: tuple[str, ...] = ()


@dataclass(frozen=True)
class News:
    began: Sequence[Outage] = ()
    goes_on: Sequence[Outage] = ()
    ended: Sequence[Outage] = ()


def after(state: State, seen: Seen, check: Check, now: datetime) -> State:
    if seen.is_well:
        return State(seen.words)
    failures = state.failures + 1
    return replace(
        state,
        words=seen.words,
        failures=failures,
        failing_since=state.failing_since or now,
        is_down=failures >= (1 if check.kind == "sign" else FAILURES),
    )


def news(
    checks: Mapping[str, Check],
    before: Mapping[str, State],
    now_states: Mapping[str, State],
    now: datetime,
) -> tuple[News, dict[str, State]]:
    """What to tell, and the states with a note of what has been told."""
    states = dict(_with_causes(checks, now_states, now))
    began = []
    for id_, state in states.items():
        if state.is_down and state.cause == id_ and not state.told_alone and _is_due(state, now):
            also = [each for each, other in states.items() if other.is_down and other.cause == id_]
            also.remove(id_)
            began.append(Outage(id_, state.failing_since or now, tuple(also)))

    causes = {outage.cause for outage in began}
    goes_on = [
        Outage(id_, state.failing_since or now)
        for id_, state in states.items()
        if state.told_alone and state.told_at and now - state.told_at >= REMIND_AFTER
    ]
    causes |= {outage.cause for outage in goes_on}
    for id_, state in states.items():
        if id_ in causes:
            states[id_] = replace(state, told_at=now, told_alone=True)
        elif state.is_down and states[state.cause].is_down and not state.told_at:
            # Whoever has heard of the cause has heard enough.
            states[id_] = replace(state, told_at=now)

    ended = [
        Outage(id_, old.failing_since or now)
        for id_, old in before.items()
        if id_ in states and old.told_at and not states[id_].is_down
    ]
    return News(began, goes_on, ended), states


def _is_due(state: State, now: datetime) -> bool:
    """At once, unless it has been told as a consequence of something that works again."""
    return state.told_at is None or now - (state.cause_since or now) >= GRACE


def _with_causes(
    checks: Mapping[str, Check], states: Mapping[str, State], now: datetime
) -> Iterator[tuple[str, State]]:
    for id_ in checks:
        state, cause = states[id_], _cause(checks, states, id_)
        if state.failures and state.cause != cause:
            state = replace(state, cause=cause, cause_since=now)
        yield id_, state


def _cause(checks: Mapping[str, Check], states: Mapping[str, State], id_: str) -> str:
    cause, needed = id_, checks[id_].needs
    while needed:
        if states[needed].failures:
            cause = needed
        needed = checks[needed].needs
    return cause
