"""What the tool would do, in the plan and in words."""

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path

from lists import LIST, staff_from
from staff.people import Staff
from staff.plan import Account, Action, Step, compare
from staff.report import access_in_words, plan_in_words, work_by_hand

ANNA = Account("anna", "Анна Гай", "anna@fictio.test", "admin", has_second_step=True)
BORYS = Account("borys", "Борис Клен", "borys@fictio.test", "Lawyer", has_second_step=True)

BORYS_LEFT = LIST + 'leaves = 2027-01-15\nsuccessor = "anna"\n'


@dataclass(frozen=True)
class Fake:
    """A system that only has a name."""

    title: str
    estate: str = "the open work"
    default_heir: str = "the intake manager"
    tells_sign_ins: bool = True

    @property
    def technical(self) -> Mapping[str, str]:
        return {"admin": "for emergencies"}

    def wanted(self, staff: Staff) -> dict[str, Account]:
        raise NotImplementedError

    def found(self) -> dict[str, Account]:
        raise NotImplementedError

    def carry_out(self, steps: Sequence[Step]) -> Iterator[str]:
        raise NotImplementedError

    def renew(self, login: str) -> None:
        raise NotImplementedError


MAIL = Fake("mail", "the mailbox", "nobody")
CRM = Fake("CRM")
BOARD = Fake("board", "the open cards", "the team", tells_sign_ins=False)


def by_login(*accounts: Account) -> dict[str, Account]:
    return {account.login: account for account in accounts}


def test_equal_accounts_need_nothing_whenever_they_were_used(tmp_path: Path) -> None:
    used = replace(BORYS, last_sign_in=datetime(2027, 1, 14, tzinfo=UTC))
    assert compare(by_login(ANNA, BORYS), by_login(ANNA, used), staff_from(tmp_path)) == []


def test_only_what_differs_is_changed(tmp_path: Path) -> None:
    before = replace(BORYS, role="Intake manager", practices=frozenset({"other", "trademarks"}))
    after = replace(BORYS, practices=frozenset({"it-contracts", "trademarks"}))
    [step] = compare(by_login(after), by_login(before), staff_from(tmp_path))
    assert (step.action, step.account) == (Action.CHANGE, after)
    assert step.changes == ("role Intake manager → Lawyer", "practices +it-contracts -other")


def test_a_name_that_a_system_does_not_tell_is_no_difference(tmp_path: Path) -> None:
    found = by_login(replace(BORYS, name=None))
    assert compare(by_login(BORYS), found, staff_from(tmp_path)) == []


def test_a_second_step_that_somebody_switched_off_comes_back(tmp_path: Path) -> None:
    found = by_login(replace(BORYS, has_second_step=False))
    [step] = compare(by_login(BORYS), found, staff_from(tmp_path))
    assert step.changes == ("a second step at sign-in",)


def test_the_successor_is_ready_before_the_other_one_is_closed(tmp_path: Path) -> None:
    steps = compare(by_login(ANNA), by_login(BORYS), staff_from(tmp_path, BORYS_LEFT))
    assert [(step.action, step.account.login) for step in steps] == [
        (Action.OPEN, "anna"),
        (Action.CLOSE, "borys"),
    ]
    assert steps[1].successor == "anna"


def test_a_successor_without_an_account_here_cannot_take_over(tmp_path: Path) -> None:
    [step] = compare({}, by_login(BORYS), staff_from(tmp_path, BORYS_LEFT))
    assert step.successor == ""


def test_an_account_that_nobody_listed_is_a_strangers(tmp_path: Path) -> None:
    wanted, petro = by_login(ANNA, BORYS), Account("petro", role="Lawyer")
    [step] = compare(wanted, wanted | by_login(petro), staff_from(tmp_path))
    assert (step.action, step.is_of_a_stranger) == (Action.CLOSE, True)


def test_somebody_whose_role_no_longer_opens_a_system_is_not_a_stranger(tmp_path: Path) -> None:
    [step] = compare(by_login(ANNA), by_login(ANNA, BORYS), staff_from(tmp_path))
    assert (step.action, step.is_of_a_stranger) == (Action.CLOSE, False)


def test_the_plan_reads_person_by_person(tmp_path: Path) -> None:
    text = f"""{BORYS_LEFT}
[people.olha]
name = "Ольга Липа"
role = "lawyer"
practices = ["it-contracts"]
equipment = ["ThinkPad, №8", "ключ, №9"]
"""
    staff = staff_from(tmp_path, text)
    olha = Account("olha", role="Lawyer", practices=frozenset({"it-contracts"}))
    plan = [
        (
            MAIL,
            [
                Step(Action.OPEN, Account("olha")),
                Step(Action.CLOSE, Account("borys"), successor="anna"),
            ],
        ),
        (
            CRM,
            [
                Step(Action.OPEN, replace(olha, has_second_step=True)),
                Step(Action.CLOSE, BORYS, successor="anna"),
                Step(Action.CLOSE, Account("petro"), is_of_a_stranger=True),
            ],
        ),
    ]
    assert list(plan_in_words(plan, staff)) == [
        "Борис Клен (borys), gone since 2027-01-15",
        "  - mail     close, anna gets the mailbox",
        "  - CRM      close, anna gets the open work",
        "Ольга Липа (olha)",
        "  + mail     olha@",
        "  + CRM      Lawyer, it-contracts",
        "petro, who is not on the list",
        "  - CRM      close, the intake manager gets the open work",
    ]
    assert list(work_by_hand(plan, staff, untold={"olha"})) == [
        "Борис Клен: take back ThinkPad, №5",
        "Ольга Липа: tell them the password in secrets/mail/olha",
        "Ольга Липа: the CRM wrote to olha@fictio.test",
        "Ольга Липа: hand over ThinkPad, №8, ключ, №9",
    ]


def test_whoever_gets_one_more_account_has_the_equipment_already(tmp_path: Path) -> None:
    plan = [(BOARD, [Step(Action.OPEN, Account("borys", role="SEO"))])]
    words = list(work_by_hand(plan, staff_from(tmp_path), untold=()))
    assert words == ["Борис Клен: the board wrote to borys@fictio.test"]


def test_the_report_shows_those_who_should_not_be_there(tmp_path: Path) -> None:
    used = replace(BORYS, last_sign_in=datetime(2027, 1, 16, 8, 30, tzinfo=UTC))
    strangers = (Account("petro", role="API key"), Account("roman"))
    accounts = by_login(Account("admin"), used, *strangers)
    on_the_board = by_login(Account("borys", None, "borys@fictio.test", "SEO"))
    found = [(CRM, accounts), (BOARD, on_the_board)]
    report = list(access_in_words(found, staff_from(tmp_path, BORYS_LEFT)))
    seen = datetime(2027, 1, 16, 8, 30, tzinfo=UTC).astimezone()
    assert report == [
        "Анна Гай (anna), boss",
        "  no access",
        "",
        "Борис Клен (borys), gone since 2027-01-15",
        f"  CRM      Lawyer; last seen {seen:%Y-%m-%d %H:%M}",
        "  board    SEO, a password alone opens it",
        "",
        "Programs and emergencies",
        "  CRM      admin, for emergencies; not seen yet",
        "",
        "Not on the list",
        "  CRM      petro, API key; not seen yet",
        "  CRM      roman, no role; not seen yet",
        "",
    ]
