from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import ColumnElement, Select, and_, or_, select, true
from sqlalchemy.orm import Session, joinedload, selectinload

from app.auth.models import User, VerificationStatus
from app.listings.models import Listing, ListingResident
from app.listings.repository import is_live
from app.locations.models import Locality
from app.profiles.dependencies import Member
from app.profiles.models import GenderPreference, LifestylePreferences, Profile
from app.search.forms import SearchForm


@dataclass(frozen=True)
class Room:
    """A listing with what a seeker sees about the lister."""

    listing: Listing
    lister_profile: Profile
    lister_lifestyle: LifestylePreferences


def list_rooms(session: Session, seeker: Member | None, form: SearchForm) -> list[Room]:
    query = _visible_rooms(seeker).where(*_place_and_price_filters(form), *_feature_filters(form))
    return [
        Room(listing, profile, lifestyle) for listing, profile, lifestyle in session.execute(query)
    ]


def find_room(session: Session, seeker: Member | None, listing_id: int) -> Room | None:
    """City and budget do not matter here: someone may follow a link from another search."""
    row = session.execute(_visible_rooms(seeker).where(Listing.id == listing_id)).one_or_none()
    if row is None:
        return None
    listing, profile, lifestyle = row
    return Room(listing, profile, lifestyle)


def has_visible_room(session: Session, seeker: Member, lister_id: int) -> bool:
    query = _visible_rooms(seeker).where(Listing.lister_id == lister_id).limit(1)
    return session.execute(query).first() is not None


def _visible_rooms(
    seeker: Member | None,
) -> Select[Listing, Profile, LifestylePreferences]:
    """Every page that shows a room to someone starts from here."""
    query = (
        select(Listing, Profile, LifestylePreferences)
        .join(User, User.id == Listing.lister_id)
        .join(Profile, Profile.user_id == Listing.lister_id)
        .join(LifestylePreferences, LifestylePreferences.user_id == Listing.lister_id)
        .where(is_live(), User.is_active)
        .options(
            selectinload(Listing.photos),
            selectinload(Listing.residents),
            joinedload(Listing.locality).joinedload(Locality.city),
            joinedload(Listing.lister),
        )
    )
    return query if seeker is None else query.where(_deal_breakers(seeker))


def _deal_breakers(seeker: Member) -> ColumnElement[bool]:
    """A guest has told us nothing about themselves, so these apply to members only.

    Members always see their own rooms.
    """
    return or_(
        Listing.lister_id == seeker.user.id,
        and_(
            _flat_accepts(seeker),
            _suits_preferred_gender(seeker.lifestyle.preferred_gender),
        ),
    )


def _flat_accepts(seeker: Member) -> ColumnElement[bool]:
    return or_(
        Listing.gender_preference == GenderPreference.ANY,
        # No listing can prefer "other", so those members see only flats that accept anyone.
        Listing.gender_preference == seeker.profile.gender.value,
    )


def _suits_preferred_gender(preference: GenderPreference) -> ColumnElement[bool]:
    """Everyone in the flat must fit, not only the lister."""
    if preference is GenderPreference.ANY:
        return true()
    return and_(
        Profile.gender == preference.value,
        ~Listing.residents.any(ListingResident.gender != preference.value),
    )


def _place_and_price_filters(form: SearchForm) -> Sequence[ColumnElement[bool]]:
    filters: list[ColumnElement[bool]] = []
    if form.city_id is not None:
        filters.append(Listing.locality.has(Locality.city_id == form.city_id))
    if form.budget_min is not None:
        filters.append(Listing.rent >= form.budget_min)
    if form.budget_max is not None:
        filters.append(Listing.rent <= form.budget_max)
    return filters


def _feature_filters(form: SearchForm) -> Sequence[ColumnElement[bool]]:
    filters: list[ColumnElement[bool]] = [
        column == wanted
        for column, wanted in (
            (Listing.room_type, form.room_type),
            (Listing.flat_type, form.flat_type),
            (Listing.furnishing, form.furnishing),
        )
        if wanted is not None
    ]
    if form.locality_ids:
        filters.append(Listing.locality_id.in_(form.locality_ids))
    if form.amenities:
        filters.append(Listing.amenities.contains([amenity.value for amenity in form.amenities]))
    if form.id_verified_only:
        filters.append(User.verification_status == VerificationStatus.VERIFIED)
    return filters
