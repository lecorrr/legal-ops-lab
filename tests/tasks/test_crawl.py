"""How the audit goes through the site."""

import pytest

from sites import GOOD, HOME, ROBOTS, html, moved, page, sitemap, url, visit
from tasks.audit.crawl import Answer, SiteDown, crawl


def test_every_page_and_file_of_the_site_is_visited_once() -> None:
    asked = []

    def ask(address: str) -> Answer:
        asked.append(address)
        return (
            GOOD[address.removeprefix(HOME[:-1])] if "such-a-page" not in address else Answer(404)
        )

    site = crawl(HOME, [], ask)
    assert len(asked) == len(set(asked)) == len(GOOD) + 1
    assert list(site.pages) == [url(path) for path in ("/", "/contacts/", "/en/", "/en/contacts/")]
    assert site.styles == {url("/style.css"): (url("/font.woff2"),)}
    assert (site.nowhere.status, site.path(url("/en/"))) == (404, "/en/")


def test_a_redirect_is_noted_and_its_target_is_visited() -> None:
    link = page(html("/contacts/", "Контакти").replace("</main>", '<a href="/old/">x</a></main>'))
    site = visit(
        {**GOOD, "/contacts/": link, "/old/": moved("/new/"), "/new/": page("<h1>Нова</h1>")}
    )
    assert site.answers[url("/old/")].moved_to == url("/new/")
    assert site.pages[url("/new/")].headings == ("Нова",)


def test_an_address_that_nothing_leads_to_is_visited_when_asked_for() -> None:
    assert url("/old/") not in visit(GOOD).answers
    assert visit(GOOD, "/old/").answers[url("/old/")].status == 404


def test_other_sites_are_left_alone() -> None:
    link = html("/", "Фірма").replace("</main>", '<a href="https://bank.test/">Банк</a></main>')
    assert all(address.startswith(HOME) for address in visit({**GOOD, "/": page(link)}).answers)


def test_a_sitemap_can_lead_to_others() -> None:
    index = f"<sitemapindex><loc>{url('/one.xml')}</loc><loc>{url('/two.xml')}</loc></sitemapindex>"
    more = {
        "/sitemap.xml": Answer(200, "text/xml", text=index),
        "/one.xml": sitemap("/", "/?a=1&amp;b=2"),
        "/two.xml": Answer(404),
    }
    assert visit({**GOOD, **more}).sitemap == (HOME, url("/?a=1&b=2"))


@pytest.mark.parametrize(
    ("is_closed", "more_robots", "is_for_search"),
    [(False, "", True), (True, "", False), (False, "Disallow: /contacts/", False)],
)
def test_a_search_engine_shows_what_nothing_forbids(
    is_closed: bool, more_robots: str, is_for_search: bool
) -> None:
    contacts = Answer(200, "text/html", is_closed=is_closed, text=html("/contacts/", "Контакти"))
    robots = Answer(200, "text/plain", text=ROBOTS.replace("\n\n", f"\n{more_robots}\n\n"))
    site = visit({**GOOD, "/contacts/": contacts, "/robots.txt": robots})
    assert site.is_for_search(site.pages[url("/contacts/")]) is is_for_search


def test_the_audit_asks_again_after_an_error_that_passes() -> None:
    answers = iter([Answer(502), GOOD["/"]])
    waited: list[float] = []

    def ask(address: str) -> Answer:
        return next(answers) if address == HOME else Answer(404)

    assert HOME in crawl(HOME, [], ask, waited.append).pages
    assert waited == [5]


def test_a_site_with_trouble_is_not_judged() -> None:
    with pytest.raises(SiteDown, match="/contacts/ answers 500"):
        visit({**GOOD, "/contacts/": Answer(500)})
    with pytest.raises(SiteDown, match="/ answers 404"):
        visit({"/robots.txt": GOOD["/robots.txt"]})


def test_a_site_without_an_end_is_not_visited_forever() -> None:
    def ask(address: str) -> Answer:
        return page(f'<a href="{address}x/">далі</a>')

    with pytest.raises(SiteDown, match="more than 2000 addresses"):
        crawl(HOME, [], ask)
