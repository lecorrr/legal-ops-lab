"""A small firm for the unit tests of the staff tool."""

from datetime import date
from pathlib import Path

from staff.people import Staff, load

TODAY = date(2027, 1, 15)

LIST = """
[roles.boss]
crm = "admin"
site = "administrator"

[roles.lawyer]
crm = "Lawyer"

[roles.contractor]
site = "editor"
board = "SEO"

[people.anna]
name = "Анна Гай"
role = "boss"
addresses = ["office", "postmaster", "abuse", "dmarc", "it", "site", "crm"]
practices = ["other"]

[people.borys]
name = "Борис Клен"
role = "lawyer"
practices = ["trademarks"]
equipment = ["ThinkPad, №5"]
"""


def staff_from(folder: Path, text: str = LIST, today: date = TODAY) -> Staff:
    file = folder / "people.toml"
    file.write_text(text, encoding="utf-8")
    return load(file, today)
