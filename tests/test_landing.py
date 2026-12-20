from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import City


def test_landing_page_lists_active_cities(client: TestClient, session: Session) -> None:
    session.add_all([City(name="Jaipur"), City(name="Delhi")])
    session.commit()

    page = client.get("/")

    assert "Jaipur" in page.text
    assert "Delhi" in page.text


def test_landing_page_hides_inactive_cities(client: TestClient, session: Session) -> None:
    session.add(City(name="Hiddenville", is_active=False))
    session.commit()

    page = client.get("/")

    assert page.status_code == 200
    assert "Hiddenville" not in page.text
