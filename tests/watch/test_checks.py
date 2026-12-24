"""checks.toml, and what is wrong with it."""

import re
from datetime import timedelta
from pathlib import Path

import pytest

from watch.plan import read_checks

ROOT = Path(__file__).parents[2]
SIGN = """
[backup]
name = "Копії"
kind = "sign"
at_most = "3h"
means = "Щось пропаде."
first = "make backup"
runbook = "backups"
"""


def test_the_lab_has_a_port_and_a_real_server_has_none() -> None:
    assert read_checks(":7443")["site"].url == "https://www.fictio.test:7443/"
    assert read_checks("")["site"].url == "https://www.fictio.test/"
    assert read_checks("")["certificates"].servers[0] == "www.fictio.test"
    assert read_checks("")["backup"].at_most == timedelta(hours=3)


def test_every_alert_leads_to_a_chapter_of_the_runbook() -> None:
    text = (ROOT / "docs/runbook.md").read_text(encoding="utf-8")
    headings = re.findall(r"^## (.+)$", text, re.MULTILINE)
    chapters = {re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-") for heading in headings}
    assert {check.runbook for check in read_checks("").values()} <= chapters


@pytest.mark.parametrize(
    ("text", "reason"),
    [
        (SIGN.replace('"sign"', '"smell"'), 'backup: there is no kind "smell"'),
        (SIGN.replace("at_most", "at_least"), "backup: unknown or missing: at_least, at_most"),
        (SIGN + 'url = "https://x/"\n', "backup: unknown or missing: url"),
        (SIGN + 'needs = "edge"\n', 'backup: there is no check "edge"'),
        (SIGN + 'needs = "backup"\n', "backup needs backup"),
        (SIGN.replace("3h", "three hours"), '"three hours" is no time such as 5m, 3h or 8d'),
    ],
)
def test_a_mistake_is_named(tmp_path: Path, text: str, reason: str) -> None:
    path = tmp_path / "checks.toml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match=re.escape(reason)):
        read_checks("", path)
