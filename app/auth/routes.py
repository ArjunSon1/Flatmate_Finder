from typing import Annotated

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.auth import accounts, otp
from app.auth.dependencies import OptionalUser
from app.auth.email_otp import EmailOtpSender
from app.auth.forms import LoginForm, SignupForm
from app.auth.login_sessions import end_login, start_login
from app.auth.models import User
from app.auth.return_page import redirect_to_return_page, remember_return_page
from app.core.database import DbSession
from app.core.forms import FormError, TextFields, validate_form
from app.core.rate_limits import RateLimitExceeded
from app.core.templating import redirect_to, render_invalid_form, templates
from app.integrations.email import EmailDeliveryError, EmailSender, EmailSenderDep

router = APIRouter(default_response_class=HTMLResponse)

NextPage = Annotated[str, Query(alias="next")]

SIGNUP_MESSAGES: dict[type[accounts.SignupRejected], dict[str, str]] = {
    accounts.WrongInviteCode: {"invite_code": "This invite code is not right."},
    accounts.EmailAlreadyRegistered: {
        "email": "This email already has an account. Log in instead."
    },
    accounts.PhoneAlreadyRegistered: {"phone": "This phone number already has an account."},
}


@router.get("/signup")
def show_signup(request: Request, user: OptionalUser, next_page: NextPage = "") -> Response:
    if user:
        return redirect_to("/")
    return _render_entry_page(request, "auth/signup.html", next_page)


@router.post("/signup")
def sign_up(
    request: Request, session: DbSession, email_sender: EmailSenderDep, fields: TextFields
) -> Response:
    try:
        form = validate_form(SignupForm, fields)
        user = accounts.create_account(session, form, _find_visitor_address(request))
    except FormError as error:
        return render_invalid_form(request, "auth/signup.html", fields, error.messages)
    except accounts.SignupRejected as error:
        messages = SIGNUP_MESSAGES[type(error)]
        return render_invalid_form(request, "auth/signup.html", fields, messages)
    except RateLimitExceeded:
        messages = {"form": "Too many new accounts just now. Try again in an hour."}
        return render_invalid_form(request, "auth/signup.html", fields, messages)

    code_was_sent = _send_first_code(session, email_sender, user)
    response = redirect_to("/verify-email" if code_was_sent else "/verify-email?email=failed")
    start_login(session, response, user)
    return response


def _find_visitor_address(request: Request) -> str:
    """On Render, Cloudflare sets this header itself. A visitor can fake X-Forwarded-For."""
    address = request.headers.get("cf-connecting-ip")
    if not address and request.client:
        address = request.client.host
    # No longer than an IPv6 address, so a made-up value cannot overflow the counter's key.
    return (address or "unknown")[:45]


def _send_first_code(session: Session, email_sender: EmailSender, user: User) -> bool:
    """The account exists by now, so a failed email must not lose the signup."""
    try:
        otp.send_new_code(session, EmailOtpSender(session, email_sender), user)
    except EmailDeliveryError:
        return False
    return True


@router.get("/login")
def show_login(request: Request, user: OptionalUser, next_page: NextPage = "") -> Response:
    if user:
        return redirect_to("/")
    return _render_entry_page(request, "auth/login.html", next_page)


@router.post("/login")
def log_in(request: Request, session: DbSession, fields: TextFields) -> Response:
    try:
        user = accounts.check_login(session, validate_form(LoginForm, fields))
    except FormError as error:
        return render_invalid_form(request, "auth/login.html", fields, error.messages)
    except accounts.WrongLogin:
        messages = {"form": "The email or password is not right."}
        return render_invalid_form(request, "auth/login.html", fields, messages)
    except RateLimitExceeded:
        messages = {"form": "Too many attempts. Try again in 15 minutes."}
        return render_invalid_form(request, "auth/login.html", fields, messages)

    if user.has_verified_email:
        response = redirect_to_return_page(request)
    else:
        response = redirect_to("/verify-email")
    start_login(session, response, user)
    return response


@router.post("/logout")
def log_out(request: Request, session: DbSession) -> Response:
    response = redirect_to("/")
    end_login(session, request, response)
    return response


def _render_entry_page(request: Request, template: str, next_page: str) -> Response:
    response = templates.TemplateResponse(request, template, {"fields": {}, "messages": {}})
    remember_return_page(response, next_page)
    return response
