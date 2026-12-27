import logging

from sqlalchemy.orm import Session

from app.integrations.email import Email, EmailDeliveryError, EmailSender
from app.notifications import repository
from app.notifications.models import NotificationKind, NotificationLog, NotificationStatus

MAX_ATTEMPTS = 5
# Each try can take seconds, and a visitor is waiting for the page.
MAX_RETRIES_AT_ONCE = 3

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


def notify(session: Session, sender: EmailSender, kind: NotificationKind, email: Email) -> None:
    """For news about events. A failed email never undoes the event: it is tried again later.

    Call it after the event is committed.
    """
    try:
        sender.send(email)
    except EmailDeliveryError as error:
        logger.warning("Will retry %s email: %s", kind, error)
        _keep_for_retry(session, email, kind, str(error))
        return
    _record(session, email, kind, NotificationStatus.SENT)
    _retry_failed_emails(session, sender)


def _keep_for_retry(session: Session, email: Email, kind: NotificationKind, error: str) -> None:
    session.add(
        NotificationLog(
            recipient=email.to,
            kind=kind,
            status=NotificationStatus.FAILED,
            error=error,
            subject=email.subject,
            body=email.body,
        )
    )
    session.commit()


def _retry_failed_emails(session: Session, sender: EmailSender) -> None:
    """Runs when an email just worked. Free hosting has no scheduler that could do this."""
    for _ in range(MAX_RETRIES_AT_ONCE):
        log = repository.lock_next_email_to_retry(session, MAX_ATTEMPTS)
        if log is None or not _try_again(session, sender, log):
            return


def _try_again(session: Session, sender: EmailSender, log: NotificationLog) -> bool:
    log.attempts += 1
    try:
        sender.send(Email(to=log.recipient, subject=log.subject, body=log.body))
    except EmailDeliveryError as error:
        log.error = str(error)
    else:
        log.status, log.error, log.subject, log.body = NotificationStatus.SENT, "", "", ""
    session.commit()
    return log.status is NotificationStatus.SENT


def _record(
    session: Session,
    email: Email,
    kind: NotificationKind,
    status: NotificationStatus,
    error: str = "",
) -> None:
    session.add(NotificationLog(recipient=email.to, kind=kind, status=status, error=error))
    session.commit()
