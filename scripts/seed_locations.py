"""Adds the launch cities and localities. Safe to run again: it only adds what is missing."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_engine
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
    for city_name, localities in LOCATIONS.items():
        city = session.scalar(select(City).where(City.name == city_name))
        if city is None:
            city = City(name=city_name)
            session.add(city)
        existing = {locality.name for locality in city.localities}
        city.localities.extend(Locality(name=name) for name in localities if name not in existing)
    session.commit()


if __name__ == "__main__":
    with Session(get_engine()) as db:
        seed_locations(db)
    print("Cities and localities are ready.")
