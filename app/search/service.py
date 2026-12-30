from dataclasses import dataclass
from datetime import datetime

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
# Above any match percentage.
UNSCORED_RANK = 101


@dataclass(frozen=True)
class ScoredRoom:
    room: Room
    # None for a guest, who has no answers to compare with, and for a member's own room.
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

    def match_for(room: Room) -> Match | None:
        if room.listing.lister_id == seeker.user.id:
            return None
        return calculate_match(seeker.lifestyle, room.lister_lifestyle, weights)

    return [ScoredRoom(room, match_for(room)) for room in rooms]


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
    """A room without a score is the member's own and comes first.

    For a guest that is every room, so their best matches are simply the newest ones.
    """
    return scored.match.percent if scored.match else UNSCORED_RANK


def _listed_at(scored: ScoredRoom) -> datetime:
    return scored.listing.listed_at or scored.listing.created_at


def get_room(session: Session, seeker: Member | None, listing_id: int) -> ScoredRoom:
    room = repository.find_room(session, seeker, listing_id)
    if room is None:
        raise NotFound
    return _score(session, seeker, [room])[0]
