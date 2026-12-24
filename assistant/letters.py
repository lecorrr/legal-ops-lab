"""Questions as they come by mail, and what goes back."""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate
from uuid import uuid4

from assistant.answers import Verdict
from assistant.articles import Section
from assistant.markdown import from_html

FIRM = "fictio.test"
SENDER = Address("Fictio, помічник", "help", FIRM)

# So that an answer to one of these letters is recognised.
_OURS = f".assistant@{FIRM}>"

MOST_CHARACTERS = 2000

# Where a mail program begins to repeat the letter that is being answered, or signs for somebody.
_QUOTE_BEGINS = re.compile(
    r"^\s*(>|--\s*$|_{10,}|-{3,} ?\w+|On .+ wrote:|.*\d.*(пише|писав|писала|написав|написала):?\s*$"
    r"|(Від|From): |(Надіслано|Відправлено) з |Sent from )",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Question:
    asker: Address
    subject: str
    text: str
    message_id: str
    references: str
    # An answer to a letter of the assistant. Whoever writes that was not helped.
    is_reply: bool

    @property
    def name(self) -> str:
        return self.asker.display_name or self.asker.addr_spec


def read(message: EmailMessage) -> Question | None:
    """Nothing when a program has written it, or somebody from outside. Two programs could go on
    answering each other for ever."""
    senders: Sequence[Address] = message["From"].addresses if message["From"] else ()
    if len(senders) != 1 or senders[0].domain.lower() != FIRM or senders[0].username == "help":
        return None
    if str(message.get("Auto-Submitted", "no")).lower() != "no" or "List-Id" in message:
        return None
    subject = re.sub(r"^((re|fwd?|відп|пер):\s*)+", "", str(message["Subject"] or ""), flags=re.I)
    return Question(
        senders[0],
        subject.strip(),
        _own_words(message),
        str(message["Message-ID"] or ""),
        str(message["References"] or ""),
        _OURS in str(message["In-Reply-To"] or ""),
    )


def _own_words(message: EmailMessage) -> str:
    part = message.get_body(("plain", "html"))
    text = str(part.get_content()) if part else ""
    if part and part.get_content_subtype() == "html":
        text = from_html(text)
    lines = []
    for line in text.splitlines():
        if _QUOTE_BEGINS.match(line):
            break
        lines.append(line.rstrip())
    return "\n".join(lines).strip()[:MOST_CHARACTERS]


def answer(question: Question, verdict: Verdict, link: Callable[[str], str]) -> EmailMessage:
    """What a colleague gets."""
    section, lines = verdict.section, ["Вітаю!", ""]
    if section is None:
        lines += ["В інструкціях про це нічого немає, тож ваше запитання вже в адміністратора."]
        lines += ["Він відповість вам сам."]
    elif verdict.words:
        lines += [verdict.words, "", f"Звідки це: {_place(section)}.", "", _quoted(section)]
    elif verdict.is_sure:
        lines += [f"Ось що про це є в інструкції: {_place(section)}.", "", _quoted(section)]
    else:
        lines += ["Не знаю напевно, чи це воно. Найближче до вашого запитання в інструкціях:"]
        lines += [f"{_place(section)}.", "", _quoted(section)]
    if section:
        lines += ["", f"Уся інструкція: {link(section.article)}"]
    if verdict.also:
        lines += ["", "Може, допоможе й це:"]
        lines += [f"- {_place(also)}: {link(also.article)}" for also in verdict.also]
    if section:
        lines += ["", "Не те? Просто дайте відповідь на цей лист, і його прочитає адміністратор."]
    lines += ["", _who_answers(verdict)]
    reply = _letter(question.asker, f"Re: {question.subject or 'Запитання'}", lines)
    if question.message_id:
        reply["In-Reply-To"] = question.message_id
        reply["References"] = f"{question.references} {question.message_id}".strip()
    # Whoever is on holiday does not get into a conversation with a program.
    reply["Auto-Submitted"] = "auto-replied"
    return reply


def _who_answers(verdict: Verdict) -> str:
    if verdict.words:
        return (
            "Відповідь склала програма зі штучним інтелектом, і вона може помилитися. Правильне те,"
            " що написано в інструкції."
        )
    return "Це відповіла програма, яка шукає в інструкціях."


def hand_over(question: Question, reason: str, administrator: str, articles: str) -> EmailMessage:
    """What the administrator gets. An answer to it goes to whoever has asked."""
    lines = [
        f"{question.name} питає:",
        "",
        question.text or question.subject,
        "",
        reason,
        "",
        f"Дайте відповідь на цей лист, і її отримає {question.asker.addr_spec}.",
        f"Питають не вперше? Допишіть це в інструкцію: {articles}",
    ]
    username, _, domain = administrator.partition("@")
    about = question.subject or question.text.partition("\n")[0][:60]
    letter = _letter(Address("", username, domain), f"Запитання: {about}", lines)
    letter["Reply-To"] = question.asker
    return letter


def _letter(to: Address, subject: str, lines: list[str]) -> EmailMessage:
    message = EmailMessage()
    message["From"], message["To"] = SENDER, to
    message["Subject"] = " ".join(subject.split())[:200]
    message["Date"] = formatdate(localtime=True)
    message["Message-ID"] = f"<{uuid4().hex}{_OURS}"
    message.set_content("\n".join(lines) + "\n")
    return message


def _place(section: Section) -> str:
    if section.is_introduction:
        return f"«{section.title}»"
    return f"«{section.title}», «{section.heading}»"


def _quoted(section: Section) -> str:
    """Mail programs show this as a quotation, which it is."""
    return "\n".join(f"> {line}".rstrip() for line in plain(section.text).splitlines())


def plain(markdown: str) -> str:
    """The text without the marks, which a mail program would show as they are."""
    text = re.sub(r"\[([^]]+)]\((https?://[^)]+)\)", r"\1 (\2)", markdown)
    text = re.sub(r"\[([^]]+)]\([^)]*\)", r"«\1»", text)
    text = re.sub(r"\*\*([^*]+)\*\*|(?<!`)`([^`\n]+)`", lambda match: match[1] or match[2], text)
    text = re.sub(r"^(```.*\n?|#+ +)", "", text, flags=re.MULTILINE)
    return "\n".join(_without_tables(text.splitlines()))


def _without_tables(lines: list[str]) -> list[str]:
    """A row becomes a line, with the names of the columns when there are more than two."""
    written, names = list[str](), list[str]()
    for line in lines:
        cells = [cell.strip() for cell in line.split("|")[1:-1]] if line.startswith("|") else []
        if not cells:
            written.append(line)
            names = []
        elif not names:
            names = cells
        elif set(line) - set("|:- "):
            first, *others = cells
            if len(names) == 2:
                written.append(f"- {first}{_between(first, others[0])}{others[0]}")
            else:
                named = (f"{name}: {cell}" for name, cell in zip(names[1:], others, strict=True))
                written.append(f"- {first}. {'; '.join(named)}")
    return written


def _between(one: str, other: str) -> str:
    """Two sentences, or a name and what it stands for."""
    if not other[:1].isupper():
        return ": "
    return " " if one.endswith(("?", "!")) else ". "
