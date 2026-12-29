from datetime import timedelta

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.auth.accounts import SIGNUPS, SIGNUPS_PER_VISITOR
from app.core.clock import utc_now
from app.core.rate_limits import count_attempt
from app.models import NotificationLog, User
from app.notifications.models import NotificationStatus
from tests.helpers import PASSWORD, SIGNUP_FIELDS, FakeEmailSender, Visitor


def _count_users(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(User)) or 0


def test_signup_leads_to_email_verification(visitor: Visitor) -> None:
    assert visitor.sign_up().url.path == "/verify-email"


def test_signup_emails_a_code(visitor: Visitor, emails: FakeEmailSender) -> None:
    visitor.sign_up()
    assert emails.sent[0].to == SIGNUP_FIELDS["email"]
    assert len(emails.latest_code()) == 6


@pytest.mark.parametrize(("earlier_signups", "accounts"), [(19, 1), (20, 0)])
def test_site_accepts_twenty_signups_an_hour(
    visitor: Visitor, session: Session, earlier_signups: int, accounts: int
) -> None:
    for _ in range(earlier_signups):
        count_attempt(session, SIGNUPS, "site")
    visitor.sign_up()
    assert _count_users(session) == accounts


@pytest.mark.parametrize(("earlier_signups", "accounts"), [(4, 1), (5, 0)])
def test_one_visitor_gets_five_signups_an_hour(
    visitor: Visitor, session: Session, earlier_signups: int, accounts: int
) -> None:
    for _ in range(earlier_signups):
        count_attempt(session, SIGNUPS_PER_VISITOR, "203.0.113.7")
    visitor.client.headers["CF-Connecting-IP"] = "203.0.113.7"
    visitor.sign_up()
    assert _count_users(session) == accounts


def test_blocked_visitor_does_not_use_up_the_site_limit(
    visitor: Visitor, other_visitor: Visitor, session: Session
) -> None:
    for _ in range(19):
        count_attempt(session, SIGNUPS, "site")
    for _ in range(5):
        count_attempt(session, SIGNUPS_PER_VISITOR, "203.0.113.7")
    visitor.client.headers["CF-Connecting-IP"] = "203.0.113.7"
    visitor.sign_up()
    other_visitor.client.headers["CF-Connecting-IP"] = "203.0.113.8"
    other_visitor.sign_up()
    assert _count_users(session) == 1


def _age_accounts(session: Session, age: timedelta) -> None:
    session.execute(update(User).values(created_at=utc_now() - age))
    session.commit()


@pytest.mark.parametrize(
    "taken", [{"phone": "9123456789"}, {"email": "ravi@example.com"}], ids=["email", "phone"]
)
def test_old_unverified_account_gives_way_to_a_new_signup(
    visitor: Visitor, other_visitor: Visitor, session: Session, taken: dict[str, str]
) -> None:
    visitor.sign_up()
    _age_accounts(session, timedelta(days=1, minutes=1))
    assert other_visitor.sign_up(**taken).url.path == "/verify-email"
    assert _count_users(session) == 1


def test_recent_unverified_account_is_kept(
    visitor: Visitor, other_visitor: Visitor, session: Session
) -> None:
    visitor.sign_up()
    _age_accounts(session, timedelta(hours=23))
    assert other_visitor.sign_up().status_code == 422
    assert _count_users(session) == 1


def test_old_verified_account_is_kept(
    visitor: Visitor, other_visitor: Visitor, session: Session, emails: FakeEmailSender
) -> None:
    visitor.sign_up()
    visitor.submit("/verify-email", code=emails.latest_code())
    _age_accounts(session, timedelta(days=30))
    assert other_visitor.sign_up().status_code == 422
    assert _count_users(session) == 1


def test_signup_page_explains_the_invite_code(visitor: Visitor) -> None:
    assert "Ask a member for the code." in visitor.open("/signup").text


def test_wrong_invite_code_is_rejected(visitor: Visitor, session: Session) -> None:
    page = visitor.sign_up(invite_code="guess")
    assert "This invite code is not right." in page.text
    assert _count_users(session) == 0


def test_wrong_invite_code_does_not_use_up_the_site_limit(
    visitor: Visitor, session: Session
) -> None:
    for _ in range(19):
        count_attempt(session, SIGNUPS, "site")
    visitor.sign_up(invite_code="guess")
    visitor.sign_up()
    assert _count_users(session) == 1


def test_eight_character_password_is_enough(visitor: Visitor) -> None:
    assert visitor.sign_up(password="x" * 8).url.path == "/verify-email"


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("full_name", "   ", "Enter your full name."),
        ("email", "asha@", "Enter a valid email address."),
        ("phone", "1234567890", "Enter a 10-digit Indian mobile number."),
        ("phone", "987654321", "Enter a 10-digit Indian mobile number."),
        ("password", "x" * 7, "Use at least 8 characters."),
        ("password", "x" * 129, "Use at most 128 characters."),
    ],
)
def test_invalid_field_is_explained(
    visitor: Visitor, session: Session, field: str, value: str, message: str
) -> None:
    page = visitor.sign_up(**{field: value})
    assert page.status_code == 422
    assert message in page.text
    assert _count_users(session) == 0


def test_same_email_in_other_case_is_a_duplicate(visitor: Visitor, session: Session) -> None:
    visitor.sign_up()
    visitor.log_out()
    page = visitor.sign_up(email="ASHA@Example.com", phone="9876543211")
    assert "This email already has an account." in page.text
    assert _count_users(session) == 1


def test_same_phone_in_other_format_is_a_duplicate(visitor: Visitor, session: Session) -> None:
    visitor.sign_up()
    visitor.log_out()
    page = visitor.sign_up(email="other@example.com", phone="+91 98765-43210")
    assert "This phone number already has an account." in page.text
    assert _count_users(session) == 1


def test_password_is_stored_only_as_a_hash(visitor: Visitor, session: Session) -> None:
    visitor.sign_up()
    user = session.scalars(select(User)).one()
    assert user.password_hash.startswith("$argon2id$")
    assert PASSWORD not in user.password_hash


def test_rejected_form_never_repeats_the_password(visitor: Visitor) -> None:
    page = visitor.sign_up(phone="1")
    assert SIGNUP_FIELDS["email"] in page.text
    assert PASSWORD not in page.text


def test_text_from_users_is_escaped(visitor: Visitor) -> None:
    page = visitor.sign_up(full_name="<script>alert(1)</script>", phone="1")
    assert "<script>alert(1)" not in page.text


def test_failed_email_does_not_lose_the_account(
    visitor: Visitor, session: Session, emails: FakeEmailSender
) -> None:
    emails.is_broken = True
    page = visitor.sign_up()
    assert "We could not send the email." in page.text
    assert _count_users(session) == 1


def test_failed_email_is_logged_without_the_code(
    visitor: Visitor, session: Session, emails: FakeEmailSender
) -> None:
    emails.is_broken = True
    visitor.sign_up()
    log = session.scalars(select(NotificationLog)).one()
    assert (log.status, log.error) == (NotificationStatus.FAILED, "provider is down")
