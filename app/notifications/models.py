from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, text_enum


class NotificationKind(StrEnum):
    EMAIL_CODE = "email_code"


class NotificationStatus(StrEnum):
    SENT = "sent"
    FAILED = "failed"


class NotificationLog(Base):
    """What was sent and whether it worked. Never the text, because it can hold login codes."""

    __tablename__ = "notifications_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    recipient: Mapped[str] = mapped_column(String(320))
    kind: Mapped[NotificationKind] = mapped_column(text_enum(NotificationKind))
    status: Mapped[NotificationStatus] = mapped_column(text_enum(NotificationStatus))
    error: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
