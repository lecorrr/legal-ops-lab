"""Talks to the lab the way a visitor, the website, an employee and an administrator do."""

import base64
import hashlib
import hmac
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cache
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import dns.resolver
import httpx

ROOT = Path(__file__).resolve().parents[2]
PORT = os.environ.get("HTTPS_PORT", "7443")
HTTP_PORT = os.environ.get("HTTP_PORT", "7080")
NETWORK = os.environ.get("NETWORK", "10.213.7")
SITE, CRM, BOARD, WEBMAIL, STATUS, MAIL_OUTSIDE = (
    f"https://{name}.fictio.test:{PORT}".removesuffix(":443")
    for name in ("www", "crm", "tasks", "mail", "status", "outside")
)

_resolve = socket.getaddrinfo


def look_up(name: str, kind: str) -> list[str]:
    """What the firm's own name server answers."""
    resolver = dns.resolver.Resolver(configure=False)
    resolver.nameservers = [f"{NETWORK}.2"]
    return sorted(record.to_text() for record in resolver.resolve(name, kind))


@cache
def _address(name: str) -> str:
    return look_up(name, "A")[0]


def _resolve_lab(host: Any, *args: Any, **kwargs: Any) -> Any:
    is_lab = isinstance(host, str) and host.endswith("fictio.test")
    return _resolve(_address(host) if is_lab else host, *args, **kwargs)


def use_lab_names() -> None:
    """The lab's names lead here where its zone says, with or without a line in /etc/hosts."""
    socket.getaddrinfo = _resolve_lab


def secret(name: str) -> str:
    return (ROOT / "secrets" / name).read_text().strip()


def mail_password(account: str) -> str:
    """The password of a mailbox, or of a program that only sends."""
    if account in {"site", "crm", "news", "automation", "tasks", "watch"}:
        return secret(f"{account}_mail_password")
    return (Path(os.environ["MAIL_PASSWORDS"]) / account).read_text().strip()


def staff(*arguments: str, people: Path | None = None, answer: str = "") -> str:
    """Runs the staff tool on the list of the tests, or on another one."""
    options = [] if people is None else ["--list", str(people)]
    result = subprocess.run(
        [sys.executable, "-m", "staff", *options, *arguments],
        cwd=ROOT,
        input=answer,
        capture_output=True,
        text=True,
        check=False,
    )
    # 3 means that the accounts are not as the list says.
    if result.returncode not in {0, 3}:
        raise RuntimeError(f"staff {' '.join(arguments)}: {result.stderr}")
    return result.stdout


_clients: list[httpx.Client] = []


def client(base_url: str) -> httpx.Client:
    """Trusts only the lab's own certificate authority. Open until close_clients()."""
    context = ssl.create_default_context(cafile=str(ROOT / "secrets" / "ca.crt"))
    http = httpx.Client(base_url=base_url, verify=context, timeout=30, trust_env=False)
    _clients.append(http)
    return http


def close_clients() -> None:
    while _clients:
        _clients.pop().close()


def compose(*arguments: str) -> str:
    result = subprocess.run(
        ["docker", "compose", *arguments], cwd=ROOT, capture_output=True, text=True, check=False
    )
    if result.returncode != 0:
        said = result.stdout[-1000:] + result.stderr[-2000:]
        raise RuntimeError(f"docker compose {' '.join(arguments)}: {said}")
    return result.stdout


def wp(*arguments: str) -> str:
    return compose("exec", "-T", "site", "wp", *arguments)


def run_job(name: str) -> None:
    """Runs a scheduled job of the CRM now, and not when its turn comes."""
    compose("exec", "-T", "--user", "www-data", "crm", "bin/command", "run-job", name)


def ask_the_crm(sql: str) -> str:
    """For what nobody may do in the CRM itself, such as move a deadline."""
    script = """
        export MYSQL_PWD="$(cat /run/secrets/db_root_password)"
        mariadb --user=root --skip-column-names crm --execute "$1"
    """
    return compose("exec", "-T", "db", "sh", "-c", script, "sh", sql)


def forget_failures() -> None:
    """Empties the counters that stop floods and guessing. All tests come from one address."""
    wp("transient", "delete", "--all")
    ask_the_crm("DELETE FROM auth_log_record")


def submissions(sql: str) -> list[dict[str, str]]:
    """Runs SQL on the website's queue; "{table}" stands for its table."""
    query = json.dumps(sql.replace("{table}", "wp_legal_intake_submissions"))
    code = f"global $wpdb; echo json_encode($wpdb->get_results({query}, ARRAY_A));"
    rows: list[dict[str, str]] = json.loads(wp("eval", code))
    return rows


def wait_for[T](read: Callable[[], T | None], what: str, seconds: float = 20) -> T:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = read()
        if value:
            return value
        time.sleep(0.5)
    raise TimeoutError(f"{what} did not happen within {seconds:.0f} s")


