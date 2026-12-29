from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.database import DbSession, RecordId
from app.core.error_pages import NotFound
from app.core.forms import TextFields
from app.core.templating import redirect_to, templates
from app.profiles.dependencies import Member, OptionalMember
from app.requests.contact import reveal_contact
from app.requests.service import (
    MAX_MESSAGE_LENGTH,
    InterestRequests,
    InterestRequestsDep,
    RequestRuleBroken,
    find_reason_against_new,
)
from app.search.service import ScoredRoom, get_room

router = APIRouter(default_response_class=HTMLResponse)

# A guest sees every room, so someone can log in to contact one that their answers rule out.
ROOM_NOT_FOR_YOU = (
    "This room is not available to you. It may be taken, "
    "or its flatmate preferences do not match your profile."
)


@router.get("/rooms/{listing_id}")
def show_room(
    listing_id: RecordId, request: Request, session: DbSession, member: OptionalMember
) -> Response:
    """Open to guests. The template shows the people in the flat to members only."""
    reason = member and find_reason_against_new(session, member.user, listing_id)
    context = {
        "scored": _get_room_to_show(session, member, listing_id),
        "is_member": member is not None,
        "reason_against_request": reason,
        "max_message_length": MAX_MESSAGE_LENGTH,
    }
    return templates.TemplateResponse(request, "search/room.html", context)


def _get_room_to_show(session: Session, member: Member | None, listing_id: int) -> ScoredRoom:
    try:
        return get_room(session, member, listing_id)
    except NotFound as error:
        if member is None:
            raise
        raise HTTPException(status.HTTP_404_NOT_FOUND, ROOM_NOT_FOR_YOU) from error


@router.post("/rooms/{listing_id}/request")
def send_request(
    listing_id: RecordId, request: Request, requests: InterestRequestsDep, fields: TextFields
) -> Response:
    try:
        requests.send(listing_id, fields.get("message", ""))
    except RequestRuleBroken as error:
        return _render_requests(request, requests, str(error))
    return redirect_to("/requests")


@router.get("/requests")
def show_requests(request: Request, requests: InterestRequestsDep) -> Response:
    requests.close_stale()
    return _render_requests(request, requests)


@router.post("/requests/{request_id}/accept")
def accept(request_id: RecordId, request: Request, requests: InterestRequestsDep) -> Response:
    try:
        requests.accept(request_id)
    except RequestRuleBroken as error:
        return _render_requests(request, requests, str(error))
    return redirect_to("/requests")


@router.post("/requests/{request_id}/decline")
def decline(request_id: RecordId, request: Request, requests: InterestRequestsDep) -> Response:
    try:
        requests.decline(request_id)
    except RequestRuleBroken as error:
        return _render_requests(request, requests, str(error))
    return redirect_to("/requests")


@router.post("/requests/{request_id}/withdraw")
def withdraw(request_id: RecordId, request: Request, requests: InterestRequestsDep) -> Response:
    try:
        requests.withdraw(request_id)
    except RequestRuleBroken as error:
        return _render_requests(request, requests, str(error))
    return redirect_to("/requests")


def _render_requests(
    request: Request, requests: InterestRequests, problem_text: str = ""
) -> Response:
    context = {
        "received": requests.list_received(),
        "sent": requests.list_sent(),
        "reveal_contact": reveal_contact,
        "problem_text": problem_text,
    }
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT if problem_text else status.HTTP_200_OK
    return templates.TemplateResponse(
        request, "requests/requests.html", context, status_code=status_code
    )
