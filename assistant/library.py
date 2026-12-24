"""The instructions as they are in the CRM at this moment. Whoever changes one there changes the
answers."""

import json
import os
import ssl
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from assistant.articles import Section, sections
from assistant.markdown import from_html

TIMEOUT_SECONDS = 20
MOST_ARTICLES = 200


def read_sections() -> list[Section]:
    """Only what is published. A draft is nobody's business yet."""
    parameters = {
        "primaryFilter": "published",
        "select": "name,body,isHtml",
        "orderBy": "order",
        "maxSize": str(MOST_ARTICLES),
    }
    request = Request(
        f"{os.environ['CRM_URL']}/api/v1/KnowledgeBaseArticle?{urlencode(parameters)}",
        headers={"X-Api-Key": _key()},
    )
    trust = ssl.create_default_context(cafile="/run/secrets/ca.crt")
    with urlopen(request, timeout=TIMEOUT_SECONDS, context=trust) as response:
        articles = json.load(response)["list"]
    return [
        section
        for article in articles
        for section in sections(article["id"], article["name"], _markdown(article))
    ]


def articles_page() -> str:
    return f"{os.environ['CRM_URL'].removesuffix(':443')}/#KnowledgeBaseArticle"


def link(article: str) -> str:
    return f"{articles_page()}/view/{article}"


def _markdown(article: dict[str, str]) -> str:
    body = article["body"] or ""
    return from_html(body) if article["isHtml"] else body


def _key() -> str:
    return Path("/run/secrets/assistant_api_key").read_text(encoding="utf-8").strip()
