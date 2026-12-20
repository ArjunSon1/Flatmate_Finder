"""Adds the launch cities and localities. Safe to run again: it only adds what is missing."""

from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.locations.repository import find_city_by_name
from app.models import City, Locality

LOCATIONS = {
    "Delhi": [
        "Dwarka",
        "Hauz Khas",
        "Karol Bagh",
        "Lajpat Nagar",
        "Laxmi Nagar",
        "Mukherjee Nagar",
        "Rohini",
        "Saket",
    ],
    "Jaipur": [
        "C-Scheme",
        "Jagatpura",
        "Jhotwara",
        "Malviya Nagar",
        "Mansarovar",
        "Raja Park",
        "Vaishali Nagar",
    ],
}


def seed_locations(session: Session) -> None:
    for city_name, locality_names in LOCATIONS.items():
        city = _find_or_create_city(session, city_name)
        _add_missing_localities(city, locality_names)
    session.commit()


def _find_or_create_city(session: Session, name: str) -> City:
    city = find_city_by_name(session, name)
    if city is None:
        city = City(name=name)
        session.add(city)
    return city


def _add_missing_localities(city: City, names: list[str]) -> None:
    existing_names = {locality.name for locality in city.localities}
    city.localities.extend(Locality(name=name) for name in names if name not in existing_names)


if __name__ == "__main__":
    with Session(get_engine()) as db:
        seed_locations(db)
    print("Cities and localities are ready.")
