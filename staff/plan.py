"""Compares the accounts that the list wants with those that are there."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, fields
from datetime import datetime
from enum import Enum

from staff.people import Staff


@dataclass(frozen=True)
class Account:
    """An account in one system, as it is or as the list wants it.

    What a system does not have stays empty: the mail knows no roles, the website no practices.
    """

    login: str
    # None when a system has names and does not tell them.
    name: str | None = ""
    email: str = ""
    role: str = ""
    addresses: frozenset[str] = frozenset()
    practices: frozenset[str] = frozenset()
    has_second_step: bool = False
    # The list has no opinion about this one.
    last_sign_in: datetime | None = field(default=None, compare=False)


class Action(Enum):
    OPEN = "+"
    CHANGE = "~"
    CLOSE = "-"


@dataclass(frozen=True)
class Step:
    action: Action
    # As it will be. When it is closed, as it was.
    account: Account
    changes: tuple[str, ...] = ()
    successor: str = ""
    # Nobody has decided about an account that the list does not know, so a person has to.
    is_of_a_stranger: bool = False


def compare(
    wanted: Mapping[str, Account], found: Mapping[str, Account], staff: Staff
) -> list[Step]:
    """What to do so that the accounts are as the list wants them.

    What is closed comes last: by then the successor has an account and can take over.
    """
    steps = []

    for login, account in wanted.items():
        if login not in found:
            steps.append(Step(Action.OPEN, account))
        elif changes := tuple(_differences(found[login], account)):
            steps.append(Step(Action.CHANGE, account, changes))

    for login, account in found.items():
        if login not in wanted:
            person = staff.find(login)
            # Somebody can take over the matters and still have no account on the website.
            successor = person.successor if person and person.successor in wanted else ""
            steps.append(
                Step(Action.CLOSE, account, successor=successor, is_of_a_stranger=person is None)
            )

    return steps


def _differences(before: Account, after: Account) -> Iterator[str]:
    for attribute in fields(Account):
        old, new = getattr(before, attribute.name), getattr(after, attribute.name)
        if not attribute.compare or old is None or old == new:
            continue
        if attribute.name == "has_second_step":
            yield "a second step at sign-in" if new else "no second step at sign-in"
        elif isinstance(new, frozenset):
            yield attribute.name + "".join(
                [f" +{item}" for item in sorted(new - old)]
                + [f" -{item}" for item in sorted(old - new)]
            )
        else:
            yield f"{attribute.name} {old or 'nothing'} → {new}"
