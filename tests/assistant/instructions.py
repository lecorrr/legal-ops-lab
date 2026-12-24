"""The instructions of the firm as the assistant gets them from the CRM."""

import json
import re
from pathlib import Path

from assistant.articles import Section, sections

ROOT = Path(__file__).parents[2]


def all_sections() -> list[Section]:
    names = json.loads(_read("crm/module/Resources/setup/instructions.json"))
    texts = {name: _read(f"docs/uk/{name}.md").removeprefix("# ").partition("\n") for name in names}

    def link(to: re.Match[str]) -> str:
        return f"[{texts[to[1]][0]}](#KnowledgeBaseArticle/view/{_id(to[1])})"

    return [
        section
        for name, (heading, _, body) in texts.items()
        for section in sections(
            _id(name), heading, re.sub(r"\[[^]]+]\(([a-z-]+)\.md\)", link, body)
        )
    ]


def _id(name: str) -> str:
    return f"kb{name.replace('-', '')}"


def section(heading: str) -> Section:
    [found] = [each for each in all_sections() if each.heading == heading]
    return found


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8")
