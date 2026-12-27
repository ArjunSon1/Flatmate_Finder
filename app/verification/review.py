import logging
from typing import Annotated

from fastapi import Depends

from app.admin.dependencies import AdminUser
from app.auth.models import VerificationStatus
from app.core.clock import utc_now
from app.core.database import DbSession
from app.core.error_pages import NotFound
from app.integrations.email import EmailSenderDep
from app.integrations.id_store import IdStoreDep, IdStoreError
from app.notifications.models import NotificationKind
from app.notifications.service import notify
from app.verification.emails import approval_email, rejection_email
from app.verification.models import IdVerification
from app.verification.repository import lock_verification

logger = logging.getLogger(__name__)


class AlreadyDecided(Exception):
    pass


class IdReview:
    """What an admin can do with an uploaded ID."""

    def __init__(
        self, session: DbSession, admin: AdminUser, store: IdStoreDep, email_sender: EmailSenderDep
    ) -> None:
        self._session = session
        self._admin = admin
        self._store = store
        self._email_sender = email_sender

    def approve(self, verification_id: int) -> None:
        verification = self._lock_undecided(verification_id)
        self._decide(verification, VerificationStatus.VERIFIED)
        email = approval_email(verification.user)
        notify(self._session, self._email_sender, NotificationKind.ID_APPROVED, email)

    def reject(self, verification_id: int, reason: str) -> None:
        verification = self._lock_undecided(verification_id)
        verification.reason = reason
        self._decide(verification, VerificationStatus.REJECTED)
        email = rejection_email(verification.user, reason)
        notify(self._session, self._email_sender, NotificationKind.ID_REJECTED, email)

    def _lock_undecided(self, verification_id: int) -> IdVerification:
        verification = lock_verification(self._session, verification_id)
        if verification is None:
            raise NotFound
        if verification.status is not VerificationStatus.PENDING:
            raise AlreadyDecided
        return verification

    def _decide(self, verification: IdVerification, status: VerificationStatus) -> None:
        verification.status = status
        verification.user.verification_status = status
        verification.reviewer_id = self._admin.id
        verification.decided_at = utc_now()
        self._session.commit()
        self._try_to_delete_file(verification)

    def _try_to_delete_file(self, verification: IdVerification) -> None:
        """The decision stands even if this fails. The admin page then offers another try."""
        try:
            self._delete_file(verification)
        except IdStoreError as error:
            logger.error("ID file of verification %s is not deleted: %s", verification.id, error)

    def retry_file_deletion(self, verification_id: int) -> None:
        verification = lock_verification(self._session, verification_id)
        if verification is None or verification.status is VerificationStatus.PENDING:
            raise NotFound
        self._delete_file(verification)

    def _delete_file(self, verification: IdVerification) -> None:
        if verification.file_key is not None:
            self._store.delete(verification.file_key)
            verification.file_key = None
        self._session.commit()

    def read_file(self, verification_id: int) -> bytes:
        """Only while a decision is open. Afterwards nobody has a reason to look at the ID."""
        verification = self._session.get(IdVerification, verification_id)
        if verification is None or verification.status is not VerificationStatus.PENDING:
            raise NotFound
        if verification.file_key is None:
            raise NotFound
        return self._store.read(verification.file_key)


IdReviewDep = Annotated[IdReview, Depends()]
