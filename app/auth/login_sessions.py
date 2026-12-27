from datetime import UTC, datetime, timedelta

from fastapi import Request, Response
from sqlalchemy.orm import Session

from app.auth import repository
from app.auth.models import LoginSession, User
from app.core.cookies import delete_cookie, read_cookie, set_private_cookie
from app.core.tokens import hash_token, new_token

SESSION_COOKIE = "session"
SESSION_LIFETIME = timedelta(days=14)


def start_login(session: Session, response: Response, user: User) -> None:
    now = datetime.now(UTC)
    token = new_token()
    repository.delete_expired_logins(session, user, now)
    session.add(
        LoginSession(
            token_hash=hash_token(token), user_id=user.id, expires_at=now + SESSION_LIFETIME
        )
    )
    session.commit()
    set_private_cookie(
        response, SESSION_COOKIE, token, max_age=int(SESSION_LIFETIME.total_seconds())
    )


def find_logged_in_user(session: Session, request: Request) -> User | None:
    token = read_cookie(request, SESSION_COOKIE)
    if token is None:
        return None
    return repository.find_user_by_live_login(session, hash_token(token), datetime.now(UTC))


def end_login(session: Session, request: Request, response: Response) -> None:
    token = read_cookie(request, SESSION_COOKIE)
    if token is not None:
        repository.delete_login(session, hash_token(token))
        session.commit()
    delete_cookie(response, SESSION_COOKIE)
