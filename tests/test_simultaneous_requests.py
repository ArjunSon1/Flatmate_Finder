"""Uses real, separate database connections, because the bugs only appear between them."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.auth.accounts import EmailAlreadyRegistered, create_account
from app.auth.forms import SignupForm
from app.core.database import get_engine
from app.core.rate_limits import RateLimit, RateLimitExceeded, count_attempt
from app.listings.models import ListingStatus
from app.listings.service import ListingRuleBroken, OwnListings
from app.models import (
    City,
    LifestylePreferences,
    Listing,
    Locality,
    Profile,
    RateLimitCounter,
    User,
)
from app.profiles.dependencies import Member
from tests.helpers import SIGNUP_FIELDS, FakeFileStore, add_listing, add_member


@pytest.fixture(autouse=True)
def clean_tables() -> Iterator[None]:
    yield
    with Session(get_engine()) as session:
        # Deleting users also deletes everything that belongs to them.
        session.execute(delete(User))
        session.execute(delete(Locality))
        session.execute(delete(City))
        session.execute(delete(RateLimitCounter))
        session.commit()


def _count_one_attempt(_: int) -> bool:
    limit = RateLimit("test", max_attempts=3, window=timedelta(minutes=1))
    with Session(get_engine()) as session:
        try:
            count_attempt(session, limit, "same-subject")
        except RateLimitExceeded:
            return False
        return True


def test_simultaneous_attempts_cannot_beat_a_limit() -> None:
    with ThreadPoolExecutor(5) as pool:
        allowed = list(pool.map(_count_one_attempt, range(10)))
    assert allowed.count(True) == 3


def _sign_up_with_same_email(number: int) -> bool:
    form = SignupForm(**{**SIGNUP_FIELDS, "phone": f"987654321{number}"})
    with Session(get_engine()) as session:
        try:
            create_account(session, form)
        except EmailAlreadyRegistered:
            return False
        return True


def test_simultaneous_signups_create_one_account() -> None:
    with ThreadPoolExecutor(5) as pool:
        created = list(pool.map(_sign_up_with_same_email, range(5)))
    assert created.count(True) == 1
    with Session(get_engine()) as session:
        assert session.scalar(select(func.count()).select_from(User)) == 1


def _publish(user_id: int, listing_id: int) -> bool:
    with Session(get_engine()) as session:
        records = (User, Profile, LifestylePreferences)
        member = Member(*(session.get_one(record, user_id) for record in records))
        try:
            OwnListings(session, member, FakeFileStore()).publish(listing_id)
        except ListingRuleBroken:
            return False
        return True


def test_simultaneous_publishing_cannot_beat_the_limit() -> None:
    with Session(get_engine()) as session:
        user_id = add_member(session).id
        lister = session.get_one(User, user_id)
        drafts = [add_listing(session, lister, status=ListingStatus.DRAFT).id for _ in range(5)]
    with ThreadPoolExecutor(5) as pool:
        published = list(pool.map(lambda draft: _publish(user_id, draft), drafts))
    assert published.count(True) == 3
    with Session(get_engine()) as session:
        active = select(func.count()).where(Listing.status == ListingStatus.ACTIVE)
        assert session.scalar(active) == 3
