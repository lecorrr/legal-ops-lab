"""The accounts of the task manager, as its own program lists them."""

import pytest

from tasks.accounts import AccountError, Known, read_accounts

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
