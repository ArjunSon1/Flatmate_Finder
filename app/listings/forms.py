from datetime import date
from typing import Annotated

from pydantic import Field, field_validator

from app.core.database import RecordId
from app.core.forms import TrimmedForm
from app.listings.models import Amenity, FlatType, Furnishing, RoomType
from app.profiles.forms import MAX_AGE, MAX_RENT, MIN_AGE, Rupees
from app.profiles.models import Gender, GenderPreference, Occupation


class ListingForm(TrimmedForm):
    title: Annotated[str, Field(min_length=1, max_length=100)]
    locality_id: RecordId
    address: Annotated[str, Field(min_length=1, max_length=300)]
    rent: Annotated[int, Field(ge=1, le=MAX_RENT)]
    deposit: Rupees
    maintenance: Rupees
    available_from: date
    room_type: RoomType
    flat_type: FlatType
    furnishing: Furnishing
    amenities: list[Amenity]
    house_rules: Annotated[str, Field(min_length=1, max_length=1000)]
    gender_preference: GenderPreference


class ResidentForm(TrimmedForm):
    first_name: Annotated[str, Field(min_length=1, max_length=50)]
    age: Annotated[int, Field(ge=MIN_AGE, le=MAX_AGE)]
    gender: Gender
    occupation: Occupation
    consent: str

    @field_validator("consent")
    @classmethod
    def require_consent(cls, value: str) -> str:
        if value != "yes":
            raise ValueError("Ask this person first, then tick the box.")
        return value
