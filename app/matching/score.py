"""The compatibility score. Only plain calculation: no database, no web."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction

from app.matching.models import Factor
from app.profiles.models import Drinking, FoodHabit, LifestylePreferences, PetRule, Smoking

FULL = Fraction(1)
HALF = Fraction(1, 2)
NONE = Fraction(0)
SHARE_BY_CLEANLINESS_DIFFERENCE = {0: FULL, 1: Fraction(2, 3), 2: Fraction(1, 3)}

FACTOR_NAMES = {
    Factor.FOOD: "Food habits",
    Factor.SMOKING: "Smoking habits",
    Factor.DRINKING: "Drinking habits",
    Factor.SLEEP: "Sleep schedules",
    Factor.CLEANLINESS: "Cleanliness levels",
    Factor.GUESTS: "Views on overnight guests",
    Factor.PETS: "Views on pets",
}


@dataclass(frozen=True)
class FactorResult:
    factor: Factor
    share: Fraction
    weight: int

    @property
    def points(self) -> str:
        return f"{float(self.share * self.weight):.3g}"

    @property
    def explanation(self) -> str:
        name = FACTOR_NAMES[self.factor]
        if self.share == FULL:
            return f"{name} fit together"
        return f"{name} differ slightly" if self.share else f"{name} differ"


@dataclass(frozen=True)
class Match:
    results: list[FactorResult]

    @property
    def percent(self) -> int:
        total_weight = sum(result.weight for result in self.results)
        if total_weight == 0:
            return 0
        points = sum((result.share * result.weight for result in self.results), NONE)
        # Halves go up. Python's round() would turn 86.5 into 86.
        return int(100 * points / total_weight + HALF)


def calculate_match(
    seeker: LifestylePreferences, lister: LifestylePreferences, weights: Mapping[Factor, int]
) -> Match:
    shares = {
        Factor.FOOD: _share_with_middle(seeker.food, lister.food, FoodHabit.EGGETARIAN),
        Factor.SMOKING: _share_with_middle(seeker.smoking, lister.smoking, Smoking.OUTSIDE_ONLY),
        Factor.DRINKING: _share_with_middle(
            seeker.drinking, lister.drinking, Drinking.OCCASIONALLY
        ),
        Factor.SLEEP: _share_if_same(seeker.sleep, lister.sleep),
        Factor.CLEANLINESS: SHARE_BY_CLEANLINESS_DIFFERENCE.get(
            abs(seeker.cleanliness - lister.cleanliness), NONE
        ),
        Factor.GUESTS: _share_if_same(seeker.guests, lister.guests),
        Factor.PETS: _share_for_pets(seeker.pets, lister.pets),
    }
    return Match([FactorResult(factor, shares[factor], weights[factor]) for factor in Factor])


def _share_if_same(first: StrEnum, second: StrEnum) -> Fraction:
    return FULL if first == second else NONE


def _share_with_middle(first: StrEnum, second: StrEnum, middle: StrEnum) -> Fraction:
    """The middle answer is half compatible with both ends."""
    if first == second:
        return FULL
    return HALF if middle in (first, second) else NONE


def _share_for_pets(first: PetRule, second: PetRule) -> Fraction:
    has_conflict = {first, second} == {PetRule.HAVE_PETS, PetRule.NOT_OK}
    return NONE if has_conflict else FULL
