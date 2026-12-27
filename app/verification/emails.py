from app.auth.models import User
from app.integrations.email import Email


def approval_email(user: User) -> Email:
    return Email(
        to=user.email,
        subject="Your ID is approved",
        body=(
            f"Hello {user.full_name},\n\n"
            'Your ID is approved. Your profile now shows the "ID verified" badge.\n'
            "We delete the ID file after every decision.\n"
        ),
    )


def rejection_email(user: User, reason: str) -> Email:
    return Email(
        to=user.email,
        subject="Your ID was not approved",
        body=(
            f"Hello {user.full_name},\n\n"
            f"Your ID was not approved. Reason: {reason}\n\n"
            "You can still list rooms and send requests, and you can upload an ID again.\n"
        ),
    )
