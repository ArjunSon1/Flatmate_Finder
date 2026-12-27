"""What happens when a listing ends, whether its lister or an admin ends it."""

from sqlalchemy.orm import Session

from app.integrations.email import EmailSender
from app.listings.models import Listing, ListingStatus
from app.requests.closing import tell_seekers_about_closing
from app.requests.repository import close_pending_for_listing


def end_listing(
    session: Session, email_sender: EmailSender, listing: Listing, status: ListingStatus
) -> None:
    listing.status = status
    closed = close_pending_for_listing(session, listing)
    session.commit()
    tell_seekers_about_closing(session, email_sender, closed)


def delete_listing(session: Session, email_sender: EmailSender, listing: Listing) -> list[str]:
    """Keeps the record for past requests. Returns the keys of all its photos."""
    photo_keys = [photo.photo_key for photo in listing.photos]
    photo_keys += [resident.photo_key for resident in listing.residents]
    listing.photos.clear()
    listing.residents.clear()
    end_listing(session, email_sender, listing, ListingStatus.DELETED)
    return photo_keys
