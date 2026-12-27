from sqlalchemy.orm import Session

from app.models import Listing, User
from scripts.seed_demo import DEMO_PASSWORD, LISTERS, seed_demo
from tests.helpers import FakeFileStore, Visitor


def test_demo_data_can_be_added_twice(session: Session) -> None:
    store = FakeFileStore()
    seed_demo(session, store)
    seed_demo(session, store)
    assert session.query(User).count() == len(LISTERS) + 1
    assert all(listing.is_live and len(listing.photos) == 5 for listing in session.query(Listing))


def test_demo_seeker_finds_rooms(visitor: Visitor, session: Session) -> None:
    seed_demo(session, FakeFileStore())
    visitor.log_in("sana@example.com", DEMO_PASSWORD)
    page = visitor.open("/search")
    assert "Sunny room near the park" in page.text
    assert "Room close to the metro" not in page.text
