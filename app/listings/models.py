from datetime import date, datetime, timedelta
from enum import StrEnum
from math import ceil

from sqlalchemy import Date, DateTime, ForeignKey, String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.auth.models import User
from app.core.clock import utc_now
from app.core.database import Base, text_enum
from app.locations.models import Locality
from app.profiles.models import Gender, GenderPreference, Occupation


class RoomType(StrEnum):
    PRIVATE = "private"
    SHARED = "shared"


class FlatType(StrEnum):
    ONE_BHK = "1_bhk"
    TWO_BHK = "2_bhk"
    THREE_BHK = "3_bhk"
    FOUR_PLUS_BHK = "4_plus_bhk"


class Furnishing(StrEnum):
    UNFURNISHED = "unfurnished"
    SEMI_FURNISHED = "semi_furnished"
    FULLY_FURNISHED = "fully_furnished"


class Amenity(StrEnum):
    WIFI = "wifi"
    AC = "ac"
    WASHING_MACHINE = "washing_machine"
    PARKING = "parking"
    COOK = "cook"
    MAID = "maid"
    OTHER = "other"


class ListingStatus(StrEnum):
    """Expiry is not here: nothing runs at that moment, so it is worked out from the date."""

    DRAFT = "draft"
    ACTIVE = "active"
    FILLED = "filled"
    DELETED = "deleted"


class Listing(Base):
    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(primary_key=True)
    lister_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    status: Mapped[ListingStatus] = mapped_column(
        text_enum(ListingStatus), default=ListingStatus.DRAFT
    )
    title: Mapped[str] = mapped_column(String(100))
    locality_id: Mapped[int] = mapped_column(ForeignKey("localities.id"), index=True)
    # Private. Only the owner and accepted seekers may see it.
    address: Mapped[str] = mapped_column(String(300))
    rent: Mapped[int]
    deposit: Mapped[int]
    maintenance: Mapped[int]
    available_from: Mapped[date] = mapped_column(Date)
    room_type: Mapped[RoomType] = mapped_column(text_enum(RoomType))
    flat_type: Mapped[FlatType] = mapped_column(text_enum(FlatType))
    furnishing: Mapped[Furnishing] = mapped_column(text_enum(Furnishing))
    amenities: Mapped[list[str]] = mapped_column(ARRAY(String(30)))
    house_rules: Mapped[str] = mapped_column(String(1000))
    gender_preference: Mapped[GenderPreference] = mapped_column(text_enum(GenderPreference))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    # Set again on every renewal, so renewed listings count as new.
    listed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    lister: Mapped[User] = relationship()
    locality: Mapped[Locality] = relationship()
    photos: Mapped[list["ListingPhoto"]] = relationship(
        order_by="ListingPhoto.id", cascade="all, delete-orphan"
    )
    residents: Mapped[list["ListingResident"]] = relationship(
        order_by="ListingResident.id", cascade="all, delete-orphan"
    )

    @property
    def is_expired(self) -> bool:
        return (
            self.status is ListingStatus.ACTIVE
            and self.expires_at is not None
            and self.expires_at <= utc_now()
        )

    @property
    def is_live(self) -> bool:
        return self.status is ListingStatus.ACTIVE and not self.is_expired

    @property
    def shown_status(self) -> str:
        return "expired" if self.is_expired else self.status.value

    @property
    def days_left(self) -> int:
        """Counts the last, partly used day too."""
        if not self.is_live or self.expires_at is None:
            return 0
        return ceil((self.expires_at - utc_now()) / timedelta(days=1))


class ListingPhoto(Base):
    __tablename__ = "listing_photos"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(
        ForeignKey("listings.id", ondelete="CASCADE"), index=True
    )
    photo_key: Mapped[str] = mapped_column(String(100))


class ListingResident(Base):
    """Someone who lives in the flat besides the lister, whose own profile is shown instead."""

    __tablename__ = "listing_residents"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(
        ForeignKey("listings.id", ondelete="CASCADE"), index=True
    )
    first_name: Mapped[str] = mapped_column(String(50))
    age: Mapped[int]
    gender: Mapped[Gender] = mapped_column(text_enum(Gender))
    occupation: Mapped[Occupation] = mapped_column(text_enum(Occupation))
    photo_key: Mapped[str] = mapped_column(String(100))
