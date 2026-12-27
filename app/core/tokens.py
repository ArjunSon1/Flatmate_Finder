import hashlib
import hmac
import secrets

from app.core.settings import get_settings


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """For long random tokens. They cannot be guessed, so a plain hash is enough."""
    return hashlib.sha256(token.encode()).hexdigest()


def sign(value: str) -> str:
    """For short codes. Without the secret key, a leaked hash could be reversed by guessing."""
    key = get_settings().secret_key.get_secret_value().encode()
    return hmac.new(key, value.encode(), hashlib.sha256).hexdigest()


def is_same_secret(first: str, second: str) -> bool:
    return hmac.compare_digest(first.encode(), second.encode())
