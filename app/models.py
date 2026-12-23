"""Imports every model, so Alembic and SQLAlchemy see all tables."""

from app.core.database import Base
from app.locations.models import City, Locality

__all__ = ["Base", "City", "Locality"]
