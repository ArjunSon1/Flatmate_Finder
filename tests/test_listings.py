from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.core.clock import today_in_india, utc_now
from app.core.labels import rupees
from app.listings.models import ListingStatus
from app.models import Listing, User
from tests.helpers import FakeFileStore, Visitor, add_listing, add_member, make_photo

MY_LISTINGS = "/my-listings"
RESIDENT = {
    "first_name": "Neha",
    "age": "25",
    "gender": "female",
    "occupation": "student",
    "consent": "yes",
}


@pytest.fixture
def lister(visitor: Visitor, session: Session) -> User:
    user = add_member(session)
    visitor.log_in()
    return user


@pytest.fixture
def draft(session: Session, lister: User) -> Listing:
    return add_listing(session, lister, photos=0, status=ListingStatus.DRAFT)


def _details(listing: Listing, **changes: Any) -> dict[str, Any]:
    names = (
        "title locality_id address rent deposit maintenance available_from room_type flat_type "
        "furnishing amenities house_rules gender_preference"
    )
    details = {**{name: getattr(listing, name) for name in names.split()}, **changes}
    return {**details, "available_from": str(details["available_from"])}


def _expire(session: Session, listing: Listing) -> None:
    listing.expires_at = utc_now()
    session.commit()


def test_member_without_an_id_can_list_a_room(
    visitor: Visitor, session: Session, lister: User
) -> None:
    example = _details(add_listing(session, lister), title="Quiet room")
    page = visitor.submit(f"{MY_LISTINGS}/new", **example)
    assert page.url.path.endswith("/photos")
    created = session.query(Listing).filter_by(title="Quiet room").one()
    assert created.status is ListingStatus.DRAFT


def test_listing_needs_a_complete_profile(visitor: Visitor, session: Session) -> None:
    user = add_member(session)
    session.execute(User.metadata.tables["profiles"].delete())
    session.commit()
    visitor.log_in(user.email)
    assert visitor.open(f"{MY_LISTINGS}/new").url.path == "/profile"


def test_listing_needs_a_verified_email(visitor: Visitor) -> None:
    visitor.sign_up()
    assert visitor.open(f"{MY_LISTINGS}/new").url.path == "/verify-email"


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"rent": "0"}, "Enter 1 or more."),
        ({"locality_id": str(2**31)}, "Enter 2147483647 or less."),
        ({"rent": ""}, "Enter a whole number."),
        ({"room_type": "castle"}, "Choose an option."),
        ({"locality_id": "999999"}, "Choose a locality."),
        ({"available_from": today_in_india() - timedelta(days=1)}, "Choose today or a later"),
    ],
)
def test_invalid_detail_is_explained(
    visitor: Visitor, draft: Listing, changes: dict[str, Any], message: str
) -> None:
    page = visitor.submit(f"{MY_LISTINGS}/new", **_details(draft, **changes))
    assert page.status_code == 422
    assert message in page.text


def test_old_listing_can_be_edited_without_changing_its_date(
    visitor: Visitor, session: Session, draft: Listing
) -> None:
    draft.available_from = today_in_india() - timedelta(days=9)
    session.commit()
    visitor.submit(f"{MY_LISTINGS}/{draft.id}/edit", **_details(draft, rent="7000"))
    assert draft.rent == 7000


@pytest.mark.parametrize(
    ("photo_count", "status"), [(4, ListingStatus.DRAFT), (5, ListingStatus.ACTIVE)]
)
def test_publishing_needs_five_photos(
    visitor: Visitor, draft: Listing, photo_count: int, status: ListingStatus
) -> None:
    for _ in range(photo_count):
        visitor.submit(f"{MY_LISTINGS}/{draft.id}/photos", make_photo())
    page = visitor.submit(f"{MY_LISTINGS}/{draft.id}/publish")
    assert draft.status is status
    assert ("Add 5 to 10 photos. You have 4." in page.text) == (photo_count == 4)


def test_eleventh_photo_is_refused(visitor: Visitor, session: Session, lister: User) -> None:
    listing = add_listing(session, lister, photos=9)
    visitor.submit(f"{MY_LISTINGS}/{listing.id}/photos", make_photo())
    page = visitor.submit(f"{MY_LISTINGS}/{listing.id}/photos", make_photo())
    assert "at most 10 photos" in page.text
    assert len(listing.photos) == 10


