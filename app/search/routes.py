from typing import Any

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import HTMLResponse

from app.core.database import DbSession
from app.core.forms import FormError, validate_form
from app.core.templating import templates
from app.listings import models as listing_options
from app.locations.repository import list_active_cities
from app.profiles.dependencies import CurrentMember
from app.search.forms import SearchForm, Sort
from app.search.service import ResultPage, default_filters, get_room, search_rooms

router = APIRouter(default_response_class=HTMLResponse)


@router.get("/search")
def show_search(request: Request, session: DbSession, member: CurrentMember) -> Response:
    fields = _read_filters(request) or default_filters(member)
    results: ResultPage | None = None
    messages: dict[str, str] = {}
    try:
        results = search_rooms(session, member, validate_form(SearchForm, fields))
    except FormError as error:
        messages = error.messages
    context = {
        "fields": fields,
        "messages": messages,
        "results": results,
        "cities": list_active_cities(session),
        "options": listing_options,
        "sorts": Sort,
    }
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT if messages else status.HTTP_200_OK
    return templates.TemplateResponse(
        request, "search/results.html", context, status_code=status_code
    )


def _read_filters(request: Request) -> dict[str, Any]:
    """Empty when someone opens the page without a search."""
    query = request.query_params
    if not query:
        return {}
    lists = {name: query.getlist(name) for name in ("locality_ids", "amenities")}
    return {**query, **lists}


@router.get("/rooms/{listing_id}")
def show_room(
    listing_id: int, request: Request, session: DbSession, member: CurrentMember
) -> Response:
    context = {"scored": get_room(session, member, listing_id)}
    return templates.TemplateResponse(request, "search/room.html", context)
