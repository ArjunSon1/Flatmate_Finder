import logging

from sqlalchemy.orm import Session

from app.integrations.email import Email, EmailDeliveryError, EmailSender
from app.notifications.models import NotificationKind, NotificationLog, NotificationStatus

logger = logging.getLogger(__name__)


def deliver_email(
    session: Session, sender: EmailSender, kind: NotificationKind, email: Email
) -> None:
    """Records the outcome either way, then lets the caller decide what a failure means."""
    try:
        sender.send(email)
    except EmailDeliveryError as error:
        logger.warning("Could not send %s email: %s", kind, error)
        _record(session, email, kind, NotificationStatus.FAILED, str(error))
        raise
    _record(session, email, kind, NotificationStatus.SENT)


def _record(
    session: Session,
    email: Email,
    kind: NotificationKind,
    status: NotificationStatus,
    error: str = "",
) -> None:
    session.add(NotificationLog(recipient=email.to, kind=kind, status=status, error=error))
    session.commit()
