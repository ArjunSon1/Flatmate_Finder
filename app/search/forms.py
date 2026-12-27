from enum import StrEnum
from typing import Annotated

from pydantic import BeforeValidator, Field, ValidationInfo, field_validator

from app.core.database import RecordId
from app.core.forms import TrimmedForm
from app.listings.models import Amenity, FlatType, Furnishing, RoomType
from app.profiles.forms import Rupees


class Sort(StrEnum):
    BEST_MATCH = "best_match"
    NEWEST = "newest"
    LOWEST_RENT = "lowest_rent"


def _blank_to_none(value: object) -> object:
    return value or None


class SearchForm(TrimmedForm):
    city_id: RecordId
    locality_ids: list[RecordId]
    budget_min: Rupees
    budget_max: Rupees
    room_type: Annotated[RoomType | None, BeforeValidator(_blank_to_none)]
    flat_type: Annotated[FlatType | None, BeforeValidator(_blank_to_none)]
    furnishing: Annotated[Furnishing | None, BeforeValidator(_blank_to_none)]
    amenities: list[Amenity]
    id_verified_only: Annotated[bool, BeforeValidator(lambda value: value == "yes")]
    sort: Annotated[Sort, BeforeValidator(lambda value: value or Sort.BEST_MATCH)]
    page: Annotated[int, BeforeValidator(lambda value: value or 1), Field(ge=1, le=1000)]

    @field_validator("budget_max")
    @classmethod
    def check_budget_order(cls, value: int, info: ValidationInfo) -> int:
        if value < info.data.get("budget_min", 0):
            raise ValueError("The maximum must not be below the minimum.")
        return value
