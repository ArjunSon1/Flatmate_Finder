from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse

from app.auth import accounts
from app.auth.dependencies import LoggedInUser
from app.auth.forms import ChangePasswordForm
from app.auth.login_sessions import start_login
from app.core.database import DbSession
from app.core.forms import FormError, TextFields, validate_form
from app.core.rate_limits import RateLimitExceeded
from app.core.templating import redirect_to, render_invalid_form, templates

router = APIRouter(prefix="/change-password", default_response_class=HTMLResponse)

TEMPLATE = "auth/change_password.html"


@router.get("")
def show_change_password(request: Request, user: LoggedInUser) -> Response:
    return templates.TemplateResponse(request, TEMPLATE, {"messages": {}})


@router.post("")
def change_password(
    request: Request, session: DbSession, user: LoggedInUser, fields: TextFields
) -> Response:
    try:
        accounts.change_password(session, user, validate_form(ChangePasswordForm, fields))
    except FormError as error:
        return render_invalid_form(request, TEMPLATE, {}, error.messages)
    except accounts.WrongLogin:
        messages = {"current_password": "This password is not right."}
        return render_invalid_form(request, TEMPLATE, {}, messages)
    except RateLimitExceeded:
        messages = {"current_password": "Too many attempts. Try again in 15 minutes."}
        return render_invalid_form(request, TEMPLATE, {}, messages)
    response = redirect_to("/home?saved=password")
    start_login(session, response, user)
    return response
