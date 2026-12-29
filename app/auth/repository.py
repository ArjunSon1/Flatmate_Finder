from datetime import datetime

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.auth.models import LoginSession, OtpChannel, OtpCode, User


def find_user_by_email(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(User.email == email))


def delete_abandoned_accounts(
    session: Session, email: str, phone: str, created_before: datetime
) -> None:
    """Old accounts that hold this email or phone but never proved the email is theirs."""
    session.execute(
        delete(User).where(
            or_(User.email == email, User.phone == phone),
            User.email_verified_at.is_(None),
            User.created_at < created_before,
            # A blocked account stays, so it cannot be registered again.
            User.is_active,
        )
    )


def lock_user(session: Session, user: User) -> None:
    """Makes other requests that lock the same user wait, then reads what they changed."""
    session.refresh(user, with_for_update=True)


def find_user_by_live_login(session: Session, token_hash: str, now: datetime) -> User | None:
    return session.scalar(
        select(User)
        .join(LoginSession, LoginSession.user_id == User.id)
        .where(
            LoginSession.token_hash == token_hash,
            LoginSession.expires_at > now,
            User.is_active,
        )
    )


def delete_login(session: Session, token_hash: str) -> None:
    session.execute(delete(LoginSession).where(LoginSession.token_hash == token_hash))


def delete_all_logins(session: Session, user: User) -> None:
    session.execute(delete(LoginSession).where(LoginSession.user_id == user.id))


def delete_expired_logins(session: Session, user: User, now: datetime) -> None:
    session.execute(
        delete(LoginSession).where(LoginSession.user_id == user.id, LoginSession.expires_at <= now)
    )


def find_otp_code(session: Session, user: User, channel: OtpChannel) -> OtpCode | None:
    return session.scalar(
        select(OtpCode)
        .where(OtpCode.user_id == user.id, OtpCode.channel == channel)
        .order_by(OtpCode.id.desc())
        .limit(1)
    )


def delete_otp_codes(session: Session, user: User, channel: OtpChannel) -> None:
    session.execute(delete(OtpCode).where(OtpCode.user_id == user.id, OtpCode.channel == channel))
