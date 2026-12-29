from collections.abc import Mapping
from typing import Any

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.auth.dependencies import VerifiedUser
from app.auth.models import User
from app.core.database import DbSession
from app.core.forms import FormError, SubmittedForm
from app.core.templating import redirect_to, templates
from app.integrations.image_store import ImageStoreDep
from app.locations.repository import list_active_cities
from app.profiles import models, service
from app.profiles.repository import find_lifestyle, find_profile

router = APIRouter(default_response_class=HTMLResponse)


@router.get("/profile")
def show_profile_form(request: Request, session: DbSession, user: VerifiedUser) -> Response:
    fields = service.profile_fields(user, find_profile(session, user))
    return _render_profile_form(request, session, user, fields)


@router.post("/profile")
def save_profile(
    request: Request,
    session: DbSession,
    user: VerifiedUser,
    store: ImageStoreDep,
    submission: SubmittedForm,
) -> Response:
    try:
        service.save_profile(session, store, user, submission)
    except FormError as error:
        fields = submission.fields_with_choices("languages")
        return _render_profile_form(request, session, user, fields, error.messages)
    if find_lifestyle(session, user) is None:
        return redirect_to("/lifestyle?saved=profile")
    return redirect_to("/profile?saved=changes")


def _render_profile_form(
    request: Request,
    session: Session,
    user: User,
    fields: Mapping[str, Any],
    messages: Mapping[str, str] | None = None,
) -> Response:
    context = {
        "fields": fields,
        "messages": messages or {},
        "options": models,
        "profile": find_profile(session, user),
        "is_locked": service.has_locked_identity(user),
    }
    return templates.TemplateResponse(
        request, "profiles/profile_form.html", context, status_code=_status_for(messages)
    )


@router.get("/lifestyle")
def show_lifestyle_form(request: Request, session: DbSession, user: VerifiedUser) -> Response:
    fields = service.lifestyle_fields(find_lifestyle(session, user))
    return _render_lifestyle_form(request, session, fields)


@router.post("/lifestyle")
def save_lifestyle(
    request: Request, session: DbSession, user: VerifiedUser, submission: SubmittedForm
) -> Response:
    is_first_time = find_lifestyle(session, user) is None
    try:
        service.save_lifestyle(session, user, submission)
    except FormError as error:
        fields = submission.fields_with_choices("locality_ids")
        return _render_lifestyle_form(request, session, fields, error.messages)
    return redirect_to("/home?saved=changes" if is_first_time else "/lifestyle?saved=changes")


def _render_lifestyle_form(
    request: Request,
    session: Session,
    fields: Mapping[str, Any],
    messages: Mapping[str, str] | None = None,
) -> Response:
    context = {
        "fields": fields,
        "messages": messages or {},
        "options": models,
        "cities": list_active_cities(session),
    }
    return templates.TemplateResponse(
        request, "profiles/lifestyle_form.html", context, status_code=_status_for(messages)
    )


def _status_for(messages: Mapping[str, str] | None) -> int:
    return status.HTTP_422_UNPROCESSABLE_CONTENT if messages else status.HTTP_200_OK
