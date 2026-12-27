"""Creates the admin account from ADMIN_EMAIL and ADMIN_PASSWORD. Never changes an account."""

import sys

from sqlalchemy.orm import Session

from app.auth.forms import MIN_PASSWORD_LENGTH, normalize_email
from app.auth.models import Role, User
from app.auth.passwords import hash_password
from app.auth.repository import find_user_by_email
from app.core.clock import utc_now
from app.core.database import get_engine
from app.core.settings import get_settings

# Admins do not take part, so no phone number is needed. No member's number can start with 0.
ADMIN_PHONE = "0000000000"


class AdminSetupError(Exception):
    pass


def seed_admin(session: Session, email: str, password: str) -> None:
    email = normalize_email(email)
    if not email or len(password) < MIN_PASSWORD_LENGTH:
        raise AdminSetupError(
            f"Set ADMIN_EMAIL, and ADMIN_PASSWORD with {MIN_PASSWORD_LENGTH} characters or more."
        )
    existing = find_user_by_email(session, email)
    if existing is None:
        session.add(_new_admin(email, password))
        session.commit()
    elif not existing.is_admin:
        raise AdminSetupError("ADMIN_EMAIL belongs to a member. Use another address.")


def _new_admin(email: str, password: str) -> User:
    return User(
        full_name="Admin",
        email=email,
        phone=ADMIN_PHONE,
        password_hash=hash_password(password),
        role=Role.ADMIN,
        email_verified_at=utc_now(),
    )


if __name__ == "__main__":
    settings = get_settings()
    with Session(get_engine()) as db:
        try:
            seed_admin(db, settings.admin_email, settings.admin_password.get_secret_value())
        except AdminSetupError as error:
            sys.exit(str(error))
    print("The admin account is ready.")
