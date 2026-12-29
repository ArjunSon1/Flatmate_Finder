import pytest
from fastapi.testclient import TestClient

from app.core.settings import get_settings


@pytest.mark.parametrize(
    "path",
    [
        "/static/logo.svg",
        "/static/fonts/nunito-latin-wght-normal.woff2",
        "/static/fonts/nunito-latin-ext-wght-normal.woff2",
    ],
)
def test_logo_and_font_come_from_our_own_site(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 200


def test_footer_shows_the_contact_address_only_when_set(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "contact_email", "")
    assert "mailto:" not in client.get("/").text
    monkeypatch.setattr(get_settings(), "contact_email", "help@example.com")
    assert "mailto:help@example.com" in client.get("/").text
