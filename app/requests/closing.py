from collections.abc import Iterable

from sqlalchemy.orm import Session

from app.integrations.email import EmailSender
from app.notifications.models import NotificationKind
from app.notifications.service import notify
from app.requests.emails import request_closed_email
from app.requests.models import InterestRequest


def tell_seekers_about_closing(
    session: Session, email_sender: EmailSender, requests: Iterable[InterestRequest]
) -> None:
    """Call it after the closing is committed."""
    for request in requests:
        email = request_closed_email(request)
        notify(session, email_sender, NotificationKind.REQUEST_CLOSED, email)
