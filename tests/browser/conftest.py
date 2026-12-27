import os
import re
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import httpx
import pytest
from playwright.sync_api import Browser, Page, sync_playwright
from sqlalchemy.orm import Session

from app.core.database import get_engine
from scripts.seed_locations import seed_locations

STARTUP_SECONDS = 20
LOCAL_SETTINGS = {
    "ENVIRONMENT": "local",
    "EMAIL_PROVIDER": "console",
    "IMAGE_STORE": "local",
    "ID_STORE": "local",
}


@dataclass(frozen=True)
class Site:
    url: str
    log: Path

    def latest_email_code(self) -> str:
        return re.findall(r"Your code is (\d{6})", self.log.read_text())[-1]


@pytest.fixture(scope="session")
def site(database: None, tmp_path_factory: pytest.TempPathFactory) -> Iterator[Site]:
    """The real app in its own process, on the test database."""
    with Session(get_engine()) as session:
        seed_locations(session)
    log = tmp_path_factory.mktemp("site") / "log.txt"
    port = _find_free_port()
    command = [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)]
    with log.open("w") as output:
        process = subprocess.Popen(  # noqa: S603  # a fixed command
            command, env={**os.environ, **LOCAL_SETTINGS}, stdout=output, stderr=output
        )
        try:
            found = Site(f"http://localhost:{port}", log)
            _wait_until_ready(found)
            yield found
        finally:
            process.terminate()
            process.wait()


def _find_free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _wait_until_ready(site: Site) -> None:
    deadline = time.monotonic() + STARTUP_SECONDS
    while time.monotonic() < deadline:
        try:
            httpx.get(f"{site.url}/readyz").raise_for_status()
        except httpx.HTTPError:
            time.sleep(0.2)
        else:
            return
    pytest.fail(f"The app did not start:\n{site.log.read_text()}")


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def page(site: Site, browser: Browser) -> Iterator[Page]:
    yield from _open_window(site, browser)


@pytest.fixture
def other_page(site: Site, browser: Browser) -> Iterator[Page]:
    """A second person, with their own cookies."""
    yield from _open_window(site, browser)


def _open_window(site: Site, browser: Browser) -> Iterator[Page]:
    # The size of a phone, because most visitors use one.
    context = browser.new_context(base_url=site.url, viewport={"width": 390, "height": 844})
    context.set_default_timeout(10_000)
    yield context.new_page()
    context.close()
