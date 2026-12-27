from collections.abc import Sequence

from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.orm import Session, selectinload

from app.auth.models import User
from app.core.clock import utc_now
from app.listings.models import Listing, ListingStatus


def is_live() -> ColumnElement[bool]:
    """The same rule as Listing.is_live, for queries."""
    return and_(Listing.status == ListingStatus.ACTIVE, Listing.expires_at > utc_now())


def list_own_listings(session: Session, user: User) -> Sequence[Listing]:
    return session.scalars(
        select(Listing)
        .where(Listing.lister_id == user.id, Listing.status != ListingStatus.DELETED)
        .options(selectinload(Listing.photos), selectinload(Listing.locality))
        .order_by(Listing.id.desc())
    ).all()


def lock_own_listing(session: Session, user: User, listing_id: int) -> Listing | None:
    return session.scalar(
        select(Listing)
        .where(
            Listing.id == listing_id,
            Listing.lister_id == user.id,
            Listing.status != ListingStatus.DELETED,
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )


def count_other_live_listings(session: Session, listing: Listing) -> int:
    query = (
        select(func.count())
        .select_from(Listing)
        .where(Listing.lister_id == listing.lister_id, Listing.id != listing.id, is_live())
    )
    return session.scalar(query) or 0
