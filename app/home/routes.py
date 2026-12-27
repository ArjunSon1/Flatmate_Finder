from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse

from app.auth.dependencies import VerifiedUser
from app.core.database import DbSession
from app.core.templating import templates
from app.profiles.repository import find_lifestyle, find_profile
from app.verification.service import is_upload_open

router = APIRouter()


@router.get("/home", response_class=HTMLResponse)
def show_home(request: Request, session: DbSession, user: VerifiedUser) -> Response:
    context = {
        "has_profile": find_profile(session, user) is not None,
        "has_lifestyle": find_lifestyle(session, user) is not None,
        "is_id_upload_open": is_upload_open(),
    }
    return templates.TemplateResponse(request, "home.html", context)
