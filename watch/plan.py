"""What is watched, as checks.toml says."""

import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from datetime import timedelta
from pathlib import Path

CHECKS = Path(__file__).with_name("checks.toml")

_UNITS = {"m": "minutes", "h": "hours", "d": "days"}

# What each kind of check needs to know.
_DETAILS: Mapping[str, frozenset[str]] = {
    "page": frozenset({"url", "has"}),
    "letter": frozenset(),
    "name": frozenset({"query", "record", "answer"}),
    "certificate": frozenset({"servers", "at_least_left"}),
    "sign": frozenset({"at_most"}),
}
_OPTIONAL = {"has"}


@dataclass(frozen=True)
class Check:
    id: str
    name: str
    kind: str
    # What it means for the firm, where to begin, and where to read on.
    means: str
    first: str
    runbook: str
    # Colleagues see it on the status page.
    is_public: bool = False
    needs: str = ""
    every: timedelta = timedelta(minutes=1)
    # Of a "page".
    url: str = ""
    has: str = ""
    # Of a "name".
    query: str = ""
    record: str = ""
    answer: str = ""
    # Of a "certificate".
    servers: tuple[str, ...] = ()
    at_least_left: float = 0
    # Of a "sign".
    at_most: timedelta = field(default_factory=timedelta)


def read_checks(port: str, path: Path = CHECKS) -> dict[str, Check]:
    """The port is ":7443" in the lab and empty on a real server."""
    sections = tomllib.loads(path.read_text(encoding="utf-8"))
    checks = {id_: _read(path, id_, section, port) for id_, section in sections.items()}
    for check in checks.values():
        seen = [check.id]
        while needed := checks[seen[-1]].needs:
            if needed not in checks:
                raise ValueError(f'{path}, {seen[-1]}: there is no check "{needed}"')
            if needed in seen:
                raise ValueError(f"{path}: {' needs '.join([*seen, needed])}")
            seen.append(needed)
    return checks


def _read(path: Path, id_: str, section: Mapping[str, object], port: str) -> Check:
    kind = str(section.get("kind"))
    if kind not in _DETAILS:
        raise ValueError(f'{path}, {id_}: there is no kind "{kind}"')
    allowed = {each.name for each in fields(Check)} - {"id"}
    details = {name for names in _DETAILS.values() for name in names}
    allowed -= details - _DETAILS[kind]
    required = {"name", "means", "first", "runbook"} | (_DETAILS[kind] - _OPTIONAL)
    if wrong := sorted((section.keys() - allowed) | (required - section.keys())):
        raise ValueError(f"{path}, {id_}: unknown or missing: {', '.join(wrong)}")

    values = {name: _with_port(value, port) for name, value in section.items()}
    for name in {"every", "at_most"} & values.keys():
        values[name] = _duration(str(values[name]))
    return Check(id=id_, **values)  # type: ignore[arg-type]


def _with_port(value: object, port: str) -> object:
    if isinstance(value, str):
        return value.replace("{port}", port)
    if isinstance(value, list):
        return tuple(_with_port(each, port) for each in value)
    return value


def _duration(text: str) -> timedelta:
    match = re.fullmatch(r"([1-9]\d*)([mhd])", text)
    if match is None:
        raise ValueError(f'"{text}" is no time such as 5m, 3h or 8d')
    return timedelta(**{_UNITS[match[2]]: int(match[1])})
