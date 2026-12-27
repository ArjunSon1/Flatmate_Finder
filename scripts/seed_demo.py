"""Fills a local database with invented people and rooms. Refuses to run on the live site."""

import sys
from collections.abc import Iterator
from datetime import date, timedelta
from io import BytesIO
from typing import Any

from PIL import Image, ImageDraw
from sqlalchemy.orm import Session

from app.auth.models import User
from app.auth.passwords import hash_password
from app.auth.repository import find_user_by_email
from app.core.clock import today_in_india, utc_now
from app.core.database import get_engine
from app.core.settings import get_settings
from app.integrations.image_store import ImageStore, get_image_store
from app.listings import models as rooms
from app.listings.service import LISTING_LIFETIME, MIN_PHOTOS
from app.locations.repository import find_city_by_name
from app.models import Locality
from app.profiles import models as people
from scripts.seed_locations import seed_locations

DEMO_PASSWORD = "demo-password"  # noqa: S105  # printed for local use, never on the live site
COLORS = ["#2f6f73", "#8a5a44", "#5b6c9d", "#7a8450", "#a0616a", "#4f5d75"]

# Name, gender, city, locality, rent, food, cleanliness, title
LISTERS = [
    ("Meera Demo", "female", "Jaipur", "Malviya Nagar", 9000, "veg", 4, "Sunny room near the park"),
    ("Kabir Demo", "male", "Jaipur", "Mansarovar", 7500, "non_veg", 2, "Room in a lively flat"),
    ("Tara Demo", "female", "Jaipur", "C-Scheme", 14000, "eggetarian", 5, "Quiet room, central"),
    ("Arnav Demo", "male", "Delhi", "Saket", 16000, "veg", 3, "Room close to the metro"),
    ("Zoya Demo", "female", "Delhi", "Dwarka", 11000, "non_veg", 4, "Bright room with balcony"),
]


def seed_demo(session: Session, store: ImageStore) -> None:
    if find_user_by_email(session, _email("Sana Demo")):
        return
    seed_locations(session)
    _add_member(session, store, "Sana Demo", 0, gender="female", food="veg", cleanliness=4)
    for number, (name, gender, city, place, rent, food, tidy, title) in enumerate(LISTERS, 1):
        lister = _add_member(
            session, store, name, number, gender=gender, food=food, cleanliness=tidy
        )
        locality = _find_locality(session, city, place)
        session.add(_new_listing(store, lister, locality, title=title, rent=rent))
    session.commit()


def _add_member(
    session: Session, store: ImageStore, name: str, number: int, **answers: Any
) -> User:
    user = User(
        full_name=name,
        email=_email(name),
        phone=f"90000000{number:02}",
        password_hash=hash_password(DEMO_PASSWORD),
        email_verified_at=utc_now(),
    )
    session.add(user)
    session.flush()
    session.add(
        people.Profile(
            user_id=user.id,
            date_of_birth=date(1996 + number, 3, 14),
            gender=people.Gender(answers["gender"]),
            occupation=people.Occupation.WORKING,
            workplace="Demo Company",
            hometown="Kota",
            languages=["hindi", "english"],
            bio="An invented person for trying out the site.",
            photo_key=store.save(_draw_face(COLORS[number % len(COLORS)])),
        )
    )
    session.add(
        people.LifestylePreferences(
            user_id=user.id,
            food=people.FoodHabit(answers["food"]),
            smoking=people.Smoking.NO,
            drinking=people.Drinking.OCCASIONALLY,
            sleep=people.SleepSchedule.NIGHT_OWL,
            cleanliness=answers["cleanliness"],
            guests=people.GuestRule.OK,
            pets=people.PetRule.OK_WITH_PETS,
            preferred_gender=people.GenderPreference.ANY,
            budget_min=5000,
            budget_max=20000,
            city_id=_find_locality(session, "Jaipur", "Malviya Nagar").city_id,
        )
    )
    return user


def _new_listing(
    store: ImageStore, lister: User, locality: Locality, **details: Any
) -> rooms.Listing:
    now = utc_now()
    return rooms.Listing(
        lister_id=lister.id,
        status=rooms.ListingStatus.ACTIVE,
        locality_id=locality.id,
        address=f"Demo flat, {locality.name}",
        deposit=details["rent"] * 2,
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
        **details,
    )


def _find_locality(session: Session, city_name: str, name: str) -> Locality:
    city = find_city_by_name(session, city_name)
    if city is None:
        raise LookupError(city_name)
    return next(locality for locality in city.localities if locality.name == name)


def _email(name: str) -> str:
    return f"{name.split()[0].lower()}@example.com"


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
    if get_settings().is_production:
        sys.exit("Demo data is only for local use.")
    with Session(get_engine()) as db:
        seed_demo(db, get_image_store())
    print(f"Log in as sana@example.com or meera@example.com with: {DEMO_PASSWORD}")
