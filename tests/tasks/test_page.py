"""What the audit reads from the HTML of a page."""

from sites import HOME, url
from tasks.audit.page import Image, Link, read_page

TEXT = """
<html lang="uk-UA"><head>
<title>Торгові
  марки</title>
<meta name="Description" content=" Перевіримо назву ">
<meta name="robots" content="max-image-preview:large, NOINDEX">
<link rel="canonical" href="/marky/">
<link rel="alternate" hreflang="EN" href="/en/trademarks/">
<link rel="alternate" type="application/rss+xml" href="/feed/">
<link rel="stylesheet" href="https://fonts.example/a.css">
<script src="/a.js"></script>
<script type="application/ld+json">{"name": "a < b"}</script>
<style>h1::before { content: "<p>ні</p>" }</style>
</head><body>
<header><a href="/">Головна</a></header>
<main>
<h1>Торгові <em>марки</em></h1>
<h1></h1>
<p>Назва <a href="../contacts/#form">стає
вашою</a>.<svg><title>Стрілка</title></svg></p>
<a><img src="/x.png" alt=""></a>
<a href="/file.pdf"><img src="/y.png" alt="Зразок" width="20" height="10"></a>
<img src="/z.png" width="100%" height="10">
<script>document.write("<h1>ні</h1>")</script>
</main>
<footer>Внизу</footer>
</body></html>
"""


def test_everything_that_a_page_says_is_read() -> None:
    page = read_page(url("/marky/"), TEXT)
    assert (page.language, page.title, page.description) == (
        "uk",
        "Торгові марки",
        "Перевіримо назву",
    )
    assert page.headings == ("Торгові марки", "")
    assert (page.canonical, page.is_closed) == (url("/marky/"), True)
    assert page.translations == {"en": url("/en/trademarks/")}
    assert page.links == (
        Link(HOME, "Головна"),
        Link(url("/contacts/"), "стає вашою"),
        Link(url("/file.pdf"), "Зразок"),
    )
    assert page.images == (
        Image(url("/x.png"), "", has_size=False),
        Image(url("/y.png"), "Зразок", has_size=True),
        Image(url("/z.png"), None, has_size=False),
    )
    pictures = (url("/x.png"), url("/y.png"), url("/z.png"))
    assert page.files == ("https://fonts.example/a.css", url("/a.js"), *pictures)
    assert page.structured_data == ('{"name": "a < b"}',)
    assert page.text == "Торгові марки Назва стає вашою ."


def test_a_page_without_a_main_part_is_read_as_a_whole() -> None:
    assert read_page(HOME, "<body><p>Один</p> <p>два").words == 2
