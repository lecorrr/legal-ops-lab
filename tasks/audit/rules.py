"""What is wrong with the site. Every rule of rules.toml has a function here that finds the pages.

A rule yields the page that somebody has to open and, in a few words of Ukrainian, what to look at
there. Everything else about a rule, such as who gets the task, is in rules.toml.
"""

import json
import re
from collections import defaultdict
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass

from tasks.audit.crawl import Site
from tasks.audit.page import Page

type Findings = Iterator[tuple[str, str]]


@dataclass(frozen=True)
class Limits:
    longest_title: int
    shortest_description: int
    longest_description: int
    fewest_words: int
    most_page_kb: int
    most_image_kb: int
    # Of a Ukrainian page, as a part of the words on its English version.
    fewest_ukrainian_words: float
    # Regular expressions for what a law firm may not say about itself.
    promises: tuple[str, ...]


def broken_links(site: Site, _: Limits) -> Findings:
    yield from _links(site, lambda url: _error(site, url), "а там помилка")


def moved_links(site: Site, _: Limits) -> Findings:
    yield from _links(site, lambda url: _new_address(site, url), "нова адреса")


def _error(site: Site, url: str) -> str:
    answer = site.answers.get(url)
    return str(answer.status) if answer and answer.status >= 400 else ""


def _new_address(site: Site, url: str) -> str:
    answer = site.answers.get(url)
    return site.path(answer.moved_to) if answer and answer.moved_to else ""


def _links(site: Site, what_is_wrong: Callable[[str], str], text: str) -> Findings:
    pages_by_target: dict[str, list[str]] = defaultdict(list)
    for page in site.pages.values():
        for url in dict.fromkeys(link.url for link in page.links):
            if what_is_wrong(url):
                pages_by_target[url].append(page.url)

    for url, pages in pages_by_target.items():
        problem = f"веде на {site.path(url)}, {text} {what_is_wrong(url)}"
        # A link of the menu or the footer is on every page, and is repaired in one place.
        if len(pages) > max(3, len(site.pages) / 3):
            yield site.home, f"у меню або внизу сторінки: {problem}"
        else:
            yield from ((page, problem) for page in pages)


def titles(site: Site, limits: Limits) -> Findings:
    for page in _for_search(site):
        if not page.title:
            yield page.url, "немає Title"
        elif len(page.title) > limits.longest_title:
            yield page.url, f"Title задовгий, знаків: {len(page.title)}"
    yield from _repeated(site, lambda page: page.title, "такий самий Title, як на")


def descriptions(site: Site, limits: Limits) -> Findings:
    for page in _for_search(site):
        length = len(page.description)
        if not length:
            yield page.url, "немає Description"
        elif length > limits.longest_description:
            yield page.url, f"Description задовгий, знаків: {length}"
        elif length < limits.shortest_description:
            yield page.url, f"Description закороткий, знаків: {length}"
    yield from _repeated(site, lambda page: page.description, "такий самий Description, як на")


def _repeated(site: Site, text_of: Callable[[Page], str], problem: str) -> Findings:
    first: dict[str, str] = {}
    for page in _for_search(site):
        if text := text_of(page).casefold():
            other = first.setdefault(text, page.url)
            if other != page.url:
                yield page.url, f"{problem} {site.path(other)}"


def headings(site: Site, _: Limits) -> Findings:
    for page in _for_search(site):
        filled = [heading for heading in page.headings if heading]
        if not filled:
            yield page.url, "немає H1"
        elif len(filled) > 1:
            yield page.url, f"H1 тут {len(filled)}: {', '.join(f'«{text}»' for text in filled)}"


def image_texts(site: Site, _: Limits) -> Findings:
    for page in site.pages.values():
        if names := [_name(image.url) for image in page.images if image.alt is None]:
            yield page.url, f"без тексту: {', '.join(names)}"


def lonely_pages(site: Site, _: Limits) -> Findings:
    linked = {
        link.url for page in site.pages.values() for link in page.links if link.url != page.url
    }
    for page in _for_search(site):
        if page.url not in linked and page.url != site.home:
            yield page.url, "жодна сторінка сюди не веде"


def thin_pages(site: Site, limits: Limits) -> Findings:
    for page in _for_search(site):
        if page.words < limits.fewest_words:
            yield page.url, f"слів: {page.words}"


def promises(site: Site, limits: Limits) -> Findings:
    for page in site.pages.values():
        everything = " ".join((page.title, page.description, page.text))
        if found := forbidden_words(everything, limits):
            yield page.url, ", ".join(f"«{words}»" for words in found)


def forbidden_words(text: str, limits: Limits) -> list[str]:
    """What a law firm may not say about itself, as it stands in the text, each once."""
    pattern = re.compile("|".join(limits.promises), re.IGNORECASE)
    return list(dict.fromkeys(match.group().lower() for match in pattern.finditer(text)))


