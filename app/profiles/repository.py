from sqlalchemy.orm import Session

from app.auth.models import User
from app.profiles.models import LifestylePreferences, Profile


def find_profile(session: Session, user: User) -> Profile | None:
    return session.get(Profile, user.id)


def find_lifestyle(session: Session, user: User) -> LifestylePreferences | None:
    return session.get(LifestylePreferences, user.id)
