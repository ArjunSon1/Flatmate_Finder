"""Sends email over HTTPS. Render's free plan blocks the normal email (SMTP) ports."""

import base64
from dataclasses import dataclass
from email.message import EmailMessage
from functools import lru_cache
from typing import Annotated, Protocol

import httpx
from fastapi import Depends

from app.core.settings import EmailProvider, Settings, get_settings

APP_NAME = "Flatmate Finder"
TIMEOUT_SECONDS = 10
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105  # an address, not a secret
GMAIL_SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
BREVO_SEND_URL = "https://api.brevo.com/v3/smtp/email"


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    body: str


class EmailDeliveryError(Exception):
    pass


class EmailSender(Protocol):
    def send(self, email: Email) -> None:
        """Raises EmailDeliveryError when the email could not be handed over."""


class DisabledEmailSender:
    def send(self, email: Email) -> None:
        raise EmailDeliveryError("EMAIL_PROVIDER is not set up")


class ConsoleEmailSender:
    def send(self, email: Email) -> None:
        print(f"\n--- Email to {email.to}: {email.subject}\n{email.body}\n---", flush=True)


class GmailSender:
    def __init__(self, settings: Settings, http: httpx.Client) -> None:
        self._settings = settings
        self._http = http

    def send(self, email: Email) -> None:
        try:
            self._send_message(email, self._fetch_access_token())
        except (httpx.HTTPError, KeyError, ValueError) as error:
            raise EmailDeliveryError(f"Gmail did not accept the email: {error}") from error

    def _fetch_access_token(self) -> str:
        response = self._http.post(
            GOOGLE_TOKEN_URL,
            data={
                "grant_type": "refresh_token",
                "client_id": self._settings.gmail_client_id,
                "client_secret": self._settings.gmail_client_secret.get_secret_value(),
                "refresh_token": self._settings.gmail_refresh_token.get_secret_value(),
            },
        )
        response.raise_for_status()
        return str(response.json()["access_token"])

    def _send_message(self, email: Email, access_token: str) -> None:
        response = self._http.post(
            GMAIL_SEND_URL,
            headers={"Authorization": f"Bearer {access_token}"},
            json={"raw": self._encode(email)},
        )
        response.raise_for_status()

    def _encode(self, email: Email) -> str:
        message = EmailMessage()
        message["From"] = f"{APP_NAME} <{self._settings.email_from}>"
        message["To"] = email.to
        message["Subject"] = email.subject
        message.set_content(email.body)
        return base64.urlsafe_b64encode(message.as_bytes()).decode()


class BrevoSender:
    def __init__(self, settings: Settings, http: httpx.Client) -> None:
        self._settings = settings
        self._http = http

    def send(self, email: Email) -> None:
        try:
            self._http.post(
                BREVO_SEND_URL,
                headers={"api-key": self._settings.brevo_api_key.get_secret_value()},
                json={
                    "sender": {"name": APP_NAME, "email": self._settings.email_from},
                    "to": [{"email": email.to}],
                    "subject": email.subject,
                    "textContent": email.body,
                },
            ).raise_for_status()
        except httpx.HTTPError as error:
            raise EmailDeliveryError(f"Brevo did not accept the email: {error}") from error


def create_email_sender(settings: Settings, http: httpx.Client) -> EmailSender:
    match settings.email_provider:
        case EmailProvider.GMAIL:
            return GmailSender(settings, http)
        case EmailProvider.BREVO:
            return BrevoSender(settings, http)
        case EmailProvider.CONSOLE:
            return ConsoleEmailSender()
        case EmailProvider.DISABLED:
            return DisabledEmailSender()


@lru_cache
def get_email_sender() -> EmailSender:
    return create_email_sender(get_settings(), httpx.Client(timeout=TIMEOUT_SECONDS))


EmailSenderDep = Annotated[EmailSender, Depends(get_email_sender)]
