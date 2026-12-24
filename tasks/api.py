"""Talks to the task manager as one of its accounts."""

import json
import time
from collections.abc import Iterator, Mapping
from http import HTTPStatus
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

# A little less than in config.yml, so that no token runs out on its way.
TOKEN_SECONDS = 50
TIMEOUT_SECONDS = 30


class ApiError(Exception):
    """The task manager refused. The text is its own."""

    def __init__(self, status: int, text: str) -> None:
        super().__init__(f"{status}: {text}")
        self.status = status


def secret(name: str) -> str:
    return Path("/run/secrets", name).read_text(encoding="utf-8").strip()


class Api:
    def __init__(self, url: str, login: str, password: str) -> None:
        self._url = f"{url}/api/v2"
        self._account = {"username": login, "password": password}
        self._token = ""
        self._token_time = 0.0

    def get(self, path: str, **query: str | int) -> Any:
        return self._ask("GET", path, query=query)

    def every(self, path: str, **query: str | int) -> Iterator[dict[str, Any]]:
        """All records of a list, which comes in pages."""
        page, pages = 1, 1
        while page <= pages:
            answer = self.get(path, **query, page=page, per_page=50)
            pages = answer["total_pages"]
            yield from answer["items"] or []
            page += 1

    def post(self, path: str, data: Mapping[str, Any], **query: str | int) -> Any:
        return self._ask("POST", path, data, query)

    def put(self, path: str, data: Mapping[str, Any], **query: str | int) -> Any:
        return self._ask("PUT", path, data, query)

    def patch(self, path: str, data: Mapping[str, Any]) -> Any:
        """Changes only what is in "data". With PUT everything else would become empty."""
        return self._ask("PATCH", path, data)

    def delete(self, path: str) -> None:
        self._ask("DELETE", path)

    def file(self, path: str) -> bytes:
        return self._send("GET", path, None, {"Authorization": f"Bearer {self._sign_in()}"})

    def _ask(
        self,
        method: str,
        path: str,
        data: Mapping[str, Any] | None = None,
        query: Mapping[str, str | int] | None = None,
    ) -> Any:
        if query:
            path += "?" + urlencode(query, quote_via=quote)
        answer = self._send(method, path, data, {"Authorization": f"Bearer {self._sign_in()}"})
        return json.loads(answer) if answer else None

    def _sign_in(self) -> str:
        if time.monotonic() - self._token_time > TOKEN_SECONDS or not self._token:
            answer = self._send("POST", "/login", self._account, {})
            self._token, self._token_time = json.loads(answer)["token"], time.monotonic()
        return self._token

    def _send(
        self, method: str, path: str, data: Mapping[str, Any] | None, headers: dict[str, str]
    ) -> bytes:
        body = None if data is None else json.dumps(data).encode()
        kind = "application/merge-patch+json" if method == "PATCH" else "application/json"
        request = Request(self._url + path, body, {"Content-Type": kind, **headers}, method=method)
        try:
            with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                answer: bytes = response.read()
                return answer
        except HTTPError as error:
            if error.code == HTTPStatus.NOT_MODIFIED:
                # The answer to a change that changes nothing.
                return b""
            raise ApiError(error.code, _reason(error.read())) from error


def _reason(body: bytes) -> str:
    try:
        problem = json.loads(body)
    except ValueError:
        return body[:200].decode(errors="replace")
    return str(problem.get("detail") or problem.get("message") or problem)
