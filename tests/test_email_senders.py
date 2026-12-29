import base64
import json
from collections.abc import Callable
from email import message_from_bytes

import httpx
import pytest

from app.core.settings import EmailProvider, Settings
from app.integrations.email import Email, EmailDeliveryError, EmailSender, create_email_sender

EMAIL = Email(to="asha@example.com", subject="Your code", body="नमस्ते, 123456")
Handler = Callable[[httpx.Request], httpx.Response]


def _sender(provider: EmailProvider, handler: Handler) -> EmailSender:
    settings = Settings(
        database_url="postgresql://unused",
        secret_key="x" * 32,
        invite_code="x" * 8,
        email_provider=provider,
        email_from="app@example.com",
        gmail_client_id="id",
        gmail_client_secret="secret",
        gmail_refresh_token="refresh",
        brevo_api_key="brevo-key",
    )
    return create_email_sender(settings, httpx.Client(transport=httpx.MockTransport(handler)))


def test_gmail_sends_the_message_with_a_fresh_token() -> None:
    requests: list[httpx.Request] = []

    def google(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, json={"access_token": "fresh"})

    _sender(EmailProvider.GMAIL, google).send(EMAIL)

    send_request = requests[1]
    raw = base64.urlsafe_b64decode(json.loads(send_request.content)["raw"])
    message = message_from_bytes(raw)
    assert send_request.headers["authorization"] == "Bearer fresh"
    assert message["To"] == EMAIL.to
    assert message.get_payload(decode=True).decode().strip() == EMAIL.body


def test_brevo_sends_the_message() -> None:
    requests: list[httpx.Request] = []

    def brevo(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(201)

    _sender(EmailProvider.BREVO, brevo).send(EMAIL)

    body = json.loads(requests[0].content)
    assert requests[0].headers["api-key"] == "brevo-key"
    assert body["to"] == [{"email": EMAIL.to}]
    assert body["textContent"] == EMAIL.body


@pytest.mark.parametrize("provider", [EmailProvider.GMAIL, EmailProvider.BREVO])
def test_rejected_email_raises_our_own_error(provider: EmailProvider) -> None:
    with pytest.raises(EmailDeliveryError):
        _sender(provider, lambda _: httpx.Response(401)).send(EMAIL)


@pytest.mark.parametrize("provider", [EmailProvider.GMAIL, EmailProvider.BREVO])
def test_unreachable_provider_raises_our_own_error(provider: EmailProvider) -> None:
    def time_out(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("too slow", request=request)

    with pytest.raises(EmailDeliveryError):
        _sender(provider, time_out).send(EMAIL)
