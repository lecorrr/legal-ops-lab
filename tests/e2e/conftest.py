import os
from collections.abc import Generator, Iterator

import pytest
from playwright.sync_api import Browser, sync_playwright

import logbook
from lab import Crm, Site, WebsiteKey, close_clients, compose, forget_failures, use_lab_names
from post import serial_numbers

use_lab_names()


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """What needs the lab to have run for a while comes at the end, and what takes it apart after
    that."""
    items.sort(key=lambda item: sum(1 for _ in item.iter_markers("last")))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    report = yield
    if report.failed:
        try:
            said = logbook.keep(item.name, call.start)
        except (OSError, RuntimeError) as error:
            said = f"Its logs could not be read: {error}"
        report.sections.append(("What the lab said meanwhile", said))
    return report


@pytest.fixture(scope="session", autouse=True)
def first_certificates() -> set[str]:
    """The certificates that the servers had when the tests began."""
    return serial_numbers()


@pytest.fixture(scope="session", autouse=True)
def demo_data() -> None:
    compose("exec", "-T", "-u", "www-data", "crm", "bin/command", "legal:demo")


@pytest.fixture(autouse=True)
def clean_start() -> Iterator[None]:
    forget_failures()
    yield
    close_clients()


@pytest.fixture
def site() -> Site:
    return Site()


@pytest.fixture
def crm() -> Crm:
    return Crm()


@pytest.fixture
def website_key() -> WebsiteKey:
    return WebsiteKey()


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ.get("E2E_BROWSER"),
            args=["--host-resolver-rules=MAP *.fictio.test 127.0.0.1", "--no-proxy-server"],
        )
        yield browser
        browser.close()
