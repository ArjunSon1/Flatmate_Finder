from datetime import timedelta

import pytest
from sqlalchemy.orm import Session

from app.auth.models import VerificationStatus
from app.core.clock import today_in_india
from app.locations.repository import find_city_by_name
from app.models import LifestylePreferences, Profile, User
from scripts.seed_locations import seed_locations
from tests.helpers import (
    LIFESTYLE_FIELDS,
    PROFILE_FIELDS,
    FakeEmailSender,
    FakeFileStore,
    Visitor,
    add_member,
    make_photo,
)

SAVED = "Your changes have been saved."


@pytest.fixture
def newcomer(visitor: Visitor, emails: FakeEmailSender) -> Visitor:
    visitor.sign_up()
    visitor.submit("/verify-email", code=emails.latest_code())
    return visitor


@pytest.fixture
def member(visitor: Visitor, session: Session) -> User:
    user = add_member(session)
    visitor.log_in()
    return user


def _birthday(years_ago: int) -> str:
    today = today_in_india()
    return f"{today.year - years_ago}-{today.month:02}-{min(today.day, 28):02}"


def test_onboarding_goes_from_profile_to_lifestyle_to_home(
    newcomer: Visitor, session: Session
) -> None:
    page = newcomer.submit("/profile", make_photo(), **PROFILE_FIELDS)
    assert page.url.path == "/lifestyle"
    assert "Profile saved. One more step." in page.text
    assert session.query(Profile).one().languages == ["hindi", "english"]


def test_first_lifestyle_answers_finish_the_setup(newcomer: Visitor, session: Session) -> None:
    newcomer.submit("/profile", make_photo(), **PROFILE_FIELDS)
    page = newcomer.submit("/lifestyle", **_lifestyle_fields(session))
    assert page.url.path == "/home"
    assert SAVED in page.text


def test_editing_the_profile_is_confirmed(visitor: Visitor, member: User) -> None:
    page = visitor.submit("/profile", make_photo(), **PROFILE_FIELDS)
    assert page.url.path == "/profile"
    assert SAVED in page.text


def test_profile_needs_a_photo(newcomer: Visitor) -> None:
    page = newcomer.submit("/profile", **PROFILE_FIELDS)
    assert "Add a clear photo of your face." in page.text


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"date_of_birth": _birthday(17)}, "at least 18"),
        ({"date_of_birth": "soon"}, "Enter a date."),
        ({"gender": ""}, "Choose an option."),
        ({"languages": []}, "Choose at least one."),
        ({"bio": "x" * 501}, "Use at most 500 characters."),
        ({"workplace": "  "}, "Fill in this field."),
    ],
)
def test_invalid_profile_answer_is_explained(
    newcomer: Visitor, session: Session, changes: dict[str, object], message: str
) -> None:
    page = newcomer.submit("/profile", make_photo(), **{**PROFILE_FIELDS, **changes})
    assert page.status_code == 422
    assert message in page.text
    assert session.query(Profile).count() == 0


def test_someone_who_turned_18_today_can_join(newcomer: Visitor) -> None:
    fields = {**PROFILE_FIELDS, "date_of_birth": _birthday(18)}
    assert newcomer.submit("/profile", make_photo(), **fields).url.path == "/lifestyle"


def test_someone_who_turns_18_tomorrow_cannot_join(newcomer: Visitor) -> None:
    tomorrow = today_in_india() + timedelta(days=1)
    birthday = f"{tomorrow.year - 18}-{tomorrow.month:02}-{tomorrow.day:02}"
    page = newcomer.submit(
        "/profile", make_photo(), **{**PROFILE_FIELDS, "date_of_birth": birthday}
    )
    assert "at least 18" in page.text


def test_broken_photo_store_keeps_the_answers(newcomer: Visitor, photos: FakeFileStore) -> None:
    photos.is_broken = True
    page = newcomer.submit("/profile", make_photo(), **PROFILE_FIELDS)
    assert "We could not save the photo." in page.text
    assert "Example Labs" in page.text


def test_new_photo_replaces_the_old_file(
    visitor: Visitor, member: User, session: Session, photos: FakeFileStore
) -> None:
    photos.files["face"] = b"old"
    visitor.submit("/profile", make_photo(), **PROFILE_FIELDS)
    profile = session.get_one(Profile, member.id)
    assert list(photos.files) == [profile.photo_key] != ["face"]


@pytest.mark.parametrize("status", [VerificationStatus.PENDING, VerificationStatus.VERIFIED])
def test_identity_is_locked_during_and_after_id_review(
    visitor: Visitor, member: User, session: Session, status: VerificationStatus
) -> None:
    member.verification_status = status
    session.commit()
    changes = {"full_name": "Someone Else", "gender": "male", "date_of_birth": "1990-01-01"}
    visitor.submit("/profile", make_photo(), **{**PROFILE_FIELDS, **changes, "hometown": "Ajmer"})

    profile = session.get_one(Profile, member.id)
    assert member.full_name == "Asha Verma"
    assert (profile.gender, str(profile.date_of_birth)) == ("female", "1998-05-20")
    assert profile.photo_key == "face"
    assert profile.hometown == "Ajmer"


def _lifestyle_fields(session: Session, city: str = "Jaipur") -> dict[str, object]:
    seed_locations(session)
    found = find_city_by_name(session, city)
    assert found is not None
    return {**LIFESTYLE_FIELDS, "city_id": found.id, "locality_ids": [found.localities[0].id]}


def test_lifestyle_answers_are_saved(visitor: Visitor, member: User, session: Session) -> None:
    fields = _lifestyle_fields(session, "Delhi")
    page = visitor.submit("/lifestyle", **fields)
    assert page.url.path == "/lifestyle"
    assert SAVED in page.text
    saved = session.get_one(LifestylePreferences, member.id)
    assert (saved.city.name, saved.localities[0].name) == ("Delhi", "Dwarka")
    assert saved.drinking == "occasionally"


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"cleanliness": "6"}, "Enter 5 or less."),
        ({"cleanliness": "0"}, "Enter 1 or more."),
        ({"budget_min": "many"}, "Enter a whole number."),
        ({"budget_min": "15001"}, "The maximum must not be below the minimum."),
        ({"city_id": "999999"}, "Choose a city."),
    ],
)
def test_invalid_lifestyle_answer_is_explained(
    visitor: Visitor, member: User, session: Session, changes: dict[str, str], message: str
) -> None:
    page = visitor.submit("/lifestyle", **{**_lifestyle_fields(session), **changes})
    assert page.status_code == 422
    assert message in page.text


def test_localities_must_be_in_the_chosen_city(
    visitor: Visitor, member: User, session: Session
) -> None:
    fields = _lifestyle_fields(session)
    fields["locality_ids"] = _lifestyle_fields(session, "Delhi")["locality_ids"]
    assert "Choose only localities in Jaipur." in visitor.submit("/lifestyle", **fields).text


def test_forms_show_the_saved_answers(visitor: Visitor, member: User) -> None:
    assert 'value="1998-05-20"' in visitor.open("/profile").text
    assert '<option value="night_owl" selected>' in visitor.open("/lifestyle").text


def test_profile_shows_the_login_email_but_cannot_change_it(visitor: Visitor, member: User) -> None:
    page = visitor.open("/profile").text
    assert "asha@example.com" in page
    assert 'name="email"' not in page
