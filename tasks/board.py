"""The board of the website: what board.toml wants, and where it is in the task manager."""

import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tasks.api import Api

PLAN = Path(__file__).with_name("board.toml")

# The account that owns the board and writes the cards of the audit.
AUDITOR = "audit"
PERMISSIONS = {"read": 0, "write": 1, "admin": 2}


class BoardError(Exception):
    """The board is not as the audit needs it."""


@dataclass(frozen=True)
class Plan:
    title: str
    code: str
    description: str
    columns: tuple[str, str, str, str]
    teams: Mapping[str, str]


def read_plan(path: Path = PLAN) -> Plan:
    values = tomllib.loads(path.read_text(encoding="utf-8"))
    queue, in_work, in_review, done = values["columns"]
    unknown = set(values["teams"].values()) - PERMISSIONS.keys()
    if unknown:
        raise ValueError(f"{path}: a team cannot have {', '.join(sorted(unknown))}")
    return Plan(
        title=values["title"],
        code=values["code"],
        description=values["description"],
        columns=(queue, in_work, in_review, done),
        teams=values["teams"],
    )


@dataclass(frozen=True)
class Board:
    project: int
    view: int
    # Their numbers by title.
    columns: Mapping[str, int]


def find_board(api: Api, plan: Plan) -> Board | None:
    """The one project of the auditor that others see. Everybody who may write cards may also give
    it another name."""
    for project in api.every("/projects"):
        is_own = project["owner"]["username"] == AUDITOR
        if is_own and (project["is_shared"] or project["identifier"] == plan.code):
            return board_of(api, project)
    return None


def require_board(api: Api, plan: Plan) -> Board:
    board = find_board(api, plan)
    lacks = set(plan.columns) - (board.columns.keys() if board else set())
    if board is None or lacks:
        raise BoardError(f"The board has no {', '.join(sorted(lacks))}. To bring it back: make up")
    return board


def board_of(api: Api, project: Mapping[str, Any]) -> Board:
    view = next(view for view in project["views"] if view["view_kind"] == "kanban")
    columns = api.every(f"/projects/{project['id']}/views/{view['id']}/buckets")
    return Board(project["id"], view["id"], {column["title"]: column["id"] for column in columns})
