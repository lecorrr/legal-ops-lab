"""Answers colleagues who write to help@ from the firm's instructions.

python3 -m assistant                goes on until it is stopped
python3 -m assistant ask QUESTION   answers here instead of by mail
python3 -m assistant exam [PART]    asks the questions in questions.toml and counts
"""

import imaplib
import os
import smtplib
import sys
import time
from collections import defaultdict, deque
from datetime import UTC, datetime
from email.message import EmailMessage
from pathlib import Path

from assistant import letters
from assistant.answers import consider
from assistant.exam import hold
from assistant.letters import Question
from assistant.library import articles_page, link, read_sections
from assistant.model import Model
from assistant.post import Mailbox, open_mailbox, send
from watch.sign import say

# For the health check of the container.
LAST_LOOK = Path("/tmp/last-look")

BETWEEN_LOOKS = 10
BETWEEN_SIGNS = 300
AFTER_A_FAULT = 30

# Nobody asks more often. A program that answers itself does.
MOST_PER_HOUR = 20

NOT_KNOWN = "В інструкціях відповіді немає."
NOT_HELPED = "Це відповідь на лист помічника: він не допоміг, або людина хоче спитати ще."
TOO_MANY = "Помічник замовк, бо за годину з цієї адреси прийшло надто багато листів."


class Office:
    def __init__(self) -> None:
        self._model = model_from_settings()
        self._administrator = os.environ["ADMINISTRATOR"]
        self._recent: dict[str, deque[float]] = defaultdict(deque)

    def work(self) -> None:
        """Until something breaks."""
        next_sign = 0.0
        with open_mailbox() as mailbox:
            while True:
                for number, message in mailbox.unread():
                    self._handle(message)
                    mailbox.is_done(number)
                LAST_LOOK.touch()
                if time.monotonic() >= next_sign and self._say_that_all_is_well(mailbox):
                    next_sign = time.monotonic() + BETWEEN_SIGNS
                time.sleep(BETWEEN_LOOKS)

    def _say_that_all_is_well(self, mailbox: Mailbox) -> bool:
        mailbox.forget_old(datetime.now(UTC).date())
        sections = read_sections()
        how = f"з моделлю {self._model.name}" if self._model else "без моделі"
        words = f"Розділів в інструкціях: {len(sections)}, {how}."
        return say("assistant", is_well=True, words=words)

    def _handle(self, message: EmailMessage) -> None:
        question = letters.read(message)
        if question is None:
            print("not a question of a colleague", flush=True)
        elif not self._has_patience_with(question.asker.addr_spec):
            print(f"too many letters from {question.asker.addr_spec}", flush=True)
        elif question.is_reply:
            send(self._to_the_administrator(question, NOT_HELPED))
            print("handed over: an answer was not enough", flush=True)
        else:
            self._answer(question)

    def _answer(self, question: Question) -> None:
        verdict = consider(f"{question.subject}\n{question.text}", read_sections(), self._model)
        outgoing = [letters.answer(question, verdict, link)]
        if verdict.section is None:
            outgoing.append(self._to_the_administrator(question, NOT_KNOWN))
        send(*outgoing)
        # What was asked is nobody's business but the mailbox's.
        section = verdict.section
        found = f"{section.article}, {section.heading}" if section else "not in the instructions"
        words = ", in its own words" if verdict.words else ""
        print(f"{found} ({verdict.asked}{words}, {verdict.seconds:.1f} s)", flush=True)

    def _to_the_administrator(self, question: Question, reason: str) -> EmailMessage:
        return letters.hand_over(question, reason, self._administrator, articles_page())

    def _has_patience_with(self, address: str) -> bool:
        times, now = self._recent[address], time.monotonic()
        while times and now - times[0] > 3600:
            times.popleft()
        times.append(now)
        return len(times) <= MOST_PER_HOUR


def model_from_settings() -> Model | None:
    name = os.environ["AI_MODEL"]
    key = Path("/run/secrets/ai_key").read_text(encoding="utf-8").strip()
    return Model(os.environ["AI_URL"], name, key) if name else None


def run() -> None:
    office = Office()
    while True:
        try:
            office.work()
        except (OSError, imaplib.IMAP4.error, smtplib.SMTPException, ValueError) as error:
            print(f"{type(error).__name__}: {error}", flush=True)
        time.sleep(AFTER_A_FAULT)


def ask(question: str) -> None:
    verdict = consider(question, read_sections(), model_from_settings())
    asked = letters.Question(letters.SENDER, "", question, "", "", is_reply=False)
    print(letters.answer(asked, verdict, link).get_content())
    print(f"({verdict.asked}, {verdict.seconds:.1f} s)")


def exam(part: str) -> None:
    sections, model = read_sections(), model_from_settings()
    print(f"{len(sections)} sections in the instructions")
    for each in [None, model] if model else [None]:
        print("\n" + "\n".join(hold(sections, each, part).lines()), flush=True)


def main() -> int:
    match sys.argv[1:]:
        case []:
            run()
        case ["ask", question]:
            ask(question)
        case ["exam"]:
            exam("tuning")
        case ["exam", "tuning" | "held_out" as part]:
            exam(part)
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
