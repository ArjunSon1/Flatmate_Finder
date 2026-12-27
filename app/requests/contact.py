"""The only code that reads a phone number or address in order to show it to someone else."""

from dataclasses import dataclass

from app.auth.models import User
from app.requests.models import InterestRequest, RequestStatus


@dataclass(frozen=True)
class Contact:
    name: str
    phone: str
    # Only for the seeker. The lister lives there.
    address: str | None

    @property
    def whatsapp_url(self) -> str:
        return f"https://wa.me/91{self.phone}"


def reveal_contact(viewer: User, request: InterestRequest) -> Contact | None:
    if not can_see_contact(viewer, request):
        return None
    if viewer.id == request.seeker_id:
        lister = request.listing.lister
        return Contact(lister.full_name, lister.phone, request.listing.address)
    return Contact(request.seeker.full_name, request.seeker.phone, None)


def can_see_contact(viewer: User, request: InterestRequest) -> bool:
    """Still true after the room is filled, because the two may be arranging the move."""
    lister = request.listing.lister
    return (
        request.status is RequestStatus.ACCEPTED
        and viewer.id in (request.seeker_id, lister.id)
        and request.seeker.is_active
        and lister.is_active
    )
