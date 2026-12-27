from datetime import date
from typing import Annotated

from pydantic import Field, ValidationInfo, field_validator

from app.auth.forms import FullName
from app.core.clock import today_in_india, years_between
from app.core.database import RecordId
from app.core.forms import TrimmedForm
from app.profiles.models import (
    Drinking,
    FoodHabit,
    Gender,
    GenderPreference,
    GuestRule,
    Language,
    Occupation,
    PetRule,
    SleepSchedule,
    Smoking,
)

MIN_AGE = 18
MAX_AGE = 100
MAX_RENT = 1_000_000

Rupees = Annotated[int, Field(ge=0, le=MAX_RENT)]


class ProfileForm(TrimmedForm):
    full_name: FullName
    date_of_birth: date
    gender: Gender
    occupation: Occupation
    workplace: Annotated[str, Field(min_length=1, max_length=100)]
    hometown: Annotated[str, Field(min_length=1, max_length=80)]
    languages: Annotated[list[Language], Field(min_length=1)]
    bio: Annotated[str, Field(min_length=1, max_length=500)]

    @field_validator("date_of_birth")
    @classmethod
    def check_age(cls, value: date) -> date:
        age = years_between(value, today_in_india())
        if age < MIN_AGE:
            raise ValueError(f"You must be at least {MIN_AGE} years old.")
        if age > MAX_AGE:
            raise ValueError("Check the year.")
        return value


class LifestyleForm(TrimmedForm):
    food: FoodHabit
    smoking: Smoking
    drinking: Drinking
    sleep: SleepSchedule
    cleanliness: Annotated[int, Field(ge=1, le=5)]
    guests: GuestRule
    pets: PetRule
    preferred_gender: GenderPreference
    budget_min: Rupees
    budget_max: Rupees
    city_id: RecordId
    locality_ids: list[RecordId]

    @field_validator("budget_max")
    @classmethod
    def check_budget_order(cls, value: int, info: ValidationInfo) -> int:
        if value < info.data.get("budget_min", 0):
            raise ValueError("The maximum must not be below the minimum.")
        return value
