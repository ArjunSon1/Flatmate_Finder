from datetime import UTC, datetime, timedelta

from psycopg.errors import UniqueViolation
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth import otp, repository
from app.auth.forms import ChangePasswordForm, LoginForm, SignupForm
from app.auth.models import OtpChannel, User
from app.auth.passwords import (
    hash_password,
    is_correct_password,
    spend_time_of_a_password_check,
)
from app.core.rate_limits import RateLimit, count_attempt
from app.core.settings import get_settings
from app.core.tokens import is_same_secret

LOGINS_PER_EMAIL = RateLimit("login", max_attempts=10, window=timedelta(minutes=15))
# Every signup sends an email, so this protects the email quota if the invite code gets around.
SIGNUPS = RateLimit("signup", max_attempts=20, window=timedelta(hours=1))
# Lower than the site's limit, and slows guessing of the invite code.
SIGNUPS_PER_VISITOR = RateLimit("signup_visitor", max_attempts=5, window=timedelta(hours=1))
# After this, a new signup may take the email or phone of an account nobody verified.
UNVERIFIED_ACCOUNT_LIFETIME = timedelta(days=1)
PASSWORD_CHANGES = RateLimit("change_password", max_attempts=10, window=timedelta(minutes=15))


class SignupRejected(Exception):
    pass


class WrongInviteCode(SignupRejected):
    pass


class EmailAlreadyRegistered(SignupRejected):
    pass


class PhoneAlreadyRegistered(SignupRejected):
    pass


class WrongLogin(Exception):
    """Never says which part was wrong, so nobody can find out who has an account."""


DUPLICATE_ERRORS = {
    "uq_users_email": EmailAlreadyRegistered,
    "uq_users_phone": PhoneAlreadyRegistered,
}


def create_account(session: Session, form: SignupForm, visitor_address: str) -> User:
    # The visitor first, so someone who is already blocked does not use up the site's limit.
    count_attempt(session, SIGNUPS_PER_VISITOR, visitor_address)
    _require_invite_code(form.invite_code)
    # After the code check, so people without the code cannot use up the site's limit.
    count_attempt(session, SIGNUPS, "site")
    oldest_kept = datetime.now(UTC) - UNVERIFIED_ACCOUNT_LIFETIME
    repository.delete_abandoned_accounts(session, form.email, form.phone, oldest_kept)
    user = User(
        full_name=form.full_name,
        email=form.email,
        phone=form.phone,
        password_hash=hash_password(form.password),
    )
    session.add(user)
    _commit_new_user(session)
    return user


def _require_invite_code(submitted_code: str) -> None:
    if not is_same_secret(submitted_code, get_settings().invite_code.get_secret_value()):
        raise WrongInviteCode


def _commit_new_user(session: Session) -> None:
    """Lets the database decide what is a duplicate, so two signups at once cannot both pass."""
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise _explain_duplicate(error) from error


def _explain_duplicate(error: IntegrityError) -> Exception:
    if isinstance(error.orig, UniqueViolation):
        duplicate_error = DUPLICATE_ERRORS.get(error.orig.diag.constraint_name or "")
        if duplicate_error:
            return duplicate_error()
    return error


def check_login(session: Session, form: LoginForm) -> User:
    count_attempt(session, LOGINS_PER_EMAIL, form.email)
    user = repository.find_user_by_email(session, form.email)
    if user is None:
        spend_time_of_a_password_check(form.password)
        raise WrongLogin
    if not is_correct_password(user.password_hash, form.password) or not user.is_active:
        raise WrongLogin
    return user


def change_password(session: Session, user: User, form: ChangePasswordForm) -> None:
    """Ends every login, so a thief who knew the old password is logged out too."""
    count_attempt(session, PASSWORD_CHANGES, str(user.id))
    if not is_correct_password(user.password_hash, form.current_password):
        raise WrongLogin
    user.password_hash = hash_password(form.new_password)
    repository.delete_all_logins(session, user)
    session.commit()


def verify_email(session: Session, user: User, code: str) -> None:
    otp.use_code(session, user, OtpChannel.EMAIL, code)
    user.email_verified_at = datetime.now(UTC)
    session.commit()
