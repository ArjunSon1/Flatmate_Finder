from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.auth.models import User, VerificationStatus
from app.core.clock import utc_now
from app.core.database import Base, text_enum


class IdType(StrEnum):
    PAN = "pan"
    AADHAAR = "aadhaar"


class IdVerification(Base):
    """One uploaded ID and its decision. The file itself is deleted after the decision."""

    __tablename__ = "id_verifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    id_type: Mapped[IdType] = mapped_column(text_enum(IdType))
    # Empty once the file is deleted.
    file_key: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[VerificationStatus] = mapped_column(
        text_enum(VerificationStatus), default=VerificationStatus.PENDING
    )
    reason: Mapped[str] = mapped_column(String(300), default="")
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship(foreign_keys=user_id)
