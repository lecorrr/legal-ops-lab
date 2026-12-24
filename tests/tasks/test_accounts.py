"""The accounts of the task manager, as its own program lists them."""

import os
from pathlib import Path

import pytest

from tasks.accounts import AccountError, Known, read_accounts, vikunja

TABLE = """
┌────┬──────────┬───────────────────┬──────────┬────────┬─────────┬─────────┬─────────┐
│ ID │ USERNAME │       EMAIL       │  STATUS  │ ISSUER │ SUBJECT │ CREATED │ UPDATED │
├────┼──────────┼───────────────────┼──────────┼────────┼─────────┼─────────┼─────────┤
│ 1  │ audit    │ tasks@fictio.test │ Active   │ local  │         │ 2026    │ 2026    │
│ 2  │ olena    │ olena@seo.example │ Disabled │ local  │         │ 2026    │ 2026    │
└────┴──────────┴───────────────────┴──────────┴────────┴─────────┴─────────┴─────────┘
"""


def test_the_table_of_the_program_is_read() -> None:
    assert read_accounts(TABLE) == {
        "audit": Known("tasks@fictio.test", is_open=True),
        "olena": Known("olena@seo.example", is_open=False),
    }


def test_a_table_with_other_columns_is_not_guessed_at() -> None:
    with pytest.raises(AccountError, match="other columns"):
        read_accounts(TABLE.replace("STATUS", "ROLE  "))


@pytest.fixture
def log_of_the_program(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Stands in for the program: it ends without a fault, and has this in its log."""
    log = tmp_path / "log"
    program = tmp_path / "vikunja"
    program.write_text(f'#!/bin/sh\ncat "{log}" >&2\necho done\n')
    program.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}:{os.environ['PATH']}")
    monkeypatch.setenv("VIKUNJA_SERVICE_PUBLICURL", "https://tasks.fictio.test:443")
    return log


def test_a_letter_that_was_not_sent_is_noticed(log_of_the_program: Path) -> None:
    log_of_the_program.write_text('time=now level=ERROR msg="Could not send the mail"\n')
    with pytest.raises(AccountError, match="user reset-password: Could not send the mail"):
        vikunja("user", "reset-password", "olena")


def test_nobody_has_to_hear_that_an_account_was_closed(log_of_the_program: Path) -> None:
    log_of_the_program.write_text(
        'time=now level=ERROR msg="Failed to dispatch event user.sessions.revoked:'
        ' event system not initialized: call InitEvents before dispatching"\n'
    )
    assert vikunja("user", "change-status", "olena", "--disable") == "done\n"
