"""Emails link to the site. They never contain a phone number, an address or a message."""

from app.core.settings import get_settings
from app.integrations.email import Email
from app.requests.models import InterestRequest


def request_received_email(request: InterestRequest) -> Email:
    lister = request.listing.lister
    return Email(
        to=lister.email,
        subject="Someone is interested in your room",
        body=(
            f"Hello {lister.full_name},\n\n"
            f'{request.seeker.full_name} is interested in "{request.listing.title}".\n'
            f"Accept or decline here: {_requests_url()}\n"
        ),
    )


def request_accepted_email(request: InterestRequest) -> Email:
    return Email(
        to=request.seeker.email,
        subject="Your request was accepted",
        body=(
            f"Hello {request.seeker.full_name},\n\n"
            f'Your request for "{request.listing.title}" was accepted.\n'
            f"See the phone number and address here: {_requests_url()}\n\n"
            "Never pay before visiting the flat in person.\n"
        ),
    )


def acceptance_confirmation_email(request: InterestRequest) -> Email:
    lister = request.listing.lister
    return Email(
        to=lister.email,
        subject="You accepted a request",
        body=(
            f"Hello {lister.full_name},\n\n"
            f"{request.seeker.full_name} can now see your phone number and address.\n"
            f"See their phone number here: {_requests_url()}\n"
        ),
    )


def request_declined_email(request: InterestRequest) -> Email:
    return Email(
        to=request.seeker.email,
        subject="Your request was declined",
        body=(
            f"Hello {request.seeker.full_name},\n\n"
            f'Your request for "{request.listing.title}" was declined.\n'
            f"Find other rooms here: {_search_url()}\n"
        ),
    )


def request_closed_email(request: InterestRequest) -> Email:
    return Email(
        to=request.seeker.email,
        subject="A room is no longer available",
        body=(
            f"Hello {request.seeker.full_name},\n\n"
            f'"{request.listing.title}" is no longer available, so your request is closed.\n'
            f"Find other rooms here: {_search_url()}\n"
        ),
    )


def _requests_url() -> str:
    return f"{get_settings().site_url}/requests"


def _search_url() -> str:
    return f"{get_settings().site_url}/search"
