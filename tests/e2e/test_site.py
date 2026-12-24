"""What a visitor, a search engine and an uninvited guest get from the website."""

import re
import uuid
from urllib.parse import urldefrag, urljoin

import httpx
import pytest

from lab import HTTP_PORT, SITE, Page, Site, compose, wp
from post import sign_in_to_the_site


@pytest.fixture(scope="module")
def pages() -> dict[str, Page]:
    """Every page that the sitemap names."""
    site = Site()
    index = site.http.get("/wp-sitemap.xml").text
    urls = [
        url
        for sitemap in re.findall(r"<loc>(.+?)</loc>", index)
        for url in re.findall(r"<loc>(.+?)</loc>", site.http.get(sitemap).text)
    ]
    return {url: site.page(url) for url in urls}


def test_the_sitemap_lists_both_languages(pages: dict[str, Page]) -> None:
    english = [url for url in pages if url.startswith(f"{SITE}/en/")]
    assert len(pages) == 21
    assert len(english) == 10


def test_every_page_has_what_search_engines_read(pages: dict[str, Page]) -> None:
    for url, page in pages.items():
        assert page.title, url
        assert len(page.headings) == 1, url
        assert 40 <= len(page.meta["description"]) <= 170, url
        assert page.canonical == url
        assert page.meta["og:url"] == url
    assert len({page.title for page in pages.values()}) == len(pages)
    assert len({page.meta["description"] for page in pages.values()}) == len(pages)


def test_every_page_is_in_the_language_of_its_address(pages: dict[str, Page]) -> None:
    for url, page in pages.items():
        is_english = url.startswith(f"{SITE}/en/")
        assert page.language.startswith("en" if is_english else "uk"), url
        is_cyrillic = re.search("[а-яіїєґ]", page.headings[0]) is not None
        assert is_cyrillic is not is_english, url


def test_translations_point_at_each_other(pages: dict[str, Page]) -> None:
    # The news are written in Ukrainian only.
    assert pages[f"{SITE}/pidpyska/"].alternates == {}
    for url, page in pages.items():
        if url == f"{SITE}/pidpyska/":
            continue
        assert set(page.alternates) == {"uk", "en", "x-default"}, url
        assert url in page.alternates.values(), url
        for language in ("uk", "en"):
            assert pages[page.alternates[language]].alternates == page.alternates, url


def test_no_link_is_broken(site: Site, pages: dict[str, Page]) -> None:
    targets = {
        urldefrag(urljoin(url, link)).url
        for url, page in pages.items()
        for link in page.links
        if not link.startswith("mailto:")
    }
    broken = {url for url in targets if site.http.get(url).status_code != 200}
    assert broken == set()


def test_the_privacy_policy_is_true_about_cookies_and_other_servers(site: Site) -> None:
    for path in ("/", "/contacts/", "/articles/"):
        response = site.http.get(path)
        assert "set-cookie" not in response.headers
        loaded = re.findall(
            r'(?:src|href)="(https?://[^"]+\.(?:js|css|woff2|png|svg))', response.text
        )
        assert loaded
        assert all(url.startswith(SITE) for url in loaded)


def test_a_form_links_to_the_privacy_policy_in_its_language(site: Site) -> None:
    for path, policy in (("/contacts/", "/privacy/"), ("/en/contacts/", "/en/privacy/")):
        form = site.http.get(path).text.split("<form", 1)[1].split("</form>")[0]
        assert Page(form).links == [SITE + policy]


def test_an_english_article_has_one_address(site: Site) -> None:
    response = site.http.get("/articles/who-owns-the-code/")
    assert response.status_code == 301
    assert response.headers["location"] == f"{SITE}/en/articles/who-owns-the-code/"


def test_a_missing_page_answers_in_the_language_of_the_address(site: Site) -> None:
    for path, text in (("/nope/", "Такої сторінки немає"), ("/en/nope/", "There is no such page")):
        response = site.http.get(path)
        assert response.status_code == 404
        assert Page(response.text).headings == [text]


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("/xmlrpc.php", 403),
        ("/?author=1", 404),
        ("/category/uk/", 404),
        ("/wp-json/wp/v2/users", 401),
        ("/wp-json/wp/v2/users/1", 401),
        ("/wp-content/uploads/shell.php", 403),
    ],
)
def test_what_nobody_needs_is_closed(site: Site, path: str, status: int) -> None:
    assert site.http.get(path).status_code == status


def test_no_password_opens_the_api_without_the_second_step(site: Site) -> None:
    # WordPress names here how programs can sign in.
    assert site.http.get("/wp-json/").json()["authentication"] == []


def test_answers_carry_the_protective_headers(site: Site) -> None:
    headers = site.http.get("/").headers
    policy = headers["content-security-policy"]
    assert "script-src 'self' 'nonce-" in policy
    assert "frame-ancestors 'none'" in policy
    assert headers["strict-transport-security"] == "max-age=31536000"
    assert headers["x-content-type-options"] == "nosniff"
    assert "x-powered-by" not in headers


