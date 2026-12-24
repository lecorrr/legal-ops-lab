"""Puts plans and accounts into words."""

from collections.abc import Collection, Iterator, Mapping, Sequence
from datetime import datetime

from staff.people import Person, Staff
from staff.plan import Account, Action, Step
from staff.systems import System

type Plan = Sequence[tuple[System, Sequence[Step]]]
type Found = Sequence[tuple[System, Mapping[str, Account]]]


def plan_in_words(plan: Plan, staff: Staff) -> Iterator[str]:
    """Person by person, in the order of the list, and then everybody who is not on it."""
    logins = [person.login for person in staff.people]
    strangers = [step.account.login for _, steps in plan for step in steps]

    for login in dict.fromkeys(logins + strangers):
        lines = [
            f"  {step.action.value} {system.title:8} {_step_in_words(step, system)}"
            for system, steps in plan
            for step in steps
            if step.account.login == login
        ]
        if lines:
            yield _heading(login, staff)
            yield from lines


def _heading(login: str, staff: Staff) -> str:
    person = staff.find(login)
    if person is None:
        return f"{login}, who is not on the list"
    if person.leaves and not person.is_here(staff.today):
        return f"{person.name} ({login}), gone since {person.leaves}"
    return f"{person.name} ({login})"


def _step_in_words(step: Step, system: System) -> str:
    match step.action:
        case Action.OPEN:
            return _account_in_words(step.account)
        case Action.CHANGE:
            return ", ".join(step.changes)
        case Action.CLOSE:
            return f"close, {step.successor or system.default_heir} gets {system.estate}"


def _account_in_words(account: Account) -> str:
    parts = [account.role] if account.role else [f"{account.login}@"]
    parts += [f"{address}@" for address in sorted(account.addresses)]
    parts += sorted(account.practices)
    if account.role and not account.has_second_step:
        parts.append("a password alone opens it")
    return ", ".join(parts)


def work_by_hand(plan: Plan, staff: Staff, untold: Collection[str]) -> Iterator[str]:
    """What the program cannot do itself when somebody comes or goes.

    "untold" are the logins whose mail password lies there and waits to be told.
    """
    for person in staff.people:
        opened, closed = (
            [
                system.title
                for system, steps in plan
                for step in steps
                if step.action is action and step.account.login == person.login
            ]
            for action in (Action.OPEN, Action.CLOSE)
        )
        invitations = [title for title in opened if title != "mail"]

        if opened and person.login in untold:
            yield f"{person.name}: tell them the password in secrets/mail/{person.login}"
        if invitations:
            yield f"{person.name}: the {' and the '.join(invitations)} wrote to {person.address}"
        # A colleague who has been here gets another account, and has the equipment already.
        if person.equipment and ("mail" in opened or (opened and not person.has_mailbox)):
            yield f"{person.name}: hand over {', '.join(person.equipment)}"
        if closed and person.equipment and person in staff.gone:
            yield f"{person.name}: take back {', '.join(person.equipment)}"


def access_in_words(found: Found, staff: Staff) -> Iterator[str]:
    """Who can open what at this moment, whether the list wants it or not."""
    for person in staff.people:
        lines = [
            _access_line(system, accounts[person.login])
            for system, accounts in found
            if person.login in accounts
        ]
        if lines or person in staff.here:
            yield f"{person.name} ({person.login}), {_position(person, staff)}"
            yield from lines or ["  no access"]
            yield ""

    known = {person.login for person in staff.people}
    for heading, is_technical in (("Programs and emergencies", True), ("Not on the list", False)):
        lines = [
            _access_line(system, account, note=system.technical.get(login, ""))
            for system, accounts in found
            for login, account in accounts.items()
            if login not in known and (login in system.technical) is is_technical
        ]
        if lines:
            yield heading
            yield from lines
            yield ""


def _position(person: Person, staff: Staff) -> str:
    if person.leaves is None:
        return person.role.name
    if person.is_here(staff.today):
        return f"{person.role.name}, until {person.leaves}"
    return f"gone since {person.leaves}"


def _access_line(system: System, account: Account, note: str | None = None) -> str:
    if note is None:
        what = _account_in_words(account)
    else:
        what = f"{account.login}, {note or account.role or 'no role'}"
    seen = f"; {_last_sign_in(account.last_sign_in)}" if system.tells_sign_ins else ""
    return f"  {system.title:8} {what}{seen}"


def _last_sign_in(time: datetime | None) -> str:
    return f"last seen {time.astimezone():%Y-%m-%d %H:%M}" if time else "not seen yet"
