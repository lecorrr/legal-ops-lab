"""The form as a person meets it: with its script, a keyboard and a phone screen."""

from collections.abc import Iterator

import pytest
from playwright.sync_api import Browser, Page, Route, expect

from lab import SITE, Crm, Site, new_request, secret, wait_for, wp
from post import Mailbox, link_in


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    context = browser.new_context(ignore_https_errors=True, viewport={"width": 390, "height": 844})
    page = context.new_page()
    errors: list[str] = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.on(
        "console",
        lambda message: errors.append(message.text) if "Content Security" in message.text else None,
    )
    yield page
    context.close()
    assert errors == []


def test_sends_the_form_without_leaving_the_page(page: Page, crm: Crm) -> None:
    request = new_request()
    page.goto(f"{SITE}/trademarks/")
    form = page.locator("#intake-request")
    expect(form.get_by_label("Про що питання")).to_have_value("trademarks")

    page.wait_for_timeout(2100)
    form.get_by_role("button", name="Надіслати звернення").click()
    expect(form.get_by_role("alert")).to_contain_text("Виправте позначені поля")
    name = form.get_by_label("Як до вас звертатися")
    expect(name).to_be_focused()
    expect(name).to_have_attribute("aria-invalid", "true")

    name.fill(request["name"])
    form.get_by_label("Електронна пошта").fill(request["email"])
    form.get_by_label("Що сталося або що потрібно").fill(request["message"])
    form.get_by_label("Я погоджуюся").check()
    form.get_by_role("button", name="Надіслати звернення").press("Enter")
    expect(form.get_by_role("status")).to_contain_text("Звернення отримано.")
    expect(form.get_by_role("status")).to_be_focused()
    assert crm.inquiry_of(request["email"])["status"] == "New"


def test_keeps_the_text_when_the_connection_is_lost(page: Page) -> None:
    page.goto(f"{SITE}/en/contacts/")
    form = page.locator("#intake-request")
    form.get_by_label("Your name").fill("John")
    page.context.set_offline(True)
    form.get_by_role("button", name="Send the request").click()
    expect(form.get_by_role("alert")).to_contain_text("there is no connection to the site")
    expect(form.get_by_label("Your name")).to_have_value("John")


@pytest.mark.parametrize(
    "path", ["/", "/en/", "/it-contracts/", "/contacts/", "/articles/", "/pidpyska/"]
)
def test_fits_a_phone(page: Page, path: str) -> None:
    page.goto(SITE + path)
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


# What Google counts for a page on a phone, and what it calls good: the largest thing on the screen
# is there within 2.5 seconds, and nothing jumps while the rest comes.
MEASURE = """() => new Promise((tell) => {
    const seen = { painted: 0, moved: 0 };
    new PerformanceObserver((list) => {
        seen.painted = list.getEntries().at(-1).startTime;
    }).observe({ type: 'largest-contentful-paint', buffered: true });
    new PerformanceObserver((list) => {
        list.getEntries().forEach((shift) => { seen.moved += shift.value; });
    }).observe({ type: 'layout-shift', buffered: true });
    setTimeout(() => tell(seen), 500);
})"""


@pytest.mark.parametrize("path", ["/", "/en/", "/trademarks/", "/articles/komu-nalezhyt-kod/"])
def test_opens_fast_on_a_slow_phone(page: Page, path: str) -> None:
    phone = page.context.new_cdp_session(page)
    phone.send("Emulation.setCPUThrottlingRate", {"rate": 4})
    slow_4g = {"latency": 150, "downloadThroughput": 200_000, "uploadThroughput": 90_000}
    phone.send("Network.emulateNetworkConditions", {"offline": False, **slow_4g})
    page.goto(SITE + path)
    seen = page.evaluate(MEASURE)
    assert 0 < seen["painted"] < 2500
    assert seen["moved"] < 0.1


# How far the page jumps when a font arrives depends on the phone's own font, so the test above can
# pass on one computer and fail on another. The widths of the texts change on every computer.
WIDTHS = """() => [...document.querySelectorAll('main :is(h1, h2, p, li, a)')].map((text) => {
    const range = document.createRange();
    range.selectNodeContents(text);
    return range.getBoundingClientRect().width;
})"""


