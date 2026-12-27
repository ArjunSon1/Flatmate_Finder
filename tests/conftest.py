import os
from collections.abc import Iterator

import pytest

# Tests roll back and rebuild tables, so they must never use the normal DATABASE_URL.
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://flatmate:flatmate@localhost:5432/flatmate_test"
)
# Tests run with production settings, so they check the cookies that real users get.
os.environ["ENVIRONMENT"] = "production"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough"
os.environ["INVITE_CODE"] = "test-invite"
os.environ["EMAIL_PROVIDER"] = "disabled"
# The stores are replaced by fakes below. These values only shape links and switch uploads on.
os.environ["IMAGE_STORE"] = "cloudinary"
os.environ["CLOUDINARY_CLOUD_NAME"] = "test-cloud"
os.environ["CLOUDINARY_API_KEY"] = "test-key"
os.environ["CLOUDINARY_API_SECRET"] = "test-secret"
os.environ["ID_STORE"] = "supabase"
os.environ["SUPABASE_URL"] = "https://ids.example.com"
os.environ["SUPABASE_SECRET_KEY"] = "test-secret"

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import URL, create_engine, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import get_engine, get_session  # noqa: E402
from app.integrations.email import get_email_sender  # noqa: E402
from app.integrations.id_store import get_id_store  # noqa: E402
from app.integrations.image_store import get_image_store  # noqa: E402
from app.main import app  # noqa: E402
from tests.helpers import FakeEmailSender, FakeFileStore, Visitor  # noqa: E402


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config("alembic.ini")


@pytest.fixture(scope="session", autouse=True)
def database(alembic_config: Config) -> Iterator[None]:
    _recreate_test_database(get_engine().url)
    command.upgrade(alembic_config, "head")
    yield
    get_engine().dispose()


def _recreate_test_database(url: URL) -> None:
    _require_test_database_name(url)
    server = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
        connection.execute(text(f'CREATE DATABASE "{url.database}"'))
    server.dispose()


def _require_test_database_name(url: URL) -> None:
    if not (url.database or "").endswith("_test"):
        pytest.exit("TEST_DATABASE_URL must name a database ending in _test", returncode=2)


@pytest.fixture
def session() -> Iterator[Session]:
    """Everything a test writes is rolled back, even after session.commit()."""
    with get_engine().connect() as connection:
        transaction = connection.begin()
        with Session(
            connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        ) as db:
            yield db
        transaction.rollback()


@pytest.fixture
def emails() -> FakeEmailSender:
    return FakeEmailSender()


@pytest.fixture
def photos() -> FakeFileStore:
    return FakeFileStore()


@pytest.fixture
def id_files() -> FakeFileStore:
    return FakeFileStore()


@pytest.fixture
def client(
    session: Session, emails: FakeEmailSender, photos: FakeFileStore, id_files: FakeFileStore
) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_email_sender] = lambda: emails
    app.dependency_overrides[get_image_store] = lambda: photos
    app.dependency_overrides[get_id_store] = lambda: id_files
    # HTTPS, because browsers and this client send secure cookies only over HTTPS.
    with TestClient(app, base_url="https://testserver") as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def other_visitor(client: TestClient) -> Visitor:
    """A second browser, for pages that two people use together."""
    return Visitor(TestClient(app, base_url="https://testserver"))


@pytest.fixture
def visitor(client: TestClient) -> Visitor:
    return Visitor(client)
