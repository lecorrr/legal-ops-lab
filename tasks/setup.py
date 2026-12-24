"""Brings the board to what board.toml says. Runs at every start; a second time it changes nothing.

Cards, and columns that people have added, stay as they are. A column of ours that is missing comes
back, and so does the name of the board.
"""

from tasks.accounts import as_auditor, read_accounts, vikunja
from tasks.api import Api, ApiError, secret
from tasks.board import AUDITOR, PERMISSIONS, Board, Plan, board_of, find_board, read_plan

AUDITOR_EMAIL = "tasks@fictio.test"
AUDITOR_NAME = "Перевірка сайту"


def prepare_auditor() -> Api:
    """Its account, with the password from secrets/."""
    password = secret("tasks_audit_password")
    if AUDITOR not in read_accounts(vikunja("user", "list")):
        create = ("user", "create", "--username", AUDITOR, "--email", AUDITOR_EMAIL)
        vikunja(*create, password=password, sends_mail=False)
    api = as_auditor()
    try:
        settings = api.get("/user/settings/general")
    except ApiError:
        # There is a new password in secrets/, or somebody has guessed until the account was locked.
        reset = ("user", "reset-password", AUDITOR, "--direct")
        vikunja(*reset, password=password, sends_mail=False)
        vikunja("user", "change-status", AUDITOR, "--enable")
        settings = api.get("/user/settings/general")
    # Nobody waits for its reminders.
    wanted = {**settings, "name": AUDITOR_NAME, "overdue_tasks_reminders_enabled": False}
    if wanted != settings:
        api.put("/user/settings/general", wanted)
    return api


def prepare_board(api: Api, plan: Plan) -> Board:
    queue, in_work, _, done = plan.columns
    about = {"title": plan.title, "identifier": plan.code, "description": plan.description}
    board = find_board(api, plan)
    if board is None:
        board = board_of(api, api.post("/projects", about, format="markdown"))
        # What a new project calls its columns.
        names = {"To-Do": queue, "Doing": in_work, "Done": done}
        columns = {names[title]: number for title, number in board.columns.items()}
    else:
        api.patch(f"/projects/{board.project}", {**about, "is_archived": False})
        columns = dict(board.columns)

    view = f"/projects/{board.project}/views/{board.view}"
    for place, title in enumerate(plan.columns, start=1):
        column = {"title": title, "position": place * 100}
        if title in columns:
            api.put(f"{view}/buckets/{columns[title]}", column)
        else:
            columns[title] = api.post(f"{view}/buckets", column)["id"]

    # The board comes before the list, the calendar and the table, and it knows two columns.
    first = {"title": "Kanban", "view_kind": "kanban", "position": 50}
    known = {"default_bucket_id": columns[queue], "done_bucket_id": columns[done]}
    api.put(view, {**first, "bucket_configuration_mode": "manual", **known})
    return Board(board.project, board.view, columns)


def prepare_teams(api: Api, plan: Plan, board: Board) -> None:
    teams = {team["name"]: team["id"] for team in api.every("/teams")}
    shared = {
        team["id"]: team["permission"] for team in api.every(f"/projects/{board.project}/teams")
    }
    for name, permission in plan.teams.items():
        number = teams.get(name) or api.post("/teams", {"name": name})["id"]
        wanted = {"team_id": number, "permission": PERMISSIONS[permission]}
        if number not in shared:
            api.post(f"/projects/{board.project}/teams", wanted)
        elif shared[number] != wanted["permission"]:
            api.put(f"/projects/{board.project}/teams/{number}", wanted)


def main() -> None:
    plan = read_plan()
    api = prepare_auditor()
    prepare_teams(api, plan, prepare_board(api, plan))
    print("The board is set up")


if __name__ == "__main__":
    main()
