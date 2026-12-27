from collections.abc import Mapping

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.database import DbSession
from app.core.forms import FormError, SubmittedForm
from app.core.rate_limits import RateLimitExceeded
from app.core.templating import redirect_to, templates
from app.integrations.id_store import IdStoreDep
from app.profiles.dependencies import CurrentMember, Member
from app.verification import service
from app.verification.repository import find_latest_verification

router = APIRouter(prefix="/verify-id", default_response_class=HTMLResponse)


@router.get("")
def show_id_verification(request: Request, session: DbSession, member: CurrentMember) -> Response:
    return _render(request, session, member, {})


@router.post("")
def upload_id(
    request: Request,
    session: DbSession,
    member: CurrentMember,
    store: IdStoreDep,
    submission: SubmittedForm,
) -> Response:
    if not service.is_upload_open():
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    try:
        service.submit_id(session, store, member.user, submission)
    except FormError as error:
        return _render(request, session, member, error.messages)
    except RateLimitExceeded:
        return _render(request, session, member, {"image": "Too many uploads. Try tomorrow."})
    except service.UploadNotAllowed:
        pass  # A double click. The page below shows the current status.
    return redirect_to("/verify-id")


def _render(
    request: Request, session: Session, member: Member, messages: Mapping[str, str]
) -> Response:
    context = {
        "messages": messages,
        "id_types": service.list_accepted_id_types(),
        "is_upload_open": service.is_upload_open(),
        "verification": find_latest_verification(session, member.user),
    }
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT if messages else status.HTTP_200_OK
    return templates.TemplateResponse(
        request, "verification/id_upload.html", context, status_code=status_code
    )
