"""Lists, opens and closes accounts in the task manager. The staff tool calls it, as it calls the
CRM and the website: a command, one line of JSON in, JSON out.

New accounts and passwords are the business of the program on the command line, and so is a list of
all accounts. Teams and cards are only in its API. The name belongs to its owner: it is set once,
in the first minute of the account.
"""

import json
import os
import pty
import re
import secrets
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from tasks.api import Api, ApiError, secret
from tasks.board import AUDITOR, find_board, read_plan

URL = "http://tasks:3456"

# Now and then the program is done before it can tell others about it. In a program that ends right
# after its work there is nobody to tell.
NO_FAULT = "event system not initialized"


class AccountError(Exception):
    """What was asked for cannot be done."""


def vikunja(*command: str, password: str = "", sends_mail: bool = True) -> str:
    """Runs the program of the task manager. It asks for a password on a terminal and wants it
    twice; among the arguments every user of the computer could read it."""
    ours, theirs = pty.openpty()
    settings = {
        "VIKUNJA_MAILER_ENABLED": str(sends_mail).lower(),
        # It begins by emptying the folder for uploads, and the server may have one in hand.
        "VIKUNJA_FILES_BASEPATH": "/tmp/vikunja",
        "VIKUNJA_SERVICE_PUBLICURL": os.environ["VIKUNJA_SERVICE_PUBLICURL"].removesuffix(":443"),
    }
    try:
        with subprocess.Popen(
            ["vikunja", *command],
            env={**os.environ, **settings},
            stdin=theirs,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
        ) as process:
            if password:
                os.write(ours, f"{password}\n{password}\n".encode())
            answer, log = process.communicate(timeout=60)
    finally:
        os.close(ours)
        os.close(theirs)

    # A letter that could not be sent is only in its log, and the program ends as if it had been.
    said = re.findall(r'level=ERROR msg="(.*)"$', log, re.MULTILINE)
    if problems := [each for each in said if NO_FAULT not in each]:
        raise AccountError(f"vikunja {' '.join(command[:2])}: {'; '.join(problems)}")
    if process.returncode != 0:
        raise AccountError(f"vikunja {' '.join(command[:2])}: {log.strip() or answer.strip()}")
    return answer


@dataclass(frozen=True)
class Known:
    email: str
    is_open: bool


def read_accounts(table: str) -> dict[str, Known]:
    """The accounts by login. The program draws a table for people."""
    rows = [
        [cell.strip() for cell in line.strip("│").split("│")]
        for line in table.splitlines()
        if line.startswith("│")
    ]
    columns, *accounts = rows
    if columns[1:4] != ["USERNAME", "EMAIL", "STATUS"]:
        raise AccountError(f"The list of accounts has other columns now: {columns}")
    return {login: Known(email, status != "Disabled") for _, login, email, status, *_ in accounts}


def as_auditor() -> Api:
    return Api(URL, AUDITOR, secret("tasks_audit_password"))


def teams_of(api: Api) -> dict[str, dict[str, int]]:
    """The numbers of the teams, by login and by name."""
    found: dict[str, dict[str, int]] = {}
    for team in api.every("/teams"):
        for member in team["members"] or []:
            found.setdefault(member["username"], {})[team["name"]] = team["id"]
    return found


def show(_: dict[str, Any]) -> list[dict[str, Any]]:
    teams = teams_of(as_auditor())
    return [
        {"login": login, "email": known.email, "role": ", ".join(sorted(teams.get(login, {})))}
        for login, known in read_accounts(vikunja("user", "list")).items()
        if known.is_open
    ]


def save(wanted: dict[str, Any]) -> None:
    login, email = wanted["login"], wanted["email"]
    known = read_accounts(vikunja("user", "list")).get(login)

    if known is not None and known.email != email:
        vikunja("user", "update", login, "--email", email)
    if known is None or not known.is_open:
        _open(login, email, wanted["name"], is_new=known is None)
    _put_into_team(login, wanted["role"])
    if known is None or not known.is_open:
        vikunja("user", "reset-password", login)


def _open(login: str, email: str, name: str, *, is_new: bool) -> None:
    """With a password that nobody knows. The invitation asks for another one."""
    password = secrets.token_urlsafe(24)
    if is_new:
        create = ("user", "create", "--username", login, "--email", email)
        vikunja(*create, password=password, sends_mail=False)
    else:
        vikunja("user", "reset-password", login, "--direct", password=password, sends_mail=False)
        vikunja("user", "change-status", login, "--enable")

    own = Api(URL, login, password)
    own.put("/user/settings/general", {**own.get("/user/settings/general"), "name": name})


def _put_into_team(login: str, name: str) -> None:
    api = as_auditor()
    now = teams_of(api).get(login, {})
    if name not in now:
        team = next(team for team in api.every("/teams") if team["name"] == name)
        api.post(f"/teams/{team['id']}/members", {"username": login})
    for other, number in now.items():
        if other != name:
            api.delete(f"/teams/{number}/members/{login}")


def close(wanted: dict[str, Any]) -> dict[str, int]:
    """Ends the access first. Then the successor gets the open cards; without one they wait for
    somebody else of the team."""
    login, successor = wanted["login"], wanted["successor"]
    vikunja("user", "change-status", login, "--disable")
    api = as_auditor()
    board = find_board(api, read_plan())
    handed_over = 0

    for card in (
        api.every(f"/projects/{board.project}/tasks", filter="done = false") if board else ()
    ):
        assignees = {person["username"]: person["id"] for person in card["assignees"] or []}
        if login in assignees:
            handed_over += 1
            api.delete(f"/tasks/{card['id']}/assignees/{assignees[login]}")
            if successor and successor not in assignees:
                api.post(f"/tasks/{card['id']}/assignees", {"user_id": _number_of(api, successor)})

    for number in teams_of(api).get(login, {}).values():
        api.delete(f"/teams/{number}/members/{login}")
    return {"open tasks": handed_over} if handed_over else {}


def _number_of(api: Api, login: str) -> int:
    number: int = next(
        member["id"]
        for team in api.every("/teams")
        for member in team["members"] or []
        if member["username"] == login
    )
    return number


def invite(wanted: dict[str, Any]) -> None:
    """Ends the password and the sessions, and sends a link for a new password."""
    login, unknown = wanted["login"], secrets.token_urlsafe(24)
    vikunja("user", "reset-password", login, "--direct", password=unknown, sends_mail=False)
    vikunja("user", "reset-password", login)


COMMANDS: dict[str, Callable[[dict[str, Any]], Any]] = {
    "list": show,
    "save": save,
    "close": close,
    "invite": invite,
}


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(f"usage: python3 -m tasks.accounts {'|'.join(COMMANDS)}", file=sys.stderr)
        return 2
    command = sys.argv[1]
    try:
        given = {} if command == "list" else json.loads(sys.stdin.readline())
        print(json.dumps(COMMANDS[command](given), ensure_ascii=False))
    except (AccountError, ApiError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
