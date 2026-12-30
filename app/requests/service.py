from collections.abc import Sequence
from datetime import datetime, time
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.repository import lock_user
from app.core.clock import INDIA, today_in_india
from app.core.database import DbSession
from app.core.error_pages import NotFound
from app.integrations.email import Email, EmailSenderDep
from app.notifications.models import NotificationKind
from app.notifications.service import notify
from app.profiles.dependencies import CurrentMember
from app.requests import emails, repository
from app.requests.closing import tell_seekers_about_closing
from app.requests.models import InterestRequest, RequestStatus
from app.search.repository import find_room

MAX_REQUESTS_PER_DAY = 10
MAX_MESSAGE_LENGTH = 500

# A withdrawn or closed request does not stop a new one.
REASONS_AGAINST_A_NEW_REQUEST = {
    RequestStatus.PENDING: "You already sent a request for this room.",
    RequestStatus.ACCEPTED: "Your request for this room was already accepted.",
    RequestStatus.DECLINED: "The lister declined your request for this room.",
}


class RequestRuleBroken(Exception):
    """The message is written for the user."""


def find_reason_against_new(session: Session, seeker: User, listing_id: int) -> str | None:
    for earlier in repository.list_for_listing(session, seeker, listing_id):
        if earlier.status in REASONS_AGAINST_A_NEW_REQUEST:
            return REASONS_AGAINST_A_NEW_REQUEST[earlier.status]
    return None


class InterestRequests:
    """What a member can do with requests, as a seeker and as a lister.

    Locks are always taken in the order user, listing, request, so they cannot block each other.
    """

    def __init__(
        self, session: DbSession, member: CurrentMember, email_sender: EmailSenderDep
    ) -> None:
        self._session = session
        self._member = member
        self._user = member.user
        self._email_sender = email_sender

    def list_sent(self) -> Sequence[InterestRequest]:
        return repository.list_sent(self._session, self._user)

    def list_received(self) -> Sequence[InterestRequest]:
        return repository.list_received(self._session, self._user)

    def close_stale(self) -> None:
        closed = repository.close_stale_of_user(self._session, self._user)
        self._session.commit()
        tell_seekers_about_closing(self._session, self._email_sender, closed)

    def send(self, listing_id: int, message: str) -> None:
        """The lock on the user makes simultaneous clicks count one after the other."""
        if len(message) > MAX_MESSAGE_LENGTH:
            raise RequestRuleBroken(f"Use at most {MAX_MESSAGE_LENGTH} characters.")
        lock_user(self._session, self._user)
        room = find_room(self._session, self._member, listing_id)
        if room is None or room.listing.lister_id == self._user.id:
            raise NotFound
        if not repository.lock_listing(self._session, listing_id).is_live:
            raise NotFound
        self._require_new_request_allowed(listing_id)
        request = InterestRequest(
            seeker_id=self._user.id, listing_id=listing_id, message=message.strip()
        )
        self._session.add(request)
        self._session.commit()
        self._notify(NotificationKind.REQUEST_RECEIVED, emails.request_received_email(request))

    def _require_new_request_allowed(self, listing_id: int) -> None:
        reason = find_reason_against_new(self._session, self._user, listing_id)
        if reason:
            raise RequestRuleBroken(reason)
        midnight = datetime.combine(today_in_india(), time.min, INDIA)
        sent_today = repository.count_sent_since(self._session, self._user, midnight)
        if sent_today >= MAX_REQUESTS_PER_DAY:
            raise RequestRuleBroken(
                f"You sent {MAX_REQUESTS_PER_DAY} requests today. Try again tomorrow."
            )

    def accept(self, request_id: int) -> None:
        request = self._get_received(request_id)
        listing = repository.lock_listing(self._session, request.listing_id)
        self._lock_pending(request)
        if not listing.is_live or not request.seeker.is_active:
            self._session.rollback()
            self.close_stale()
            raise RequestRuleBroken("This request is closed, because the listing is not active.")
        request.end_as(RequestStatus.ACCEPTED)
        self._session.commit()
        self._notify(NotificationKind.REQUEST_ACCEPTED, emails.request_accepted_email(request))
        confirmation = emails.acceptance_confirmation_email(request)
        self._notify(NotificationKind.REQUEST_ACCEPTED, confirmation)

    def decline(self, request_id: int) -> None:
        request = self._get_received(request_id)
        self._lock_pending(request)
        request.end_as(RequestStatus.DECLINED)
        self._session.commit()
        self._notify(NotificationKind.REQUEST_DECLINED, emails.request_declined_email(request))

    def withdraw(self, request_id: int) -> None:
        request = repository.find_request(self._session, request_id)
        if request is None or request.seeker_id != self._user.id:
            raise NotFound
        self._lock_pending(request)
        request.end_as(RequestStatus.WITHDRAWN)
        self._session.commit()

    def _get_received(self, request_id: int) -> InterestRequest:
        request = repository.find_request(self._session, request_id)
        if request is None or request.listing.lister_id != self._user.id:
            raise NotFound
        return request

    def _lock_pending(self, request: InterestRequest) -> None:
        repository.lock_request(self._session, request)
        if request.status is not RequestStatus.PENDING:
            raise RequestRuleBroken(f"This request is already {request.status}.")

    def _notify(self, kind: NotificationKind, email: Email) -> None:
        notify(self._session, self._email_sender, kind, email)


InterestRequestsDep = Annotated[InterestRequests, Depends()]
