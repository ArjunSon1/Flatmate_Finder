from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.database import DbSession, RecordId
from app.core.error_pages import NotFound
from app.core.templating import templates
from app.profiles.dependencies import CurrentMember, Member
from app.profiles.models import Profile
from app.requests.repository import are_connected
from app.search.repository import has_visible_room

router = APIRouter(default_response_class=HTMLResponse)


@router.get("/members/{user_id}")
def show_member(
    user_id: RecordId, request: Request, session: DbSession, viewer: CurrentMember
) -> Response:
    profile = session.get(Profile, user_id)
    if profile is None or not _can_see(session, viewer, user_id):
        raise NotFound
    return templates.TemplateResponse(request, "profiles/member.html", {"profile": profile})


def _can_see(session: Session, viewer: Member, user_id: int) -> bool:
    """Needs a reason to look. Otherwise anyone could count through every member's profile."""
    return (
        user_id == viewer.user.id
        or has_visible_room(session, viewer, user_id)
        or are_connected(session, viewer.user.id, user_id)
    )
