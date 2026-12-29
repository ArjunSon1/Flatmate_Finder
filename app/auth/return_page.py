"""Brings a guest back to the room they wanted to contact, once they are logged in."""

import re

from fastapi import Request, Response

from app.core.cookies import delete_cookie, read_cookie, set_private_cookie
from app.core.templating import redirect_to

RETURN_COOKIE = "return_to"
RETURN_COOKIE_SECONDS = 30 * 60
# Only room pages, so a crafted link cannot send anyone to another site.
ROOM_PAGE = re.compile(r"/rooms/\d{1,10}", re.ASCII)


def remember_return_page(response: Response, page: str) -> None:
    if ROOM_PAGE.fullmatch(page):
        set_private_cookie(response, RETURN_COOKIE, page, max_age=RETURN_COOKIE_SECONDS)


def redirect_to_return_page(request: Request) -> Response:
    """Goes to the room list when no room is remembered."""
    page = read_cookie(request, RETURN_COOKIE) or ""
    response = redirect_to(page if ROOM_PAGE.fullmatch(page) else "/")
    delete_cookie(response, RETURN_COOKIE)
    return response
