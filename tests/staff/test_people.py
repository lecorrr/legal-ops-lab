"""What a list may say, and what the reader answers when it is wrong."""

from datetime import date
from pathlib import Path

import pytest

from lists import LIST, TODAY, staff_from
from staff.people import ListError, load

ROOT = Path(__file__).parents[2]

BORYS_LEAVES = 'leaves = 2027-01-15\nsuccessor = "anna"\n'


@pytest.mark.parametrize("path", ["staff/people.toml", "tests/e2e/people.toml"])
def test_the_lists_of_the_repository_are_right(path: str) -> None:
    assert load(ROOT / path, TODAY).here


def test_the_day_in_the_list_is_the_first_one_without_access(tmp_path: Path) -> None:
    text = LIST + BORYS_LEAVES
    day_before = staff_from(tmp_path, text, date(2027, 1, 14))
    assert [person.login for person in day_before.here] == ["anna", "borys"]
    that_day = staff_from(tmp_path, text, date(2027, 1, 15))
    assert [person.login for person in that_day.here] == ["anna"]


def test_the_successor_gets_the_addresses_and_practices(tmp_path: Path) -> None:
    staff = staff_from(tmp_path, LIST + 'addresses = ["marky"]\n' + BORYS_LEAVES)
    anna = staff.here[0]
    assert staff.addresses_of(anna)[-2:] == ("borys", "marky")
    assert staff.practices_of(anna) == ("other", "trademarks")


@pytest.mark.parametrize(
    ("old", "new", "mistake"),
    [
        ('role = "lawyer"', 'role = "lawer"', 'does not know the role "lawer"'),
        ('role = "lawyer"', 'roll = "lawyer"', 'does not know the field "roll"'),
        ('"Борис Клен"', '"Борис"', "has to be a first and a last name"),
        ('"Борис Клен"', "7", '"name" has to be text in quotation marks'),
        ('["trademarks"]', '"trademarks"', '"practices" has to be a list'),
        ('["trademarks"]', '["trade-marks"]', 'There is no practice "trade-marks"'),
        ('["trademarks"]', '["other"]', 'The practice "other" has 2 lawyers'),
        ('["other"]', "[]", 'Nobody has the practice "other"'),
        ("[people.borys]", "[people.Borys]", "the name of the section is the login"),
        ("[people.borys]", "[people.website]", "a program or the account for emergencies"),
        ("[people.borys]", "[people.anna]", "Cannot declare"),
        ("[people.borys]", "[people.office]", "office@ leads to anna and office"),
        ('"office", ', "", "Nobody reads office@"),
        ('"office"', '"office@fictio.test"', "write only what comes before the @"),
        ('crm = "Lawyer"', 'crm = "Jurist"', 'the CRM has no role "Jurist"'),
        ('site = "editor"', 'site = "boss"', 'the site has no role "boss"'),
        ('board = "SEO"', 'board = "CEO"', 'the board has no team "CEO"'),
        ('crm = "admin"', 'crm = "Lawyer"', "Nobody who is here is an administrator"),
        ("[roles.boss]", "[role.boss]", 'does not know the field "role"'),
    ],
)
def test_a_mistake_is_named(tmp_path: Path, old: str, new: str, mistake: str) -> None:
    assert LIST.count(old) == 1 or old == "[people.borys]"
    with pytest.raises(ListError, match=mistake.replace("[", r"\[")):
        staff_from(tmp_path, LIST.replace(old, new))


@pytest.mark.parametrize(
    ("lines", "mistake"),
    [
        ("leaves = 2027-01-15", 'needs a "successor"'),
        ('successor = "anna"', 'has a successor and no day in "leaves"'),
        ('leaves = "2027-01-15"\nsuccessor = "anna"', "has to be a day without quotation marks"),
        ('leaves = 2027-01-15T09:00:00\nsuccessor = "anna"', "has to be a day"),
        ('leaves = 2027-01-15\nsuccessor = "borys"', "is not one of the colleagues"),
        ('leaves = 2027-01-15\nsuccessor = "olha"', '"olha" is not one of the colleagues'),
        ('email = "borys@bureau.example"', 'comes from outside, so "leaves" has to say until when'),
        ('email = "borys@fictio.test"', "is not an email outside the firm"),
    ],
)
def test_a_mistake_about_leaving_is_named(tmp_path: Path, lines: str, mistake: str) -> None:
    with pytest.raises(ListError, match=mistake):
        staff_from(tmp_path, f"{LIST}{lines}\n")


CONTRACTOR = """
[people.olena]
name = "Олена Синиця"
role = "contractor"
email = "olena@bureau.example"
leaves = 2027-04-01
"""


def test_a_contractor_cannot_take_over_a_lawyer(tmp_path: Path) -> None:
    text = LIST + BORYS_LEAVES.replace("anna", "olena") + CONTRACTOR
    with pytest.raises(ListError) as error:
        staff_from(tmp_path, text)
    assert str(error.value).splitlines() == [
        "[people.borys] the successor olena has no mailbox here",
        "[people.borys] the successor olena cannot open the CRM",
    ]


def test_a_successor_who_has_left_too_is_no_help(tmp_path: Path) -> None:
    olha = '\n[people.olha]\nname = "Ольга Липа"\nrole = "lawyer"\nleaves = 2027-01-10\n'
    text = f'{LIST}{BORYS_LEAVES}{olha}successor = "borys"\n'
    with pytest.raises(ListError, match="the successor borys has left as well"):
        staff_from(tmp_path, text)
