import pytest
from fastapi.testclient import TestClient


def test_pages_cannot_be_framed(client: TestClient) -> None:
    assert "frame-ancestors 'none'" in client.get("/").headers["content-security-policy"]


def test_browsers_must_not_guess_content_types(client: TestClient) -> None:
    assert client.get("/").headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_docs_are_not_public(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404
