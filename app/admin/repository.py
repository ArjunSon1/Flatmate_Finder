from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import Select, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.auth.models import Role, User
from app.listings.models import Listing, ListingStatus
from app.requests.models import InterestRequest

PAGE_SIZE = 50


@dataclass(frozen=True)
class AdminPage[Record]:
    records: Sequence[Record]
    number: int
    has_next: bool


def list_listings(session: Session, page: int) -> AdminPage[Listing]:
    query = (
        select(Listing)
        .options(
            joinedload(Listing.lister),
            joinedload(Listing.locality),
            selectinload(Listing.photos),
        )
        .order_by(Listing.id.desc())
    )
    return _load_page(session, query, page)


def list_members(session: Session, page: int) -> AdminPage[User]:
    query = select(User).where(User.role == Role.MEMBER).order_by(User.id.desc())
    return _load_page(session, query, page)


def list_requests(session: Session, page: int) -> AdminPage[InterestRequest]:
    query = (
        select(InterestRequest)
        .options(
            joinedload(InterestRequest.seeker),
            joinedload(InterestRequest.listing).joinedload(Listing.lister),
        )
        .order_by(InterestRequest.id.desc())
    )
    return _load_page(session, query, page)


def _load_page[Record](session: Session, query: Select[Record], number: int) -> AdminPage[Record]:
    """Asks for one record too many, to learn whether there is a next page."""
    records = session.scalars(query.offset((number - 1) * PAGE_SIZE).limit(PAGE_SIZE + 1)).all()
    return AdminPage(records[:PAGE_SIZE], number, len(records) > PAGE_SIZE)


def list_listings_of(session: Session, member: User) -> Sequence[Listing]:
    return session.scalars(
        select(Listing).where(Listing.lister_id == member.id).order_by(Listing.id.desc())
    ).all()


def find_member(session: Session, user_id: int) -> User | None:
    return session.scalar(select(User).where(User.id == user_id, User.role == Role.MEMBER))


def lock_undeleted_listing(session: Session, listing_id: int) -> Listing | None:
    return session.scalar(
        select(Listing)
        .where(Listing.id == listing_id, Listing.status != ListingStatus.DELETED)
        .with_for_update()
    )
