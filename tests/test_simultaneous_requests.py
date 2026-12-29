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
from app.requests.models import InterestRequest, RequestStatus
from app.requests.service import InterestRequests, RequestRuleBroken
from tests.helpers import SIGNUP_FIELDS, FakeEmailSender, FakeFileStore, add_listing, add_member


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
            create_account(session, form, "203.0.113.7")
        except EmailAlreadyRegistered:
            return False
        return True


def test_simultaneous_signups_create_one_account() -> None:
    with ThreadPoolExecutor(5) as pool:
        created = list(pool.map(_sign_up_with_same_email, range(5)))
    assert created.count(True) == 1
    with Session(get_engine()) as session:
        assert session.scalar(select(func.count()).select_from(User)) == 1


def _load_member(session: Session, user_id: int) -> Member:
    return Member(
        session.get_one(User, user_id),
        session.get_one(Profile, user_id),
        session.get_one(LifestylePreferences, user_id),
    )


def _publish(user_id: int, listing_id: int) -> bool:
    with Session(get_engine()) as session:
        member = _load_member(session, user_id)
        try:
            OwnListings(session, member, FakeFileStore(), FakeEmailSender()).publish(listing_id)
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


def _send_request(user_id: int, listing_id: int) -> bool:
    with Session(get_engine()) as session:
        requests = InterestRequests(session, _load_member(session, user_id), FakeEmailSender())
        try:
            requests.send(listing_id, "")
        except RequestRuleBroken:
            return False
        return True


def _add_rooms_and_seeker(count: int) -> tuple[int, list[int]]:
    with Session(get_engine()) as session:
        lister = add_member(session, "lister@example.com")
        rooms = [add_listing(session, lister).id for _ in range(count)]
        return add_member(session, "seeker@example.com").id, rooms


def test_simultaneous_requests_cannot_beat_the_daily_limit() -> None:
    seeker_id, rooms = _add_rooms_and_seeker(14)
    with ThreadPoolExecutor(5) as pool:
        sent = list(pool.map(lambda room: _send_request(seeker_id, room), rooms))
    assert sent.count(True) == 10


def test_double_click_sends_one_request() -> None:
    seeker_id, (room,) = _add_rooms_and_seeker(1)
    with ThreadPoolExecutor(5) as pool:
        sent = list(pool.map(lambda _: _send_request(seeker_id, room), range(5)))
    assert sent.count(True) == 1


def _accept(request_id: int, lister_id: int) -> bool:
    with Session(get_engine()) as session:
        requests = InterestRequests(session, _load_member(session, lister_id), FakeEmailSender())
        try:
            requests.accept(request_id)
        except RequestRuleBroken:
            return False
        return True


def _withdraw(request_id: int, seeker_id: int) -> bool:
    with Session(get_engine()) as session:
        requests = InterestRequests(session, _load_member(session, seeker_id), FakeEmailSender())
        try:
            requests.withdraw(request_id)
        except RequestRuleBroken:
            return False
        return True


def test_accept_and_withdraw_at_once_have_one_winner() -> None:
    seeker_id, (room,) = _add_rooms_and_seeker(1)
    _send_request(seeker_id, room)
    with Session(get_engine()) as session:
        request = session.scalars(select(InterestRequest)).one()
        request_id, lister_id = request.id, request.listing.lister_id
    with ThreadPoolExecutor(2) as pool:
        accepted = pool.submit(_accept, request_id, lister_id)
        withdrawn = pool.submit(_withdraw, request_id, seeker_id)
    assert accepted.result() != withdrawn.result()
    with Session(get_engine()) as session:
        status = session.get_one(InterestRequest, request_id).status
    assert status is (RequestStatus.ACCEPTED if accepted.result() else RequestStatus.WITHDRAWN)
