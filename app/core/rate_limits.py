"""Counts attempts in the database, because memory is wiped whenever free hosting sleeps."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import DateTime, String, case
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.core.database import Base


class RateLimitExceeded(Exception):
    pass


@dataclass(frozen=True)
class RateLimit:
    name: str
    max_attempts: int
    window: timedelta


class RateLimitCounter(Base):
    __tablename__ = "rate_limits"

    key: Mapped[str] = mapped_column(String(400), primary_key=True)
    window_started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int]


def count_attempt(session: Session, limit: RateLimit, subject: str) -> None:
    """Saves the attempt at once, so a failed request still counts."""
    now = datetime.now(UTC)
    window_is_over = RateLimitCounter.window_started_at <= now - limit.window
    # One statement, so two requests at the same moment cannot both read the old count.
    attempts = session.scalar(
        insert(RateLimitCounter)
        .values(key=f"{limit.name}:{subject}", window_started_at=now, attempts=1)
        .on_conflict_do_update(
            index_elements=[RateLimitCounter.key],
            set_={
                "attempts": case((window_is_over, 1), else_=RateLimitCounter.attempts + 1),
                "window_started_at": case(
                    (window_is_over, now), else_=RateLimitCounter.window_started_at
                ),
            },
        )
        .returning(RateLimitCounter.attempts)
    )
    session.commit()
    if attempts is None or attempts > limit.max_attempts:
        raise RateLimitExceeded(limit.name)
