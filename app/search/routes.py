from typing import Any

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import HTMLResponse

from app.core.database import DbSession
from app.core.forms import FormError, validate_form
from app.core.templating import redirect_to, templates
from app.listings import models as listing_options
from app.locations.repository import list_active_cities
from app.profiles.dependencies import Member, OptionalMember
from app.search.forms import SearchForm, Sort
from app.search.service import ResultPage, default_filters, search_rooms

router = APIRouter(default_response_class=HTMLResponse)


@router.get("/")
def show_search(request: Request, session: DbSession, member: OptionalMember) -> Response:
    """The first page for everyone, with or without a login."""
    fields = _read_filters(request, member)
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
        "is_member": member is not None,
        "cities": list_active_cities(session),
        "options": listing_options,
        "sorts": Sort,
    }
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT if messages else status.HTTP_200_OK
    return templates.TemplateResponse(
        request, "search/results.html", context, status_code=status_code
    )


@router.get("/search")
def redirect_old_search(request: Request) -> Response:
    """Keeps links in bookmarks and earlier emails working."""
    query = request.url.query
    return redirect_to(f"/?{query}" if query else "/")


def _read_filters(request: Request, member: Member | None) -> dict[str, Any]:
    """The search form always sends a city, so without one nobody has searched yet."""
    query = request.query_params
    if "city_id" not in query:
        return {**default_filters(member), "page": query.get("page", "")}
    lists = {name: query.getlist(name) for name in ("locality_ids", "amenities")}
    return {**query, **lists}
