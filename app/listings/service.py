from collections.abc import Sequence
from datetime import timedelta
from typing import Annotated, Any

from fastapi import Depends

from app.auth.repository import lock_user
from app.core.clock import today_in_india, utc_now
from app.core.database import DbSession
from app.core.error_pages import NotFound
from app.core.forms import FormError, Submission, validate_form
from app.integrations.email import EmailSenderDep
from app.integrations.image_store import ImageStoreDep
from app.integrations.photos import save_photo
from app.listings import repository
from app.listings.forms import ListingForm, ResidentForm
from app.listings.models import Listing, ListingPhoto, ListingResident, ListingStatus
from app.locations.repository import find_active_locality
from app.profiles.dependencies import CurrentMember
from app.requests.closing import tell_seekers_about_closing
from app.requests.repository import close_pending_for_listing

MIN_PHOTOS = 5
MAX_PHOTOS = 10
MAX_RESIDENTS = 10
MAX_LIVE_LISTINGS = 3
LISTING_LIFETIME = timedelta(days=30)


class ListingRuleBroken(Exception):
    """The message is written for the lister."""


class OwnListings:
    """Everything a lister can do. Each change locks the listing, so two tabs cannot clash."""

    def __init__(
        self,
        session: DbSession,
        member: CurrentMember,
        store: ImageStoreDep,
        email_sender: EmailSenderDep,
    ) -> None:
        self._session = session
        self._user = member.user
        self._store = store
        self._email_sender = email_sender

    def list_all(self) -> Sequence[Listing]:
        return repository.list_own_listings(self._session, self._user)

    def get(self, listing_id: int) -> Listing:
        listing = repository.lock_own_listing(self._session, self._user, listing_id)
        if listing is None:
            raise NotFound
        return listing

    def create_draft(self, submission: Submission) -> Listing:
        listing = Listing(lister_id=self._user.id)
        self._fill_in(listing, submission)
        self._session.add(listing)
        self._session.commit()
        return listing

    def update_details(self, listing_id: int, submission: Submission) -> Listing:
        listing = self.get(listing_id)
        self._fill_in(listing, submission)
        self._session.commit()
        return listing

    def _fill_in(self, listing: Listing, submission: Submission) -> None:
        form = validate_form(ListingForm, submission.fields_with_choices("amenities"))
        # An unchanged date may be in the past: the room is simply free by now.
        if form.available_from < today_in_india() and form.available_from != listing.available_from:
            raise FormError({"available_from": "Choose today or a later date."})
        if find_active_locality(self._session, form.locality_id) is None:
            raise FormError({"locality_id": "Choose a locality."})
        for name, value in form.model_dump().items():
            setattr(listing, name, value)

    def add_photo(self, listing_id: int, image: bytes | None) -> None:
        listing = self.get(listing_id)
        if image is None:
            raise FormError({"image": "Choose a photo."})
        if len(listing.photos) >= MAX_PHOTOS:
            raise FormError({"image": f"A listing can have at most {MAX_PHOTOS} photos."})
        listing.photos.append(ListingPhoto(photo_key=save_photo(self._store, image)))
        self._session.commit()

    def remove_photo(self, listing_id: int, photo_id: int) -> str:
        """Returns the key of the file that nothing shows any more."""
        listing = self.get(listing_id)
        photo = next((photo for photo in listing.photos if photo.id == photo_id), None)
        if photo is None:
            raise NotFound
        if listing.status is not ListingStatus.DRAFT and len(listing.photos) <= MIN_PHOTOS:
            raise ListingRuleBroken(
                f"A published listing needs {MIN_PHOTOS} photos. Add another one first."
            )
        listing.photos.remove(photo)
        self._session.commit()
        return photo.photo_key

    def add_resident(self, listing_id: int, submission: Submission) -> None:
        listing = self.get(listing_id)
        form = validate_form(ResidentForm, submission.fields)
        if submission.image is None:
            raise FormError({"image": "Add a photo of this person."})
        if len(listing.residents) >= MAX_RESIDENTS:
            raise FormError({"first_name": f"You can add at most {MAX_RESIDENTS} people."})
        photo_key = save_photo(self._store, submission.image)
        answers = form.model_dump(exclude={"consent"})
        listing.residents.append(ListingResident(**answers, photo_key=photo_key))
        self._session.commit()

    def remove_resident(self, listing_id: int, resident_id: int) -> str:
        """Returns the key of the file that nothing shows any more."""
        listing = self.get(listing_id)
        resident = next((person for person in listing.residents if person.id == resident_id), None)
        if resident is None:
            raise NotFound
        listing.residents.remove(resident)
        self._session.commit()
        return resident.photo_key

    def publish(self, listing_id: int) -> None:
        lock_user(self._session, self._user)
        listing = self.get(listing_id)
        if listing.status is not ListingStatus.DRAFT:
            return  # A double click.
        if not MIN_PHOTOS <= len(listing.photos) <= MAX_PHOTOS:
            raise ListingRuleBroken(
                f"Add {MIN_PHOTOS} to {MAX_PHOTOS} photos. You have {len(listing.photos)}."
            )
        self._go_live(listing)

    def renew(self, listing_id: int) -> None:
        lock_user(self._session, self._user)
        listing = self.get(listing_id)
        if listing.status is not ListingStatus.ACTIVE:
            raise ListingRuleBroken("Only an active or expired listing can be renewed.")
        self._go_live(listing)

    def list_again(self, listing_id: int) -> None:
        """For a room that fell through, or was marked as filled by mistake.

        Requests closed at that time stay closed, but those people can send a new one.
        """
        lock_user(self._session, self._user)
        listing = self.get(listing_id)
        if listing.status is ListingStatus.ACTIVE:
            return  # A double click.
        if listing.status is not ListingStatus.FILLED:
            raise ListingRuleBroken("Only a filled listing can be listed again.")
        self._go_live(listing)

    def _go_live(self, listing: Listing) -> None:
        """Needs a lock on the user. Without it, two fast clicks could beat the limit."""
        if repository.count_other_live_listings(self._session, listing) >= MAX_LIVE_LISTINGS:
            raise ListingRuleBroken(
                f"You already have {MAX_LIVE_LISTINGS} active listings. "
                "Mark one as filled or delete it first."
            )
        listing.status = ListingStatus.ACTIVE
        listing.listed_at = utc_now()
        listing.expires_at = listing.listed_at + LISTING_LIFETIME
        self._session.commit()

    def mark_filled(self, listing_id: int) -> None:
        listing = self.get(listing_id)
        if listing.status is ListingStatus.DRAFT:
            raise ListingRuleBroken("Publish this listing first, or delete it.")
        self._end(listing, ListingStatus.FILLED)

    def delete(self, listing_id: int) -> list[str]:
        """Keeps the record for past requests. Returns the keys of all its photos."""
        listing = self.get(listing_id)
        photo_keys = [photo.photo_key for photo in listing.photos]
        photo_keys += [resident.photo_key for resident in listing.residents]
        listing.photos.clear()
        listing.residents.clear()
        self._end(listing, ListingStatus.DELETED)
        return photo_keys

    def _end(self, listing: Listing, status: ListingStatus) -> None:
        listing.status = status
        closed = close_pending_for_listing(self._session, listing)
        self._session.commit()
        tell_seekers_about_closing(self._session, self._email_sender, closed)


OwnListingsDep = Annotated[OwnListings, Depends()]


def listing_fields(listing: Listing) -> dict[str, Any]:
    return {name: getattr(listing, name) for name in ListingForm.model_fields}
