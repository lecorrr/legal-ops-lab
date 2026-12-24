"""Reads the list of people and says in plain words what is wrong with it."""

import json
import re
import tomllib
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from tasks.board import read_plan

DOMAIN = "fictio.test"

# Clients write to office@, other mail servers expect postmaster@ and abuse@, and the reports about
# forged mail go to dmarc@. The lab itself writes to it@, and people answer what site@ and crm@
# have sent them.
NEEDED_ADDRESSES = ("office", "postmaster", "abuse", "dmarc", "it", "site", "crm")

# Who has it gets the requests that fit no other practice, and is called the intake manager.
GENERAL_PRACTICE = "other"

SITE_ROLES = ("administrator", "editor", "author", "contributor")

# Accounts of programs, and the ones for emergencies.
RESERVED_LOGINS = (
    "admin", "assistant", "audit", "automation", "backup", "crm", "help", "news", "site", "system",
    "tasks", "watch", "website"
)  # fmt: skip

_CRM_SETUP = Path(__file__).parents[1] / "crm/module/Resources/setup"
_NAME = re.compile(r"[a-z][a-z0-9-]{1,30}")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class ListError(Exception):
    """The list has mistakes. The text has a line for each of them."""


@dataclass(frozen=True)
class Role:
    name: str = ""
    crm: str = ""
    site: str = ""
    board: str = ""


@dataclass(frozen=True)
class Person:
    login: str
    name: str
    role: Role
    email: str
    addresses: tuple[str, ...]
    practices: tuple[str, ...]
    equipment: tuple[str, ...]
    leaves: date | None
    successor: str

    @property
    def has_mailbox(self) -> bool:
        return self.email == ""

    @property
    def address(self) -> str:
        return self.email or f"{self.login}@{DOMAIN}"

    def is_here(self, today: date) -> bool:
        return self.leaves is None or today < self.leaves


@dataclass(frozen=True)
class Staff:
    people: tuple[Person, ...]
    today: date

    @property
    def here(self) -> list[Person]:
        return [person for person in self.people if person.is_here(self.today)]

    @property
    def gone(self) -> list[Person]:
        return [person for person in self.people if not person.is_here(self.today)]

    def find(self, login: str) -> Person | None:
        return next((person for person in self.people if person.login == login), None)

    def addresses_of(self, person: Person) -> tuple[str, ...]:
        """Which other addresses lead to them, with those of the colleagues they took over from."""
        inherited = (
            address
            for left in self._left_to(person)
            if left.has_mailbox
            for address in (left.login, *left.addresses)
        )
        return (*person.addresses, *inherited)

    def practices_of(self, person: Person) -> tuple[str, ...]:
        inherited = (practice for left in self._left_to(person) for practice in left.practices)
        return (*person.practices, *inherited)

    def _left_to(self, person: Person) -> list[Person]:
        return [left for left in self.gone if left.successor == person.login]


