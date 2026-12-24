"""The second half of a restore. The lab stands still, and what "fetch" has brought is in order.

python3 -m backup.restore files        the volumes, secrets/ and .env
python3 -m backup.restore databases    into a database server that is new and empty
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from backup.contents import DATA, DATABASES, DUMPS, LAB, SQLITE_FILES, within
from backup.databases import Server
from backup.trying import FETCHED

# These two have just opened the vault. The old ones may not do so any more.
KEYS_OF_THE_VAULT = {"backup_key", "vault_password"}


def files() -> None:
    dumps = within(FETCHED, DUMPS)
    for volume in sorted(DATA.iterdir()):
        print(volume.name, flush=True)
        _replace(volume, within(FETCHED, volume))
    for file in SQLITE_FILES:
        _copy(f"{dumps / file}", DATA / file)
    _bring_secrets_back()


def _replace(target: Path, source: Path) -> None:
    """The folder itself stays, because a volume hangs on it."""
    for old in target.iterdir():
        if old.is_dir() and not old.is_symlink():
            shutil.rmtree(old)
        else:
            old.unlink()
    _copy(f"{source}/.", target)


def _bring_secrets_back() -> None:
    """They belong to whoever has this repository here, who can be somebody else than before."""
    secrets = within(FETCHED, LAB / "secrets")
    for key in KEYS_OF_THE_VAULT:
        (secrets / key).unlink(missing_ok=True)
    (LAB / "secrets").mkdir(mode=0o700, exist_ok=True)
    _copy(f"{secrets}/.", LAB / "secrets")
    settings = _bring_settings_back()
    owner = LAB.stat()
    for path in (*settings, LAB / "secrets", *(LAB / "secrets").rglob("*")):
        os.chown(path, owner.st_uid, owner.st_gid)


def _bring_settings_back() -> list[Path]:
    """On a new computer .env already says where the vault is, so a person has to put the two
    together. Returns what was written."""
    old, new = within(FETCHED, LAB / ".env"), LAB / ".env"
    if not old.exists() or (new.exists() and new.read_bytes() == old.read_bytes()):
        return []
    if not new.exists():
        _copy(f"{old}", new)
        return [new]
    beside = LAB / "out/env-of-the-copy"
    beside.parent.mkdir(exist_ok=True)
    _copy(f"{old}", beside)
    return [beside.parent, beside]


def _copy(source: str, target: Path) -> None:
    """With the owners, the rights and the times. "FOLDER/." means what is in it."""
    subprocess.run(["cp", "--archive", source, target], check=True)


def databases() -> None:
    password = (LAB / "secrets/db_root_password").read_text(encoding="utf-8").strip()
    server = Server(("--no-defaults", "--host=db", "--user=root"), password)
    for name in DATABASES:
        print(f"database {name}", flush=True)
        server.load(within(FETCHED, DUMPS) / f"{name}.sql")
    shutil.rmtree(FETCHED)


def main() -> int:
    match sys.argv[1:]:
        case ["files"]:
            files()
        case ["databases"]:
            databases()
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
