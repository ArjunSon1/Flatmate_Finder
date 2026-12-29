from enum import StrEnum
from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    LOCAL = "local"
    PRODUCTION = "production"


class EmailProvider(StrEnum):
    DISABLED = "disabled"
    CONSOLE = "console"
    GMAIL = "gmail"
    BREVO = "brevo"


class ImageStoreProvider(StrEnum):
    DISABLED = "disabled"
    LOCAL = "local"
    CLOUDINARY = "cloudinary"


class IdStoreProvider(StrEnum):
    DISABLED = "disabled"
    LOCAL = "local"
    SUPABASE = "supabase"


SETTINGS_NEEDED_BY_PROVIDER: dict[str, tuple[str, ...]] = {
    EmailProvider.GMAIL: (
        "email_from",
        "gmail_client_id",
        "gmail_client_secret",
        "gmail_refresh_token",
    ),
    EmailProvider.BREVO: ("email_from", "brevo_api_key"),
    ImageStoreProvider.CLOUDINARY: (
        "cloudinary_cloud_name",
        "cloudinary_api_key",
        "cloudinary_api_secret",
    ),
    IdStoreProvider.SUPABASE: ("supabase_url", "supabase_secret_key"),
}


class Settings(BaseSettings):
    # A setting left blank in a dashboard counts as not set.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    database_url: str
    secret_key: SecretStr = Field(min_length=32)
    invite_code: SecretStr = Field(min_length=8)
    # Production is the default, so forgetting this setting can never weaken cookies.
    environment: Environment = Environment.PRODUCTION

    # Shown in the footer. Empty hides it, so no address has to be in the public repo.
    contact_email: str = ""

    # For links in emails. Render sets the second name by itself.
    site_url: str = Field(
        "http://localhost:8000", validation_alias=AliasChoices("SITE_URL", "RENDER_EXTERNAL_URL")
    )

    email_provider: EmailProvider = EmailProvider.DISABLED
    email_from: str = ""
    gmail_client_id: str = ""
    gmail_client_secret: SecretStr = SecretStr("")
    gmail_refresh_token: SecretStr = SecretStr("")
    brevo_api_key: SecretStr = SecretStr("")

    image_store: ImageStoreProvider = ImageStoreProvider.DISABLED
    cloudinary_cloud_name: str = ""
    cloudinary_api_key: str = ""
    cloudinary_api_secret: SecretStr = SecretStr("")

    # Disabled turns ID upload off. Badges that were already given stay.
    id_store: IdStoreProvider = IdStoreProvider.DISABLED
    supabase_url: str = ""
    supabase_secret_key: SecretStr = SecretStr("")
    supabase_id_bucket: str = "id-files"
    # Keeping Aadhaar copies has legal conditions. Get advice before switching this on.
    is_aadhaar_accepted: bool = False

    # Only scripts/seed_admin.py reads these.
    admin_email: str = ""
    admin_password: SecretStr = SecretStr("")

    # Only scripts/seed_demo.py reads this.
    demo_password: SecretStr = SecretStr("")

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
        for provider in (self.email_provider, self.image_store, self.id_store):
            needed = SETTINGS_NEEDED_BY_PROVIDER.get(provider, ())
            missing = [name.upper() for name in needed if not getattr(self, name)]
            if missing:
                raise ValueError(f"The provider {provider} needs {', '.join(missing)}")
        return self

    @model_validator(mode="after")
    def keep_local_providers_out_of_production(self) -> "Settings":
        if not self.is_production:
            return self
        if self.email_provider is EmailProvider.CONSOLE:
            raise ValueError("EMAIL_PROVIDER=console prints login codes. Use it only locally.")
        if "local" in (self.image_store, self.id_store):
            raise ValueError("The host wipes its disk. Use local file stores only locally.")
        return self

    @property
    def is_production(self) -> bool:
        return self.environment is Environment.PRODUCTION


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]  # values come from the environment
