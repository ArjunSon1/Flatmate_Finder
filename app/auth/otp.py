"""One-time codes. Works for any channel, so phone codes only need a new OtpSender."""

import secrets
from datetime import UTC, datetime, timedelta
from typing import Protocol

from sqlalchemy.orm import Session

from app.auth import repository
from app.auth.models import OtpChannel, OtpCode, User
from app.core.rate_limits import RateLimit, count_attempt
from app.core.tokens import is_same_secret, sign

CODE_DIGITS = 6
CODE_LIFETIME = timedelta(minutes=10)
MAX_WRONG_ATTEMPTS = 5
WAIT_BETWEEN_CODES = timedelta(seconds=60)
CODES_PER_HOUR = RateLimit("otp_send", max_attempts=5, window=timedelta(hours=1))


class OtpSender(Protocol):
    channel: OtpChannel

    def send_code(self, user: User, code: str) -> None: ...


class CodeRequestedTooSoon(Exception):
    pass


class CodeExpired(Exception):
    """Too old, already used, replaced, or guessed wrong too often."""


class WrongCode(Exception):
    pass


def send_new_code(session: Session, sender: OtpSender, user: User) -> None:
    _require_wait_is_over(session, user, sender.channel)
    count_attempt(session, CODES_PER_HOUR, f"{sender.channel}:{user.id}")
    code = _replace_code(session, user, sender.channel)
    sender.send_code(user, code)


def _require_wait_is_over(session: Session, user: User, channel: OtpChannel) -> None:
    latest = repository.find_otp_code(session, user, channel)
    if latest and datetime.now(UTC) < latest.created_at + WAIT_BETWEEN_CODES:
        raise CodeRequestedTooSoon


def _replace_code(session: Session, user: User, channel: OtpChannel) -> str:
    code = f"{secrets.randbelow(10**CODE_DIGITS):0{CODE_DIGITS}}"
    repository.lock_user(session, user)
    repository.delete_otp_codes(session, user, channel)
    session.add(
        OtpCode(
            user_id=user.id,
            channel=channel,
            code_hash=_hash_code(user, code),
            expires_at=datetime.now(UTC) + CODE_LIFETIME,
        )
    )
    session.commit()
    return code


def use_code(session: Session, user: User, channel: OtpChannel, submitted_code: str) -> None:
    """Accepts a code once. The caller commits, together with whatever the code unlocks."""
    repository.lock_user(session, user)
    code = repository.find_otp_code(session, user, channel)
    if code is None or not _is_usable(code):
        raise CodeExpired
    if not is_same_secret(code.code_hash, _hash_code(user, submitted_code)):
        code.wrong_attempts += 1
        session.commit()
        raise WrongCode
    repository.delete_otp_codes(session, user, channel)


def _is_usable(code: OtpCode) -> bool:
    return datetime.now(UTC) < code.expires_at and code.wrong_attempts < MAX_WRONG_ATTEMPTS


def _hash_code(user: User, code: str) -> str:
    return sign(f"otp:{user.id}:{code}")
