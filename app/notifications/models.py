from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, text_enum


class NotificationKind(StrEnum):
    EMAIL_CODE = "email_code"
    ID_APPROVED = "id_approved"
    ID_REJECTED = "id_rejected"
    REQUEST_RECEIVED = "request_received"
    REQUEST_ACCEPTED = "request_accepted"
    REQUEST_DECLINED = "request_declined"
    REQUEST_CLOSED = "request_closed"


class NotificationStatus(StrEnum):
    SENT = "sent"
    FAILED = "failed"


class NotificationLog(Base):
    """What was sent and whether it worked.

    The text is kept only while an event email waits for another try. It is never kept for login
    codes.
    """

    __tablename__ = "notifications_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    recipient: Mapped[str] = mapped_column(String(320))
    kind: Mapped[NotificationKind] = mapped_column(text_enum(NotificationKind))
    status: Mapped[NotificationStatus] = mapped_column(text_enum(NotificationStatus))
    error: Mapped[str] = mapped_column(Text, default="")
    subject: Mapped[str] = mapped_column(String(200), default="", server_default="")
    body: Mapped[str] = mapped_column(Text, default="", server_default="")
    attempts: Mapped[int] = mapped_column(default=1, server_default="1")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )
