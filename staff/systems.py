"""The systems where people have accounts. Each is asked and changed through its container."""

import json
import os
import secrets
import subprocess
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from staff.people import Person, Staff
from staff.plan import Account, Action, Step

ROOT = Path(__file__).parents[1]

# A new mailbox has nobody who could get a link, so its password is told to its owner. The tests
# keep the passwords of their own people apart.
PASSWORDS = Path(os.environ.get("MAIL_PASSWORDS", ROOT / "secrets/mail"))

# Without the letters and digits that are taken for each other when somebody reads them out.
_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"


class LabError(Exception):
    """The lab did not do what it was asked for."""


class System(Protocol):
    @property
    def title(self) -> str: ...

    @property
    def estate(self) -> str:
        """What somebody who leaves has here, and a colleague takes over."""

    @property
    def default_heir(self) -> str:
        """Who takes it over when the list does not say."""

    @property
    def technical(self) -> Mapping[str, str]:
        """The accounts of programs and for emergencies: the login, and what it is for."""

    @property
    def tells_sign_ins(self) -> bool:
        """Whether it knows when somebody was there for the last time."""

    def wanted(self, staff: Staff) -> dict[str, Account]:
        """The accounts that the list asks for, by login."""

    def found(self) -> dict[str, Account]:
        """The accounts that are there, the technical ones too, by login."""

    def carry_out(self, steps: Sequence[Step]) -> Iterator[str]:
        """Does what the plan says and tells what else is worth knowing."""

    def renew(self, login: str) -> None:
        """Ends the sessions and the password of an account, and starts it anew."""


def _run(*command: str, given: str = "") -> str:
    """Runs a command in a container: first the service and its options, then the command."""
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", *command],
        cwd=ROOT,
        input=given,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode != 0:
        reason = (result.stderr.strip() or result.stdout.strip()).removeprefix("Error: ")
        if "is not running" in reason or "no such service" in reason:
            reason += "\nThe lab has to run for this: make up"
        raise LabError(f"{' '.join(command)}\n{reason}")
    return result.stdout


class Mail:
    title = "mail"
    estate = "the mailbox"
    default_heir = "nobody"
    technical: Mapping[str, str] = {}
    tells_sign_ins = True

    def wanted(self, staff: Staff) -> dict[str, Account]:
        return {
            person.login: Account(person.login, addresses=frozenset(staff.addresses_of(person)))
            for person in staff.here
            if person.has_mailbox
        }

    def found(self) -> dict[str, Account]:
        accounts, _, sign_ins = _run("mailboxes", "accounts", "list").partition("---\n")
        times = dict(line.split() for line in sign_ins.splitlines())
        found = {}
        for line in accounts.splitlines():
            login, *addresses = line.split()
            time = times.get(login)
            found[login] = Account(
                login,
                addresses=frozenset(addresses),
                last_sign_in=datetime.fromtimestamp(int(time), UTC) if time else None,
            )
        return found

    def carry_out(self, steps: Sequence[Step]) -> Iterator[str]:
        accounts = self.found()
        for step in steps:
            login = step.account.login
            if step.action is Action.CLOSE:
                del accounts[login]
                (PASSWORDS / login).unlink(missing_ok=True)
                continue
            accounts[login] = step.account
            if step.action is Action.OPEN:
                self._set_password(login)

        # All at once: an address that moves to a colleague is never without an owner.
        lines = [f"{login} {' '.join(sorted(a.addresses))}\n" for login, a in accounts.items()]
        _run("mailboxes", "accounts", "install", given="".join(lines))
        _run("smtp", "sh", "-c", "accounts addresses && postfix reload")
        return iter(())

    def renew(self, login: str) -> None:
        (PASSWORDS / login).unlink(missing_ok=True)
        self._set_password(login)

    def _set_password(self, login: str) -> None:
        """Takes the password that is noted for this mailbox, or notes a new one."""
        file = PASSWORDS / login
        # A power cut can leave an empty file.
        password = file.read_text(encoding="utf-8").strip() if file.exists() else ""
        if not password:
            groups = ("".join(secrets.choice(_ALPHABET) for _ in range(5)) for _ in range(4))
            password = "-".join(groups)
            PASSWORDS.mkdir(mode=0o700, parents=True, exist_ok=True)
            file.touch(mode=0o600)
            file.write_text(password + "\n", encoding="utf-8")
        _run("mailboxes", "accounts", "password", login, given=password + "\n")


@dataclass(frozen=True)
class Application:
    """A system with a command of our own that takes and gives JSON."""

    title: str
    estate: str
    default_heir: str
    technical: Mapping[str, str]
    command: tuple[str, ...]
    account_of: Callable[[Person, Staff], Account | None]
    tells_sign_ins: bool = True

    def wanted(self, staff: Staff) -> dict[str, Account]:
        accounts = (self.account_of(person, staff) for person in staff.here)
        return {account.login: account for account in accounts if account}

    def found(self) -> dict[str, Account]:
        records: list[dict[str, Any]] = json.loads(_run(*self.command, "list"))
        return {record["login"]: _account_from(record) for record in records}

    def carry_out(self, steps: Sequence[Step]) -> Iterator[str]:
        for step in steps:
            account = step.account
            if step.action is not Action.CLOSE:
                self._call(
                    "save",
                    login=account.login,
                    name=account.name,
                    email=account.email,
                    role=account.role,
                    practices=sorted(account.practices),
                )
                continue
            moved = json.loads(self._call("close", login=account.login, successor=step.successor))
            if moved:
                yield f"{account.login} handed over {_in_words(moved)}"

    def renew(self, login: str) -> None:
        self._call("invite", login=login)

    def _call(self, action: str, **data: str | list[str] | None) -> str:
        return _run(*self.command, action, given=json.dumps(data) + "\n")


def _account_from(record: dict[str, Any]) -> Account:
    """The board tells no names, and it knows no second step."""
    time = record.get("last_sign_in")
    return Account(
        login=record["login"],
        name=record.get("name"),
        email=record["email"],
        role=record["role"],
        practices=frozenset(record.get("practices", ())),
        has_second_step=record.get("has_second_step", False),
        last_sign_in=datetime.fromisoformat(time).replace(tzinfo=UTC) if time else None,
    )


def _in_words(moved: dict[str, int] | int) -> str:
    """The website counts pages and articles together, the others by the kind of record."""
    if isinstance(moved, int):
        return f"pages and articles: {moved}"
    return ", ".join(f"{kind}: {number}" for kind, number in moved.items())


def _in_the_crm(person: Person, staff: Staff) -> Account | None:
    if not person.role.crm:
        return None
    return Account(
        person.login,
        person.name,
        person.address,
        person.role.crm,
        practices=frozenset(staff.practices_of(person)),
        has_second_step=True,
    )


def _on_the_site(person: Person, _: Staff) -> Account | None:
    if not person.role.site:
        return None
    return Account(
        person.login, person.name, person.address, person.role.site, has_second_step=True
    )


def _on_the_board(person: Person, _: Staff) -> Account | None:
    if not person.role.board:
        return None
    return Account(person.login, person.name, person.address, person.role.board)


# The mail comes first. A new colleague needs the mailbox for the invitations to the others, and
# whoever has left can no longer ask there for a new password.
SYSTEMS: tuple[System, ...] = (
    Mail(),
    Application(
        title="CRM",
        estate="the open work",
        default_heir="the intake manager",
        technical={
            "admin": "for emergencies, password in secrets/crm_admin_password",
            "website": "for the website, which may only add inquiries",
            "automation": "for n8n, which sees no names of clients",
            "assistant": "for the assistant, which reads the instructions and nothing else",
        },
        command=("--user", "www-data", "crm", "bin/command", "legal:staff"),
        account_of=_in_the_crm,
    ),
    Application(
        title="website",
        estate="the pages",
        default_heir="the emergency account",
        technical={"admin": "for emergencies, password in secrets/site_admin_password"},
        command=("site", "wp", "fictio", "staff"),
        account_of=_on_the_site,
    ),
    Application(
        title="board",
        estate="the open cards",
        default_heir="the team",
        technical={"audit": "for the audit of the website, which writes cards"},
        command=("tasks", "python3", "-m", "tasks.accounts"),
        account_of=_on_the_board,
        tells_sign_ins=False,
    ),
)
