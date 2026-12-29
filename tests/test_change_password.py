import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.helpers import PASSWORD, Visitor, add_member

NEW_PASSWORD = "a different password"


@pytest.fixture(autouse=True)
def logged_in(visitor: Visitor, session: Session) -> None:
    add_member(session)
    visitor.log_in()


def test_new_password_replaces_the_old_one(visitor: Visitor) -> None:
    page = visitor.submit("/change-password", current_password=PASSWORD, new_password=NEW_PASSWORD)
    assert page.url.path == "/home"
    assert "Your password has been changed." in page.text
    visitor.log_out()
    assert visitor.log_in().status_code == 422
    assert visitor.log_in(password=NEW_PASSWORD).url.path == "/home"


def test_wrong_current_password_changes_nothing(visitor: Visitor) -> None:
    page = visitor.submit("/change-password", current_password="guess", new_password=NEW_PASSWORD)
    assert "This password is not right." in page.text
    visitor.log_out()
    assert visitor.log_in().url.path == "/home"


def test_change_ends_other_logins(visitor: Visitor, client: TestClient) -> None:
    stolen_token = client.cookies["__Host-session"]
    visitor.submit("/change-password", current_password=PASSWORD, new_password=NEW_PASSWORD)
    client.cookies.set("__Host-session", stolen_token, domain="testserver.local")
    assert visitor.open("/home").url.path == "/login"