def ukrainian_version(site: Site, limits: Limits) -> Findings:
    for page in site.pages.values():
        if page.language == "uk" or page.is_closed:
            continue
        version = site.pages.get(page.translations.get("uk", ""))
        if version is None:
            yield page.url, "немає української версії"
        elif version.words < page.words * limits.fewest_ukrainian_words:
            yield version.url, f"слів: {version.words}, а в іншій мовній версії {page.words}"


def closed_pages(site: Site, _: Limits) -> Findings:
    for url in site.sitemap:
        page = site.pages.get(url)
        if page and page.is_closed:
            yield url, "є в карті сайту, а пошуку заборонено її показувати"
        elif page and not site.is_for_search(page):
            yield url, "є в карті сайту, а robots.txt забороняє її відкривати"


def sitemap(site: Site, _: Limits) -> Findings:
    for url in site.sitemap:
        answer = site.answers[url]
        if answer.status != 200:
            yield url, f"є в карті сайту, а відповідає {answer.status}"
    for page in _for_search(site):
        if page.url not in site.sitemap and page.canonical == page.url:
            yield page.url, "немає в карті сайту"


def canonical(site: Site, _: Limits) -> Findings:
    for page in _for_search(site):
        if not page.canonical:
            yield page.url, "немає canonical"
        elif page.canonical != page.url and "?" not in page.url:
            yield page.url, f"canonical веде на {site.path(page.canonical)}"


def translations(site: Site, _: Limits) -> Findings:
    for page in site.pages.values():
        for language, url in page.translations.items():
            version = site.pages.get(url)
            if version is None:
                yield (
                    page.url,
                    f"hreflang {language} веде туди, де немає сторінки: {site.path(url)}",
                )
            elif page.url not in version.translations.values():
                yield page.url, f"{site.path(url)} не посилається назад"


def structured_data(site: Site, _: Limits) -> Findings:
    for page in site.pages.values():
        for block in page.structured_data:
            try:
                data = json.loads(block)
            except ValueError as error:
                yield page.url, f"розмітка не читається: {error}"
                continue
            records = data if isinstance(data, list) else [data]
            if not all(_has_type(record) for record in records):
                yield page.url, "у розмітці немає @type"


def _has_type(record: object) -> bool:
    return isinstance(record, dict) and bool({"@type", "@graph"} & record.keys())


def image_sizes(site: Site, _: Limits) -> Findings:
    for page in site.pages.values():
        if names := [_name(image.url) for image in page.images if not image.has_size]:
            yield page.url, f"без ширини й висоти: {', '.join(names)}"


def heavy_pages(site: Site, limits: Limits) -> Findings:
    def kilobytes(url: str) -> int:
        answer = site.answers.get(url)
        return round(answer.size / 1000) if answer else 0

    for page in site.pages.values():
        total = sum(kilobytes(url) for url in (page.url, *page.files))
        images = dict.fromkeys(image.url for image in page.images)
        heavy = [url for url in images if kilobytes(url) > limits.most_image_kb]
        if heavy:
            names = (f"{_name(url)} ({kilobytes(url)} КБ)" for url in heavy)
            yield page.url, f"важкі зображення: {', '.join(names)}"
        elif total > limits.most_page_kb:
            yield page.url, f"разом {total} КБ"


def error_page(site: Site, _: Limits) -> Findings:
    if site.nowhere.status != 404:
        yield site.home, f"на вигадану адресу сайт відповідає {site.nowhere.status}, а має 404"


def strangers(site: Site, _: Limits) -> Findings:
    for page in site.pages.values():
        files = [*page.files]
        for url in page.files:
            files += site.styles.get(url, ())
        others = dict.fromkeys(
            url.split("/")[2] for url in files if _is_of_another_server(site, url)
        )
        if others:
            yield page.url, f"завантажує файли з {', '.join(others)}"
        if cookies := site.answers[page.url].cookies:
            yield page.url, f"ставить cookie: {', '.join(cookies)}"


def _is_of_another_server(site: Site, url: str) -> bool:
    return url.startswith(("http://", "https://")) and not site.is_own(url)


def _for_search(site: Site) -> Iterator[Page]:
    return (page for page in site.pages.values() if site.is_for_search(page))


def _name(url: str) -> str:
    return url.rpartition("/")[2] or url


RULES: Mapping[str, Callable[[Site, Limits], Findings]] = {
    "broken-links": broken_links,
    "moved-links": moved_links,
    "titles": titles,
    "descriptions": descriptions,
    "headings": headings,
    "image-texts": image_texts,
    "lonely-pages": lonely_pages,
    "thin-pages": thin_pages,
    "promises": promises,
    "ukrainian-version": ukrainian_version,
    "closed-pages": closed_pages,
    "sitemap": sitemap,
    "canonical": canonical,
    "translations": translations,
    "structured-data": structured_data,
    "image-sizes": image_sizes,
    "heavy-pages": heavy_pages,
    "error-page": error_page,
    "strangers": strangers,
}
