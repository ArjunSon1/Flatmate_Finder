import pytest

from app.matching.models import Factor
from app.matching.score import Match, calculate_match
from app.profiles.models import (
    Drinking,
    FoodHabit,
    GuestRule,
    LifestylePreferences,
    PetRule,
    SleepSchedule,
    Smoking,
)

WEIGHTS = {
    Factor.FOOD: 20,
    Factor.SMOKING: 20,
    Factor.DRINKING: 15,
    Factor.SLEEP: 15,
    Factor.CLEANLINESS: 15,
    Factor.GUESTS: 10,
    Factor.PETS: 5,
}


def _answers(**changes: object) -> LifestylePreferences:
    answers = {
        "food": FoodHabit.VEG,
        "smoking": Smoking.NO,
        "drinking": Drinking.NO,
        "sleep": SleepSchedule.NIGHT_OWL,
        "cleanliness": 4,
        "guests": GuestRule.OK,
        "pets": PetRule.OK_WITH_PETS,
    }
    return LifestylePreferences(**{**answers, **changes})


def _match(seeker: dict[str, object], lister: dict[str, object]) -> Match:
    return calculate_match(_answers(**seeker), _answers(**lister), WEIGHTS)


def _points(match: Match, factor: Factor) -> str:
    return next(result.points for result in match.results if result.factor is factor)


def test_example_from_the_requirements_gives_88_percent() -> None:
    match = _match({"drinking": Drinking.OCCASIONALLY}, {"cleanliness": 3})
    assert [result.points for result in match.results] == ["20", "20", "7.5", "15", "10", "10", "5"]
    assert match.percent == 88


def test_same_answers_give_100_percent() -> None:
    assert _match({}, {}).percent == 100


def test_opposite_answers_give_0_percent() -> None:
    opposite = {
        "food": FoodHabit.NON_VEG,
        "smoking": Smoking.YES,
        "drinking": Drinking.YES,
        "sleep": SleepSchedule.EARLY_BIRD,
        "cleanliness": 1,
        "guests": GuestRule.NOT_OK,
        "pets": PetRule.NOT_OK,
    }
    assert _match({"pets": PetRule.HAVE_PETS}, opposite).percent == 0


@pytest.mark.parametrize(
    ("factor", "seeker", "lister", "points"),
    [
        (Factor.FOOD, FoodHabit.EGGETARIAN, FoodHabit.EGGETARIAN, "20"),
        (Factor.FOOD, FoodHabit.EGGETARIAN, FoodHabit.VEG, "10"),
        (Factor.FOOD, FoodHabit.EGGETARIAN, FoodHabit.NON_VEG, "10"),
        (Factor.FOOD, FoodHabit.VEG, FoodHabit.NON_VEG, "0"),
        (Factor.SMOKING, Smoking.OUTSIDE_ONLY, Smoking.YES, "10"),
        (Factor.SMOKING, Smoking.OUTSIDE_ONLY, Smoking.NO, "10"),
        (Factor.SMOKING, Smoking.YES, Smoking.NO, "0"),
        (Factor.DRINKING, Drinking.OCCASIONALLY, Drinking.YES, "7.5"),
        (Factor.DRINKING, Drinking.YES, Drinking.NO, "0"),
        (Factor.SLEEP, SleepSchedule.EARLY_BIRD, SleepSchedule.NIGHT_OWL, "0"),
        (Factor.CLEANLINESS, 5, 4, "10"),
        (Factor.CLEANLINESS, 5, 3, "5"),
        (Factor.CLEANLINESS, 5, 2, "0"),
        (Factor.CLEANLINESS, 5, 1, "0"),
        (Factor.GUESTS, GuestRule.OK, GuestRule.NOT_OK, "0"),
        (Factor.PETS, PetRule.HAVE_PETS, PetRule.NOT_OK, "0"),
        (Factor.PETS, PetRule.HAVE_PETS, PetRule.OK_WITH_PETS, "5"),
        (Factor.PETS, PetRule.HAVE_PETS, PetRule.HAVE_PETS, "5"),
        (Factor.PETS, PetRule.OK_WITH_PETS, PetRule.NOT_OK, "5"),
    ],
)
def test_points_for_each_pair_count_both_ways(
    factor: Factor, seeker: object, lister: object, points: str
) -> None:
    name = factor.value
    assert _points(_match({name: seeker}, {name: lister}), factor) == points
    assert _points(_match({name: lister}, {name: seeker}), factor) == points


def test_score_is_a_percentage_of_whatever_the_weights_add_up_to() -> None:
    weights = dict.fromkeys(Factor, 1)
    match = calculate_match(_answers(), _answers(food=FoodHabit.NON_VEG), weights)
    assert match.percent == 86


def test_explanations_name_what_differs() -> None:
    match = _match({"cleanliness": 5}, {"food": FoodHabit.NON_VEG})
    texts = [result.explanation for result in match.results]
    assert "Food habits differ" in texts
    assert "Cleanliness levels differ slightly" in texts
    assert "Smoking habits fit together" in texts
