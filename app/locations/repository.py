from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.locations.models import City


def list_active_cities(session: Session) -> Sequence[City]:
    return session.scalars(select(City).where(City.is_active).order_by(City.name)).all()


def find_city_by_name(session: Session, name: str) -> City | None:
    return session.scalar(select(City).where(City.name == name))


def find_active_city(session: Session, city_id: int) -> City | None:
    return session.scalar(select(City).where(City.id == city_id, City.is_active))
