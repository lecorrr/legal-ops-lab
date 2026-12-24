"""What the programs of the lab said while a test failed. Whoever looks for the reason is often not
at the computer where it happened, and has only the output of the tests."""

import re
from datetime import UTC, datetime, timedelta

from lab import ROOT, compose

FOLDER = ROOT / "out" / "failed"

# The cause can be a little older than the test that it breaks.
BEFORE = timedelta(seconds=20)
MOST_LINES = 40
LINE_LENGTH = 220

TROUBLE = re.compile(
    r"\b(crit(ical)?|deferred|denied|emerg|errors?|exception|failed|fatal|panic|refused|throttling|"
    r'timed out|unavailable|warn(ing)?)\b|HTTP/1.1" 5',
    re.IGNORECASE,
)


def keep(test: str, began: float) -> str:
    """Keeps everything that was said since then in a file, and returns the lines about trouble."""
    since = datetime.fromtimestamp(began, UTC) - BEFORE
    said = compose("logs", "--no-color", "--timestamps", "--since", since.isoformat())
    lines = [_short(line) for line in _by_time(_without_secrets(said).splitlines())]
    path = FOLDER / f"{re.sub(r'[^A-Za-z0-9_.-]+', '-', test)}.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    trouble = [line[:LINE_LENGTH] for line in lines if TROUBLE.search(line)]
    return "\n".join([*trouble[-MOST_LINES:], f"All of it is in {path.relative_to(ROOT)}"])


def _by_time(lines: list[str]) -> list[str]:
    return sorted(lines, key=lambda line: line.partition("| ")[2].partition(" ")[0])


def _short(line: str) -> str:
    """Makes "15:04:49.497 smtp-1 text" of "smtp-1  | 2026-12-24T15:04:49.497913597Z text"."""
    return re.sub(r"^(\S+) *\| \S+?T([\d:]+\.\d{3})\d*Z", r"\2 \1", line)


def _without_secrets(text: str) -> str:
    """The key of the news form, for example, is a part of an address, so the CRM's log has it."""
    for path in (ROOT / "secrets").iterdir():
        value = path.read_text().strip() if path.is_file() else ""
        if value and "\n" not in value:
            text = text.replace(value, f"[{path.name}]")
    return text
