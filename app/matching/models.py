from enum import StrEnum

from sqlalchemy import CheckConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, text_enum


class Factor(StrEnum):
    FOOD = "food"
    SMOKING = "smoking"
    DRINKING = "drinking"
    SLEEP = "sleep"
    CLEANLINESS = "cleanliness"
    GUESTS = "guests"
    PETS = "pets"


class FactorWeight(Base):
    """How much each factor counts. Change the rows to tune the score without new code."""

    __tablename__ = "matching_config"
    __table_args__ = (CheckConstraint("weight >= 0", name="weight_not_negative"),)

    factor: Mapped[Factor] = mapped_column(text_enum(Factor), primary_key=True)
    weight: Mapped[int]
