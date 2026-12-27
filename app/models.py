"""Imports every model, so Alembic and SQLAlchemy see all tables."""

from app.auth.models import LoginSession, OtpCode, User
from app.core.database import Base
from app.core.rate_limits import RateLimitCounter
from app.locations.models import City, Locality
from app.notifications.models import NotificationLog

__all__ = [
    "Base",
    "City",
    "Locality",
    "LoginSession",
    "NotificationLog",
    "OtpCode",
    "RateLimitCounter",
    "User",
]
