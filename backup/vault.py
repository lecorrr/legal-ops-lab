"""Keeps the copies. The backup can add and read here, and nothing else: it cannot change or delete
what is there, and neither can whoever has broken into it. Old copies are thrown away here, once a
night.

    python3 -m backup.vault          goes on until it is stopped
    python3 -m backup.vault clean    throws old copies away now
"""

import base64
import hashlib
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from backup import restic
from backup.jobs import Fault, Job, work_by_the_clock
from watch.words import clock

VAULT = Path("/vault")
# The name is that of the user as well, who gets into this one only.
REPOSITORY = VAULT / "lab"
USERS = Path("/tmp/users")

KEEP = ("--keep-within=2d", "--keep-within-daily=30d", "--keep-within-monthly=1y")

# So much may lie between the moment that a copy names and the one in which it came.
_ON_THE_WAY = timedelta(hours=12)


class Cleaning(Job):
    def is_due(self) -> bool:
        """Before the first copy there is nothing to clean, and nothing to tell."""
        copies = REPOSITORY / "snapshots"
        return copies.exists() and any(copies.iterdir()) and super().is_due()


def clean() -> str:
    restic.run("unlock")
    _require_true_dates()
    restic.run("forget", "--group-by=", "--prune", *KEEP)
    restic.run("check")
    left = restic.snapshots()
    print(f"{len(left)} copies, the oldest of {left[0].time:%d.%m.%Y}", flush=True)
    return f"Копій {len(left)}, найдавніша від {clock(left[0].time, datetime.now(UTC))}."


def _require_true_dates() -> None:
    """Whoever wants to get rid of the good copies could add empty ones with dates of their choice,
    and the good ones would be thrown away as superfluous. When a copy really came, the disk
    knows."""
    for snapshot in restic.snapshots():
        came = (REPOSITORY / "snapshots" / snapshot.id).stat().st_mtime
        if abs(datetime.fromtimestamp(came, UTC) - snapshot.time) > _ON_THE_WAY:
            raise Fault(
                f"копія {snapshot.short_id} має дату {snapshot.time:%d.%m.%Y %H:%M}, а надійшла"
                " іншого дня. Нічого не видалено"
            )


def serve(cleaning: Job) -> int:
    password = Path("/run/secrets/vault_password").read_bytes().strip()
    # For 128 random bits this is enough, and it is all that Python can do by itself.
    digest = base64.b64encode(hashlib.sha1(password, usedforsecurity=False).digest()).decode()
    USERS.write_text(f"{REPOSITORY.name}:{{SHA}}{digest}\n", encoding="utf-8")

    command = ["rest-server", "--append-only", "--private-repos", f"--path={VAULT}"]
    with subprocess.Popen([*command, f"--htpasswd-file={USERS}"]) as server:
        work_by_the_clock([cleaning], as_long_as=lambda: server.poll() is None)
        return server.returncode


def main() -> int:
    cleaning = Cleaning("vault", clean, timedelta(days=1), VAULT / "last-cleaning")
    match sys.argv[1:]:
        case []:
            return serve(cleaning)
        case ["clean"]:
            return 0 if cleaning.do() else 1
        case _:
            print(__doc__, file=sys.stderr)
            return 2


if __name__ == "__main__":
    sys.exit(main())
