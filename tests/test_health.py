from collections.abc import Iterator
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.database import get_session
from app.main import app


@pytest.fixture
def client_without_database() -> Iterator[TestClient]:
    broken_session = Mock()
    broken_session.execute.side_effect = OperationalError("SELECT 1", {}, Exception("down"))
    app.dependency_overrides[get_session] = lambda: broken_session
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_process_is_healthy_without_database(client_without_database: TestClient) -> None:
    assert client_without_database.get("/healthz").status_code == 200


def test_app_is_ready_when_database_answers(client: TestClient) -> None:
    assert client.get("/readyz").status_code == 200


def test_app_is_not_ready_without_database(client_without_database: TestClient) -> None:
    assert client_without_database.get("/readyz").status_code == 503
