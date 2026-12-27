from sqlalchemy import select
from sqlalchemy.orm import Session

from app.notifications.models import NotificationLog, NotificationStatus


def lock_next_email_to_retry(session: Session, max_attempts: int) -> NotificationLog | None:
    """Skips emails that another request is sending right now, so nobody gets one twice."""
    return session.scalar(
        select(NotificationLog)
        .where(
            NotificationLog.status == NotificationStatus.FAILED,
            NotificationLog.body != "",
            NotificationLog.attempts < max_attempts,
        )
        .order_by(NotificationLog.attempts, NotificationLog.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
