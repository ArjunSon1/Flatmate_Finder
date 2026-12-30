from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth.models import VerificationStatus
from app.core.clock import utc_now
from app.listings.models import ListingResident, ListingStatus, RoomType
from app.locations.repository import find_city_by_name
from app.matching.repository import load_weights
from app.models import City, FactorWeight, LifestylePreferences, Listing, Profile, User
from app.profiles.models import FoodHabit, Gender, GenderPreference, Occupation
from tests.helpers import Visitor, add_listing, add_member


@pytest.fixture
def seeker(visitor: Visitor, session: Session) -> User:
    user = add_member(session, "seeker@example.com", full_name="Sana Seeker")
    visitor.log_in(user.email)
    return user


@pytest.fixture
def lister(session: Session) -> User:
    return add_member(session, "lister@example.com", full_name="Leela Lister")


def _change_seeker(session: Session, **changes: Any) -> None:
    """The seeker fixture already saved the answers, so change them in place."""
    seeker = session.query(User).filter_by(email="seeker@example.com").one()
    for name, value in changes.items():
        record_type = Profile if hasattr(Profile, name) else LifestylePreferences
        setattr(session.get_one(record_type, seeker.id), name, value)
    session.commit()


def _titles(visitor: Visitor, **filters: Any) -> list[str]:
    page = visitor.client.get("/", params=filters or None)
    assert page.status_code == 200
    return [part.split("</h2>")[0] for part in page.text.split("<h2>")[1:]]


def _filters(session: Session, city: str = "Jaipur", **changes: Any) -> dict[str, Any]:
    found = find_city_by_name(session, city)
    assert found is not None
    return {"city_id": found.id, "budget_min": 0, "budget_max": 100000, **changes}


def _add_resident(session: Session, listing: Listing, gender: Gender) -> None:
    listing.residents.append(
        ListingResident(
            first_name="Dev", age=25, gender=gender, occupation=Occupation.OTHER, photo_key="dev"
        )
    )
    session.commit()


