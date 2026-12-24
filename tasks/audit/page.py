"""Reads a page as a search engine does: what it says about itself, and where it leads."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urldefrag, urljoin

# What is inside them is for the browser and not for the reader.
UNSEEN = {"script", "style", "template", "noscript", "svg"}

# These fetch what is in their "src".
LOADING = {"script", "iframe", "source", "video", "audio", "embed"}

# <link rel="…"> that a browser fetches by itself.
FETCHED = {"stylesheet", "icon", "preload", "modulepreload", "manifest"}


@dataclass(frozen=True)
class Link:
    url: str
    text: str


@dataclass(frozen=True)
class Image:
    url: str
    # None when nobody has thought about it. Empty for an image that only decorates.
    alt: str | None
    has_size: bool


@dataclass(frozen=True)
class Page:
    url: str
    language: str = ""
    title: str = ""
    description: str = ""
    headings: tuple[str, ...] = ()
    canonical: str = ""
    is_closed: bool = False
    # The address of each version, its own too, by language.
    translations: Mapping[str, str] = field(default_factory=dict)
    links: tuple[Link, ...] = ()
    images: tuple[Image, ...] = ()
    # What a browser fetches together with the page.
    files: tuple[str, ...] = ()
    structured_data: tuple[str, ...] = ()
    # Without the header and the footer that every page has.
    text: str = ""

    @property
    def words(self) -> int:
        return len(self.text.split())


def read_page(url: str, html: str) -> Page:
    reader = _Reader(url)
    reader.feed(html)
    reader.close()
    return Page(
        url=url,
        language=reader.language,
        title=_tidy(reader.title),
        description=_tidy(reader.description),
        headings=tuple(_tidy(heading) for heading in reader.headings),
        canonical=reader.canonical,
        is_closed=reader.is_closed,
        translations=reader.translations,
        links=tuple(Link(target, _tidy(text)) for target, text in reader.links if target),
        images=tuple(reader.images),
        files=tuple(dict.fromkeys(reader.files)),
        structured_data=tuple(reader.structured_data),
        text=_tidy(reader.main_text or reader.body_text),
    )


def _tidy(text: str) -> str:
    return " ".join(text.split())


class _Reader(HTMLParser):
    def __init__(self, url: str) -> None:
        super().__init__()
        self._base = url
        self.language = self.title = self.description = self.canonical = ""
        self.main_text = self.body_text = ""
        self.is_closed = False
        self.headings: list[str] = []
        self.translations: dict[str, str] = {}
        self.links: list[tuple[str, str]] = []
        self.images: list[Image] = []
        self.files: list[str] = []
        self.structured_data: list[str] = []
        # The elements that are open now, of those that matter here.
        self._open: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if tag == "script" and values.get("type") == "application/ld+json":
            self.structured_data.append("")
            self._open.append("structured data")
            return
        match tag:
            case "html":
                self.language = values.get("lang", "").partition("-")[0].lower()
            case "meta":
                self._read_meta(values)
            case "link":
                self._read_link(values)
            case "img":
                self._read_image(values)
            case "a":
                self.links.append((self._address(values["href"]) if values.get("href") else "", ""))
            case "h1":
                self.headings.append("")
            case _ if tag in LOADING and values.get("src"):
                self.files.append(self._address(values["src"]))
        if tag in UNSEEN or tag in {"title", "a", "h1", "main", "body"}:
            self._open.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and "structured data" in self._open:
            tag = "structured data"
        if tag in self._open:
            # Whatever somebody forgot to close inside ends with it.
            while self._open.pop() != tag:
                pass

    def handle_data(self, data: str) -> None:
        if "structured data" in self._open:
            self.structured_data[-1] += data
        elif "title" in self._open and "svg" not in self._open:
            self.title += data
        elif not UNSEEN & set(self._open):
            self._read_text(data)

    def _read_text(self, data: str) -> None:
        if "a" in self._open and self.links:
            url, text = self.links[-1]
            self.links[-1] = (url, text + data)
        if "h1" in self._open:
            self.headings[-1] += data
        if "main" in self._open:
            self.main_text += data + " "
        elif "body" in self._open:
            self.body_text += data + " "

    def _read_meta(self, values: dict[str, str]) -> None:
        name, content = values.get("name", "").lower(), values.get("content", "")
        if name == "description":
            self.description = content
        elif name in {"robots", "googlebot"} and "noindex" in content.lower():
            self.is_closed = True

    def _read_link(self, values: dict[str, str]) -> None:
        kinds = set(values.get("rel", "").lower().split())
        address = self._address(values.get("href", ""))
        if "canonical" in kinds:
            self.canonical = address
        elif "alternate" in kinds and values.get("hreflang"):
            self.translations[values["hreflang"].lower()] = address
        elif kinds & FETCHED:
            self.files.append(address)

    def _read_image(self, values: dict[str, str]) -> None:
        if values.get("src"):
            address = self._address(values["src"])
            has_size = values.get("width", "").isdigit() and values.get("height", "").isdigit()
            self.images.append(Image(address, values.get("alt"), has_size))
            self.files.append(address)
        if "a" in self._open and self.links:
            url, text = self.links[-1]
            self.links[-1] = (url, text + values.get("alt", ""))

    def _address(self, reference: str) -> str:
        return urldefrag(urljoin(self._base, reference.strip()))[0]
