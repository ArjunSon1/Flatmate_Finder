import pytest
from fastapi.testclient import TestClient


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
