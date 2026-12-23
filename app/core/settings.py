from enum import StrEnum
from functools import lru_cache

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    LOCAL = "local"
    PRODUCTION = "production"


class EmailProvider(StrEnum):
    DISABLED = "disabled"
    CONSOLE = "console"
    GMAIL = "gmail"
    BREVO = "brevo"


SETTINGS_NEEDED_BY_PROVIDER = {
    EmailProvider.DISABLED: (),
    EmailProvider.CONSOLE: (),
    EmailProvider.GMAIL: (
        "email_from",
        "gmail_client_id",
        "gmail_client_secret",
        "gmail_refresh_token",
    ),
    EmailProvider.BREVO: ("email_from", "brevo_api_key"),
}


class Settings(BaseSettings):
    # A setting left blank in a dashboard counts as not set.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str
    secret_key: SecretStr = Field(min_length=32)
    invite_code: SecretStr = Field(min_length=8)
    # Production is the default, so forgetting this setting can never weaken cookies.
    environment: Environment = Environment.PRODUCTION

    email_provider: EmailProvider = EmailProvider.DISABLED
    email_from: str = ""
    gmail_client_id: str = ""
    gmail_client_secret: SecretStr = SecretStr("")
    gmail_refresh_token: SecretStr = SecretStr("")
    brevo_api_key: SecretStr = SecretStr("")

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """Hosts hand out postgres:// or postgresql:// URLs; SQLAlchemy needs the driver name."""
        for prefix in ("postgresql://", "postgres://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value.removeprefix(prefix)
        return value

    @model_validator(mode="after")
    def require_provider_settings(self) -> "Settings":
        needed = SETTINGS_NEEDED_BY_PROVIDER[self.email_provider]
        missing = [name.upper() for name in needed if not getattr(self, name)]
        if missing:
            raise ValueError(f"EMAIL_PROVIDER={self.email_provider} needs {', '.join(missing)}")
        return self

    @model_validator(mode="after")
    def keep_codes_out_of_production_logs(self) -> "Settings":
        if self.is_production and self.email_provider is EmailProvider.CONSOLE:
            raise ValueError("EMAIL_PROVIDER=console prints login codes. Use it only locally.")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment is Environment.PRODUCTION


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
