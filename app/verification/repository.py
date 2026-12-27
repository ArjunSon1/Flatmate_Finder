from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.models import User, VerificationStatus
from app.profiles.models import Profile
from app.verification.models import IdVerification


def find_latest_verification(session: Session, user: User) -> IdVerification | None:
    return session.scalar(
        select(IdVerification)
        .where(IdVerification.user_id == user.id)
        .order_by(IdVerification.id.desc())
        .limit(1)
    )


def list_waiting_for_decision(session: Session) -> Sequence[tuple[IdVerification, Profile]]:
    rows = session.execute(
        select(IdVerification, Profile)
        .join(Profile, Profile.user_id == IdVerification.user_id)
        .where(IdVerification.status == VerificationStatus.PENDING)
        .order_by(IdVerification.id)
    )
    return [(verification, profile) for verification, profile in rows]


def list_undeleted_files(session: Session) -> Sequence[IdVerification]:
    return session.scalars(
        select(IdVerification)
        .where(
            IdVerification.status != VerificationStatus.PENDING,
            IdVerification.file_key.is_not(None),
        )
        .order_by(IdVerification.id)
    ).all()


def lock_verification(session: Session, verification_id: int) -> IdVerification | None:
    """Two admins, or two clicks, then decide one after the other."""
    return session.get(
        IdVerification, verification_id, with_for_update=True, populate_existing=True
    )
