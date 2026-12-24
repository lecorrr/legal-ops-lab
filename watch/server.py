"""The status page for people, and the door at which programs say that all is well."""

import json
from collections.abc import Callable
from hmac import compare_digest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from watch.look import Seen

PORT = 8000
MOST_BYTES = 2000
MOST_WORDS = 300


class Server(ThreadingHTTPServer):
    daemon_threads = True


def handler(
    page: Callable[[], str], hear: Callable[[str, Seen], bool], key: str
) -> type[BaseHTTPRequestHandler]:
    """What "hear" returns says whether anybody waits for a sign of that name."""

    class Handler(BaseHTTPRequestHandler):
        # Somebody who sends nothing must not hold a thread for ever.
        timeout = 15

        def do_GET(self) -> None:
            if self.path == "/":
                self._answer(200, page(), "text/html; charset=utf-8")
            else:
                self._answer(404, "")

        def do_POST(self) -> None:
            size = self.headers.get("Content-Length", "")
            if not size.isdecimal() or int(size) > MOST_BYTES:
                self.close_connection = True
                self._answer(413, f"expected at most {MOST_BYTES} bytes")
                return
            body = self.rfile.read(int(size))
            # First who it is, and then what it says.
            if not compare_digest(self.headers.get("X-Watch-Key", "").encode(), key.encode()):
                self._answer(403, "wrong key")
                return
            seen = _read(body)
            if seen is None:
                self._answer(400, 'expected {"is_well": true, "words": "..."}')
            elif self.path.startswith("/signs/") and hear(self.path.removeprefix("/signs/"), seen):
                self._answer(204, "")
            else:
                self._answer(404, "nobody waits for that")

        def _answer(self, status: int, text: str, kind: str = "text/plain; charset=utf-8") -> None:
            body = text.encode()
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_: object) -> None:
            """The edge writes down who came."""

    return Handler


def _read(body: bytes) -> Seen | None:
    try:
        said = json.loads(body)
    except ValueError:
        return None
    match said:
        case {"is_well": bool(is_well), "words": str(words)}:
            return Seen(is_well, words[:MOST_WORDS])
    return None
