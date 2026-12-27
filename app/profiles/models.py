from datetime import date
from enum import StrEnum

from sqlalchemy import CheckConstraint, Column, Date, ForeignKey, String, Table
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.auth.models import User
from app.core.clock import today_in_india, years_between
from app.core.database import Base, text_enum
from app.locations.models import City, Locality


class Gender(StrEnum):
    MALE = "male"
    FEMALE = "female"
    OTHER = "other"


class GenderPreference(StrEnum):
    MALE = "male"
    FEMALE = "female"
    ANY = "any"


class Occupation(StrEnum):
    STUDENT = "student"
    WORKING = "working"
    OTHER = "other"


class Language(StrEnum):
    HINDI = "hindi"
    ENGLISH = "english"
    RAJASTHANI = "rajasthani"
    PUNJABI = "punjabi"
    URDU = "urdu"
    BENGALI = "bengali"
    GUJARATI = "gujarati"
    MARATHI = "marathi"
    TAMIL = "tamil"
    TELUGU = "telugu"
    OTHER = "other"


class FoodHabit(StrEnum):
    VEG = "veg"
    NON_VEG = "non_veg"
    EGGETARIAN = "eggetarian"


class Smoking(StrEnum):
    YES = "yes"
    NO = "no"
    OUTSIDE_ONLY = "outside_only"


class Drinking(StrEnum):
    YES = "yes"
    NO = "no"
    OCCASIONALLY = "occasionally"


class SleepSchedule(StrEnum):
    EARLY_BIRD = "early_bird"
    NIGHT_OWL = "night_owl"


class GuestRule(StrEnum):
    OK = "ok"
    NOT_OK = "not_ok"


class PetRule(StrEnum):
    HAVE_PETS = "have_pets"
    OK_WITH_PETS = "ok_with_pets"
    NOT_OK = "not_ok"


class Profile(Base):
    __tablename__ = "profiles"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    date_of_birth: Mapped[date] = mapped_column(Date)
    gender: Mapped[Gender] = mapped_column(text_enum(Gender))
    occupation: Mapped[Occupation] = mapped_column(text_enum(Occupation))
    workplace: Mapped[str] = mapped_column(String(100))
    hometown: Mapped[str] = mapped_column(String(80))
    languages: Mapped[list[str]] = mapped_column(ARRAY(String(30)))
    bio: Mapped[str] = mapped_column(String(500))
    photo_key: Mapped[str] = mapped_column(String(100))

    user: Mapped[User] = relationship()

    @property
    def age(self) -> int:
        return years_between(self.date_of_birth, today_in_india())


preferred_localities = Table(
    "preferred_localities",
    Base.metadata,
    Column(
        "user_id",
        ForeignKey("lifestyle_preferences.user_id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("locality_id", ForeignKey("localities.id"), primary_key=True),
)


class LifestylePreferences(Base):
    __tablename__ = "lifestyle_preferences"
    __table_args__ = (CheckConstraint("cleanliness BETWEEN 1 AND 5", name="cleanliness_range"),)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    food: Mapped[FoodHabit] = mapped_column(text_enum(FoodHabit))
    smoking: Mapped[Smoking] = mapped_column(text_enum(Smoking))
    drinking: Mapped[Drinking] = mapped_column(text_enum(Drinking))
    sleep: Mapped[SleepSchedule] = mapped_column(text_enum(SleepSchedule))
    cleanliness: Mapped[int]
    guests: Mapped[GuestRule] = mapped_column(text_enum(GuestRule))
    pets: Mapped[PetRule] = mapped_column(text_enum(PetRule))
    preferred_gender: Mapped[GenderPreference] = mapped_column(text_enum(GenderPreference))
    budget_min: Mapped[int]
    budget_max: Mapped[int]
    city_id: Mapped[int] = mapped_column(ForeignKey("cities.id"))

    city: Mapped[City] = relationship()
    localities: Mapped[list[Locality]] = relationship(
        secondary=preferred_localities, order_by=Locality.name
    )
