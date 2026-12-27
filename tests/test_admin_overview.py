import pytest
from sqlalchemy.orm import Session

from app.admin import repository
from app.listings.models import ListingStatus
from app.models import InterestRequest, Listing, User
from app.requests.models import RequestStatus
from tests.helpers import (
    FakeEmailSender,
    FakeFileStore,
    Visitor,
    add_admin,
    add_listing,
    add_member,
)


@pytest.fixture
def lister(session: Session) -> User:
    return add_member(session, "lister@example.com", full_name="Lila Lister")


@pytest.fixture
def listing(session: Session, lister: User) -> Listing:
    return add_listing(session, lister)


@pytest.fixture
def admin(visitor: Visitor, session: Session) -> Visitor:
    add_admin(session)
    visitor.log_in("admin@example.com")
    return visitor


def _add_request(session: Session, listing: Listing) -> InterestRequest:
    seeker = add_member(session, "seeker@example.com", full_name="Sam Seeker")
    request = InterestRequest(seeker_id=seeker.id, listing_id=listing.id, message="")
    session.add(request)
    session.commit()
    return request


@pytest.mark.parametrize("status", ListingStatus)
def test_admin_sees_listings_in_every_status(
    admin: Visitor, session: Session, lister: User, status: ListingStatus
) -> None:
    listing = add_listing(session, lister, status=status)
    assert "Sunny room" in admin.open("/admin/listings").text
    assert "Flat 12, Secret Street" in admin.open(f"/admin/listings/{listing.id}").text


def test_admin_sees_members_with_their_contact_details(admin: Visitor, lister: User) -> None:
    assert "Lila Lister" in admin.open("/admin/members").text
    page = admin.open(f"/admin/members/{lister.id}")
    assert lister.email in page.text
    assert lister.phone in page.text


def test_admin_sees_a_member_without_a_profile(admin: Visitor, session: Session) -> None:
    newcomer = User(full_name="New", email="new@example.com", phone="9111111111", password_hash="x")
    session.add(newcomer)
    session.commit()
    assert "Not filled in yet." in admin.open(f"/admin/members/{newcomer.id}").text


def test_admin_sees_all_requests(admin: Visitor, session: Session, listing: Listing) -> None:
    _add_request(session, listing)
    page = admin.open("/admin/requests")
    assert "Sam Seeker" in page.text
    assert "Lila Lister" in page.text


def test_removing_a_listing_closes_requests_and_deletes_photos(
    admin: Visitor,
    session: Session,
    listing: Listing,
    emails: FakeEmailSender,
    photos: FakeFileStore,
) -> None:
    request = _add_request(session, listing)
    for photo in listing.photos:
        photo.photo_key = photos.save(b"photo")
    session.commit()
    path = f"/admin/listings/{listing.id}/remove"
    admin.submit(path)
    admin.submit(path)  # A double click changes nothing.
    session.refresh(listing)
    session.refresh(request)
    assert listing.shown_status == "deleted"
    assert request.status is RequestStatus.CLOSED
    assert [email.to for email in emails.sent] == ["seeker@example.com"]
    assert not photos.files


def test_shut_off_member_is_logged_out_until_restored(
    admin: Visitor, other_visitor: Visitor, lister: User
) -> None:
    other_visitor.log_in(lister.email)
    admin.submit(f"/admin/members/{lister.id}/shut-off")
    assert other_visitor.open("/home").url.path == "/login"
    admin.submit(f"/admin/members/{lister.id}/restore")
    other_visitor.log_in(lister.email)
    assert other_visitor.open("/home").url.path == "/home"


def test_admin_account_cannot_be_shut_off(admin: Visitor, session: Session) -> None:
    account = session.query(User).one()
    assert admin.submit(f"/admin/members/{account.id}/shut-off").status_code == 404
    assert account.is_active


@pytest.mark.parametrize("page", ["listings", "members", "requests"])
def test_members_cannot_open_the_overview(visitor: Visitor, lister: User, page: str) -> None:
    visitor.log_in(lister.email)
    assert visitor.open(f"/admin/{page}").status_code == 404


def test_members_cannot_use_admin_actions(
    visitor: Visitor, session: Session, lister: User, listing: Listing
) -> None:
    visitor.log_in(lister.email)
    assert visitor.open(f"/admin/listings/{listing.id}").status_code == 404
    assert visitor.open(f"/admin/members/{lister.id}").status_code == 404
    assert visitor.submit(f"/admin/listings/{listing.id}/remove").status_code == 404
    assert visitor.submit(f"/admin/members/{lister.id}/shut-off").status_code == 404
    session.refresh(listing)
    assert listing.is_live


def test_long_lists_are_split_into_pages(
    admin: Visitor, session: Session, lister: User, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(repository, "PAGE_SIZE", 1)
    add_listing(session, lister, title="Older room")
    add_listing(session, lister, title="Newer room")
    first, second = admin.open("/admin/listings"), admin.open("/admin/listings?page=2")
    assert "Newer room" in first.text
    assert "Older room" not in first.text
    assert "Older room" in second.text
