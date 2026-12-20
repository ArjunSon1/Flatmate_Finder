import pytest
from alembic import command
from alembic.config import Config

from app.core.settings import Settings


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_database_url_always_uses_psycopg(scheme: str) -> None:
    settings = Settings(database_url=f"{scheme}://u:p@host/db")
    assert settings.database_url == "postgresql+psycopg://u:p@host/db"


def test_migrations_match_models(alembic_config: Config) -> None:
    command.check(alembic_config)


def test_migrations_can_be_undone(alembic_config: Config) -> None:
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
