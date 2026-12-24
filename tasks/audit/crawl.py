"""Visits every page of the site once, as somebody without an account."""

import html
import re
import time
from collections import deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from urllib.robotparser import RobotFileParser

from tasks.audit.page import Page, read_page

NAME = "legal-ops-lab audit"
TIMEOUT_SECONDS = 20

# A site of a firm has some dozens of pages. If there is no end, something makes up addresses.
MOST_ADDRESSES = 2000

# Nobody has ever given a page this address.
NOWHERE = "/such-a-page-does-not-exist/"


class SiteDown(Exception):
    """The site has trouble of its own. Whatever the audit found now would be wrong."""


@dataclass(frozen=True)
class Answer:
    status: int
    kind: str = ""
    # Where a redirect leads.
    moved_to: str = ""
    size: int = 0
    cookies: tuple[str, ...] = ()
    is_closed: bool = False
    text: str = field(default="", repr=False)


@dataclass(frozen=True)
class Site:
    home: str
    # What answered with a page, by address, in the order in which a visitor finds them.
    pages: Mapping[str, Page]
    # Everything that was asked for. The texts are only in the pages.
    answers: Mapping[str, Answer]
    # What the style sheets load, such as fonts.
    styles: Mapping[str, tuple[str, ...]]
    sitemap: tuple[str, ...]
    robots: RobotFileParser
    # What the site says about an address that does not exist.
    nowhere: Answer

    def is_own(self, url: str) -> bool:
        return urlsplit(url)[:2] == urlsplit(self.home)[:2]

    def path(self, url: str) -> str:
        """The address as people write it to each other: "/contacts/"."""
        return url[len(self.home) - 1 :] if url.startswith(self.home) else url

    def is_for_search(self, page: Page) -> bool:
        return not page.is_closed and self.robots.can_fetch(NAME, page.url)


type Fetch = Callable[[str], Answer]


class _KeepRedirects(HTTPRedirectHandler):
    def redirect_request(self, *_: Any) -> None:
        """Not followed: the redirect itself is what the audit wants to know."""


_open = build_opener(_KeepRedirects()).open


def fetch(url: str) -> Answer:
    request = Request(url, headers={"User-Agent": NAME, "Accept-Language": "uk"})
    try:
        with _open(request, timeout=TIMEOUT_SECONDS) as response:
            return _read(url, response.status, response.headers, response.read())
    except HTTPError as error:
        return _read(url, error.code, error.headers, error.read())
    except (URLError, TimeoutError, ConnectionError) as error:
        raise SiteDown(f"{url}: {error}") from error


def _read(url: str, status: int, headers: Any, body: bytes) -> Answer:
    kind = headers.get_content_type()
    is_text = kind.startswith("text/") or kind.endswith("xml")
    return Answer(
        status=status,
        kind=kind,
        moved_to=urljoin(url, headers.get("Location", "")) if 300 <= status < 400 else "",
        size=len(body),
        cookies=tuple(line.partition("=")[0] for line in headers.get_all("Set-Cookie", [])),
        is_closed="noindex" in headers.get("X-Robots-Tag", "").lower(),
        text=body.decode(headers.get_content_charset("utf-8"), "replace") if is_text else "",
    )


def crawl(
    home: str,
    also: Iterable[str] = (),
    ask: Fetch = fetch,
    wait: Callable[[float], None] = time.sleep,
) -> Site:
    """Follows every link, and visits what is in "also" although nothing may lead there."""
    visit = _patient(ask, wait)
    first = visit(home)
    if first.status != 200:
        raise SiteDown(f"{home} answers {first.status}")

    robots = RobotFileParser()
    rules = visit(urljoin(home, "/robots.txt"))
    robots.parse(rules.text.splitlines() if rules.status == 200 else [])
    sitemap = _read_sitemaps(robots.site_maps() or [urljoin(home, "/sitemap.xml")], visit)

    pages: dict[str, Page] = {}
    answers: dict[str, Answer] = {}
    styles: dict[str, tuple[str, ...]] = {}
    site = Site(home, pages, answers, styles, sitemap, robots, visit(urljoin(home, NOWHERE)))
    waiting = deque(dict.fromkeys([home, *sitemap, *also]))
    seen = set(waiting)

    while waiting:
        url = waiting.popleft()
        answer = first if url == home else visit(url)
        answers[url] = replace(answer, text="")
        if answer.status == 200 and answer.kind == "text/html":
            page = read_page(url, answer.text)
            pages[url] = replace(page, is_closed=page.is_closed or answer.is_closed)
        elif answer.kind == "text/css":
            styles[url] = tuple(urljoin(url, reference) for reference in _in_styles(answer.text))

        for address in _leads_to(site, url):
            if address not in seen and site.is_own(address):
                seen.add(address)
                waiting.append(address)
        if len(seen) > MOST_ADDRESSES:
            raise SiteDown(f"more than {MOST_ADDRESSES} addresses, the last one is {url}")

    return site


def _patient(ask: Fetch, wait: Callable[[float], None]) -> Fetch:
    """Asks once more after an error of the server, which can pass while the site is updated."""

    def visit(url: str) -> Answer:
        answer = ask(url)
        if answer.status >= 500:
            wait(5)
            answer = ask(url)
        if answer.status >= 500:
            raise SiteDown(f"{url} answers {answer.status}")
        return answer

    return visit


def _leads_to(site: Site, url: str) -> Iterable[str]:
    yield from site.styles.get(url, ())
    if site.answers[url].moved_to:
        yield site.answers[url].moved_to
    if page := site.pages.get(url):
        yield from (link.url for link in page.links)
        yield from page.translations.values()
        yield from page.files


def _read_sitemaps(addresses: list[str], visit: Fetch) -> tuple[str, ...]:
    """The pages in all sitemaps. One sitemap can lead to others."""
    pages: list[str] = []
    waiting = deque(addresses)
    while waiting:
        answer = visit(waiting.popleft())
        locations = [
            html.unescape(url) for url in re.findall(r"<loc>\s*(.*?)\s*</loc>", answer.text)
        ]
        if answer.status != 200:
            continue
        if "<sitemapindex" in answer.text:
            waiting.extend(locations)
        else:
            pages.extend(locations)
    return tuple(dict.fromkeys(pages))


def _in_styles(text: str) -> list[str]:
    """What a style sheet loads: fonts, images and other style sheets."""
    references = re.findall(
        r"""url\(\s*['"]?([^'")]+)['"]?\s*\)|@import\s+['"]([^'"]+)['"]""", text
    )
    return [one or other for one, other in references if not (one or other).startswith("data:")]
