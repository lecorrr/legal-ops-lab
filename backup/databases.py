"""Writes databases out while they are in use, and reads them in again."""

import os
import sqlite3
import subprocess
import time
from collections.abc import Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path
from shutil import copystat

# Without a date and with the rows in a fixed order, so the same data always gives the same file.
_DUMP = (
    "mariadb-dump",
    "--single-transaction",
    "--routines",
    "--events",
    "--order-by-primary",
    "--hex-blob",
    "--no-tablespaces",
    "--skip-comments",
)

START_SECONDS = 60
ATTEMPTS = 5


class DatabaseError(Exception):
    pass


@dataclass(frozen=True)
class Server:
    """A database server, and how to get in."""

    options: tuple[str, ...]
    password: str = ""

    def dump(self, database: str, target: Path) -> None:
        command = [*_DUMP[:1], *self.options, *_DUMP[1:], "--databases", database]
        with target.open("wb") as file:
            _run(command, self.password, stdout=file)

    def load(self, source: Path) -> None:
        with source.open("rb") as file:
            _run(["mariadb", *self.options], self.password, stdin=file)

    def answers(self) -> bool:
        command = ["mariadb-admin", *self.options, "--silent", "ping"]
        return subprocess.run(command, capture_output=True, check=False).returncode == 0


def _run(command: Sequence[str], password: str = "", **streams: object) -> None:
    """The password goes where other users of the computer do not see it."""
    environment = os.environ | {"MYSQL_PWD": password}
    done = subprocess.run(  # type: ignore[call-overload]
        command, env=environment, stderr=subprocess.PIPE, check=False, **streams
    )
    if done.returncode:
        raise DatabaseError(done.stderr.decode(errors="replace").strip())


@contextmanager
def scratch_server(folder: Path) -> Iterator[Server]:
    """A new and empty server for a few minutes, which nobody else can reach."""
    data, socket = folder / "mysql", folder / "mysql.sock"
    _run(
        [
            "mariadb-install-db",
            "--no-defaults",
            "--user=root",
            f"--datadir={data}",
            "--auth-root-authentication-method=normal",
            "--skip-test-db",
        ],
        stdout=subprocess.DEVNULL,
    )
    command = [
        "mariadbd",
        "--no-defaults",
        "--user=root",
        f"--datadir={data}",
        f"--socket={socket}",
        "--skip-networking",
        "--innodb-buffer-pool-size=64M",
        # It is thrown away afterwards, so nothing has to survive a power cut.
        "--innodb-flush-log-at-trx-commit=0",
    ]
    server = Server(("--no-defaults", f"--socket={socket}", "--user=root"))
    with (
        (folder / "mysql.log").open("wb") as log,
        subprocess.Popen(command, stdout=log, stderr=log) as program,
    ):
        try:
            for _ in range(START_SECONDS):
                if server.answers():
                    break
                time.sleep(1)
            else:
                raise DatabaseError((folder / "mysql.log").read_text(errors="replace")[-2000:])
            yield server
        finally:
            program.terminate()


def copy_sqlite(source: Path, target: Path) -> None:
    """A whole one, also while its program writes to it."""
    target.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(ATTEMPTS):
        if _copied(source, target):
            # So that its program can write to it again after a restore.
            copystat(source, target)
            os.chown(target, source.stat().st_uid, source.stat().st_gid)
            return
        time.sleep(1)
    raise DatabaseError(f"{source}: somebody was writing to it all the time")


def _copied(source: Path, target: Path) -> bool:
    """While a program has the file open, SQLite sees to it that the copy is whole. A file that
    nobody has open cannot be read like that where nothing can be written. SQLite has to be told
    that nobody will write, and whether that was true shows afterwards."""
    was_open, before = _is_open(source), source.stat().st_mtime_ns
    how = "mode=ro" if was_open else "immutable=1"
    try:
        with (
            closing(sqlite3.connect(f"file:{source}?{how}", uri=True)) as live,
            closing(sqlite3.connect(target)) as copy,
        ):
            live.backup(copy)
    except sqlite3.OperationalError:
        # It has been opened or closed at this very moment.
        return False
    return was_open or not (_is_open(source) or source.stat().st_mtime_ns != before)


def _is_open(source: Path) -> bool:
    return any(Path(f"{source}{end}").exists() for end in ("-wal", "-journal"))


def check_sqlite(path: Path) -> None:
    with closing(sqlite3.connect(path)) as database:
        [[answer]] = database.execute("PRAGMA integrity_check(1)").fetchall()
    if answer != "ok":
        raise DatabaseError(f"{path.name}: {answer}")
