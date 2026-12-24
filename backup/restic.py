"""restic makes the copies. They are encrypted before they leave, and what did not change is kept
once."""

import json
import os
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

# Its own words for how it ended.
INCOMPLETE, NO_REPOSITORY = 3, 10

# At night the vault throws old copies away, and the others wait so long.
_WAIT_FOR_LOCK = "--retry-lock=10m"
TIMEOUT_SECONDS = 3600


class ResticError(Exception):
    def __init__(self, code: int, words: str) -> None:
        super().__init__(words)
        self.code = code


@dataclass(frozen=True)
class Snapshot:
    id: str
    time: datetime
    files: int
    size: int

    @property
    def short_id(self) -> str:
        return self.id[:8]


def run(*arguments: str) -> str:
    done = subprocess.run(
        ["restic", _WAIT_FOR_LOCK, "--json", *arguments],
        env=environment(),
        capture_output=True,
        text=True,
        timeout=TIMEOUT_SECONDS,
        check=False,
    )
    if done.returncode:
        raise ResticError(done.returncode, complaint(done.stderr) or f"code {done.returncode}")
    return done.stdout


def environment() -> dict[str, str]:
    """The rest is set in compose.yaml. restic reads only the key from a file."""
    password = Path("/run/secrets/vault_password").read_text(encoding="utf-8").strip()
    return os.environ | {"RESTIC_REST_PASSWORD": password}


def snapshots() -> list[Snapshot]:
    """The oldest first."""
    found = [
        Snapshot(
            each["id"],
            datetime.fromisoformat(each["time"]),
            each["summary"]["total_files_processed"],
            each["summary"]["total_bytes_processed"],
        )
        for each in json.loads(run("snapshots")) or []
    ]
    return sorted(found, key=lambda snapshot: snapshot.time)


def complaint(errors: str) -> str:
    """The last thing it said, which is JSON most of the time, without the places in its code."""
    last = errors.strip().rpartition("\n")[2]
    try:
        said = json.loads(last)
        last = said.get("message") or said["error"]["message"]
    except (ValueError, KeyError):
        pass
    return str(last).partition("\n")[0]
