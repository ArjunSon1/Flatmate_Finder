import re

from fastapi.testclient import TestClient
from httpx import Response

from app.integrations.email import Email, EmailDeliveryError

PASSWORD = "correct horse battery"
SIGNUP_FIELDS = {
    "full_name": "Asha Verma",
    "email": "asha@example.com",
    "phone": "9876543210",
    "password": PASSWORD,
    "invite_code": "test-invite",
}


class FakeEmailSender:
    def __init__(self) -> None:
        self.sent: list[Email] = []
        self.is_broken = False

    def send(self, email: Email) -> None:
        if self.is_broken:
            raise EmailDeliveryError("provider is down")
        self.sent.append(email)

    def latest_code(self) -> str:
        code = re.search(r"\b\d{6}\b", self.sent[-1].body)
        assert code is not None
        return code.group()


class Visitor:
    """Uses the site like a browser: submits forms with the token from its own cookie."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        client.get("/")

    def open(self, path: str) -> Response:
        return self.client.get(path)

    def submit(self, path: str, **fields: str) -> Response:
        token = self.client.cookies["__Host-csrf"]
        return self.client.post(path, data={"csrf_token": token, **fields})

    def sign_up(self, **changes: str) -> Response:
        return self.submit("/signup", **{**SIGNUP_FIELDS, **changes})

    def log_in(self, email: str = SIGNUP_FIELDS["email"], password: str = PASSWORD) -> Response:
        return self.submit("/login", email=email, password=password)

    def log_out(self) -> Response:
        return self.submit("/logout")
