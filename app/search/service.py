from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.error_pages import NotFound
from app.listings.models import Listing
from app.matching.repository import load_weights
from app.matching.score import Match, calculate_match
from app.profiles.dependencies import Member
from app.search import repository
from app.search.forms import SearchForm, Sort
from app.search.repository import Room

PAGE_SIZE = 20


@dataclass(frozen=True)
class ScoredRoom:
    room: Room
    # None for a guest, who has no answers to compare with.
    match: Match | None

    @property
    def listing(self) -> Listing:
        return self.room.listing


@dataclass(frozen=True)
class ResultPage:
    rooms: list[ScoredRoom]
    total: int
    number: int

    @property
    def has_next(self) -> bool:
        return self.number * PAGE_SIZE < self.total


def search_rooms(session: Session, seeker: Member | None, form: SearchForm) -> ResultPage:
    """Scores in Python after the database applied the deal-breakers.

    That is fine for hundreds of rooms in a city, but not for tens of thousands.
    """
    rooms = _score(session, seeker, repository.list_rooms(session, seeker, form))
    ordered = _sort(rooms, form.sort)
    first = (form.page - 1) * PAGE_SIZE
    return ResultPage(ordered[first : first + PAGE_SIZE], len(ordered), form.page)


def _score(session: Session, seeker: Member | None, rooms: list[Room]) -> list[ScoredRoom]:
    if seeker is None:
        return [ScoredRoom(room, None) for room in rooms]
    weights = load_weights(session)
    return [
        ScoredRoom(room, calculate_match(seeker.lifestyle, room.lister_lifestyle, weights))
        for room in rooms
    ]


def _sort(rooms: list[ScoredRoom], sort: Sort) -> list[ScoredRoom]:
    """Newest first breaks ties, because Python's sort keeps the earlier order for equals."""
    newest_first = sorted(rooms, key=_listed_at, reverse=True)
    match sort:
        case Sort.NEWEST:
            return newest_first
        case Sort.LOWEST_RENT:
            return sorted(newest_first, key=lambda scored: scored.listing.rent)
        case Sort.BEST_MATCH:
            return sorted(newest_first, key=_match_percent, reverse=True)


def _match_percent(scored: ScoredRoom) -> int:
    """All zero for a guest, so their best matches are simply the newest rooms."""
    return scored.match.percent if scored.match else 0


def _listed_at(scored: ScoredRoom) -> datetime:
    return scored.listing.listed_at or scored.listing.created_at


def get_room(session: Session, seeker: Member, listing_id: int) -> ScoredRoom:
    room = repository.find_room(session, seeker, listing_id)
    if room is None:
        raise NotFound
    weights = load_weights(session)
    return ScoredRoom(room, calculate_match(seeker.lifestyle, room.lister_lifestyle, weights))


def default_filters(seeker: Member | None) -> dict[str, Any]:
    """A member's first search uses the room they described. A guest sees every room."""
    if seeker is None:
        return {"locality_ids": [], "amenities": []}
    wishes = seeker.lifestyle
    return {
        "city_id": wishes.city_id,
        "budget_min": wishes.budget_min,
        "budget_max": wishes.budget_max,
        "locality_ids": [locality.id for locality in wishes.localities],
        "amenities": [],
    }
