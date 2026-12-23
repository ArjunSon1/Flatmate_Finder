from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import City
from scripts.seed_locations import LOCATIONS, seed_locations


def _saved_locations(session: Session) -> dict[str, list[str]]:
    cities = session.scalars(select(City))
    return {city.name: sorted(locality.name for locality in city.localities) for city in cities}


def test_seed_adds_every_location(session: Session) -> None:
    seed_locations(session)
    assert _saved_locations(session) == LOCATIONS


def test_seed_can_run_twice_without_duplicates(session: Session) -> None:
    seed_locations(session)
    seed_locations(session)
    assert _saved_locations(session) == LOCATIONS


def test_seed_completes_a_half_filled_city(session: Session) -> None:
    session.add(City(name="Jaipur"))
    session.commit()

    seed_locations(session)

    assert _saved_locations(session) == LOCATIONS
