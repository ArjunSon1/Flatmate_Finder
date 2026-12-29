import pytest
from pydantic import ValidationError

from app.core.settings import Settings


def _settings(**changes: str) -> Settings:
    required = {"database_url": "postgresql://unused", "secret_key": "x" * 32}
    return Settings(**{**required, "invite_code": "x" * 8, **changes})


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_database_url_always_uses_psycopg(scheme: str) -> None:
    settings = _settings(database_url=f"{scheme}://u:p@host/db")
    assert settings.database_url == "postgresql+psycopg://u:p@host/db"


@pytest.mark.parametrize(
    ("changes", "problem"),
    [
        ({"secret_key": "x" * 31}, "at least 32"),
        ({"invite_code": "x" * 7}, "at least 8"),
        ({"email_provider": "gmail"}, "GMAIL_REFRESH_TOKEN"),
        ({"email_provider": "brevo"}, "BREVO_API_KEY"),
        ({"email_provider": "console", "environment": "production"}, "only locally"),
        ({"image_store": "local", "environment": "production"}, "only locally"),
        ({"id_store": "local", "environment": "production"}, "only locally"),
        ({"image_store": "cloudinary", "cloudinary_api_key": ""}, "CLOUDINARY_API_KEY"),
        ({"id_store": "supabase", "supabase_url": ""}, "SUPABASE_URL"),
    ],
)
def test_unsafe_or_incomplete_settings_stop_the_app(changes: dict[str, str], problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        _settings(**changes)
