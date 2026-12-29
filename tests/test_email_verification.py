from datetime import timedelta

import pytest
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import OtpCode
from tests.helpers import FakeEmailSender, Visitor


@pytest.fixture(autouse=True)
def signed_up(visitor: Visitor) -> None:
    visitor.sign_up()


def _make_code_older(session: Session, age: timedelta) -> None:
    session.execute(
        update(OtpCode).values(
            created_at=OtpCode.created_at - age, expires_at=OtpCode.expires_at - age
        )
    )
    session.commit()


def _wrong_code(emails: FakeEmailSender) -> str:
    return "000000" if emails.latest_code() != "000000" else "111111"


def test_right_code_opens_the_room_list(visitor: Visitor, emails: FakeEmailSender) -> None:
    page = visitor.submit("/verify-email", code=emails.latest_code())
    assert page.url.path == "/"
    assert visitor.open("/home").url.path == "/home"


def test_home_needs_a_verified_email(visitor: Visitor) -> None:
    assert visitor.open("/home").url.path == "/verify-email"


def test_wrong_code_is_rejected(visitor: Visitor, emails: FakeEmailSender) -> None:
    page = visitor.submit("/verify-email", code=_wrong_code(emails))
    assert "This code is not right." in page.text
    assert visitor.open("/home").url.path == "/verify-email"


@pytest.mark.parametrize("code", ["", "12345", "1234567", "abcdef"])
def test_malformed_code_is_rejected(visitor: Visitor, code: str) -> None:
    page = visitor.submit("/verify-email", code=code)
    assert page.status_code == 422
    assert "This code is not right." in page.text
    assert visitor.open("/home").url.path == "/verify-email"


def test_guest_cannot_use_a_code(visitor: Visitor, emails: FakeEmailSender) -> None:
    visitor.log_out()
    page = visitor.submit("/verify-email", code=emails.latest_code())
    assert page.url.path == "/login"


def test_verified_user_gets_no_new_code(visitor: Visitor, emails: FakeEmailSender) -> None:
    visitor.submit("/verify-email", code=emails.latest_code())
    page = visitor.submit("/verify-email/resend")
    assert page.url.path == "/"
    assert len(emails.sent) == 1


def test_code_still_works_after_four_wrong_attempts(
    visitor: Visitor, emails: FakeEmailSender
) -> None:
    for _ in range(4):
        visitor.submit("/verify-email", code=_wrong_code(emails))
    assert visitor.submit("/verify-email", code=emails.latest_code()).url.path == "/"


def test_code_stops_working_after_five_wrong_attempts(
    visitor: Visitor, emails: FakeEmailSender
) -> None:
    for _ in range(5):
        visitor.submit("/verify-email", code=_wrong_code(emails))
    page = visitor.submit("/verify-email", code=emails.latest_code())
    assert "This code no longer works." in page.text


def test_code_works_just_before_ten_minutes(
    visitor: Visitor, session: Session, emails: FakeEmailSender
) -> None:
    _make_code_older(session, timedelta(minutes=9, seconds=50))
    assert visitor.submit("/verify-email", code=emails.latest_code()).url.path == "/"


def test_code_expires_after_ten_minutes(
    visitor: Visitor, session: Session, emails: FakeEmailSender
) -> None:
    _make_code_older(session, timedelta(minutes=10))
    page = visitor.submit("/verify-email", code=emails.latest_code())
    assert "This code no longer works." in page.text


def test_new_code_replaces_the_old_one(
    visitor: Visitor, session: Session, emails: FakeEmailSender
) -> None:
    _make_code_older(session, timedelta(seconds=60))
    visitor.submit("/verify-email/resend")
    assert len(emails.sent) == 2
    assert len(session.scalars(select(OtpCode)).all()) == 1
    assert visitor.submit("/verify-email", code=emails.latest_code()).url.path == "/"


def test_second_code_needs_a_one_minute_wait(visitor: Visitor, emails: FakeEmailSender) -> None:
    page = visitor.submit("/verify-email/resend")
    assert "Wait a minute" in page.text
    assert len(emails.sent) == 1


def test_sixth_code_in_an_hour_is_blocked(
    visitor: Visitor, session: Session, emails: FakeEmailSender
) -> None:
    for _ in range(5):
        _make_code_older(session, timedelta(seconds=60))
        page = visitor.submit("/verify-email/resend")
    assert "Too many codes." in page.text
    assert len(emails.sent) == 5


def test_code_of_another_user_does_not_work(visitor: Visitor, emails: FakeEmailSender) -> None:
    first_users_code = emails.latest_code()
    visitor.log_out()
    visitor.sign_up(email="ravi@example.com", phone="9876543211")
    if emails.latest_code() == first_users_code:
        pytest.skip("Both users got the same random code")
    page = visitor.submit("/verify-email", code=first_users_code)
    assert "This code is not right." in page.text
