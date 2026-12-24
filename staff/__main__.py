"""Brings the accounts in the mail, the CRM, the website and on the board to staff/people.toml."""

import argparse
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from staff.people import ListError, Staff, load
from staff.plan import Account, Step, compare
from staff.report import access_in_words, plan_in_words, work_by_hand
from staff.systems import PASSWORDS, SYSTEMS, LabError, System

LIST = Path(os.environ.get("STAFF_LIST", Path(__file__).with_name("people.toml")))
FIRM_TIME = ZoneInfo("Europe/Kyiv")

# What "plan" returns to a script when the accounts are not as the list says.
DIFFERENT = 3


def ask_all() -> list[tuple[System, dict[str, Account]]]:
    """The accounts that are there. If one system does not answer, nothing is done in any."""
    return [(system, system.found()) for system in SYSTEMS]


def make_plan(
    staff: Staff, found: Sequence[tuple[System, Mapping[str, Account]]]
) -> list[tuple[System, list[Step]]]:
    plan = []
    for system, accounts in found:
        of_people = {
            login: account for login, account in accounts.items() if login not in system.technical
        }
        plan.append((system, compare(system.wanted(staff), of_people, staff)))
    return plan


def show_plan(staff: Staff, _: argparse.Namespace) -> int:
    plan = make_plan(staff, ask_all())
    if not any(steps for _, steps in plan):
        print("The accounts are as the list says.")
        return 0
    print("\n".join(plan_in_words(plan, staff)))
    return DIFFERENT


def apply_plan(staff: Staff, arguments: argparse.Namespace) -> int:
    plan = make_plan(staff, ask_all())
    if not any(steps for _, steps in plan):
        print("The accounts are as the list says.")
        return 0

    print("\n".join(plan_in_words(plan, staff)))
    if any(step.is_of_a_stranger for _, steps in plan for step in steps):
        print("\nWho has work to hand over belongs on the list, with leaves and successor.")
    if not arguments.yes and not _is_confirmed():
        print("Nothing was changed.")
        return 0

    left = 0
    for system, steps in plan:
        # What nobody has decided about, a program should not decide on its own.
        decided = [step for step in steps if not (arguments.yes and step.is_of_a_stranger)]
        left += len(steps) - len(decided)
        if decided:
            for line in system.carry_out(decided):
                print(f"{system.title}: {line}")

    untold = {file.name for file in PASSWORDS.glob("*")}
    print("Done.", *work_by_hand(plan, staff, untold), sep="\n")
    if left:
        print("Who is not on the list was left alone. To decide about them: make staff")
    return 0


def _is_confirmed() -> bool:
    try:
        return input("\nDo this? [y/N] ").strip().lower() == "y"
    except EOFError:
        return False


def show_access(staff: Staff, _: argparse.Namespace) -> int:
    found = ask_all()
    print(f"On {staff.today} these accounts open something:\n")
    print("\n".join(access_in_words(found, staff)))
    if any(steps for _, steps in make_plan(staff, found)):
        print("The list wants something else. To see what: make staff")
    else:
        print("The accounts are as the list says.")
    return 0


def new_password(staff: Staff, arguments: argparse.Namespace) -> int:
    login = arguments.name
    person = staff.find(login)
    if person is None or person not in staff.here:
        raise ListError(f"Nobody who is here has the login {login}")

    for system in SYSTEMS:
        if login in system.wanted(staff):
            system.renew(login)
            print(f"{system.title}: the old password and all open sessions have ended")
    if person.has_mailbox:
        print(f"The new password of the mailbox is in secrets/mail/{login}. In the mailbox are")
        print("links to set the others.")
    return 0


def main() -> int:
    arguments = _read_arguments()
    run: Callable[[Staff, argparse.Namespace], int] = arguments.run
    try:
        status = run(load(arguments.list, datetime.now(FIRM_TIME).date()), arguments)
        sys.stdout.flush()
    except (ListError, LabError) as error:
        print(error, file=sys.stderr)
        return 1
    except BrokenPipeError:
        # The reader has seen enough, as in "make access | head". Python would complain at the end.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    return status


def _read_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python3 -m staff", description=__doc__)
    parser.add_argument("--list", type=Path, default=LIST, help="another list of people")
    commands = parser.add_subparsers(required=True, metavar="COMMAND")

    plan = commands.add_parser("plan", help="what would change; the exit status is 3 if anything")
    plan.set_defaults(run=show_plan)
    apply = commands.add_parser("apply", help="change it, after a question")
    apply.add_argument(
        "--yes", action="store_true", help="do not ask, and leave those alone who are not listed"
    )
    apply.set_defaults(run=apply_plan)
    access = commands.add_parser("access", help="who can open what at this moment")
    access.set_defaults(run=show_access)
    password = commands.add_parser(
        "new-password", help="end the sessions and passwords of somebody"
    )
    password.add_argument("name", help="the login")
    password.set_defaults(run=new_password)
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
