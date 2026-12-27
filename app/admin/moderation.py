from typing import Annotated

from fastapi import Depends

from app.admin import repository
from app.admin.dependencies import AdminUser
from app.auth.models import User
from app.auth.repository import delete_all_logins
from app.core.database import DbSession
from app.core.error_pages import NotFound
from app.integrations.email import EmailSenderDep
from app.listings.ending import delete_listing


class Moderation:
    """What an admin can do about bad listings and members. Admin accounts are out of reach."""

    def __init__(self, session: DbSession, _admin: AdminUser, email_sender: EmailSenderDep) -> None:
        self._session = session
        self._email_sender = email_sender

    def remove_listing(self, listing_id: int) -> list[str]:
        """Returns the keys of the files that nothing shows any more."""
        listing = repository.lock_undeleted_listing(self._session, listing_id)
        if listing is None:
            return []  # A double click, or the lister was faster.
        return delete_listing(self._session, self._email_sender, listing)

    def shut_off(self, user_id: int) -> None:
        """Hides the member's rooms too, because search skips listers who are not active."""
        member = self._get_member(user_id)
        member.is_active = False
        delete_all_logins(self._session, member)
        self._session.commit()

    def restore(self, user_id: int) -> None:
        self._get_member(user_id).is_active = True
        self._session.commit()

    def _get_member(self, user_id: int) -> User:
        member = repository.find_member(self._session, user_id)
        if member is None:
            raise NotFound
        return member


ModerationDep = Annotated[Moderation, Depends()]
