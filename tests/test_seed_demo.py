import pytest
from sqlalchemy.orm import Session

from app.integrations.image_store import ImageStoreError
from app.models import Listing, User
from scripts.seed_demo import DemoSetupError, seed_demo
from tests.helpers import PASSWORD, FakeFileStore, Visitor


class BrokenFileStore(FakeFileStore):
    def save(self, *args: object) -> str:
        raise ImageStoreError("down")


def test_demo_data_can_be_added_twice(session: Session) -> None:
    store = FakeFileStore()
    seed_demo(session, store, PASSWORD)
    seed_demo(session, store, PASSWORD)
    assert session.query(User).count() == 6
    listings = session.query(Listing).all()
    assert len(listings) == 3
    assert all(listing.is_live and len(listing.photos) == 5 for listing in listings)


def test_demo_seeker_finds_rooms(visitor: Visitor, session: Session) -> None:
    seed_demo(session, FakeFileStore(), PASSWORD)
    visitor.log_in("sana@example.com", PASSWORD)
    page = visitor.open("/search")
    assert "Sunny room near the park" in page.text
    assert "Room close to the metro" not in page.text


def test_demo_data_needs_a_password(session: Session) -> None:
    with pytest.raises(DemoSetupError):
        seed_demo(session, FakeFileStore(), "")
    assert session.query(User).count() == 0


def test_failed_photo_adds_no_one(session: Session) -> None:
    with pytest.raises(ImageStoreError):
        seed_demo(session, BrokenFileStore(), PASSWORD)
    session.rollback()
    assert session.query(User).count() == 0
