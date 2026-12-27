from datetime import datetime
from enum import StrEnum

from sqlalchemy import DateTime, ForeignKey, Index, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.auth.models import User
from app.core.clock import utc_now
from app.core.database import Base, text_enum
from app.listings.models import Listing


class RequestStatus(StrEnum):
    """Only PENDING can change. Every other status is final."""

    PENDING = "pending"
    ACCEPTED = "accepted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"
    CLOSED = "closed"


class InterestRequest(Base):
    __tablename__ = "interest_requests"
    __table_args__ = (
        Index(
            "uq_interest_requests_one_pending",
            "seeker_id",
            "listing_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    seeker_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    listing_id: Mapped[int] = mapped_column(
        ForeignKey("listings.id", ondelete="CASCADE"), index=True
    )
    message: Mapped[str] = mapped_column(String(500))
    status: Mapped[RequestStatus] = mapped_column(
        text_enum(RequestStatus), default=RequestStatus.PENDING
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    seeker: Mapped[User] = relationship()
    listing: Mapped[Listing] = relationship()

    def end_as(self, status: RequestStatus) -> None:
        self.status = status
        self.ended_at = utc_now()
