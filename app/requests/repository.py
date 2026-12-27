from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import ColumnElement, Select, and_, func, or_, select, update
from sqlalchemy.orm import Session, aliased, joinedload

from app.auth.models import User
from app.core.clock import utc_now
from app.listings.models import Listing
from app.listings.repository import is_live
from app.requests.models import InterestRequest, RequestStatus

STATUSES_OF_A_CONNECTION = (RequestStatus.PENDING, RequestStatus.ACCEPTED)


def list_sent(session: Session, seeker: User) -> Sequence[InterestRequest]:
    return session.scalars(_with_people().where(InterestRequest.seeker_id == seeker.id)).all()


def list_received(session: Session, lister: User) -> Sequence[InterestRequest]:
    """Withdrawn and closed ones are left out: the lister can do nothing with them."""
    return session.scalars(
        _with_people().where(
            InterestRequest.listing.has(Listing.lister_id == lister.id),
            InterestRequest.status.not_in((RequestStatus.WITHDRAWN, RequestStatus.CLOSED)),
        )
    ).all()


def _with_people() -> Select[InterestRequest]:
    return (
        select(InterestRequest)
        .options(
            joinedload(InterestRequest.seeker),
            joinedload(InterestRequest.listing).joinedload(Listing.lister),
        )
        .order_by(InterestRequest.id.desc())
    )


def list_for_listing(session: Session, seeker: User, listing_id: int) -> Sequence[InterestRequest]:
    return session.scalars(
        select(InterestRequest)
        .where(InterestRequest.seeker_id == seeker.id, InterestRequest.listing_id == listing_id)
        .order_by(InterestRequest.id.desc())
    ).all()


def count_sent_since(session: Session, seeker: User, start: datetime) -> int:
    query = (
        select(func.count())
        .select_from(InterestRequest)
        .where(InterestRequest.seeker_id == seeker.id, InterestRequest.created_at >= start)
    )
    return session.scalar(query) or 0


def lock_listing(session: Session, listing_id: int) -> Listing:
    return session.get_one(Listing, listing_id, with_for_update=True, populate_existing=True)


def find_request(session: Session, request_id: int) -> InterestRequest | None:
    return session.get(InterestRequest, request_id)


def lock_request(session: Session, request: InterestRequest) -> None:
    """Reads the request again into the same object. refresh() would repeat earlier joins, and
    PostgreSQL cannot lock joined rows that may be missing."""
    session.get(InterestRequest, request.id, with_for_update=True, populate_existing=True)


def are_connected(session: Session, first_id: int, second_id: int) -> bool:
    """Whether one of them asked for the other's room, and it is still open or accepted."""
    query = (
        select(InterestRequest.id)
        .join(Listing)
        .where(
            InterestRequest.status.in_(STATUSES_OF_A_CONNECTION),
            or_(
                and_(InterestRequest.seeker_id == first_id, Listing.lister_id == second_id),
                and_(InterestRequest.seeker_id == second_id, Listing.lister_id == first_id),
            ),
        )
        .limit(1)
    )
    return session.scalar(query) is not None


def close_pending_for_listing(session: Session, listing: Listing) -> Sequence[InterestRequest]:
    return _close_pending(session, InterestRequest.listing_id == listing.id)


def close_stale_of_user(session: Session, user: User) -> Sequence[InterestRequest]:
    """Requests that can no longer lead anywhere. Nothing runs when a listing expires."""
    seeker, lister = aliased(User), aliased(User)
    stale = (
        select(InterestRequest.id)
        .join(Listing)
        .join(seeker, seeker.id == InterestRequest.seeker_id)
        .join(lister, lister.id == Listing.lister_id)
        .where(
            or_(InterestRequest.seeker_id == user.id, Listing.lister_id == user.id),
            or_(~is_live(), ~seeker.is_active, ~lister.is_active),
        )
    )
    return _close_pending(session, InterestRequest.id.in_(stale))


def _close_pending(session: Session, condition: ColumnElement[bool]) -> Sequence[InterestRequest]:
    """One statement, so two visitors at once cannot both close, and email about, a request."""
    return session.scalars(
        update(InterestRequest)
        .where(condition, InterestRequest.status == RequestStatus.PENDING)
        .values(status=RequestStatus.CLOSED, ended_at=utc_now())
        .returning(InterestRequest),
        execution_options={"synchronize_session": False, "populate_existing": True},
    ).all()
