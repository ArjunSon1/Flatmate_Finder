from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.auth.dependencies import OptionalUser
from app.auth.models import User


def require_admin(user: OptionalUser) -> User:
    """Answers "not found", so normal visitors cannot tell that admin pages exist."""
    if user is None or not user.is_admin:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    return user


AdminUser = Annotated[User, Depends(require_admin)]
