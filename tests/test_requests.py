from datetime import datetime, time, timedelta

import pytest
from httpx import Response
from sqlalchemy.orm import Session

from app.core.clock import INDIA, today_in_india, utc_now
from app.listings.models import ListingStatus
from app.models import InterestRequest, Listing, User
from app.profiles.models import GenderPreference
from app.requests.models import RequestStatus
from tests.helpers import FakeEmailSender, Visitor, add_listing, add_member

FINAL_STATUSES = [status for status in RequestStatus if status is not RequestStatus.PENDING]


@pytest.fixture
def lister(other_visitor: Visitor, session: Session) -> User:
    user = add_member(session, "lister@example.com", full_name="Leela Lister", phone="9000000001")
    other_visitor.log_in(user.email)
    return user


@pytest.fixture
def seeker(visitor: Visitor, session: Session) -> User:
    user = add_member(session, "seeker@example.com", full_name="Sana Seeker", phone="9000000002")
    visitor.log_in(user.email)
    return user


@pytest.fixture
def room(session: Session, lister: User) -> Listing:
    return add_listing(session, lister)


@pytest.fixture
def pending(visitor: Visitor, session: Session, seeker: User, room: Listing) -> InterestRequest:
    _send(visitor, room)
    return session.query(InterestRequest).one()


def _send(visitor: Visitor, room: Listing, message: str = "Hello") -> Response:
    return visitor.submit(f"/rooms/{room.id}/request", message=message)


def _add_request(
    session: Session,
    seeker: User,
    room: Listing,
    status: RequestStatus = RequestStatus.WITHDRAWN,
    created_at: datetime | None = None,
) -> InterestRequest:
    request = InterestRequest(
        seeker_id=seeker.id,
        listing_id=room.id,
        message="",
        status=status,
        created_at=created_at or utc_now(),
    )
    session.add(request)
    session.commit()
    return request


def test_request_reaches_the_lister(
    other_visitor: Visitor, lister: User, pending: InterestRequest, emails: FakeEmailSender
) -> None:
    page = other_visitor.open("/requests")
    assert "Sana Seeker" in page.text
    assert "Hello" in page.text
    assert [email.to for email in emails.sent] == [lister.email]


def test_member_without_an_id_can_send_a_request(pending: InterestRequest) -> None:
    assert not pending.seeker.is_id_verified
    assert pending.status is RequestStatus.PENDING


def test_request_needs_a_complete_profile(
    visitor: Visitor, session: Session, room: Listing, emails: FakeEmailSender
) -> None:
    visitor.sign_up()
    visitor.submit("/verify-email", code=emails.latest_code())
    assert _send(visitor, room).url.path == "/profile"
    assert session.query(InterestRequest).count() == 0


def test_phone_and_address_stay_hidden_until_acceptance(
    visitor: Visitor, other_visitor: Visitor, room: Listing, pending: InterestRequest
) -> None:
    for path in ("/requests", f"/rooms/{room.id}", f"/members/{room.lister_id}", "/search"):
        page = visitor.open(path)
        assert page.status_code == 200
        assert "9000000001" not in page.text
        assert room.address not in page.text
    for path in ("/requests", f"/members/{pending.seeker_id}"):
        page = other_visitor.open(path)
        assert page.status_code == 200
        assert "9000000002" not in page.text


def test_acceptance_reveals_contact_details_to_both(
    visitor: Visitor, other_visitor: Visitor, room: Listing, pending: InterestRequest
) -> None:
    listers_page = other_visitor.submit(f"/requests/{pending.id}/accept").text
    seekers_page = visitor.open("/requests").text
    assert "9000000002" in listers_page
    assert "https://wa.me/919000000002" in listers_page
    assert "9000000001" in seekers_page
    assert "https://wa.me/919000000001" in seekers_page
    assert room.address in seekers_page
    assert "phone number not verified" in seekers_page


