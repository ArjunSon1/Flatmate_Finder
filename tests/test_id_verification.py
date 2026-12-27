import pytest
from sqlalchemy.orm import Session

from app.auth.models import VerificationStatus
from app.core.settings import IdStoreProvider, get_settings
from app.models import IdVerification, User
from tests.helpers import (
    FakeEmailSender,
    FakeFileStore,
    Visitor,
    add_admin,
    add_member,
    make_photo,
)

QUEUE = "/admin/verifications"


@pytest.fixture
def member(visitor: Visitor, session: Session) -> User:
    user = add_member(session)
    visitor.log_in()
    return user


@pytest.fixture
def pending(visitor: Visitor, member: User, session: Session) -> IdVerification:
    """An uploaded ID. The visitor is now the admin."""
    _upload(visitor)
    visitor.log_out()
    add_admin(session)
    visitor.log_in("admin@example.com")
    return session.query(IdVerification).one()


def _upload(visitor: Visitor, id_type: str = "pan") -> str:
    return visitor.submit("/verify-id", make_photo(), id_type=id_type).text


def test_uploaded_id_waits_for_a_decision(visitor: Visitor, member: User) -> None:
    assert "An admin is checking your ID." in _upload(visitor)
    assert member.verification_status is VerificationStatus.PENDING


def test_second_upload_while_pending_changes_nothing(
    visitor: Visitor, member: User, id_files: FakeFileStore
) -> None:
    _upload(visitor)
    _upload(visitor)
    assert len(id_files.files) == 1


def test_aadhaar_is_refused_by_default(visitor: Visitor, member: User) -> None:
    assert "We do not accept this ID type." in _upload(visitor, "aadhaar")
    assert member.verification_status is VerificationStatus.UNVERIFIED


def test_sixth_upload_in_a_day_is_blocked(visitor: Visitor, member: User) -> None:
    for _ in range(5):
        visitor.submit("/verify-id", b"not a photo", id_type="pan")
    assert "Too many uploads." in _upload(visitor)


def test_broken_id_store_asks_to_try_later(
    visitor: Visitor, member: User, id_files: FakeFileStore
) -> None:
    id_files.is_broken = True
    assert "Try again later." in _upload(visitor)
    assert member.verification_status is VerificationStatus.UNVERIFIED


def test_switched_off_upload_is_refused(
    visitor: Visitor, member: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "id_store", IdStoreProvider.DISABLED)
    assert "switched off" in visitor.open("/verify-id").text
    assert visitor.submit("/verify-id", make_photo(), id_type="pan").status_code == 404


def test_approval_gives_the_badge_and_an_email(
    visitor: Visitor, member: User, pending: IdVerification, emails: FakeEmailSender
) -> None:
    visitor.submit(f"{QUEUE}/{pending.id}/approve")
    assert member.is_id_verified
    assert (emails.sent[-1].to, emails.sent[-1].subject) == (member.email, "Your ID is approved")


def test_file_is_deleted_after_the_decision(
    visitor: Visitor, pending: IdVerification, id_files: FakeFileStore
) -> None:
    visitor.submit(f"{QUEUE}/{pending.id}/approve")
    assert id_files.files == {}
    assert pending.file_key is None


def test_rejection_explains_why_and_allows_a_new_upload(
    visitor: Visitor, member: User, pending: IdVerification, emails: FakeEmailSender
) -> None:
    visitor.submit(f"{QUEUE}/{pending.id}/reject", reason="The photo is blurred")
    assert "The photo is blurred" in emails.sent[-1].body
    visitor.log_out()
    visitor.log_in()
    assert "The photo is blurred" in visitor.open("/verify-id").text
    assert "An admin is checking your ID." in _upload(visitor)


def test_rejection_needs_a_reason(visitor: Visitor, member: User, pending: IdVerification) -> None:
    page = visitor.submit(f"{QUEUE}/{pending.id}/reject", reason=" ")
    assert "Enter a reason" in page.text
    assert member.verification_status is VerificationStatus.PENDING


def test_first_decision_stands(
    visitor: Visitor, member: User, pending: IdVerification, emails: FakeEmailSender
) -> None:
    visitor.submit(f"{QUEUE}/{pending.id}/approve")
    visitor.submit(f"{QUEUE}/{pending.id}/reject", reason="Too late")
    assert member.is_id_verified
    assert len(emails.sent) == 1


def test_failed_deletion_can_be_retried(
    visitor: Visitor, member: User, pending: IdVerification, id_files: FakeFileStore
) -> None:
    id_files.is_broken = True
    page = visitor.submit(f"{QUEUE}/{pending.id}/approve")
    assert member.is_id_verified
    assert "ID files that still have to be deleted" in page.text

    id_files.is_broken = False
    page = visitor.submit(f"{QUEUE}/{pending.id}/delete-file")
    assert id_files.files == {}
    assert "still have to be deleted" not in page.text


def test_admin_sees_the_file_only_until_the_decision(
    visitor: Visitor, pending: IdVerification
) -> None:
    file_url = f"{QUEUE}/{pending.id}/file"
    response = visitor.open(file_url)
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "no-store"
    visitor.submit(f"{QUEUE}/{pending.id}/approve")
    assert visitor.open(file_url).status_code == 404


def test_members_get_nothing_from_admin_pages(
    visitor: Visitor, member: User, session: Session
) -> None:
    _upload(visitor)
    verification_id = session.query(IdVerification).one().id
    assert visitor.open(QUEUE).status_code == 404
    assert visitor.open(f"{QUEUE}/{verification_id}/file").status_code == 404
    assert visitor.submit(f"{QUEUE}/{verification_id}/approve").status_code == 404
    assert member.verification_status is VerificationStatus.PENDING


def test_visitors_get_nothing_from_admin_pages(visitor: Visitor) -> None:
    assert visitor.open(QUEUE).status_code == 404


def test_admin_cannot_take_part_as_a_member(visitor: Visitor, session: Session) -> None:
    add_admin(session)
    visitor.log_in("admin@example.com")
    assert visitor.open("/verify-id").status_code == 403