@dataclass
class Page(HTMLParser):
    """What the tests need to know of an HTML page."""

    html: str
    language: str = ""
    title: str = ""
    links: list[str] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    meta: dict[str, str] = field(default_factory=dict)
    alternates: dict[str, str] = field(default_factory=dict)
    canonical: str = ""
    hidden: dict[str, dict[str, str]] = field(default_factory=dict)
    _open: str = ""

    def __post_init__(self) -> None:
        super().__init__()
        self.feed(self.html)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {name: value or "" for name, value in attrs}
        if tag in {"title", "h1"}:
            self._open = tag
            if tag == "h1":
                self.headings.append("")
        elif tag == "html":
            self.language = a.get("lang", "")
        elif tag == "a" and a.get("href"):
            self.links.append(a["href"])
        elif tag == "meta" and "content" in a:
            self.meta[a.get("name") or a.get("property", "")] = a["content"]
        elif tag == "link" and a.get("rel") == "alternate" and "hreflang" in a:
            self.alternates[a["hreflang"]] = a["href"]
        elif tag == "link" and a.get("rel") == "canonical":
            self.canonical = a["href"]
        elif tag == "form":
            self.hidden["current"] = {}
        elif tag == "input" and a.get("type") == "hidden" and "current" in self.hidden:
            field_name = a["name"].removeprefix("intake[").removesuffix("]")
            self.hidden["current"][field_name] = a.get("value", "")

    def handle_endtag(self, tag: str) -> None:
        if tag == self._open:
            self._open = ""
        if tag == "form" and "current" in self.hidden:
            values = self.hidden.pop("current")
            self.hidden[values.get("form", "")] = values

    def handle_data(self, data: str) -> None:
        if self._open == "title":
            self.title += data
        elif self._open == "h1":
            self.headings[-1] += data


def new_request(**changes: str) -> dict[str, str]:
    return {
        "name": "Ірина Мельник",
        "email": f"{uuid.uuid4().hex[:12]}@example.com",
        "practice": "trademarks",
        "message": "Хочемо зареєструвати назву.",
        "consent": "yes",
        **changes,
    }


class Site:
    def __init__(self) -> None:
        self.http = client(SITE)

    def page(self, path: str) -> Page:
        response = self.http.get(path)
        response.raise_for_status()
        return Page(response.text)

    def open_form(self, path: str = "/contacts/", form: str = "request") -> dict[str, str]:
        """The hidden fields of a form, once it has been open long enough for a person."""
        fields = self.page(path).hidden[form]
        time.sleep(2.1)
        return fields

    def post_page(self, path: str, fields: dict[str, str]) -> httpx.Response:
        """Sends a form as the browser itself does when the script did not run."""
        return self.http.post(path, data={f"intake[{name}]": fields[name] for name in fields})

    def send(self, fields: dict[str, str]) -> httpx.Response:
        """Sends a form as its script does."""
        return self.http.post("/wp-json/legal-intake/v1/submissions", json=fields)

    def queue(self) -> dict[str, int]:
        pairs = re.findall(r"^(\w+)\s+(\d+)$", wp("intake", "status"), re.MULTILINE)
        return {status: int(number) for status, number in pairs}


class Crm:
    """The CRM's API, as the administrator or a colleague sees it."""

    def __init__(self, seen_by: str = "") -> None:
        self.http = client(f"{CRM}/api/v1")
        self.http.auth = ("admin", secret("crm_admin_password"))
        if seen_by:
            self.http.headers["X-Another-User"] = seen_by

    def find(self, entity: str, **where: str) -> list[dict[str, Any]]:
        parameters: dict[str, str] = {}
        for index, (attribute, value) in enumerate(where.items()):
            parameters |= {
                f"where[{index}][type]": "equals",
                f"where[{index}][attribute]": attribute,
                f"where[{index}][value]": value,
            }
        response = self.http.get(f"/{entity}", params=parameters)
        response.raise_for_status()
        records: list[dict[str, Any]] = response.json()["list"]
        return records

    def add(self, entity: str, **fields: Any) -> str:
        """Creates a record and returns its id."""
        response = self.http.post(f"/{entity}", json=fields)
        response.raise_for_status()
        record_id: str = response.json()["id"]
        return record_id

    def inquiry_of(self, email: str) -> dict[str, Any]:
        found = wait_for(lambda: self.find("Inquiry", email=email), f"the inquiry of {email}")
        response = self.http.get(f"/Inquiry/{found[0]['id']}")
        response.raise_for_status()
        record: dict[str, Any] = response.json()
        return record


class WebsiteKey:
    """The CRM's API, called with the key that the website has."""

    def __init__(self) -> None:
        self.http = client(f"{CRM}/api/v1")

    def call(self, method: str, path: str, body: dict[str, Any] | None = None) -> httpx.Response:
        text = f"{method} /{path}".encode()
        signature = hmac.new(secret("website_api_secret").encode(), text, hashlib.sha256)
        credentials = f"{secret('website_api_key')}:{signature.hexdigest()}"
        return self.http.request(
            method,
            f"/{path}",
            content=None if body is None else json.dumps(body),
            headers={
                "Content-Type": "application/json",
                "X-Hmac-Authorization": base64.b64encode(credentials.encode()).decode(),
            },
        )