def test_member_sees_every_room_whatever_their_budget_and_city(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    add_listing(session, lister, rent=90000)
    _change_seeker(session, city_id=_filters(session, "Delhi")["city_id"])
    assert _titles(visitor) == ["Sunny room"]


def test_rooms_in_another_city_are_hidden(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    add_listing(session, lister)
    assert _titles(visitor, **_filters(session, "Delhi")) == []
    assert _titles(visitor, **_filters(session, "Jaipur")) == ["Sunny room"]


@pytest.mark.parametrize(
    "changes",
    [
        {"status": ListingStatus.DRAFT},
        {"status": ListingStatus.FILLED},
        {"status": ListingStatus.DELETED},
        {"expires_at": utc_now()},
    ],
)
def test_rooms_that_are_not_live_are_hidden_everywhere(
    visitor: Visitor, session: Session, seeker: User, lister: User, changes: dict[str, Any]
) -> None:
    listing = add_listing(session, lister, **changes)
    assert _titles(visitor) == []
    assert visitor.open(f"/rooms/{listing.id}").status_code == 404


def test_rooms_of_a_deactivated_lister_are_hidden(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    listing = add_listing(session, lister)
    lister.is_active = False
    session.commit()
    assert _titles(visitor) == []
    assert visitor.open(f"/rooms/{listing.id}").status_code == 404


def test_member_sees_their_own_room_first_and_marked(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    add_listing(session, lister, title="Theirs")
    own = add_listing(session, seeker, title="Mine", listed_at=utc_now() - timedelta(days=1))
    assert _titles(visitor) == ["Mine", "Theirs"]
    page = visitor.open("/").text
    assert "Your listing" in page
    assert f"/my-listings/{own.id}/edit" in page
    assert f"/rooms/{own.id}#contact" not in page


def test_own_room_page_offers_editing_instead_of_contact(
    visitor: Visitor, session: Session, seeker: User
) -> None:
    own = add_listing(session, seeker)
    page = visitor.open(f"/rooms/{own.id}")
    assert page.status_code == 200
    assert f"/my-listings/{own.id}/edit" in page.text
    assert "Send interest" not in page.text
    assert "% match" not in page.text


def test_dashboard_button_is_there_with_and_without_a_login(
    visitor: Visitor, session: Session
) -> None:
    button = '<a class="button outline" href="/">Dashboard</a>'
    assert button in visitor.open("/").text
    add_member(session, "seeker@example.com")
    visitor.log_in("seeker@example.com")
    assert button in visitor.open("/home").text


@pytest.mark.parametrize(
    ("flat_wants", "seeker_gender", "is_shown"),
    [
        (GenderPreference.ANY, Gender.MALE, True),
        (GenderPreference.FEMALE, Gender.FEMALE, True),
        (GenderPreference.FEMALE, Gender.MALE, False),
        (GenderPreference.FEMALE, Gender.OTHER, False),
        (GenderPreference.ANY, Gender.OTHER, True),
    ],
)
def test_flat_must_accept_the_seekers_gender(
    visitor: Visitor,
    session: Session,
    seeker: User,
    lister: User,
    flat_wants: GenderPreference,
    seeker_gender: Gender,
    is_shown: bool,
) -> None:
    _change_seeker(session, gender=seeker_gender)
    listing = add_listing(session, lister, gender_preference=flat_wants)
    assert (_titles(visitor) == ["Sunny room"]) == is_shown
    assert (visitor.open(f"/rooms/{listing.id}").status_code == 200) == is_shown


@pytest.mark.parametrize(
    ("resident", "is_shown"), [(None, True), (Gender.FEMALE, True), (Gender.MALE, False)]
)
def test_every_resident_must_fit_the_seekers_preference(
    visitor: Visitor,
    session: Session,
    seeker: User,
    lister: User,
    resident: Gender | None,
    is_shown: bool,
) -> None:
    _change_seeker(session, preferred_gender=GenderPreference.FEMALE)
    listing = add_listing(session, lister)
    _add_resident(session, listing, Gender.FEMALE)
    if resident:
        _add_resident(session, listing, resident)
    assert (_titles(visitor) == ["Sunny room"]) == is_shown


def test_lister_must_fit_the_seekers_preference(
    visitor: Visitor, session: Session, seeker: User
) -> None:
    _change_seeker(session, preferred_gender=GenderPreference.FEMALE)
    add_listing(session, add_member(session, "ravi@example.com", gender=Gender.MALE))
    assert _titles(visitor) == []


@pytest.fixture
def three_rooms(session: Session, seeker: User, lister: User) -> None:
    """Good match: old, 9000. Poor match: newest, 8000. Middle match: 7000."""
    now = utc_now()
    poor = add_member(session, "poor@example.com", food=FoodHabit.NON_VEG)
    middle = add_member(session, "middle@example.com", food=FoodHabit.EGGETARIAN)
    add_listing(session, lister, title="Good", rent=9000, listed_at=now - timedelta(days=3))
    add_listing(session, poor, title="Poor", rent=8000, listed_at=now)
    add_listing(session, middle, title="Middle", rent=7000, listed_at=now - timedelta(days=1))


@pytest.mark.parametrize(
    ("sort", "titles"),
    [
        ("", ["Good", "Middle", "Poor"]),
        ("best_match", ["Good", "Middle", "Poor"]),
        ("newest", ["Poor", "Middle", "Good"]),
        ("lowest_rent", ["Middle", "Poor", "Good"]),
    ],
)
def test_results_are_sorted(
    visitor: Visitor, session: Session, three_rooms: None, sort: str, titles: list[str]
) -> None:
    assert _titles(visitor, **_filters(session, sort=sort)) == titles


def test_newest_comes_first_among_equal_matches(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    add_listing(session, lister, title="Old", listed_at=utc_now() - timedelta(days=1))
    add_listing(session, lister, title="New")
    assert _titles(visitor) == ["New", "Old"]


def test_optional_filters_narrow_the_results(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    listing = add_listing(session, lister, amenities=["wifi", "ac"], room_type=RoomType.PRIVATE)
    other_locality = next(
        place.id for place in listing.locality.city.localities if place.id != listing.locality_id
    )
    matching: list[dict[str, Any]] = [
        {"amenities": ["wifi", "ac"]},
        {"room_type": "private"},
        {"locality_ids": [listing.locality_id, other_locality]},
    ]
    excluding: list[dict[str, Any]] = [
        {"amenities": ["wifi", "cook"]},
        {"room_type": "shared"},
        {"flat_type": "1_bhk"},
        {"furnishing": "unfurnished"},
        {"locality_ids": [other_locality]},
        {"id_verified_only": "yes"},
    ]
    assert all(_titles(visitor, **_filters(session, **extra)) for extra in matching)
    assert not any(_titles(visitor, **_filters(session, **extra)) for extra in excluding)


def test_verified_filter_shows_verified_listers(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    add_listing(session, lister)
    lister.verification_status = VerificationStatus.VERIFIED
    session.commit()
    assert _titles(visitor, **_filters(session, id_verified_only="yes")) == ["Sunny room"]


def test_long_results_are_split_into_pages(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    for _ in range(21):
        add_listing(session, lister, photos=1)
    assert len(_titles(visitor)) == 20
    assert len(_titles(visitor, **_filters(session, page=2))) == 1


@pytest.mark.parametrize(
    "changes", [{"budget_max": "cheap"}, {"sort": "random"}, {"page": "0"}, {"budget_min": 200000}]
)
def test_invalid_filter_never_breaks_the_page(
    visitor: Visitor, session: Session, seeker: User, changes: dict[str, Any]
) -> None:
    page = visitor.client.get("/", params=_filters(session, **changes))
    assert page.status_code == 422
    assert "Find a room" in page.text


def test_weights_come_from_the_database(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    _change_seeker(session, food=FoodHabit.NON_VEG)
    listing = add_listing(session, lister)
    assert sum(load_weights(session).values()) == 100
    assert "80% match" in visitor.open(f"/rooms/{listing.id}").text
    session.query(FactorWeight).filter_by(factor="food").one().weight = 0
    session.commit()
    assert "100% match" in visitor.open(f"/rooms/{listing.id}").text


def test_room_page_hides_the_address_and_contact_details(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    listing = add_listing(session, lister)
    for path in ("/", f"/rooms/{listing.id}", f"/members/{lister.id}"):
        page = visitor.open(path)
        assert page.status_code == 200
        for secret in (listing.address, lister.phone, lister.email):
            assert secret not in page.text


def test_room_page_warns_about_paying_early(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    listing = add_listing(session, lister)
    page = visitor.open(f"/rooms/{listing.id}")
    assert page.text.count("Never pay before visiting the flat in person.") == 2


def test_member_page_needs_a_visible_room(
    visitor: Visitor, session: Session, seeker: User, lister: User
) -> None:
    assert visitor.open(f"/members/{lister.id}").status_code == 404
    assert visitor.open(f"/members/{seeker.id}").status_code == 200
    add_listing(session, lister)
    assert "Leela Lister, " in visitor.open(f"/members/{lister.id}").text


@pytest.mark.parametrize("path", ["/members/1", "/requests"])
def test_members_and_requests_need_a_login(visitor: Visitor, path: str) -> None:
    assert visitor.open(path).url.path == "/login"


def test_guest_sees_every_live_room_newest_first(
    visitor: Visitor, session: Session, lister: User
) -> None:
    other = add_member(session, "ravi@example.com", gender=Gender.MALE)
    add_listing(session, lister, title="Old", listed_at=utc_now() - timedelta(days=1))
    add_listing(session, other, title="New", rent=90000, gender_preference=GenderPreference.MALE)
    assert _titles(visitor) == ["New", "Old"]
    assert "% match" not in visitor.open("/").text


def test_guest_can_filter_by_budget_alone(visitor: Visitor, session: Session, lister: User) -> None:
    add_listing(session, lister, rent=9000)
    assert _titles(visitor, city_id="", budget_max=8999) == []
    assert _titles(visitor, city_id="", budget_max=9000) == ["Sunny room"]


def test_guest_is_offered_only_active_cities(client: TestClient, session: Session) -> None:
    session.add_all([City(name="Jaipur"), City(name="Hiddenville", is_active=False)])
    session.commit()
    page = client.get("/").text
    assert "Jaipur" in page
    assert "Hiddenville" not in page


def test_old_search_address_keeps_its_filters(client: TestClient) -> None:
    page = client.get("/search?sort=newest")
    assert (page.url.path, page.url.query) == ("/", b"sort=newest")


def test_guest_sees_a_room_but_not_the_people_in_it(
    visitor: Visitor, session: Session, lister: User
) -> None:
    listing = add_listing(session, lister)
    _add_resident(session, listing, Gender.MALE)
    page = visitor.open(f"/rooms/{listing.id}")
    assert page.status_code == 200
    assert "No loud music" in page.text
    assert f"/login?next=/rooms/{listing.id}" in page.text
    for private in ("Leela Lister", "Dev,", "/members/", listing.address, lister.phone):
        assert private not in page.text


def test_card_holds_every_photo_of_the_room(
    visitor: Visitor, session: Session, lister: User
) -> None:
    add_listing(session, lister, photos=5)
    page = visitor.open("/").text
    assert all(f"photo-{number}" in page for number in range(5))
