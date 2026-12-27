from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.auth.dependencies import VerifiedUser
from app.auth.models import User
from app.core.database import DbSession
from app.profiles.models import LifestylePreferences, Profile
from app.profiles.repository import find_lifestyle, find_profile


class ProfileRequired(Exception):
    pass


class LifestyleRequired(Exception):
    pass


@dataclass(frozen=True)
class Member:
    """Someone who may list rooms and send requests."""

    user: User
    profile: Profile
    lifestyle: LifestylePreferences


def require_member(session: DbSession, user: VerifiedUser) -> Member:
    """The only place that decides who may take part. An approved ID is not needed."""
    if user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Admin accounts cannot use this page.")
    profile = find_profile(session, user)
    if profile is None:
        raise ProfileRequired
    lifestyle = find_lifestyle(session, user)
    if lifestyle is None:
        raise LifestyleRequired
    return Member(user, profile, lifestyle)


CurrentMember = Annotated[Member, Depends(require_member)]
