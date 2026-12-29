import re
from datetime import date, timedelta
from io import BytesIO
from typing import Any

from fastapi.testclient import TestClient
from httpx import Response
from PIL import Image
from sqlalchemy.orm import Session

from app.auth.models import Role, User
from app.auth.passwords import hash_password
from app.core.clock import today_in_india, utc_now
from app.integrations.email import Email, EmailDeliveryError
from app.integrations.id_store import IdStoreError
from app.integrations.image_store import ImageStoreError
from app.listings.models import (
    FlatType,
    Furnishing,
    Listing,
    ListingPhoto,
    ListingStatus,
    RoomType,
)
from app.locations.repository import find_city_by_name
from app.profiles import models as profiles
from scripts.seed_locations import seed_locations

PASSWORD = "correct horse battery"
SIGNUP_FIELDS = {
    "full_name": "Asha Verma",
    "email": "asha@example.com",
    "phone": "9876543210",
    "password": PASSWORD,
    "invite_code": "test-invite",
}

PROFILE_FIELDS: dict[str, Any] = {
    "full_name": "Asha Verma",
    "date_of_birth": "1998-05-20",
    "gender": "female",
    "occupation": "working",
    "workplace": "Example Labs",
    "hometown": "Kota",
    "languages": ["hindi", "english"],
    "bio": "I like quiet mornings.",
}
LIFESTYLE_FIELDS: dict[str, Any] = {
    "food": "veg",
    "smoking": "no",
    "drinking": "occasionally",
    "sleep": "night_owl",
    "cleanliness": "4",
    "guests": "ok",
    "pets": "ok_with_pets",
    "preferred_gender": "any",
    "budget_min": "5000",
    "budget_max": "15000",
}


def make_photo(size: tuple[int, int] = (40, 30), **save_options: Any) -> bytes:
    output = BytesIO()
    Image.new("RGB", size, "teal").save(output, save_options.pop("format", "JPEG"), **save_options)
    return output.getvalue()


def add_member(session: Session, email: str = "asha@example.com", **changes: Any) -> User:
    """A member who finished onboarding. Changes go to whichever record has that field."""
    number = 6000000000 + abs(hash(email)) % 1_000_000_000
    user = User(
        full_name="Asha Verma",
        email=email,
        phone=str(number),
        password_hash=hash_password(PASSWORD),
        email_verified_at=utc_now(),
    )
    session.add(user)
    session.flush()
    session.add_all([user, _new_profile(user), _new_lifestyle(session, user)])
    session.flush()
    for name, value in changes.items():
        for record_type in (User, profiles.Profile, profiles.LifestylePreferences):
            if hasattr(record_type, name):
                setattr(session.get_one(record_type, user.id), name, value)
    session.commit()
    return user


def _new_profile(user: User) -> profiles.Profile:
    return profiles.Profile(
        user_id=user.id,
        date_of_birth=date(1998, 5, 20),
        gender=profiles.Gender.FEMALE,
        occupation=profiles.Occupation.WORKING,
        workplace="Example Labs",
        hometown="Kota",
        languages=["hindi"],
        bio="I like quiet mornings.",
        photo_key="face",
    )


def _new_lifestyle(session: Session, user: User) -> profiles.LifestylePreferences:
    seed_locations(session)
    jaipur = find_city_by_name(session, "Jaipur")
    assert jaipur is not None
    return profiles.LifestylePreferences(
        user_id=user.id,
        food=profiles.FoodHabit.VEG,
        smoking=profiles.Smoking.NO,
        drinking=profiles.Drinking.NO,
        sleep=profiles.SleepSchedule.NIGHT_OWL,
        cleanliness=4,
        guests=profiles.GuestRule.OK,
        pets=profiles.PetRule.OK_WITH_PETS,
        preferred_gender=profiles.GenderPreference.ANY,
        budget_min=5000,
        budget_max=15000,
        city_id=jaipur.id,
    )


def add_listing(session: Session, lister: User, photos: int = 5, **changes: Any) -> Listing:
    """A published listing in Malviya Nagar, Jaipur."""
    now = utc_now()
    jaipur = find_city_by_name(session, "Jaipur")
    assert jaipur is not None
    values: dict[str, Any] = {
        "status": ListingStatus.ACTIVE,
        "title": "Sunny room",
        "locality_id": next(
            place.id for place in jaipur.localities if place.name == "Malviya Nagar"
        ),
        "address": "Flat 12, Secret Street",
        "rent": 9000,
        "deposit": 18000,
        "maintenance": 0,
        "available_from": today_in_india(),
        "room_type": RoomType.PRIVATE,
        "flat_type": FlatType.TWO_BHK,
        "furnishing": Furnishing.SEMI_FURNISHED,
        "amenities": ["wifi"],
        "house_rules": "No loud music",
        "gender_preference": profiles.GenderPreference.ANY,
        "listed_at": now,
        "expires_at": now + timedelta(days=30),
    }
    listing = Listing(lister_id=lister.id, **{**values, **changes})
    listing.photos = [ListingPhoto(photo_key=f"photo-{number}") for number in range(photos)]
    session.add(listing)
    session.commit()
    return listing


def add_admin(session: Session, email: str = "admin@example.com") -> User:
    admin = User(
        full_name="Admin",
        email=email,
        phone="0000000000",
        password_hash=hash_password(PASSWORD),
        role=Role.ADMIN,
        email_verified_at=utc_now(),
    )
    session.add(admin)
    session.commit()
    return admin


class FakeFileStore:
    """Stands in for both the photo store and the ID store."""

    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self._saved_count = 0
        self.is_broken = False

    def save(self, image: bytes) -> str:
        self._require_working()
        self._saved_count += 1
        key = f"file-{self._saved_count}"
        self.files[key] = image
        return key

    def read(self, key: str) -> bytes:
        self._require_working()
        return self.files[key]

    def delete(self, key: str) -> None:
        self._require_working()
        self.files.pop(key, None)

    def url_for(self, key: str) -> str:
        return f"https://photos.example.com/{key}"

    def _require_working(self) -> None:
        if self.is_broken:
            raise StoreIsDown("store is down")


class StoreIsDown(ImageStoreError, IdStoreError):
    pass


class FakeEmailSender:
    def __init__(self) -> None:
        self.sent: list[Email] = []
        self.is_broken = False

    def send(self, email: Email) -> None:
        if self.is_broken:
            raise EmailDeliveryError("provider is down")
        self.sent.append(email)

    def latest_code(self) -> str:
        code = re.search(r"\b\d{6}\b", self.sent[-1].body)
        assert code is not None
        return code.group()


class Visitor:
    """Uses the site like a browser: submits forms with the token from its own cookie."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        client.get("/")

    def open(self, path: str) -> Response:
        return self.client.get(path)

    def submit(self, path: str, image: bytes | None = None, **fields: Any) -> Response:
        token = self.client.cookies["__Host-csrf"]
        files = {"image": ("photo.jpg", image, "image/jpeg")} if image else None
        return self.client.post(path, data={"csrf_token": token, **fields}, files=files)

    def sign_up(self, **changes: str) -> Response:
        return self.submit("/signup", **{**SIGNUP_FIELDS, **changes})

    def log_in(self, email: str = SIGNUP_FIELDS["email"], password: str = PASSWORD) -> Response:
        return self.submit("/login", email=email, password=password)

    def log_out(self) -> Response:
        return self.submit("/logout")
