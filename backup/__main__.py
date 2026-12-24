"""Copies everything that is not in this repository into the vault, and tries every week whether it
can be restored from there.

    python3 -m backup                  goes on until it is stopped
    python3 -m backup now              makes a copy
    python3 -m backup drill            restores the last copy here to see that it works
    python3 -m backup fetch COPY       brings one here and checks it, for "make restore"
    python3 -m backup restic ...       restic, with the address and the key of the vault
"""

import os
import shutil
import sys
from datetime import timedelta

from backup import restic
from backup.contents import WORK
from backup.jobs import FAULTS, Fault, Job, alone, work_by_the_clock
from backup.saving import LAST_COPY, save
from backup.trying import bring, drill
from watch.words import size


def look_at_the_disk() -> str:
    """The disk of Docker, where the databases and the mail are as well."""
    disk = shutil.disk_usage(WORK)
    if disk.free < float(os.environ["DISK_LEAST_GB"]) * 10**9:
        raise Fault(f"лишилося {size(disk.free)}")
    return f"Вільно {size(disk.free)} з {size(disk.total)}."


def main() -> int:
    every = timedelta(minutes=float(os.environ["BACKUP_MINUTES"]))
    jobs = {
        "now": Job("backup", save, every, LAST_COPY),
        "drill": Job("drill", drill, timedelta(days=7), WORK / "last-drill"),
        "disk": Job("disk", look_at_the_disk, timedelta(minutes=5), WORK / "last-look"),
    }
    match sys.argv[1:]:
        case []:
            work_by_the_clock(jobs.values(), as_long_as=lambda: True)
        case ["now" | "drill" as name]:
            return 0 if jobs[name].do() else 1
        case ["fetch", which]:
            try:
                with alone():
                    bring(which)
            except FAULTS as error:
                print(error, file=sys.stderr)
                return 1
        case ["restic", *arguments]:
            os.execvpe("restic", ["restic", *arguments], restic.environment())  # noqa: S606
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
