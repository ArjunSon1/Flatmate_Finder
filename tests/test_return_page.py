import pytest
from sqlalchemy.orm import Session

from app.profiles.models import GenderPreference
from tests.helpers import FakeEmailSender, Visitor, add_listing, add_member


def test_login_returns_to_the_chosen_room(visitor: Visitor, session: Session) -> None:
    add_member(session)
    visitor.open("/login?next=/rooms/7")
    assert visitor.log_in().url.path == "/rooms/7"


def test_signup_returns_to_the_chosen_room_after_the_email_code(
    visitor: Visitor, emails: FakeEmailSender
) -> None:
    visitor.open("/signup?next=/rooms/7")
    visitor.sign_up()
    page = visitor.submit("/verify-email", code=emails.latest_code())
    assert page.url.path == "/rooms/7"


def test_wrong_email_code_keeps_the_chosen_room(visitor: Visitor, emails: FakeEmailSender) -> None:
    visitor.open("/signup?next=/rooms/7")
    visitor.sign_up()
    visitor.submit("/verify-email", code="not-a-code")
    page = visitor.submit("/verify-email", code=emails.latest_code())
    assert page.url.path == "/rooms/7"


def test_chosen_room_is_used_only_once(visitor: Visitor, session: Session) -> None:
    add_member(session)
    visitor.open("/login?next=/rooms/7")
    visitor.log_in()
    visitor.log_out()
    assert visitor.log_in().url.path == "/"


@pytest.mark.parametrize(
    "page", ["https://evil.example", "//evil.example", "/rooms/7/../../x", "/requests"]
)
def test_only_a_room_page_can_be_returned_to(visitor: Visitor, session: Session, page: str) -> None:
    add_member(session)
    visitor.open(f"/login?next={page}")
    assert visitor.log_in().url.path == "/"


def test_room_ruled_out_by_the_profile_is_explained_after_login(
    visitor: Visitor, session: Session
) -> None:
    add_member(session)
    lister = add_member(session, "lister@example.com")
    room = add_listing(session, lister, gender_preference=GenderPreference.MALE)
    visitor.open(f"/login?next=/rooms/{room.id}")
    page = visitor.log_in()
    assert page.status_code == 404
    assert "do not match your profile" in page.text
