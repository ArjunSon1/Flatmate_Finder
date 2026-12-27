from contextlib import suppress

from fastapi import APIRouter, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse

from app.admin.dependencies import AdminUser
from app.core.database import DbSession, RecordId
from app.core.forms import FormError, TextFields, validate_form
from app.core.templating import redirect_to, templates
from app.integrations.id_store import IdStoreError
from app.verification.forms import RejectionForm
from app.verification.repository import list_undeleted_files, list_waiting_for_decision
from app.verification.review import AlreadyDecided, IdReviewDep

QUEUE = "/admin/verifications"

router = APIRouter(prefix=QUEUE, default_response_class=HTMLResponse)


@router.get("")
def show_queue(
    request: Request, session: DbSession, admin: AdminUser, problem: str = ""
) -> Response:
    context = {
        "waiting": list_waiting_for_decision(session),
        "undeleted": list_undeleted_files(session),
        "is_reason_missing": problem == "reason",
    }
    return templates.TemplateResponse(request, "admin/verifications.html", context)


@router.get("/{verification_id}/file")
def show_id_file(verification_id: RecordId, review: IdReviewDep) -> Response:
    """Sends the file through the app, so no link exists that works without an admin login."""
    try:
        content = review.read_file(verification_id)
    except IdStoreError as error:
        raise _storage_problem() from error
    return Response(content, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.post("/{verification_id}/approve")
def approve(verification_id: RecordId, review: IdReviewDep) -> Response:
    # A double click, or another admin was faster. The queue shows the result.
    with suppress(AlreadyDecided):
        review.approve(verification_id)
    return redirect_to(QUEUE)


@router.post("/{verification_id}/reject")
def reject(verification_id: RecordId, review: IdReviewDep, fields: TextFields) -> Response:
    try:
        form = validate_form(RejectionForm, fields)
    except FormError:
        return redirect_to(f"{QUEUE}?problem=reason")
    with suppress(AlreadyDecided):
        review.reject(verification_id, form.reason)
    return redirect_to(QUEUE)


@router.post("/{verification_id}/delete-file")
def retry_file_deletion(verification_id: RecordId, review: IdReviewDep) -> Response:
    try:
        review.retry_file_deletion(verification_id)
    except IdStoreError as error:
        raise _storage_problem() from error
    return redirect_to(QUEUE)


def _storage_problem() -> HTTPException:
    return HTTPException(status.HTTP_502_BAD_GATEWAY, "ID storage is not answering. Try later.")
