from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from app.auth.models import User, VerificationStatus
from app.auth.repository import lock_user
from app.core.forms import FormError, Submission, validate_form
from app.integrations.image_store import ImageStore
from app.integrations.photos import delete_photo_quietly, save_photo
from app.locations.repository import find_active_city
from app.profiles.forms import LifestyleForm, ProfileForm
from app.profiles.models import LifestylePreferences, Profile
from app.profiles.repository import find_lifestyle, find_profile

IDENTITY_FIELDS = ("full_name", "date_of_birth", "gender")


def has_locked_identity(user: User) -> bool:
    """Otherwise a badge, or an ID under review, could end up on a different person."""
    return user.verification_status in (VerificationStatus.PENDING, VerificationStatus.VERIFIED)


def profile_fields(user: User, profile: Profile | None) -> dict[str, Any]:
    if profile is None:
        return {"full_name": user.full_name}
    values = {
        name: getattr(profile, name) for name in ProfileForm.model_fields if name != "full_name"
    }
    return {**values, "full_name": user.full_name}


def save_profile(session: Session, store: ImageStore, user: User, submission: Submission) -> None:
    lock_user(session, user)
    profile = find_profile(session, user)
    form = validate_form(ProfileForm, _submitted_profile(user, profile, submission))
    old_photo_key = profile.photo_key if profile else None
    photo_key = _save_photo(store, user, submission.image, old_photo_key)

    if profile is None:
        profile = Profile(user_id=user.id)
        session.add(profile)
    user.full_name = form.full_name
    for name, value in form.model_dump(exclude={"full_name"}).items():
        setattr(profile, name, value)
    profile.photo_key = photo_key
    session.commit()
    if old_photo_key and old_photo_key != photo_key:
        delete_photo_quietly(store, old_photo_key)


def _submitted_profile(
    user: User, profile: Profile | None, submission: Submission
) -> Mapping[str, Any]:
    submitted = submission.fields_with_choices("languages")
    if has_locked_identity(user):
        saved = profile_fields(user, profile)
        submitted |= {name: saved[name] for name in IDENTITY_FIELDS}
    return submitted


def _save_photo(store: ImageStore, user: User, image: bytes | None, current_key: str | None) -> str:
    if current_key and (image is None or has_locked_identity(user)):
        return current_key
    if image is None:
        raise FormError({"image": "Add a clear photo of your face."})
    return save_photo(store, image)


def lifestyle_fields(lifestyle: LifestylePreferences | None) -> dict[str, Any]:
    if lifestyle is None:
        return {}
    names = LifestyleForm.model_fields.keys() - {"locality_ids"}
    values = {name: getattr(lifestyle, name) for name in names}
    return {**values, "locality_ids": [locality.id for locality in lifestyle.localities]}


def save_lifestyle(session: Session, user: User, submission: Submission) -> None:
    form = validate_form(LifestyleForm, submission.fields_with_choices("locality_ids"))
    city = find_active_city(session, form.city_id)
    if city is None:
        raise FormError({"city_id": "Choose a city."})
    localities = [locality for locality in city.localities if locality.id in form.locality_ids]
    if len(localities) != len(set(form.locality_ids)):
        raise FormError({"locality_ids": f"Choose only localities in {city.name}."})

    lock_user(session, user)
    lifestyle = find_lifestyle(session, user)
    if lifestyle is None:
        lifestyle = LifestylePreferences(user_id=user.id)
        session.add(lifestyle)
    for name, value in form.model_dump(exclude={"locality_ids"}).items():
        setattr(lifestyle, name, value)
    lifestyle.localities = localities
    session.commit()
