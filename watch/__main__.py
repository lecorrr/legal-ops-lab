"""Looks once a minute whether everything works, and tells the administrator when it does not.

python3 -m watch           goes on until it is stopped
python3 -m watch status    how everything was at the last look
"""

import os
import sys
import time
from collections.abc import Mapping
from concurrent.futures import Future, ThreadPoolExecutor, wait
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Thread
from urllib.request import urlopen

from watch import look, server
from watch.history import History
from watch.look import Seen
from watch.page import render
from watch.plan import Check, read_checks
from watch.states import NOT_HEARD, NOT_SEEN, State, after, news
from watch.tell import Channel, Mail, Telegram, deliver, letters
from watch.words import clock, day, duration

MEMORY = Path("/var/lib/watch/watch.db")

# For the health check of the container.
LAST_ROUND = Path("/tmp/last-round")

# After a failure nobody waits five minutes for the next look.
MOST_PATIENCE = timedelta(minutes=1)

# Between two rounds there is a second. Much more means that the computer has slept.
SLEPT = timedelta(minutes=5)

BETWEEN_HEARTBEATS = timedelta(minutes=1)
BETWEEN_DELIVERIES = timedelta(seconds=30)


class Watch:
    def __init__(self) -> None:
        port = os.environ["HTTPS_PORT"]
        self.checks = read_checks("" if port == "443" else f":{port}")
        self.history = History(MEMORY)
        known = self.history.states()
        self.states = {id_: known.get(id_, State()) for id_ in self.checks}
        self._awake_since = self._last_round = _now()
        self._password = _secret("watch_mail_password")
        self._pool = ThreadPoolExecutor(len(self.checks))
        self._running: dict[str, Future[Seen]] = {}
        self._due = dict.fromkeys(self.checks, self._awake_since)
        # A minute is short for people and long for a test.
        self._pace = float(os.environ["WATCH_SECONDS"]) / 60

    def round(self) -> list[tuple[str, str]]:
        """Looks at what is due, and returns what there is to tell."""
        now = _now()
        if now - self._last_round > SLEPT:
            self._awake_since = now
        self._last_round = now

        for id_, check in self.checks.items():
            if id_ not in self._running and now >= self._due[id_]:
                self._running[id_] = self._pool.submit(self._look, check)
        # A letter can take a minute, and nothing else has to wait for it.
        wait([run for id_, run in self._running.items() if self.checks[id_].kind != "letter"])
        done = [id_ for id_, run in self._running.items() if run.done()]
        return self._note({id_: self._running.pop(id_).result() for id_ in done}) if done else []

    def _look(self, check: Check) -> Seen:
        try:
            if check.kind == "letter":
                return look.letter(check, self._password)
            if check.kind == "sign":
                return self._sign(check)
            return look.KINDS[check.kind](check)
        except Exception as error:  # noqa: BLE001 - a fault in one check must not end the others
            return Seen(False, f"Перевірка зламалася: {type(error).__name__}: {error}.")

    def _sign(self, check: Check) -> Seen:
        """After a start, and after the computer has slept, everybody gets the time between two
        signs."""
        sign, now = self.history.sign(check.id), _now()
        last = max(sign.at, self._awake_since) if sign else self._awake_since
        if now - last > check.at_most:
            return Seen(False, f"Мовчить уже {duration(now - last)}.")
        return sign.seen if sign else Seen(True, NOT_HEARD)

    def _note(self, looks: Mapping[str, Seen]) -> list[tuple[str, str]]:
        now, before = _now(), self.states
        states = dict(before)
        for id_, seen in looks.items():
            check = self.checks[id_]
            states[id_] = after(before[id_], seen, check, now)
            pause = check.every if seen.is_well else min(check.every, MOST_PATIENCE)
            self._due[id_] = now + pause * self._pace
        told, self.states = news(self.checks, before, states, now)
        are_well = {id_: seen.is_well for id_, seen in looks.items()}
        self.history.record(self.states, are_well, day(now))
        return letters(told, self.checks, self.states, now, os.environ["RUNBOOK_URL"])

    def hear(self, id_: str, seen: Seen) -> bool:
        if id_ not in self.checks or self.checks[id_].kind != "sign":
            return False
        self.history.note_sign(id_, seen, _now())
        return True

    def page(self) -> str:
        return render(self.checks, self.states, self.history.days(), _now())


def run() -> None:
    watch = Watch()
    channels = _channels()
    handler = server.handler(watch.page, watch.hear, _secret("watch_key"))
    door = server.Server(("", server.PORT), handler)
    Thread(target=door.serve_forever, daemon=True).start()
    heartbeat = os.environ["HEARTBEAT_URL"]
    next_beat = next_delivery = _now()

    while True:
        told = watch.round()
        now = _now()
        for subject, text in told:
            print(subject, flush=True)
            for channel in channels:
                watch.history.post(channel, subject, text, now)
        if told or now >= next_delivery:
            deliver(watch.history, channels, now)
            next_delivery = now + BETWEEN_DELIVERIES
        if heartbeat and now >= next_beat:
            _beat(heartbeat)
            next_beat = now + BETWEEN_HEARTBEATS
        LAST_ROUND.touch()
        time.sleep(1)


def _beat(url: str) -> None:
    """Tells somebody outside that the watch itself is alive."""
    try:
        with urlopen(url, timeout=10) as response:
            response.read()
    except OSError as error:
        print(f"heartbeat: {error}", flush=True)


def _channels() -> Mapping[str, Channel]:
    settings = os.environ
    telegram = Telegram(
        settings["TELEGRAM_API"], _secret("telegram_token"), settings["TELEGRAM_ALERT_CHAT"]
    )
    return {"telegram": telegram, "mail": Mail(settings["ALERT_SMTP"], settings["ALERT_EMAIL"])}


def status() -> None:
    """Everything, also what is not on the page."""
    checks, states, now = read_checks(""), History(MEMORY).states(), _now()
    width = max(len(check.name) for check in checks.values())
    marks = []
    for id_, check in checks.items():
        state = states.get(id_, State())
        since = f" Так з {clock(state.failing_since, now)}." if state.failing_since else ""
        marks.append(_mark(state))
        print(f"{marks[-1]} {check.name:{width}}  {state.words}{since}")
    if "…" in marks:
        print("\nПісля першого запуску всі озиваються за одну-дві хвилини.")


def _mark(state: State) -> str:
    if state.is_down:
        return "✗"
    if state.failures:
        return "?"
    return "…" if state.words in {NOT_SEEN, NOT_HEARD} else "✓"


def _now() -> datetime:
    return datetime.now(UTC)


def _secret(name: str) -> str:
    return Path("/run/secrets", name).read_text(encoding="utf-8").strip()


def main() -> int:
    match sys.argv[1:]:
        case []:
            run()
        case ["status"]:
            status()
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