class _Section:
    """One [section] of the file, read field by field. What is wrong with it is collected."""

    def __init__(self, title: str, values: Any, mistakes: list[str]) -> None:
        self._title = title
        self._mistakes = mistakes
        self._values: dict[str, Any] = dict(values) if isinstance(values, dict) else {}
        if not isinstance(values, dict):
            self.complain("has to be a section of its own")

    def complain(self, text: str) -> None:
        self._mistakes.append(f"[{self._title}] {text}")

    def text(self, name: str) -> str:
        value = self._values.pop(name, "")
        if not isinstance(value, str):
            self.complain(f'"{name}" has to be text in quotation marks')
            return ""
        return value.strip()

    def texts(self, name: str) -> tuple[str, ...]:
        value = self._values.pop(name, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            self.complain(f'"{name}" has to be a list, such as ["one", "two"]')
            return ()
        return tuple(value)

    def day(self, name: str) -> date | None:
        value = self._values.pop(name, None)
        # For Python a date with a time is a date as well.
        if value is None or type(value) is date:
            return value
        self.complain(f'"{name}" has to be a day without quotation marks, such as 2027-01-15')
        return None

    def sections(self, name: str) -> dict[str, "_Section"]:
        """The sections under this one: for "people" these are [people.marta], [people.ostap]…"""
        value = self._values.pop(name, {})
        if not isinstance(value, dict):
            self.complain(f'"{name}" has to be a group of sections')
            return {}
        return {
            key: _Section(f"{name}.{key}", values, self._mistakes) for key, values in value.items()
        }

    def finish(self) -> None:
        for name in self._values:
            self.complain(f'does not know the field "{name}"')


def load(path: Path, today: date) -> Staff:
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ListError(f"{path}: {error}") from error

    mistakes: list[str] = []
    file = _Section(path.name, data, mistakes)
    roles = {name: _read_role(name, section) for name, section in file.sections("roles").items()}
    people = tuple(
        _read_person(login, section, roles) for login, section in file.sections("people").items()
    )
    file.finish()
    staff = Staff(people, today)
    mistakes += _contradictions(staff)

    if mistakes:
        raise ListError("\n".join(mistakes))
    return staff


def _known_to_the_crm(file: str, field: str) -> list[str]:
    records = json.loads((_CRM_SETUP / file).read_text(encoding="utf-8"))
    return [record[field] for record in records]


def _read_role(name: str, section: _Section) -> Role:
    role = Role(
        name, crm=section.text("crm"), site=section.text("site"), board=section.text("board")
    )
    crm_roles = ["admin", *_known_to_the_crm("roles.json", "name")]
    teams = read_plan().teams

    if role.crm and role.crm not in crm_roles:
        section.complain(f'the CRM has no role "{role.crm}". There are: {", ".join(crm_roles)}')
    if role.site and role.site not in SITE_ROLES:
        section.complain(f'the site has no role "{role.site}". There are: {", ".join(SITE_ROLES)}')
    if role.board and role.board not in teams:
        section.complain(f'the board has no team "{role.board}". There are: {", ".join(teams)}')
    section.finish()
    return role


def _read_person(login: str, section: _Section, roles: dict[str, Role]) -> Person:
    name = section.text("name")
    role = section.text("role")

    if not _NAME.fullmatch(login):
        section.complain("the name of the section is the login: small Latin letters and digits")
    if login in RESERVED_LOGINS:
        section.complain("a program or the account for emergencies has this login")
    if " " not in name:
        section.complain('"name" has to be a first and a last name')
    if role not in roles:
        section.complain(f'does not know the role "{role}". There are: {", ".join(roles)}')

    person = Person(
        login=login,
        name=name,
        role=roles.get(role, Role()),
        email=section.text("email"),
        addresses=section.texts("addresses"),
        practices=section.texts("practices"),
        equipment=section.texts("equipment"),
        leaves=section.day("leaves"),
        successor=section.text("successor"),
    )
    section.finish()
    return person


def _contradictions(staff: Staff) -> Iterator[str]:
    for person in staff.people:
        for mistake in (*_about_access(person), *_about_leaving(person, staff)):
            yield f"[people.{person.login}] {mistake}"

    yield from _about_addresses(staff)
    yield from _about_practices(staff)

    if not any(person.role.crm == "admin" for person in staff.here):
        yield "Nobody who is here is an administrator of the CRM"


def _about_access(person: Person) -> Iterator[str]:
    if person.practices and not person.role.crm:
        yield "has practices, and the role does not open the CRM"
    if person.has_mailbox:
        return
    if not _EMAIL.fullmatch(person.email) or person.email.endswith(f"@{DOMAIN}"):
        yield f'"{person.email}" is not an email outside the firm'
    if person.addresses:
        yield 'has an email outside the firm, so "addresses" would lead nowhere'
    if person.leaves is None:
        yield 'comes from outside, so "leaves" has to say until when'


def _about_leaving(person: Person, staff: Staff) -> Iterator[str]:
    if person.leaves is None:
        if person.successor:
            yield 'has a successor and no day in "leaves"'
        return
    if not person.successor:
        if person.has_mailbox or person.role.crm:
            yield 'needs a "successor", or nobody gets the mail and the matters'
        return

    successor = staff.find(person.successor)
    if successor is None or successor is person:
        yield f'the successor "{person.successor}" is not one of the colleagues'
        return
    if person in staff.gone and successor in staff.gone:
        yield f"the successor {successor.login} has left as well. Name somebody who is here"
    if person.has_mailbox and not successor.has_mailbox:
        yield f"the successor {successor.login} has no mailbox here"
    if person.role.crm and not successor.role.crm:
        yield f"the successor {successor.login} cannot open the CRM"


def _about_addresses(staff: Staff) -> Iterator[str]:
    readers: dict[str, list[str]] = {}
    for person in staff.people:
        for address in (person.login, *person.addresses) if person.has_mailbox else ():
            readers.setdefault(address, []).append(person.login)

    for address, logins in readers.items():
        if not _NAME.fullmatch(address):
            yield f'"{address}" is not a name for an address: write only what comes before the @'
        if len(logins) > 1:
            yield f"{address}@ leads to {' and '.join(logins)}, and it can be only one of them"

    for address in NEEDED_ADDRESSES:
        if address not in readers:
            yield f'Nobody reads {address}@. Add it to the "addresses" of somebody'


def _about_practices(staff: Staff) -> Iterator[str]:
    known = _known_to_the_crm("practice-areas.json", "code")
    lawyers = Counter(practice for person in staff.people for practice in person.practices)

    for practice, number in lawyers.items():
        if practice not in known:
            yield f'There is no practice "{practice}". There are: {", ".join(known)}'
        if number > 1:
            yield f'The practice "{practice}" has {number} lawyers, and new requests go to one'

    if GENERAL_PRACTICE not in lawyers:
        yield f'Nobody has the practice "{GENERAL_PRACTICE}", where all other requests go'
