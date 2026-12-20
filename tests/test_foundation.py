from unittest.mock import Mock

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.settings import Settings
from app.main import app
from app.models import City, Locality
from scripts.seed_locations import LOCATIONS, seed_locations


def test_landing_lists_only_active_cities(client: TestClient, session: Session) -> None:
    seed_locations(session)
    session.add(City(name="Hiddenville", is_active=False))
    session.commit()

    page = client.get("/")

    assert page.status_code == 200
    assert "Jaipur" in page.text
    assert "Delhi" in page.text
    assert "Hiddenville" not in page.text


def test_security_headers_are_set(client: TestClient) -> None:
    headers = client.get("/").headers
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"


def test_health_checks_pass(client: TestClient) -> None:
    assert client.get("/healthz").status_code == 200
    assert client.get("/readyz").status_code == 200


def test_readyz_reports_database_failure_but_healthz_stays_up() -> None:
    broken = Mock()
    broken.execute.side_effect = OperationalError("SELECT 1", {}, Exception("down"))
    app.dependency_overrides[get_session] = lambda: broken
    try:
        client = TestClient(app)
        assert client.get("/readyz").status_code == 503
        assert client.get("/healthz").status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_api_docs_are_not_public(client: TestClient) -> None:
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404


def test_seed_can_run_twice(session: Session) -> None:
    seed_locations(session)
    seed_locations(session)
    assert session.scalar(select(func.count()).select_from(City)) == len(LOCATIONS)
    expected = sum(len(names) for names in LOCATIONS.values())
    assert session.scalar(select(func.count()).select_from(Locality)) == expected


@pytest.mark.parametrize("scheme", ["postgres", "postgresql", "postgresql+psycopg"])
def test_database_url_always_uses_psycopg(scheme: str) -> None:
    settings = Settings(database_url=f"{scheme}://u:p@host/db")
    assert settings.database_url == "postgresql+psycopg://u:p@host/db"


def test_migrations_match_models_and_can_be_undone(alembic_config: Config) -> None:
    command.check(alembic_config)
    command.downgrade(alembic_config, "base")
    command.upgrade(alembic_config, "head")
