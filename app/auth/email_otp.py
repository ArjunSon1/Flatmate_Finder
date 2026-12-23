from sqlalchemy.orm import Session

from app.auth.models import OtpChannel, User
from app.auth.otp import CODE_LIFETIME
from app.integrations.email import Email, EmailSender
from app.notifications.models import NotificationKind
from app.notifications.service import deliver_email


class EmailOtpSender:
    channel = OtpChannel.EMAIL

    def __init__(self, session: Session, email_sender: EmailSender) -> None:
        self._session = session
        self._email_sender = email_sender

    def send_code(self, user: User, code: str) -> None:
        minutes = int(CODE_LIFETIME.total_seconds() // 60)
        email = Email(
            to=user.email,
            subject="Your Flatmate Finder code",
            body=(
                f"Hello {user.full_name},\n\n"
                f"Your code is {code}. It works for {minutes} minutes.\n\n"
                "If you did not sign up for Flatmate Finder, ignore this email.\n"
            ),
        )
        deliver_email(self._session, self._email_sender, NotificationKind.EMAIL_CODE, email)