def test_published_listing_keeps_at_least_five_photos(
    visitor: Visitor, session: Session, lister: User
) -> None:
    listing = add_listing(session, lister, photos=6)
    photos_url = f"{MY_LISTINGS}/{listing.id}/photos"
    visitor.submit(f"{photos_url}/{listing.photos[0].id}/delete")
    page = visitor.submit(f"{photos_url}/{listing.photos[0].id}/delete")
    assert "needs 5 photos" in page.text
    assert len(listing.photos) == 5


def test_removed_photo_is_deleted_from_the_store(
    visitor: Visitor, draft: Listing, photos: FakeFileStore
) -> None:
    visitor.submit(f"{MY_LISTINGS}/{draft.id}/photos", make_photo())
    visitor.submit(f"{MY_LISTINGS}/{draft.id}/photos/{draft.photos[0].id}/delete")
    assert photos.files == {}


def test_published_listing_runs_for_thirty_days(
    visitor: Visitor, session: Session, lister: User
) -> None:
    listing = add_listing(session, lister, status=ListingStatus.DRAFT, expires_at=None)
    page = visitor.submit(f"{MY_LISTINGS}/{listing.id}/publish")
    assert listing.days_left == 30
    assert "30 days left" in page.text


def test_fourth_active_listing_is_refused(visitor: Visitor, session: Session, lister: User) -> None:
    for _ in range(2):
        add_listing(session, lister)
    third, fourth = (add_listing(session, lister, status=ListingStatus.DRAFT) for _ in range(2))
    visitor.submit(f"{MY_LISTINGS}/{third.id}/publish")
    page = visitor.submit(f"{MY_LISTINGS}/{fourth.id}/publish")
    assert third.is_live
    assert fourth.status is ListingStatus.DRAFT
    assert "You already have 3 active listings." in page.text


@pytest.mark.parametrize("freed_by", ["expiry", "fill", "delete"])
def test_ended_listings_do_not_count_towards_the_limit(
    visitor: Visitor, session: Session, lister: User, freed_by: str
) -> None:
    first = [add_listing(session, lister) for _ in range(3)][0]
    waiting = add_listing(session, lister, status=ListingStatus.DRAFT)
    if freed_by == "expiry":
        _expire(session, first)
    else:
        visitor.submit(f"{MY_LISTINGS}/{first.id}/{freed_by}")
    visitor.submit(f"{MY_LISTINGS}/{waiting.id}/publish")
    assert waiting.is_live


def test_renewing_an_expired_listing_checks_the_limit(
    visitor: Visitor, session: Session, lister: User
) -> None:
    expired = add_listing(session, lister)
    _expire(session, expired)
    others = [add_listing(session, lister) for _ in range(3)]
    renew_url = f"{MY_LISTINGS}/{expired.id}/renew"
    assert "You already have 3 active listings." in visitor.submit(renew_url).text
    visitor.submit(f"{MY_LISTINGS}/{others[0].id}/fill")
    visitor.submit(renew_url)
    assert expired.days_left == 30


def test_active_listing_can_be_renewed_at_the_limit(
    visitor: Visitor, session: Session, lister: User
) -> None:
    listing = [
        add_listing(session, lister, expires_at=utc_now() + timedelta(days=2)) for _ in "abc"
    ][0]
    visitor.submit(f"{MY_LISTINGS}/{listing.id}/renew")
    assert listing.days_left == 30


@pytest.mark.parametrize(
    ("status", "action"),
    [
        (ListingStatus.DRAFT, "renew"),
        (ListingStatus.DRAFT, "fill"),
        (ListingStatus.FILLED, "renew"),
        (ListingStatus.DRAFT, "list-again"),
    ],
)
def test_impossible_status_change_is_refused(
    visitor: Visitor, session: Session, lister: User, status: ListingStatus, action: str
) -> None:
    listing = add_listing(session, lister, status=status)
    assert visitor.submit(f"{MY_LISTINGS}/{listing.id}/{action}").status_code == 422
    assert listing.status is status


