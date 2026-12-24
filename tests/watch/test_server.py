"""The door at which programs say that all is well."""

import json
import socket
from collections.abc import Iterator
from contextlib import closing
from http.client import HTTPConnection
from threading import Thread

import httpx
import pytest

from watch import server
from watch.look import Seen

KEY = "a-key"
heard: list[tuple[str, Seen]] = []


def hear(name: str, seen: Seen) -> bool:
    heard.append((name, seen))
    return name == "backup"


@pytest.fixture(scope="module")
def door() -> Iterator[httpx.Client]:
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    handler = server.handler(lambda: "<h1>Усе працює</h1>", hear, KEY)
    with server.Server(("127.0.0.1", port), handler) as door:
        thread = Thread(target=door.serve_forever)
        thread.start()
        with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False) as client:
            yield client
        door.shutdown()
        thread.join()


def sign(door: httpx.Client, name: str, body: object, key: str = KEY) -> httpx.Response:
    heard.clear()
    headers = {b"X-Watch-Key": key.encode()}
    return door.post(f"/signs/{name}", content=json.dumps(body), headers=headers)


def test_the_page_is_for_everybody(door: httpx.Client) -> None:
    answer = door.get("/")
    assert (answer.status_code, answer.text) == (200, "<h1>Усе працює</h1>")
    assert answer.headers["Cache-Control"] == "no-store"
    assert door.get("/signs/backup").status_code == 404


def test_a_sign_is_heard(door: httpx.Client) -> None:
    assert sign(door, "backup", {"is_well": False, "words": "Немає місця."}).status_code == 204
    assert heard == [("backup", Seen(False, "Немає місця."))]


def test_nobody_without_the_key_is_heard(door: httpx.Client) -> None:
    for key in ("", "another-key", "ключ"):
        assert sign(door, "backup", {"is_well": True, "words": ""}, key).status_code == 403
        assert heard == []


@pytest.mark.parametrize(
    "body", ["", 1, [], {}, {"is_well": "yes", "words": ""}, {"is_well": True}, {"words": "x"}]
)
def test_what_is_no_sign_is_refused(door: httpx.Client, body: object) -> None:
    assert sign(door, "backup", body).status_code == 400
    assert heard == []


def test_a_sign_that_nobody_waits_for_is_refused(door: httpx.Client) -> None:
    assert sign(door, "coffee", {"is_well": True, "words": ""}).status_code == 404


def test_nobody_can_fill_the_memory(door: httpx.Client) -> None:
    assert sign(door, "backup", {"is_well": True, "words": "x" * 5000}).status_code == 413
    for size in ("-1", "many"):
        connection = HTTPConnection(door.base_url.host, door.base_url.port, timeout=5)
        with closing(connection):
            connection.request("POST", "/signs/backup", headers={"Content-Length": size})
            assert connection.getresponse().status == 413
    sign(door, "backup", {"is_well": True, "words": "x" * 1000})
    assert len(heard[0][1].words) == server.MOST_WORDS
