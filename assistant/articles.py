"""An instruction, taken apart into the sections that answer questions."""

import re
from collections.abc import Iterator
from dataclasses import dataclass

_HEADING = re.compile(r"^(#{1,2}) +(.+?) *#*$")
_FENCE = "```"


@dataclass(frozen=True)
class Section:
    # The id of the article in the CRM, and what a reader sees as its name.
    article: str
    title: str
    heading: str
    text: str

    @property
    def is_introduction(self) -> bool:
        return self.heading == self.title


def sections(article: str, title: str, markdown: str) -> Iterator[Section]:
    """At the headings of the first two levels. What stands before the first one has the name of the
    article."""
    heading, lines, is_code = title, list[str](), False
    for line in [*markdown.splitlines(), "# "]:
        if line.startswith(_FENCE):
            is_code = not is_code
        found = None if is_code else _HEADING.match(line)
        if found is None and line != "# ":
            lines.append(line)
            continue
        text = "\n".join(lines).strip()
        if text:
            yield Section(article, title, heading, text)
        if found:
            heading, lines = found[2], []