def test_emails_never_contain_contact_details_or_messages(
    other_visitor: Visitor,
    session: Session,
    room: Listing,
    pending: InterestRequest,
    emails: FakeEmailSender,
) -> None:
    pending.message = "Call 9111111111"
    session.commit()
    other_visitor.submit(f"/requests/{pending.id}/accept")
    assert {email.to for email in emails.sent[1:]} == {"seeker@example.com", "lister@example.com"}
    everything = " ".join(email.subject + email.body for email in emails.sent)
    for secret in ("9000000001", "9000000002", "9111111111", room.address):
        assert secret not in everything


@pytest.mark.parametrize("ending", ["fill", "expire"])
def test_accepted_seeker_keeps_the_contact_after_the_room_is_gone(
    visitor: Visitor,
    other_visitor: Visitor,
    session: Session,
    room: Listing,
    pending: InterestRequest,
    ending: str,
) -> None:
    other_visitor.submit(f"/requests/{pending.id}/accept")
    if ending == "fill":
        other_visitor.submit(f"/my-listings/{room.id}/fill")
    else:
        room.expires_at = utc_now()
        session.commit()
    assert "9000000001" in visitor.open("/requests").text


@pytest.mark.parametrize("status", [s for s in RequestStatus if s is not RequestStatus.ACCEPTED])
def test_no_other_status_reveals_contact_details(
    visitor: Visitor,
    other_visitor: Visitor,
    session: Session,
    seeker: User,
    room: Listing,
    status: RequestStatus,
) -> None:
    _add_request(session, seeker, room, status)
    seekers_page = visitor.open("/requests").text
    assert "9000000001" not in seekers_page
    assert room.address not in seekers_page
    assert "9000000002" not in other_visitor.open("/requests").text


def test_deactivated_member_disappears_from_accepted_requests(
    visitor: Visitor, session: Session, seeker: User, room: Listing
) -> None:
    _add_request(session, seeker, room, RequestStatus.ACCEPTED)
    room.lister.is_active = False
    session.commit()
    assert "9000000001" not in visitor.open("/requests").text


def test_declined_seeker_gets_an_email_and_cannot_ask_again(
    visitor: Visitor,
    other_visitor: Visitor,
    room: Listing,
    pending: InterestRequest,
    emails: FakeEmailSender,
) -> None:
    other_visitor.submit(f"/requests/{pending.id}/decline")
    assert (emails.sent[-1].to, emails.sent[-1].subject) == (
        "seeker@example.com",
        "Your request was declined",
    )
    assert "The lister declined your request" in _send(visitor, room).text
    assert "Send interest" not in visitor.open(f"/rooms/{room.id}").text


def test_withdrawn_request_can_be_sent_again(
    visitor: Visitor, session: Session, room: Listing, pending: InterestRequest
) -> None:
    visitor.submit(f"/requests/{pending.id}/withdraw")
    assert pending.status is RequestStatus.WITHDRAWN
    _send(visitor, room)
    assert session.query(InterestRequest).filter_by(status="pending").count() == 1


def test_second_open_request_is_refused(
    visitor: Visitor, room: Listing, pending: InterestRequest
) -> None:
    assert "You already sent a request for this room." in _send(visitor, room).text


@pytest.mark.parametrize("status", FINAL_STATUSES)
@pytest.mark.parametrize("action", ["accept", "decline", "withdraw"])
def test_finished_request_never_changes(
    visitor: Visitor,
    other_visitor: Visitor,
    session: Session,
    seeker: User,
    room: Listing,
    status: RequestStatus,
    action: str,
) -> None:
    request = _add_request(session, seeker, room, status)
    person = visitor if action == "withdraw" else other_visitor
    assert person.submit(f"/requests/{request.id}/{action}").status_code == 422
    assert request.status is status


@pytest.mark.parametrize("action", ["accept", "decline"])
def test_seeker_cannot_answer_their_own_request(
    visitor: Visitor, pending: InterestRequest, action: str
) -> None:
    assert visitor.submit(f"/requests/{pending.id}/{action}").status_code == 404
    assert pending.status is RequestStatus.PENDING


def test_lister_cannot_withdraw_a_request(other_visitor: Visitor, pending: InterestRequest) -> None:
    assert other_visitor.submit(f"/requests/{pending.id}/withdraw").status_code == 404
    assert pending.status is RequestStatus.PENDING


