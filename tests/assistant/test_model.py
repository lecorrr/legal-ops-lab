"""A model finds and words the answer, and nothing that it has invented reaches a colleague."""

import json
import re
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

import pytest

from assistant.answers import consider
from assistant.door import open_door
from assistant.model import PROMPT, Model, strange_facts
from instructions import all_sections, section

SECTIONS = all_sections()
QUESTION = "не можу надіслати клієнтові великий файл"
RIGHT = section("Коли листа немає")


class Server(HTTPServer):
    """Speaks like Ollama and like OpenAI. What the model says is decided in the test."""

    says: Any = None
    status = 200
    asked: dict[str, Any]
    path = ""
    key = ""


class Handler(BaseHTTPRequestHandler):
    server: Server

    def do_POST(self) -> None:
        server = self.server
        server.path, server.key = self.path, self.headers.get("Authorization", "")
        server.asked = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        content = {"content": server.says}
        is_ollama = self.path == "/api/chat"
        answer = {"message": content} if is_ollama else {"choices": [{"message": content}]}
        body = json.dumps(answer).encode()
        self.send_response(server.status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_: object) -> None:
        pass


@pytest.fixture
def server() -> Iterator[Server]:
    with Server(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        yield server
        server.shutdown()


@pytest.fixture
def ollama(server: Server, tmp_path: Path) -> Model:
    """On this computer, behind the door."""
    door = tmp_path / "model.sock"
    address = ("127.0.0.1", server.server_port)
    Thread(target=open_door, args=(door, address), daemon=True).start()
    while not door.exists():
        pass
    return Model(f"unix:{door}", "gemma", "")


@pytest.fixture
def hosted(server: Server) -> Model:
    return Model(f"http://127.0.0.1:{server.server_port}/v1", "somebody's", "a-key")


def says(number: int, words: str) -> str:
    return json.dumps({"section": number, "answer": words})


def number_of(asked: dict[str, Any], heading: str) -> int:
    """The number that a section has in this question."""
    [found] = re.findall(
        rf'<розділ номер="(\d+)".*назва="{heading}">', asked["messages"][1]["content"]
    )
    return int(found)


@pytest.fixture
def right(server: Server, ollama: Model) -> int:
    """The number of the right section, which is the same in every question."""
    server.says = says(0, "")
    consider(QUESTION, SECTIONS, ollama)
    return number_of(server.asked, RIGHT.heading)


def test_a_good_answer_is_used(server: Server, ollama: Model, right: int) -> None:
    server.says = says(right, "Дайте посилання на файл: листи понад 25 МБ не проходять.")
    verdict = consider(QUESTION, SECTIONS, ollama)
    assert verdict.section == RIGHT
    assert verdict.words == "Дайте посилання на файл: листи понад 25 МБ не проходять."
    assert verdict.also
    assert RIGHT not in verdict.also
    assert verdict.asked.startswith("gemma, prompt ")


def test_the_model_reads_all_instructions_before_the_question(
    server: Server, ollama: Model
) -> None:
    server.says = says(0, "")
    consider(QUESTION, SECTIONS, ollama)
    system, user = server.asked["messages"]
    assert system["content"] == PROMPT
    assert user["content"].count("<розділ ") == len(SECTIONS)
    assert user["content"].endswith(f"<запитання>\n{QUESTION}\n</запитання>")
    assert server.asked["options"]["num_ctx"] == 16384
    assert server.asked["think"] is False


def test_what_is_invented_is_dropped_and_the_instruction_answers(
    server: Server, ollama: Model, right: int
) -> None:
    server.says = says(right, "Листи понад 50 МБ не проходять, натисніть «Стиснути».")
    verdict = consider(QUESTION, SECTIONS, ollama)
    assert (verdict.section, verdict.words) == (RIGHT, "")


def test_the_model_may_say_that_it_does_not_know(server: Server, ollama: Model) -> None:
    server.says = says(0, "Може, спитайте в бухгалтерії.")
    verdict = consider("коли зарплата", SECTIONS, ollama)
    assert (verdict.section, verdict.words) == (None, "")


@pytest.mark.parametrize(
    "answer",
    [
        "Дуже просто!",
        "[]",
        '{"section": "2", "answer": ""}',
        '{"section": true, "answer": ""}',
        says(999, ""),
        None,
    ],
)
def test_nonsense_does_not_stop_the_answers(server: Server, ollama: Model, answer: object) -> None:
    server.says = answer
    assert consider("Коли листа немає", SECTIONS, ollama).section == RIGHT


def test_without_the_model_the_search_answers(
    server: Server, ollama: Model, tmp_path: Path
) -> None:
    server.status = 500
    assert consider("Коли листа немає", SECTIONS, ollama).asked == "search alone"
    gone = Model(f"unix:{tmp_path}/nobody.sock", "gemma", "")
    assert consider("Коли листа немає", SECTIONS, gone).section == RIGHT


def test_a_model_of_somebody_else_is_asked_in_the_usual_way(server: Server, hosted: Model) -> None:
    server.says = says(1, "")
    assert consider(QUESTION, SECTIONS, hosted).section == SECTIONS[0]
    assert (server.path, server.key) == ("/v1/chat/completions", "Bearer a-key")
    assert server.asked["response_format"]["type"] == "json_schema"
    assert server.asked["temperature"] == 0


@pytest.mark.parametrize(
    ("words", "strange"),
    [
        ("1. Гляньте у спам.\n2. Зачекайте 5 хвилин.", ["5"]),
        ("Листи понад `25 МБ` не проходять.", []),
        ("Пишіть на help@fictio.test.", ["help@fictio.test"]),
        ("Файл відкриється на https://files.example.org/a.", ["https://files.example.org/a"]),
        ("Натисніть «СПАМ».", []),
        ("Ви писали про 40 МБ.", []),
        ("Натисніть «Архів».", ["архів"]),
    ],
)
def test_facts_have_to_be_in_the_section_or_the_question(words: str, strange: list[str]) -> None:
    assert strange_facts(words, RIGHT, "не йде файл 40 МБ") == strange
