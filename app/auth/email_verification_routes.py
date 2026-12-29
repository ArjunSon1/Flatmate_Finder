from collections.abc import Mapping

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import HTMLResponse

from app.auth import accounts, otp
from app.auth.dependencies import LoggedInUser
from app.auth.email_otp import EmailOtpSender
from app.auth.return_page import redirect_to_return_page
from app.core.database import DbSession
from app.core.forms import TextFields
from app.core.rate_limits import RateLimitExceeded
from app.core.templating import redirect_to, templates
from app.integrations.email import EmailDeliveryError, EmailSenderDep

router = APIRouter(prefix="/verify-email", default_response_class=HTMLResponse)

EMAIL_FAILED = "We could not send the email. Wait a minute, then ask for a new code."


@router.get("")
def show_email_verification(request: Request, user: LoggedInUser, email: str = "") -> Response:
    if user.has_verified_email:
        return redirect_to("/")
    return _render(request, {"resend": EMAIL_FAILED} if email == "failed" else {})


@router.post("")
def verify_email(
    request: Request, session: DbSession, user: LoggedInUser, fields: TextFields
) -> Response:
    if user.has_verified_email:
        return redirect_to("/")
    try:
        accounts.verify_email(session, user, fields.get("code", "").strip())
    except otp.WrongCode:
        return _render_problem(request, {"code": "This code is not right. Check the email."})
    except otp.CodeExpired:
        return _render_problem(request, {"code": "This code no longer works. Ask for a new one."})
    return redirect_to_return_page(request)


@router.post("/resend")
def resend_code(
    request: Request, session: DbSession, user: LoggedInUser, email_sender: EmailSenderDep
) -> Response:
    if user.has_verified_email:
        return redirect_to("/")
    try:
        otp.send_new_code(session, EmailOtpSender(session, email_sender), user)
    except otp.CodeRequestedTooSoon:
        return _render_problem(request, {"resend": "Wait a minute before asking again."})
    except RateLimitExceeded:
        return _render_problem(request, {"resend": "Too many codes. Try again in an hour."})
    except EmailDeliveryError:
        return _render_problem(request, {"resend": EMAIL_FAILED})
    return redirect_to("/verify-email")


def _render_problem(request: Request, messages: Mapping[str, str]) -> Response:
    return _render(request, messages, status.HTTP_422_UNPROCESSABLE_CONTENT)


def _render(
    request: Request, messages: Mapping[str, str], status_code: int = status.HTTP_200_OK
) -> Response:
    return templates.TemplateResponse(
        request, "auth/verify_email.html", {"messages": messages}, status_code=status_code
    )
