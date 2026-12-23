from typing import Annotated

from fastapi import Depends, Request

from app.auth.login_sessions import find_logged_in_user
from app.auth.models import User
from app.core.database import DbSession


class LoginRequired(Exception):
    pass


class VerifiedEmailRequired(Exception):
    pass


def load_current_user(request: Request, session: DbSession) -> User | None:
    user = find_logged_in_user(session, request)
    request.state.current_user = user  # Templates read it to show the right menu.
    return user


OptionalUser = Annotated[User | None, Depends(load_current_user)]


def require_login(user: OptionalUser) -> User:
    if user is None:
        raise LoginRequired
    return user


LoggedInUser = Annotated[User, Depends(require_login)]


def require_verified_email(user: LoggedInUser) -> User:
    if not user.has_verified_email:
        raise VerifiedEmailRequired
    return user


VerifiedUser = Annotated[User, Depends(require_verified_email)]
