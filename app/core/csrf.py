"""Stops other sites from submitting our forms.

Every visitor gets a random token in a cookie. Our forms repeat it in a hidden field. Another
site can make the browser send the cookie, but cannot read it to fill in the field.
"""

from collections.abc import Awaitable, Callable

from fastapi import HTTPException, Request, Response, status

from app.core.cookies import read_cookie, set_private_cookie
from app.core.forms import TextFields
from app.core.tokens import is_same_secret, new_token

CSRF_COOKIE = "csrf"
CSRF_FIELD = "csrf_token"
CSRF_COOKIE_SECONDS = 30 * 24 * 60 * 60
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


async def provide_csrf_token(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    existing_token = read_cookie(request, CSRF_COOKIE)
    request.state.csrf_token = existing_token or new_token()
    response = await call_next(request)
    if existing_token is None:
        set_private_cookie(
            response, CSRF_COOKIE, request.state.csrf_token, max_age=CSRF_COOKIE_SECONDS
        )
    return response


def verify_csrf_token(request: Request, fields: TextFields) -> None:
    if request.method in SAFE_METHODS:
        return
    submitted_token = fields.get(CSRF_FIELD, "")
    if not is_same_secret(submitted_token, request.state.csrf_token):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "This form has expired. Go back, reload and try again."
        )
