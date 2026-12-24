"""Looks at the site as a visitor does, writes cards for what is wrong, and checks the ones that
people say are done.

    python3 -m tasks.audit          goes on until it is stopped
    python3 -m tasks.audit now      looks at everything once
    python3 -m tasks.audit week     sends the summary of the week now
"""

import fcntl
import os
import sys
import time
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from tasks.accounts import URL
from tasks.api import Api, ApiError, secret
from tasks.audit.cards import Cards
from tasks.audit.crawl import Site, SiteDown, crawl
from tasks.audit.week import next_monday, send, summary
from tasks.audit.work import FIRM_TIME, Work, read_rules
from tasks.board import AUDITOR, Board, BoardError, read_plan, require_board
from watch.sign import say

NIGHT = 3

# For the health check of the container.
LAST_ROUND = Path("/tmp/last-round")
LOCK = Path("/tmp/audit.lock")


class Audit:
    def __init__(self) -> None:
        self._api = Api(URL, AUDITOR, secret("tasks_audit_password"))
        self._plan, self._rules = read_plan(), read_rules()
        self._address = os.environ["TASKS_URL"].removesuffix(":443")
        self._home = os.environ["SITE_URL"].removesuffix(":443") + "/"
        self._board: Board | None = None
        self._cards: Cards | None = None

    def look(self, *, at_everything: bool) -> None:
        with _alone():
            work = Work(self._on_the_board(), self._rules, self._home, self._visit, self._members)
            for line in work.look(at_everything=at_everything):
                print(line, flush=True)

    def tell_the_week(self) -> None:
        cards = self._on_the_board()
        week = summary(cards.load(), datetime.now(FIRM_TIME), cards.address)
        send(week, os.environ["WEEK_URL"], secret("audit_hook_key"))
        print(f"the week: done {week['done']}, open {week['open']}", flush=True)

    def _on_the_board(self) -> Cards:
        """Looks for the board every time, because people can change it meanwhile."""
        board = require_board(self._api, self._plan)
        if self._cards is None or board != self._board:
            self._board = board
            self._cards = Cards(self._api, board, self._plan, self._address)
        return self._cards

    def _visit(self, also: Iterable[str]) -> Site:
        return crawl(self._home, also)

    def _members(self, team: str) -> list[int]:
        return [
            member["id"]
            for record in self._api.every("/teams")
            if record["name"] == team
            for member in record["members"] or []
            if member["username"] != AUDITOR
        ]


@contextmanager
def _alone() -> Iterator[None]:
    """Two at once would write every card twice."""
    with LOCK.open("w") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield


def _next_night(now: datetime) -> datetime:
    night = now.replace(hour=NIGHT, minute=0, second=0, microsecond=0)
    return night if night > now else night + timedelta(days=1)


def run() -> None:
    """At the start everything, then what people wait for, and everything again every night."""
    pause = int(os.environ["ROUND_SECONDS"])
    now = datetime.now(FIRM_TIME)
    night, monday = now, next_monday(now)
    audit = Audit()

    while True:
        now = datetime.now(FIRM_TIME)
        try:
            audit.look(at_everything=now >= night)
            if now >= night:
                night = _next_night(now)
            if now >= monday:
                audit.tell_the_week()
                monday = next_monday(now)
            LAST_ROUND.touch()
            say("audit", is_well=True, words="Обхід закінчено.")
        except SiteDown as error:
            print(f"The site has trouble, so nothing was looked at: {error}", flush=True)
            say("audit", is_well=True, words="Чекає, доки сайт відповість.")
        except BoardError as error:
            print(error, flush=True)
            say("audit", is_well=False, words="На дошці чогось бракує, поверне це make up.")
        except (ApiError, OSError) as error:
            print(f"The task manager does not answer: {error}", flush=True)
        time.sleep(pause)


def main() -> int:
    commands = {"now": lambda audit: audit.look(at_everything=True), "week": Audit.tell_the_week}
    match sys.argv[1:]:
        case []:
            run()
        case [name] if name in commands:
            try:
                commands[name](Audit())
            except (ApiError, BoardError, SiteDown, OSError) as error:
                print(error, file=sys.stderr)
                return 1
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