def test_tenth_request_is_allowed_and_eleventh_is_not(
    visitor: Visitor, session: Session, seeker: User, lister: User, room: Listing
) -> None:
    for _ in range(9):
        _add_request(session, seeker, room)
    tenth, eleventh = add_listing(session, lister), add_listing(session, lister)
    assert _send(visitor, tenth).status_code == 200
    assert "You sent 10 requests today." in _send(visitor, eleventh).text


def test_daily_limit_starts_again_at_midnight_in_india(
    visitor: Visitor, session: Session, seeker: User, room: Listing
) -> None:
    midnight = datetime.combine(today_in_india(), time.min, INDIA)
    for _ in range(10):
        _add_request(session, seeker, room, created_at=midnight - timedelta(seconds=1))
    assert _send(visitor, room).status_code == 200


def test_own_room_cannot_be_requested(visitor: Visitor, session: Session, seeker: User) -> None:
    assert _send(visitor, add_listing(session, seeker)).status_code == 404


@pytest.mark.parametrize(
    "changes",
    [
        {"status": ListingStatus.FILLED},
        {"status": ListingStatus.DRAFT},
        {"expires_at": utc_now()},
        {"gender_preference": GenderPreference.MALE},
    ],
)
def test_hidden_room_cannot_be_requested(
    visitor: Visitor, session: Session, seeker: User, lister: User, changes: dict[str, object]
) -> None:
    assert _send(visitor, add_listing(session, lister, **changes)).status_code == 404


@pytest.mark.parametrize("action", ["fill", "delete"])
def test_ending_a_listing_closes_its_requests_and_tells_seekers(
    other_visitor: Visitor,
    room: Listing,
    pending: InterestRequest,
    emails: FakeEmailSender,
    action: str,
) -> None:
    other_visitor.submit(f"/my-listings/{room.id}/{action}")
    assert pending.status is RequestStatus.CLOSED
    assert (emails.sent[-1].to, emails.sent[-1].subject) == (
        "seeker@example.com",
        "A room is no longer available",
    )


def test_expired_listing_cannot_be_accepted(
    other_visitor: Visitor, session: Session, room: Listing, pending: InterestRequest
) -> None:
    room.expires_at = utc_now()
    session.commit()
    page = other_visitor.submit(f"/requests/{pending.id}/accept")
    assert "the listing is not active" in page.text
    assert pending.status is RequestStatus.CLOSED


def test_opening_the_requests_page_closes_stale_ones_once(
    visitor: Visitor,
    session: Session,
    room: Listing,
    pending: InterestRequest,
    emails: FakeEmailSender,
) -> None:
    room.expires_at = utc_now()
    session.commit()
    assert "This room is no longer available." in visitor.open("/requests").text
    visitor.open("/requests")
    assert pending.status is RequestStatus.CLOSED
    assert [email.subject for email in emails.sent].count("A room is no longer available") == 1


def test_broken_email_does_not_stop_a_request(
    visitor: Visitor, session: Session, seeker: User, room: Listing, emails: FakeEmailSender
) -> None:
    emails.is_broken = True
    assert _send(visitor, room).status_code == 200
    assert session.query(InterestRequest).one().status is RequestStatus.PENDING


def test_lister_can_open_the_seekers_profile_only_with_a_request(
    visitor: Visitor, other_visitor: Visitor, seeker: User, room: Listing
) -> None:
    assert other_visitor.open(f"/members/{seeker.id}").status_code == 404
    _send(visitor, room)
    assert "Sana Seeker" in other_visitor.open(f"/members/{seeker.id}").text


def test_strangers_see_nothing_of_a_request(
    visitor: Visitor, other_visitor: Visitor, session: Session, pending: InterestRequest
) -> None:
    other_visitor.submit(f"/requests/{pending.id}/accept")
    visitor.log_out()
    visitor.log_in(add_member(session, "stranger@example.com").email)
    page = visitor.open("/requests")
    assert "9000000001" not in page.text
    assert "9000000002" not in page.text
    for action in ("accept", "decline", "withdraw"):
        assert visitor.submit(f"/requests/{pending.id}/{action}").status_code == 404
