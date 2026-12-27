import pytest
from sqlalchemy.orm import Session

from app.models import User
from scripts.seed_admin import AdminSetupError, seed_admin
from tests.helpers import PASSWORD, add_member


def test_admin_is_created_once(session: Session) -> None:
    seed_admin(session, "Boss@example.com", PASSWORD)
    seed_admin(session, "boss@example.com", "another password")
    assert session.query(User).one().is_admin


@pytest.mark.parametrize(("email", "password"), [("boss@example.com", ""), ("", PASSWORD)])
def test_missing_setting_stops_the_script(session: Session, email: str, password: str) -> None:
    with pytest.raises(AdminSetupError):
        seed_admin(session, email, password)


def test_member_never_becomes_admin(session: Session) -> None:
    member = add_member(session)
    with pytest.raises(AdminSetupError):
        seed_admin(session, member.email, PASSWORD)
    assert not member.is_admin
