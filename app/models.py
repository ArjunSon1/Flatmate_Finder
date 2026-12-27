"""Imports every model, so Alembic and SQLAlchemy see all tables."""

from app.auth.models import LoginSession, OtpCode, User
from app.core.database import Base
from app.core.rate_limits import RateLimitCounter
from app.listings.models import Listing, ListingPhoto, ListingResident
from app.locations.models import City, Locality
from app.matching.models import FactorWeight
from app.notifications.models import NotificationLog
from app.profiles.models import LifestylePreferences, Profile
from app.verification.models import IdVerification

__all__ = [
    "Base",
    "City",
    "FactorWeight",
    "IdVerification",
    "LifestylePreferences",
    "Listing",
    "ListingPhoto",
    "ListingResident",
    "Locality",
    "LoginSession",
    "NotificationLog",
    "OtpCode",
    "Profile",
    "RateLimitCounter",
    "User",
]
