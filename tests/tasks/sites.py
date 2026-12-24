"""A small site for the unit tests, on which everything is as it should be."""

from collections.abc import Mapping
from urllib.parse import urlsplit

from tasks.audit.crawl import Answer, Site, crawl

HOME = "https://www.fictio.test:7443/"

ROBOTS = f"User-agent: *\nDisallow: /wp-admin/\n\nSitemap: {HOME}sitemap.xml\n"

MENU = """<nav><a href="/">Головна</a> <a href="/contacts/">Контакти</a>
<a href="/en/">English</a> <a href="/en/contacts/">Contacts</a></nav>"""

WORDS = "Перевіряємо договори, реєструємо торгові марки й пояснюємо, що з ними робити далі. " * 8

PAGE = """<!DOCTYPE html>
<html lang="{language}">
<head>
<title>{title}</title>
<meta name="description" content="{title}. Опис, якого вистачає, щоб зрозуміти, про що сторінка.">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="uk" href="{ukrainian}">
<link rel="alternate" hreflang="en" href="{english}">
<link rel="stylesheet" href="/style.css">
<script type="application/ld+json">{{"@context": "https://schema.org", "@type": "WebPage"}}</script>
</head>
<body>
<header>{menu}</header>
<main>
<h1>{title}</h1>
<p>{words}</p>
<img src="/logo.png" alt="Вивіска" width="10" height="10">
</main>
<footer>Fictio</footer>
</body>
</html>"""


def url(path: str) -> str:
    return HOME + path.removeprefix("/")


def html(path: str, title: str, language: str = "uk", words: str = WORDS) -> str:
    name = path.removeprefix("/en") if language == "en" else path
    return PAGE.format(
        language=language,
        title=title,
        url=url(path),
        ukrainian=url(name),
        english=url("/en" + name),
        menu=MENU,
        words=words,
    )


def page(text: str) -> Answer:
    return Answer(200, "text/html", size=len(text), text=text)


def sitemap(*paths: str) -> Answer:
    text = "<urlset>" + "".join(f"<url><loc>{url(path)}</loc></url>" for path in paths)
    return Answer(200, "application/xml", text=text + "</urlset>")


def moved(path: str, status: int = 301) -> Answer:
    return Answer(status, moved_to=url(path))


MISSING = Answer(404, "text/html", text="Такої сторінки немає")

GOOD: Mapping[str, Answer] = {
    "/": page(html("/", "Юридична фірма")),
    "/contacts/": page(html("/contacts/", "Контакти фірми")),
    "/en/": page(html("/en/", "Law firm", "en")),
    "/en/contacts/": page(html("/en/contacts/", "Contacts of the firm", "en")),
    "/robots.txt": Answer(200, "text/plain", text=ROBOTS),
    "/sitemap.xml": sitemap("/", "/contacts/", "/en/", "/en/contacts/"),
    "/style.css": Answer(200, "text/css", text="@font-face { src: url('/font.woff2') }"),
    "/font.woff2": Answer(200, "font/woff2", size=20_000),
    "/logo.png": Answer(200, "image/png", size=5_000),
}


def visit(answers: Mapping[str, Answer], *also: str) -> Site:
    """What the audit sees of a site that has these addresses and no others."""

    def ask(address: str) -> Answer:
        parts = urlsplit(address)
        return answers.get(parts.path + (f"?{parts.query}" if parts.query else ""), MISSING)

    return crawl(HOME, [url(path) for path in also], ask, wait=lambda _: None)