def test_filled_listing_cannot_be_published_again(
    visitor: Visitor, session: Session, lister: User
) -> None:
    listing = add_listing(session, lister, status=ListingStatus.FILLED)
    visitor.submit(f"{MY_LISTINGS}/{listing.id}/publish")
    assert listing.status is ListingStatus.FILLED


def test_filled_listing_can_be_listed_again(
    visitor: Visitor, session: Session, lister: User
) -> None:
    listing = add_listing(session, lister, status=ListingStatus.FILLED)
    _expire(session, listing)
    visitor.submit(f"{MY_LISTINGS}/{listing.id}/list-again")
    assert listing.is_live
    assert listing.days_left == 30


def test_listing_again_checks_the_limit(visitor: Visitor, session: Session, lister: User) -> None:
    filled = add_listing(session, lister, status=ListingStatus.FILLED)
    for _ in range(3):
        add_listing(session, lister)
    page = visitor.submit(f"{MY_LISTINGS}/{filled.id}/list-again")
    assert "You already have 3 active listings." in page.text
    assert filled.status is ListingStatus.FILLED


def test_marking_as_filled_asks_first(visitor: Visitor, session: Session, lister: User) -> None:
    add_listing(session, lister)
    page = visitor.open(MY_LISTINGS)
    assert "closes its pending requests" in page.text
    assert "Yes, it is filled" in page.text


def test_deleted_listing_disappears_with_its_photos(
    visitor: Visitor, draft: Listing, photos: FakeFileStore
) -> None:
    visitor.submit(f"{MY_LISTINGS}/{draft.id}/photos", make_photo())
    visitor.submit(f"{MY_LISTINGS}/{draft.id}/residents", make_photo(), **RESIDENT)
    page = visitor.submit(f"{MY_LISTINGS}/{draft.id}/delete")
    assert "You have no listings yet." in page.text
    assert photos.files == {}
    assert visitor.open(f"{MY_LISTINGS}/{draft.id}/edit").status_code == 404


def test_resident_is_added_and_removed(visitor: Visitor, draft: Listing) -> None:
    residents_url = f"{MY_LISTINGS}/{draft.id}/residents"
    assert "Neha, 25" in visitor.submit(residents_url, make_photo(), **RESIDENT).text
    resident = draft.residents[0]
    assert "Neha, 25" not in visitor.submit(f"{residents_url}/{resident.id}/delete").text


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"consent": ""}, "Ask this person first"),
        ({"age": "17"}, "Enter 18 or more."),
        ({"gender": ""}, "Choose an option."),
    ],
)
def test_invalid_resident_is_explained(
    visitor: Visitor, draft: Listing, changes: dict[str, str], message: str
) -> None:
    page = visitor.submit(
        f"{MY_LISTINGS}/{draft.id}/residents", make_photo(), **{**RESIDENT, **changes}
    )
    assert message in page.text
    assert draft.residents == []


@pytest.mark.parametrize("page", ["edit", "photos", "residents"])
def test_other_members_cannot_open_the_edit_pages(
    visitor: Visitor, session: Session, lister: User, page: str
) -> None:
    listing = add_listing(session, add_member(session, "ravi@example.com"))
    response = visitor.open(f"{MY_LISTINGS}/{listing.id}/{page}")
    assert response.status_code == 404
    assert listing.address not in response.text


@pytest.mark.parametrize(
    "action", ["edit", "photos", "residents", "publish", "renew", "fill", "list-again", "delete"]
)
def test_other_members_cannot_change_a_listing(
    visitor: Visitor, session: Session, lister: User, action: str
) -> None:
    listing = add_listing(session, add_member(session, "ravi@example.com"))
    page = visitor.submit(
        f"{MY_LISTINGS}/{listing.id}/{action}", make_photo(), **_details(listing, title="Hacked")
    )
    assert page.status_code == 404
    assert (listing.title, listing.is_live, len(listing.photos)) == ("Sunny room", True, 5)


@pytest.mark.parametrize(
    ("amount", "text"), [(0, "₹0"), (999, "₹999"), (9000, "₹9,000"), (150000, "₹1,50,000")]
)
def test_rupees_use_indian_grouping(amount: int, text: str) -> None:
    assert rupees(amount) == text
