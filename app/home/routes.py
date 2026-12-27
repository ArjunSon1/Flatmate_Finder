from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse

from app.auth.dependencies import VerifiedUser
from app.core.database import DbSession
from app.core.templating import templates
from app.listings.repository import list_own_listings
from app.profiles.repository import find_lifestyle, find_profile
from app.requests.models import RequestStatus
from app.requests.repository import list_received, list_sent
from app.verification.service import is_upload_open

router = APIRouter()


@router.get("/home", response_class=HTMLResponse)
def show_home(request: Request, session: DbSession, user: VerifiedUser) -> Response:
    context = {
        "has_profile": find_profile(session, user) is not None,
        "has_lifestyle": find_lifestyle(session, user) is not None,
        "is_id_upload_open": is_upload_open(),
        "listings": list_own_listings(session, user),
        # Requests for an expired room are closed as soon as someone opens the requests page.
        "to_answer": [
            received
            for received in list_received(session, user)
            if received.status is RequestStatus.PENDING and received.listing.is_live
        ],
        "waiting": [
            sent
            for sent in list_sent(session, user)
            if sent.status is RequestStatus.PENDING and sent.listing.is_live
        ],
    }
    return templates.TemplateResponse(request, "home.html", context)