def test_plain_http_leads_to_https() -> None:
    response = httpx.get(f"http://www.fictio.test:{HTTP_PORT}/contacts/", trust_env=False)
    assert response.status_code == 301
    assert httpx.URL(response.headers["location"]) == f"{SITE}/contacts/"


# The edge opens some connections before it needs them. Linux looks after an unused one, here after
# only a second, and then comes the first request.
FIRST_WAITS_THEN_ASKS = """
import socket, sys, time

connections = []
for place in sys.argv[1:]:
    host, port = place.split(":")
    connection = socket.create_connection((host, int(port)), timeout=5)
    connection.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
    connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_KEEPIDLE, 1)
    connections.append(connection)
time.sleep(1.5)
for connection in connections:
    connection.sendall(b"GET / HTTP/1.1\\r\\nHost: lab\\r\\n\\r\\n")
    print(connection.recv(8).decode())
"""


def test_a_connection_that_was_opened_early_does_not_get_stuck() -> None:
    programs = ["site:80", "crm:80", "webmail:8000"]
    answers = compose(
        "exec", "-T", "audit", "python3", "-c", FIRST_WAITS_THEN_ASKS, *programs
    ).split()
    assert answers == ["HTTP/1.1"] * len(programs)


def test_the_code_of_the_site_cannot_be_changed_from_inside() -> None:
    command = "touch wp-content/plugins/legal-intake/x.php || touch index2.php || echo refused"
    assert compose("exec", "-T", "site", "sh", "-c", command).strip() == "refused"


def test_password_guessing_is_stopped(site: Site) -> None:
    def sign_in(password: str) -> str:
        fields = {"log": "admin", "pwd": password, "wp-submit": "1"}
        return site.http.post("/wp-login.php", data=fields).text

    for _ in range(5):
        assert "login_error" in sign_in("wrong")
    # The sixth attempt fails even with the right password.
    password = compose("exec", "-T", "site", "cat", "/run/secrets/site_admin_password").strip()
    assert "login_error" in sign_in(password)
    wp("transient", "delete", "--all")
    assert "login_error" not in sign_in(password)


@pytest.fixture
def editor(site: Site) -> Site:
    """The site as somebody sees it who signed in to edit pages."""
    password = uuid.uuid4().hex
    wp("user", "update", "marta", f"--user_pass={password}", "--skip-email")
    sign_in_to_the_site(site, "marta", password)
    return site


def test_an_editor_adds_a_page_with_a_form_in_two_languages(editor: Site) -> None:
    nonce = editor.http.get("/wp-admin/admin-ajax.php?action=rest-nonce").text
    [english_root] = editor.http.get("/wp-json/wp/v2/pages?slug=en&parent=0").json()

    def publish(**fields: str | int) -> str:
        content = '<!-- wp:legal-intake/form {"practice":"it-contracts"} /-->'
        meta = {"fictio_translation": "trade-secrets"}
        response = editor.http.post(
            "/wp-json/wp/v2/pages",
            json={"content": content, "meta": meta, "status": "publish", **fields},
            headers={"X-WP-Nonce": nonce},
        )
        assert response.status_code == 201
        link: str = response.json()["link"]
        return link

    ukrainian = publish(title="Комерційна таємниця", excerpt="Захистимо те, що знаєте ви.")
    english = publish(title="Trade secrets", excerpt="We protect it.", parent=english_root["id"])
    assert ukrainian == f"{SITE}/komertsiina-taiemnytsia/"
    assert english == f"{SITE}/en/trade-secrets/"

    visitor = Site()
    for url, language in ((ukrainian, "uk"), (english, "en")):
        page = visitor.page(url)
        assert page.alternates == {"uk": ukrainian, "en": english, "x-default": english}
        assert page.hidden["request"]["language"] == language


def test_the_admin_area_is_in_ukrainian(site: Site) -> None:
    if "uk" not in wp("eval", "echo implode(' ', get_available_languages());").split():
        pytest.skip("this image was built without the Ukrainian translation of WordPress")
    assert site.page("/wp-login.php").language == "uk"


def test_only_an_administrator_sees_the_list_of_requests(editor: Site) -> None:
    path = "/wp-admin/admin.php?page=legal-intake"
    assert "/wp-login.php" in Site().http.get(path).headers["location"]
    assert editor.http.get("/wp-admin/edit.php?post_type=page").status_code == 200
    assert editor.http.get(path).status_code == 403


def test_what_an_editor_deleted_stays_deleted(site: Site) -> None:
    path = "/articles/komu-nalezhyt-kod/"
    identifier = wp("post", "list", "--name=komu-nalezhyt-kod", "--field=ID").strip()
    wp("post", "delete", identifier, "--force")
    try:
        # The same command runs at every start of the lab.
        wp("fictio", "content", "seed")
        assert site.http.get(path).status_code == 404
    finally:
        wp("fictio", "content", "seed", "--overwrite")
    assert site.http.get(path).status_code == 200