@pytest.mark.parametrize("path", ["/", "/en/"])
def test_text_that_somebody_reads_keeps_its_font(page: Page, path: str) -> None:
    fonts: list[Route] = []
    page.route("**/*.woff2", fonts.append)
    page.goto(SITE + path, wait_until="domcontentloaded")
    wait_for(lambda: page.evaluate(MEASURE)["painted"], "the first drawing of the page")
    before = page.evaluate(WIDTHS)

    for font in fonts:
        font.continue_()
    page.wait_for_load_state("load")
    page.evaluate("() => document.fonts.ready.then(() => null)")

    assert fonts
    assert len(before) > 10
    assert page.evaluate(WIDTHS) == before


# A font that starts to load only when its text is drawn comes too late for the first page.
@pytest.mark.parametrize(
    ("path", "fonts"),
    [
        ("/", {"Fixel": "fixel", "Contract Serif": "contract-serif"}),
        ("/en/it-contracts/", {"Fixel": "fixel", "Contract Serif": "contract-serif"}),
        ("/articles/", {"Fixel": "fixel"}),
        ("/pidpyska/", {"Fixel": "fixel"}),
    ],
)
def test_a_page_asks_for_its_fonts_at_once(page: Page, path: str, fonts: dict[str, str]) -> None:
    page.goto(SITE + path)
    used = page.evaluate("""() => [...document.fonts]
        .filter((font) => font.status !== 'unloaded')
        .map((font) => font.family.replaceAll('"', ''))""")
    announced = page.locator("link[rel=preload][as=font]").evaluate_all(
        "(links) => links.map((link) => link.href.split('/').at(-1))"
    )
    assert set(used) == set(fonts)
    assert announced == [f"{file}.woff2" for file in fonts.values()]


def test_the_menu_opens_on_a_phone(page: Page) -> None:
    page.goto(f"{SITE}/en/")
    page.get_by_role("button", name="Open menu").click()
    page.get_by_role("dialog").get_by_role("link", name="Contracts").click()
    expect(page.get_by_role("heading", level=1)).to_have_text("IT contracts")


def test_a_colleague_chooses_a_password_for_the_crm(page: Page) -> None:
    page.goto(link_in(Mailbox("ostap"), "доступ до CRM"))
    for box in ("password", "passwordConfirm"):
        page.locator(f'[data-name="{box}"] input').fill("ранок на березі 27")
    page.get_by_role("button", name="Подати").click()
    expect(page.get_by_text("Пароль було змінено.")).to_be_visible()


def sign_in(page: Page) -> None:
    page.goto(f"{SITE}/wp-login.php")
    page.locator("#user_login").fill("admin")
    page.locator("#user_pass").fill(secret("site_admin_password"))
    page.locator("#wp-submit").click()
    page.wait_for_url("**/wp-admin/")


@pytest.fixture
def page_of_the_editor() -> Iterator[str]:
    fields = ["--post_title=Аудит договорів", "--post_content=Перевіримо.", "--post_status=publish"]
    number = wp("post", "create", "--post_type=page", *fields, "--porcelain").strip()
    yield number
    wp("post", "delete", number, "--force")


def test_an_editor_writes_what_a_search_engine_shows(
    page: Page, site: Site, page_of_the_editor: str
) -> None:
    page.set_viewport_size({"width": 1400, "height": 1000})
    sign_in(page)
    page.goto(f"{SITE}/wp-admin/post.php?post={page_of_the_editor}&action=edit")
    # The welcome, which everybody sees once.
    page.get_by_role("dialog").wait_for()
    page.keyboard.press("Escape")
    page.locator(".components-panel__body-title", has_text="Пошук").click()
    title = "Аудит договорів для IT-компаній за два дні"
    page.get_by_label("Заголовок у пошуку").fill(title)
    page.get_by_label("Опис", exact=True).fill("Прочитаємо договір і скажемо, що в ньому не так.")
    page.keyboard.press("Control+s")
    path = "/audyt-dohovoriv/"
    wait_for(lambda: site.page(path).title == title, "the new title")
    shown = site.page(path)
    assert shown.headings == ["Аудит договорів"]
    assert shown.meta["og:title"] == title
    assert shown.meta["description"] == "Прочитаємо договір і скажемо, що в ньому не так."


def test_a_false_alarm_is_released_from_the_list_of_requests(
    page: Page, site: Site, crm: Crm
) -> None:
    request = new_request(website="https://spam.example", message="Це не спам, я просто поспішав.")
    site.send(site.open_form() | request)

    sign_in(page)
    page.goto(f"{SITE}/wp-admin/admin.php?page=legal-intake")

    # Only suspected spam shows its text here; people read requests in the CRM.
    row = page.get_by_role("row").filter(has_text=request["message"])
    row.get_by_role("button").click()
    expect(row).to_have_count(0)
    assert crm.inquiry_of(request["email"])["message"] == request["message"]
