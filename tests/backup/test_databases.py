"""Copies of SQLite files that programs use at the same time."""

import sqlite3
import time
from contextlib import closing
from pathlib import Path

import pytest

from backup import databases
from backup.databases import DatabaseError, check_sqlite, copy_sqlite


@pytest.fixture
def source(tmp_path: Path) -> Path:
    """The way n8n and Roundcube keep theirs."""
    (tmp_path / "volume").mkdir()
    path = tmp_path / "volume/sqlite.db"
    with closing(sqlite3.connect(path, isolation_level=None)) as database:
        database.execute("PRAGMA journal_mode = WAL")
        database.execute("CREATE TABLE users (name TEXT)")
        database.execute("INSERT INTO users VALUES ('ostap')")
    return path


def names(path: Path) -> list[str]:
    with closing(sqlite3.connect(path)) as database:
        return [name for (name,) in database.execute("SELECT name FROM users ORDER BY name")]


def test_nothing_is_written_beside_a_file_that_nobody_uses(source: Path, tmp_path: Path) -> None:
    """The volume is mounted for reading only."""
    copy_sqlite(source, tmp_path / "dumps/webmail/sqlite.db")
    assert [path.name for path in source.parent.iterdir()] == ["sqlite.db"]
    assert names(tmp_path / "dumps/webmail/sqlite.db") == ["ostap"]


def test_a_copy_has_what_is_not_in_the_file_itself_yet(source: Path, tmp_path: Path) -> None:
    with closing(sqlite3.connect(source, isolation_level=None)) as program:
        program.execute("INSERT INTO users VALUES ('marta')")
        program.execute("BEGIN")
        program.execute("INSERT INTO users VALUES ('nobody yet')")
        copy_sqlite(source, tmp_path / "copy.db")
    assert names(tmp_path / "copy.db") == ["marta", "ostap"]
    check_sqlite(tmp_path / "copy.db")


def test_the_program_can_use_its_file_after_a_restore(source: Path, tmp_path: Path) -> None:
    source.chmod(0o646)
    copy_sqlite(source, tmp_path / "copy.db")
    before, after = source.stat(), (tmp_path / "copy.db").stat()
    assert (after.st_uid, after.st_gid, after.st_mode) == (
        before.st_uid,
        before.st_gid,
        before.st_mode,
    )


def test_a_copy_that_may_be_torn_is_none(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Somebody opens the file every time while it is being copied."""
    answers = iter([False, True] * databases.ATTEMPTS)
    monkeypatch.setattr(databases, "_is_open", lambda _: next(answers))
    monkeypatch.setattr(time, "sleep", lambda _: None)
    with pytest.raises(DatabaseError, match="somebody was writing to it all the time"):
        copy_sqlite(source, tmp_path / "copy.db")


def test_a_damaged_file_is_noticed(source: Path, tmp_path: Path) -> None:
    copy_sqlite(source, tmp_path / "copy.db")
    content = bytearray((tmp_path / "copy.db").read_bytes())
    content[4096:4196] = bytes(100)
    (tmp_path / "copy.db").write_bytes(content)
    with pytest.raises((DatabaseError, sqlite3.DatabaseError)):
        check_sqlite(tmp_path / "copy.db")
