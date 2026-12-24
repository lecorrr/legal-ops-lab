"""HTML as the Markdown that the assistant reads: from the editor of the CRM, and from letters that
have nothing else."""

import re
from html.parser import HTMLParser

_HIDDEN = frozenset({"head", "style", "script"})
_STARTS = {"h1": "\n\n## ", "h2": "\n\n## ", "h3": "\n\n## ", "li": "\n- ", "br": "\n"}
_BLOCKS = frozenset(
    {"p", "div", "ul", "ol", "table", "tr", "blockquote", "h1", "h2", "h3", "h4", "h5", "h6"}
)


def from_html(html: str) -> str:
    """Headings, items and paragraphs. How anything looks is lost."""
    reader = _Reader()
    reader.feed(html)
    reader.close()
    lines = (" ".join(line.split()) for line in "".join(reader.parts).splitlines())
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    # Some editors put a paragraph into the item.
    return re.sub(r"^-\n+", "- ", text, flags=re.MULTILINE)


class _Reader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self._hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self._hidden += tag in _HIDDEN
        self.parts.append(_STARTS.get(tag, "\n" if tag in _BLOCKS else ""))

    def handle_endtag(self, tag: str) -> None:
        self._hidden -= tag in _HIDDEN and self._hidden > 0
        self.parts.append("\n\n" if tag in _BLOCKS else " " if tag in ("td", "th") else "")

    def handle_data(self, data: str) -> None:
        if not self._hidden:
            self.parts.append(re.sub(r"\s+", " ", data))
