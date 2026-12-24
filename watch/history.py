"""What the watch remembers over a restart: how things are, the last thirty days, the signs of the
programs, and what it still has to tell."""

import json
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from watch.look import Seen
from watch.states import State

DAYS = 30

_TABLES = """
CREATE TABLE IF NOT EXISTS states (id TEXT PRIMARY KEY, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS days (
    id TEXT, day TEXT, good INTEGER NOT NULL, bad INTEGER NOT NULL, PRIMARY KEY (id, day)
);
CREATE TABLE IF NOT EXISTS signs (
    id TEXT PRIMARY KEY, at TEXT NOT NULL, is_well INTEGER NOT NULL, words TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outbox (
    number INTEGER PRIMARY KEY, channel TEXT NOT NULL, subject TEXT NOT NULL, text TEXT NOT NULL,
    at TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class Sign:
    at: datetime
    seen: Seen


@dataclass(frozen=True)
class Letter:
    number: int
    channel: str
    subject: str
    text: str
    at: datetime


class History:
    def __init__(self, path: Path) -> None:
        self._path = path
        with self._open() as database:
            database.executescript(_TABLES)

    @contextmanager
    def _open(self) -> Iterator[sqlite3.Connection]:
        """A connection for each use, because the web server asks from threads of its own."""
        with closing(sqlite3.connect(self._path, timeout=10)) as database, database:
            yield database

    def states(self) -> dict[str, State]:
        with self._open() as database:
            rows = database.execute("SELECT id, state FROM states").fetchall()
        return {id_: _state_from(json.loads(text)) for id_, text in rows}

    def record(self, states: Mapping[str, State], looks: Mapping[str, bool], today: date) -> None:
        """How everything is, and what the last looks showed: whether all was well."""
        rows = [(id_, json.dumps(asdict(state), default=str)) for id_, state in states.items()]
        counts = [
            (id_, today.isoformat(), int(is_well), int(not is_well))
            for id_, is_well in looks.items()
        ]
        oldest = (today - timedelta(days=DAYS)).isoformat()
        with self._open() as database:
            database.executemany("REPLACE INTO states VALUES (?, ?)", rows)
            database.executemany(
                "INSERT INTO days VALUES (?, ?, ?, ?) ON CONFLICT (id, day)"
                " DO UPDATE SET good = good + excluded.good, bad = bad + excluded.bad",
                counts,
            )
            database.execute("DELETE FROM days WHERE day <= ?", (oldest,))

    def days(self) -> dict[str, dict[date, float]]:
        """The part of the looks that went well, by check and day."""
        found: dict[str, dict[date, float]] = {}
        with self._open() as database:
            for id_, day, good, bad in database.execute("SELECT * FROM days"):
                found.setdefault(id_, {})[date.fromisoformat(day)] = good / (good + bad)
        return found

    def note_sign(self, id_: str, seen: Seen, now: datetime) -> None:
        with self._open() as database:
            row = (id_, now.isoformat(), int(seen.is_well), seen.words)
            database.execute("REPLACE INTO signs VALUES (?, ?, ?, ?)", row)

    def sign(self, id_: str) -> Sign | None:
        with self._open() as database:
            query = "SELECT at, is_well, words FROM signs WHERE id = ?"
            row = database.execute(query, (id_,)).fetchone()
        return Sign(datetime.fromisoformat(row[0]), Seen(bool(row[1]), row[2])) if row else None

    def post(self, channel: str, subject: str, text: str, now: datetime) -> None:
        with self._open() as database:
            row = (channel, subject, text, now.isoformat())
            query = "INSERT INTO outbox (channel, subject, text, at) VALUES (?, ?, ?, ?)"
            database.execute(query, row)

    def outbox(self) -> list[Letter]:
        with self._open() as database:
            query = "SELECT number, channel, subject, text, at FROM outbox ORDER BY number"
            rows = database.execute(query).fetchall()
        return [
            Letter(number, channel, subject, text, datetime.fromisoformat(at))
            for number, channel, subject, text, at in rows
        ]

    def drop(self, letter: Letter) -> None:
        with self._open() as database:
            database.execute("DELETE FROM outbox WHERE number = ?", (letter.number,))


def _state_from(values: dict[str, object]) -> State:
    for name in ("failing_since", "cause_since", "told_at"):
        if values[name]:
            values[name] = datetime.fromisoformat(str(values[name]))
    return State(**values)  # type: ignore[arg-type]
