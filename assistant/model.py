"""Lets a language model find and word the answer. It gets the instructions and the question, and
nothing else: it cannot look anything up, write to anybody or remember. What it says is checked
against the section that it names."""

import hashlib
import json
import re
import socket
import ssl
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from assistant.articles import Section

PROMPT = Path(__file__).with_name("prompt.txt").read_text(encoding="utf-8")
# Every answer in the log says which prompt it had.
PROMPT_VERSION = hashlib.sha256(PROMPT.encode()).hexdigest()[:8]

TIMEOUT_SECONDS = 180

# For the prompt, the sections, the question and the answer together.
MOST_TOKENS = 16384
MOST_TOKENS_OF_AN_ANSWER = 400
MOST_CHARACTERS = 1000

# Whatever a reader would copy: numbers, addresses, keys, and names of buttons in quotes.
_FACTS = re.compile(r"«[^»]+»|`[^`]+`|\S+://\S+|[\w@./:+-]*[\d@][\w@./:+-]*")
_NUMBERS_OF_STEPS = re.compile(r"^\s*\d+[.)]\s", re.MULTILINE)

_ANSWER = {
    "type": "object",
    "properties": {"section": {"type": "integer"}, "answer": {"type": "string"}},
    "required": ["section", "answer"],
    "additionalProperties": False,
}


class ModelError(Exception):
    pass


@dataclass(frozen=True)
class Said:
    # None when the model found no answer.
    section: Section | None
    # Empty when there was something in it that the section does not say.
    words: str
    seconds: float


class Model:
    """In Ollama on this computer, or behind any server with the interface of OpenAI."""

    def __init__(self, address: str, name: str, key: str) -> None:
        self.name = name
        self._address, self._key = urlsplit(address), key

    def answer(self, question: str, sections: Sequence[Section]) -> Said:
        messages = [
            {"role": "system", "content": PROMPT},
            {"role": "user", "content": _task(question, sections)},
        ]
        began = time.monotonic()
        number, words = _read(self._ask(messages))
        seconds = time.monotonic() - began
        if not 0 <= number <= len(sections):
            raise ModelError(f"there is no section {number}")
        if number == 0:
            return Said(None, "", seconds)
        section = sections[number - 1]
        is_true = bool(words) and not strange_facts(words, section, question)
        return Said(section, words if is_true else "", seconds)

    def _ask(self, messages: Sequence[Mapping[str, str]]) -> str:
        body: dict[str, Any] = {"model": self.name, "messages": messages}
        try:
            if self._address.scheme == "unix":
                # Its own interface, because the other one cannot say how much text has to fit. By
                # itself Ollama takes 4096 tokens and leaves the rest out without a word.
                body |= {"stream": False, "think": False, "format": _ANSWER}
                body["options"] = {
                    "temperature": 0,
                    "num_ctx": MOST_TOKENS,
                    "num_predict": MOST_TOKENS_OF_AN_ANSWER,
                }
                said = self._post(Door(self._address.path), "/api/chat", body)
                return str(said["message"]["content"])
            body |= {"temperature": 0, "reasoning_effort": "none"}
            body["max_completion_tokens"] = MOST_TOKENS_OF_AN_ANSWER
            schema = {"name": "answer", "strict": True, "schema": _ANSWER}
            body["response_format"] = {"type": "json_schema", "json_schema": schema}
            path = f"{self._address.path.rstrip('/')}/chat/completions"
            said = self._post(self._connection(), path, body)
            return str(said["choices"][0]["message"]["content"])
        except (LookupError, TypeError) as error:
            raise ModelError(f"no answer in what came back: {error!r}") from error

    def _connection(self) -> HTTPConnection:
        host = self._address.netloc
        if self._address.scheme == "http":
            return HTTPConnection(host, timeout=TIMEOUT_SECONDS)
        trust = ssl.create_default_context()
        return HTTPSConnection(host, timeout=TIMEOUT_SECONDS, context=trust)

    def _post(self, connection: HTTPConnection, path: str, body: Mapping[str, Any]) -> Any:
        headers = {"Content-Type": "application/json"}
        if self._key:
            headers["Authorization"] = f"Bearer {self._key}"
        try:
            connection.request("POST", path, json.dumps(body), headers)
            response = connection.getresponse()
            text = response.read().decode("utf-8", "replace")
            if response.status != 200:
                raise ModelError(f"{response.status}: {text:.300}")
            return json.loads(text)
        except (OSError, HTTPException, ValueError) as error:
            raise ModelError(f"{type(error).__name__}: {error}") from error
        finally:
            connection.close()


class Door(HTTPConnection):
    """A connection through a file, see door.py."""

    def __init__(self, path: str) -> None:
        super().__init__("localhost", timeout=TIMEOUT_SECONDS)
        self._path = path

    def connect(self) -> None:
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self._path)


def _task(question: str, sections: Sequence[Section]) -> str:
    texts = [
        f'<розділ номер="{number}" інструкція="{section.title}" назва="{section.heading}">\n'
        f"{section.text}\n</розділ>"
        for number, section in enumerate(sections, 1)
    ]
    return "\n\n".join([*texts, f"<запитання>\n{question}\n</запитання>"])


def _read(answer: str) -> tuple[int, str]:
    try:
        said = json.loads(answer)
    except ValueError as error:
        raise ModelError(f"not JSON: {answer:.300}") from error
    match said:
        case {"section": int(number), "answer": str(words)} if not isinstance(number, bool):
            return number, words.strip()[:MOST_CHARACTERS]
    raise ModelError(f"not as asked: {answer:.300}")


def strange_facts(words: str, section: Section, question: str) -> list[str]:
    """What the model names, and neither the section nor the question does."""
    known = _bare("\n".join([section.title, section.heading, section.text, question]))
    found = _FACTS.findall(_NUMBERS_OF_STEPS.sub("", words))
    facts = (_bare(fact).strip(" .,:;!()+-/") for fact in found)
    return [
        fact for fact in facts if fact and not re.search(rf"(?<!\w){re.escape(fact)}(?!\w)", known)
    ]


def _bare(text: str) -> str:
    """Without what makes no difference: case, quotes, bold type and kinds of apostrophes."""
    return " ".join(re.sub(r"[«»`*]", "", re.sub("[’ʼ]", "'", text.lower())).split())
