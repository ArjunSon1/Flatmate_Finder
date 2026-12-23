from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import LoginSession, RateLimitCounter, User
from tests.helpers import FakeEmailSender, Visitor

WRONG_LOGIN = "The email or password is not right."
SESSION_COOKIE = "__Host-session"


@pytest.fixture(autouse=True)
def verified_account(visitor: Visitor, emails: FakeEmailSender) -> None:
    visitor.sign_up()
    visitor.submit("/verify-email", code=emails.latest_code())


def _is_logged_in(visitor: Visitor) -> bool:
    return visitor.open("/home").url.path == "/home"


def test_login_opens_the_home_page(visitor: Visitor) -> None:
    visitor.log_out()
    assert visitor.log_in(email=" ASHA@example.com ").url.path == "/home"


def test_home_needs_a_login(visitor: Visitor) -> None:
    visitor.log_out()
    assert visitor.open("/home").url.path == "/login"


@pytest.mark.parametrize(
    ("email", "password"),
    [("asha@example.com", "wrong password"), ("nobody@example.com", "wrong password")],
)
def test_wrong_login_does_not_reveal_who_has_an_account(
    visitor: Visitor, email: str, password: str
) -> None:
    visitor.log_out()
    assert WRONG_LOGIN in visitor.log_in(email, password).text


def test_logout_ends_the_session_on_the_server(visitor: Visitor, client: TestClient) -> None:
    stolen_token = client.cookies[SESSION_COOKIE]
    visitor.log_out()
    client.cookies.set(SESSION_COOKIE, stolen_token, domain="testserver.local")
    assert not _is_logged_in(visitor)


def test_session_ends_after_its_lifetime(visitor: Visitor, session: Session) -> None:
    session.execute(
        update(LoginSession).values(expires_at=LoginSession.expires_at - timedelta(days=14))
    )
    session.commit()
    assert not _is_logged_in(visitor)


def test_deactivated_user_is_logged_out_at_once(visitor: Visitor, session: Session) -> None:
    session.execute(update(User).values(is_active=False))
    session.commit()
    assert not _is_logged_in(visitor)


def test_deactivated_user_cannot_log_in(visitor: Visitor, session: Session) -> None:
    visitor.log_out()
    session.execute(update(User).values(is_active=False))
    session.commit()
    assert WRONG_LOGIN in visitor.log_in().text


def test_tenth_login_attempt_is_allowed(visitor: Visitor) -> None:
    visitor.log_out()
    for _ in range(9):
        visitor.log_in(password="wrong password")
    assert visitor.log_in().url.path == "/home"


def test_eleventh_login_attempt_is_blocked(visitor: Visitor) -> None:
    visitor.log_out()
    for _ in range(10):
        visitor.log_in(password="wrong password")
    assert "Too many attempts." in visitor.log_in().text


def test_login_works_again_after_the_window(visitor: Visitor, session: Session) -> None:
    visitor.log_out()
    for _ in range(11):
        visitor.log_in(password="wrong password")
    started_at = RateLimitCounter.window_started_at
    session.execute(
        update(RateLimitCounter).values(window_started_at=started_at - timedelta(minutes=15))
    )
    session.commit()
    assert visitor.log_in().url.path == "/home"


@pytest.mark.parametrize("path", ["/login", "/signup", "/verify-email"])
def test_verified_user_skips_the_entry_pages(visitor: Visitor, path: str) -> None:
    assert visitor.open(path).url.path == "/home"
