"""What belongs to a copy, and where it lies in there."""

from pathlib import Path

# Every volume that compose.yaml mounts here.
DATA = Path("/data")
# The folder of this repository. Only what is not in git comes from here: secrets/ and .env.
LAB = Path("/lab")
WORK = Path("/work")

# Databases cannot be copied while they are in use, so they are written out here first.
DUMPS = WORK / "dumps"
DATABASES = ("site", "crm", "tasks")
SQLITE_FILES = ("automation-data/database.sqlite", "webmail-data/sqlite.db")

# Whatever their programs make again by themselves.
LEFT_OUT = (
    *(f"{DATA}/{file}*" for file in SQLITE_FILES),
    f"{DATA}/automation-data/*.log",
    f"{DATA}/crm-data/cache",
    f"{DATA}/crm-data/logs",
    f"{DATA}/crm-data/tmp",
    f"{DATA}/tasks-files/.tmp",
)


def within(folder: Path, path: Path) -> Path:
    """Where something is when a copy has been unpacked into a folder."""
    return folder / path.relative_to("/")
