"""Adds invented seekers and listers, who all log in with DEMO_PASSWORD."""

import sys
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta
from io import BytesIO

from PIL import Image, ImageDraw
from sqlalchemy.orm import Session

from app.auth.forms import MIN_PASSWORD_LENGTH
from app.auth.models import User
from app.auth.passwords import hash_password
from app.auth.repository import find_user_by_email
from app.core.clock import today_in_india, utc_now
from app.core.database import get_engine
from app.core.settings import get_settings
from app.integrations.image_store import ImageStore, ImageStoreError, get_image_store
from app.listings import models as rooms
from app.listings.service import LISTING_LIFETIME, MIN_PHOTOS
from app.locations.repository import find_city_by_name
from app.models import City
from app.profiles import models as people
from scripts.seed_locations import seed_locations

COLORS = ["#2f6f73", "#8a5a44", "#5b6c9d", "#7a8450", "#a0616a", "#4f5d75"]


@dataclass(frozen=True)
class DemoPerson:
    name: str
    gender: str
    city: str
    food: str
    cleanliness: int

    @property
    def email(self) -> str:
        return f"{self.name.split()[0].lower()}@example.com"


@dataclass(frozen=True)
class DemoRoom:
    title: str
    locality: str
    rent: int


SEEKERS = [
    DemoPerson("Sana Demo", "female", "Jaipur", "veg", 4),
    DemoPerson("Rohan Demo", "male", "Jaipur", "non_veg", 3),
    DemoPerson("Priya Demo", "female", "Delhi", "eggetarian", 5),
]
LISTERS = [
    (
        DemoPerson("Meera Demo", "female", "Jaipur", "veg", 4),
        DemoRoom("Sunny room near the park", "Malviya Nagar", 9000),
    ),
    (
        DemoPerson("Kabir Demo", "male", "Jaipur", "non_veg", 2),
        DemoRoom("Room in a lively flat", "Mansarovar", 7500),
    ),
    (
        DemoPerson("Arnav Demo", "male", "Delhi", "veg", 3),
        DemoRoom("Room close to the metro", "Saket", 16000),
    ),
]


class DemoSetupError(Exception):
    pass


def seed_demo(session: Session, store: ImageStore, password: str) -> None:
    """Adds everyone or, when something fails, no one."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise DemoSetupError(f"Set DEMO_PASSWORD with {MIN_PASSWORD_LENGTH} characters or more.")
    if find_user_by_email(session, SEEKERS[0].email):
        return
    seed_locations(session)
    people_to_add = [*SEEKERS, *(lister for lister, _ in LISTERS)]
    _add_users(session, people_to_add, hash_password(password))
    for person, color in zip(people_to_add, COLORS, strict=True):
        _add_answers(session, store, person, color)
    for person, room in LISTERS:
        session.add(_new_listing(session, store, person, room))
    session.commit()


def _add_users(session: Session, people_to_add: list[DemoPerson], password_hash: str) -> None:
    for number, person in enumerate(people_to_add, 1):
        session.add(_new_user(person, number, password_hash))
    session.flush()


def _new_user(person: DemoPerson, number: int, password_hash: str) -> User:
    return User(
        full_name=person.name,
        email=person.email,
        # No real number starts with 0, so nobody can call a stranger by accident.
        phone=f"{number:010}",
        password_hash=password_hash,
        email_verified_at=utc_now(),
    )


def _add_answers(session: Session, store: ImageStore, person: DemoPerson, color: str) -> None:
    user = _find_user(session, person)
    session.add(
        people.Profile(
            user_id=user.id,
            date_of_birth=date(1999, 3, 14),
            gender=people.Gender(person.gender),
            occupation=people.Occupation.WORKING,
            workplace="Demo Company",
            hometown="Kota",
            languages=["hindi", "english"],
            bio="An invented person for trying out the site.",
            photo_key=store.save(_draw_face(color)),
        )
    )
    session.add(
        people.LifestylePreferences(
            user_id=user.id,
            food=people.FoodHabit(person.food),
            smoking=people.Smoking.NO,
            drinking=people.Drinking.OCCASIONALLY,
            sleep=people.SleepSchedule.NIGHT_OWL,
            cleanliness=person.cleanliness,
            guests=people.GuestRule.OK,
            pets=people.PetRule.OK_WITH_PETS,
            preferred_gender=people.GenderPreference.ANY,
            budget_min=5000,
            budget_max=20000,
            city_id=_find_city(session, person.city).id,
        )
    )


def _new_listing(
    session: Session, store: ImageStore, person: DemoPerson, room: DemoRoom
) -> rooms.Listing:
    city = _find_city(session, person.city)
    locality = next(place for place in city.localities if place.name == room.locality)
    now = utc_now()
    return rooms.Listing(
        title=room.title,
        rent=room.rent,
        lister_id=_find_user(session, person).id,
        status=rooms.ListingStatus.ACTIVE,
        locality_id=locality.id,
        address=f"Demo flat, {locality.name}",
        deposit=room.rent * 2,
        maintenance=500,
        available_from=today_in_india() + timedelta(days=7),
        room_type=rooms.RoomType.PRIVATE,
        flat_type=rooms.FlatType.TWO_BHK,
        furnishing=rooms.Furnishing.SEMI_FURNISHED,
        amenities=["wifi", "washing_machine"],
        house_rules="Keep the kitchen clean.\nNo loud music after 11 pm.",
        gender_preference=people.GenderPreference.ANY,
        listed_at=now,
        expires_at=now + LISTING_LIFETIME,
        photos=[rooms.ListingPhoto(photo_key=store.save(image)) for image in _draw_rooms()],
    )


def _find_user(session: Session, person: DemoPerson) -> User:
    user = find_user_by_email(session, person.email)
    if user is None:
        raise LookupError(person.email)
    return user


def _find_city(session: Session, name: str) -> City:
    city = find_city_by_name(session, name)
    if city is None:
        raise LookupError(name)
    return city


def _draw_face(color: str) -> bytes:
    image = Image.new("RGB", (400, 400), color)
    draw = ImageDraw.Draw(image)
    draw.ellipse((130, 80, 270, 220), fill="#f1d9c0")
    draw.ellipse((70, 240, 330, 520), fill="#f4f7f6")
    return _to_jpeg(image)


def _draw_rooms() -> Iterator[bytes]:
    for wall in COLORS[:MIN_PHOTOS]:
        image = Image.new("RGB", (800, 600), wall)
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 430, 800, 600), fill="#c9b79c")
        draw.rectangle((90, 110, 310, 300), fill="#dcecf5", outline="white", width=12)
        draw.rectangle((400, 360, 740, 500), fill="#f4f7f6")
        draw.rectangle((400, 320, 500, 380), fill="#e3e8e6")
        yield _to_jpeg(image)


def _to_jpeg(image: Image.Image) -> bytes:
    output = BytesIO()
    image.save(output, "JPEG")
    return output.getvalue()


if __name__ == "__main__":
    demo_password = get_settings().demo_password.get_secret_value()
    with Session(get_engine()) as db:
        try:
            seed_demo(db, get_image_store(), demo_password)
        except (DemoSetupError, ImageStoreError) as error:
            sys.exit(str(error))
    print("The demo members are ready.")
