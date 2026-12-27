import pytest
from fastapi.testclient import TestClient

from tests.helpers import PASSWORD, Visitor


def test_pages_cannot_be_framed(client: TestClient) -> None:
    assert "frame-ancestors 'none'" in client.get("/").headers["content-security-policy"]


def test_browsers_must_not_guess_content_types(client: TestClient) -> None:
    assert client.get("/").headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_docs_are_not_public(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


FORM_PATHS = [
    "/signup",
    "/login",
    "/logout",
    "/verify-email",
    "/verify-email/resend",
    "/change-password",
    "/profile",
    "/lifestyle",
    "/verify-id",
    "/my-listings/new",
    "/my-listings/1/photos",
    "/my-listings/1/publish",
    "/my-listings/1/delete",
    "/rooms/1/request",
    "/requests/1/accept",
    "/requests/1/decline",
    "/requests/1/withdraw",
    "/admin/verifications/1/approve",
    "/admin/verifications/1/reject",
    "/admin/verifications/1/delete-file",
    "/admin/listings/1/remove",
    "/admin/members/1/shut-off",
    "/admin/members/1/restore",
]


@pytest.mark.parametrize("path", FORM_PATHS)
def test_form_without_csrf_token_is_rejected(visitor: Visitor, path: str) -> None:
    assert visitor.client.post(path).status_code == 403


def test_form_with_another_visitors_csrf_token_is_rejected(visitor: Visitor) -> None:
    page = visitor.client.post("/login", data={"csrf_token": "someone-elses-token"})
    assert page.status_code == 403
    assert "This form has expired." in page.text


def test_login_cookie_is_protected(visitor: Visitor) -> None:
    visitor.sign_up()
    response = visitor.submit("/login", email="asha@example.com", password=PASSWORD)
    cookie = response.history[0].headers["set-cookie"]
    for protection in ("__Host-session=", "HttpOnly", "Secure", "SameSite=lax", "Path=/"):
        assert protection in cookie


def test_unknown_page_shows_our_error_page(client: TestClient) -> None:
    page = client.get("/no-such-page")
    assert page.status_code == 404
    assert "Go to the start page" in page.text


def test_huge_upload_is_refused_before_it_is_read(visitor: Visitor) -> None:
    page = visitor.submit("/login", image=b"x" * (10 * 1024 * 1024))
    assert page.status_code == 413
