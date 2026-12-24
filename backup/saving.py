"""Makes one copy of everything that is not in this repository."""

import json
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backup import restic
from backup.contents import DATA, DATABASES, DUMPS, LAB, LEFT_OUT, SQLITE_FILES, WORK
from backup.databases import Server, copy_sqlite
from backup.jobs import Fault
from watch.words import clock, size

LAST_COPY = WORK / "last-copy"


def save() -> str:
    _open_the_vault()
    try:
        _write_the_databases_out()
        copy = _send()
    finally:
        shutil.rmtree(DUMPS, ignore_errors=True)
    files, whole = copy["total_files_processed"], int(copy["total_bytes_processed"])
    added = int(copy["data_added_packed"])
    print(f"Copy {copy['snapshot_id']:.8}: {files} files, {whole} bytes, {added} new", flush=True)
    now = datetime.now(UTC)
    return f"Остання о {clock(now, now)}, {size(whole)}, з них нового {size(added)}."


def _open_the_vault() -> None:
    try:
        restic.run("cat", "config")
    except restic.ResticError as error:
        if error.code != restic.NO_REPOSITORY:
            raise
        # An empty vault is not filled again in silence. Its disk may be missing, and the old
        # copies with it.
        if LAST_COPY.exists():
            raise Fault("сховище порожнє, хоча копії вже були. Чи під'єднано його диск?") from None
        restic.run("init")
    # What a power cut has left behind.
    restic.run("unlock")


def _write_the_databases_out() -> None:
    """Before the files: then every file that a database names has already been there."""
    shutil.rmtree(DUMPS, ignore_errors=True)
    DUMPS.mkdir(parents=True)
    password = Path("/run/secrets/backup_db_password").read_text(encoding="utf-8").strip()
    server = Server(("--no-defaults", "--host=db", "--user=backup"), password)
    for name in DATABASES:
        server.dump(name, DUMPS / f"{name}.sql")
    for file in SQLITE_FILES:
        copy_sqlite(DATA / file, DUMPS / file)


def _send() -> dict[str, Any]:
    settings = LAB / ".env"
    sources = [DATA, DUMPS, LAB / "secrets", *([settings] if settings.exists() else [])]
    # A container has another name after every update, and the next copy starts from the last one.
    command = ["backup", "--quiet", "--host=lab", "--group-by=host"]
    command += [f"--exclude={each}" for each in LEFT_OUT]
    command += [str(source) for source in sources]
    try:
        said = restic.run(*command)
    except restic.ResticError as error:
        if error.code != restic.INCOMPLETE:
            raise
        # A letter that somebody was just reading has another name now. That does not happen twice.
        said = restic.run(*command)
    summary: dict[str, Any] = json.loads(said.splitlines()[-1])
    return summary
