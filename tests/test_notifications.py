from sqlalchemy.orm import Session

from app.integrations.email import Email
from app.models import NotificationLog
from app.notifications.models import NotificationKind, NotificationStatus
from app.notifications.service import MAX_ATTEMPTS, notify
from tests.helpers import FakeEmailSender

NEWS = Email("asha@example.com", "News", "Something happened")
LATER_NEWS = Email("ravi@example.com", "Later", "Something else happened")


def _notify(session: Session, emails: FakeEmailSender, email: Email) -> None:
    notify(session, emails, NotificationKind.ID_APPROVED, email)


def test_failed_email_goes_out_with_the_next_one(session: Session, emails: FakeEmailSender) -> None:
    emails.is_broken = True
    _notify(session, emails, NEWS)
    emails.is_broken = False
    _notify(session, emails, LATER_NEWS)
    _notify(session, emails, LATER_NEWS)
    assert emails.sent == [LATER_NEWS, NEWS, LATER_NEWS]


def test_text_is_forgotten_once_sent(session: Session, emails: FakeEmailSender) -> None:
    emails.is_broken = True
    _notify(session, emails, NEWS)
    emails.is_broken = False
    _notify(session, emails, LATER_NEWS)
    logs = session.query(NotificationLog).all()
    assert {(log.status, log.body) for log in logs} == {(NotificationStatus.SENT, "")}


def test_retries_stop_at_the_limit(session: Session, emails: FakeEmailSender) -> None:
    emails.is_broken = True
    _notify(session, emails, NEWS)
    session.query(NotificationLog).one().attempts = MAX_ATTEMPTS
    session.commit()
    emails.is_broken = False
    _notify(session, emails, LATER_NEWS)
    assert emails.sent == [LATER_NEWS]
