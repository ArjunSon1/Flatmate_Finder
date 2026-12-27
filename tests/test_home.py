from sqlalchemy.orm import Session

from app.models import InterestRequest
from tests.helpers import Visitor, add_listing, add_member


def test_home_shows_requests_and_rooms(
    visitor: Visitor, other_visitor: Visitor, session: Session
) -> None:
    lister, seeker = add_member(session), add_member(session, "seeker@example.com")
    listing = add_listing(session, lister)
    session.add(InterestRequest(seeker_id=seeker.id, listing_id=listing.id, message=""))
    session.commit()

    visitor.log_in(lister.email)
    page = visitor.open("/home")
    assert "1 waiting for your answer" in page.text
    assert "Sunny room: active, 30 days left" in page.text

    other_visitor.log_in(seeker.email)
    page = other_visitor.open("/home")
    assert "Nothing to answer" in page.text
    assert "1 sent by you and still open" in page.text


def test_home_guides_a_new_member_through_the_setup(visitor: Visitor, session: Session) -> None:
    user = add_member(session)
    session.execute(user.metadata.tables["lifestyle_preferences"].delete())
    session.commit()
    visitor.log_in()
    page = visitor.open("/home")
    assert "Profile: done" in page.text
    assert "Answer the lifestyle questions" in page.text
