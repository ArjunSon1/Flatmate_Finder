"""The three main journeys, in a real browser."""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from sqlalchemy.orm import Session

from app.core.database import get_engine
from tests.browser.conftest import Site
from tests.helpers import PASSWORD, add_admin, add_listing, add_member, make_photo

pytestmark = pytest.mark.browser


@pytest.fixture
def photo_file(tmp_path: Path) -> Path:
    path = tmp_path / "photo.jpg"
    path.write_bytes(make_photo((800, 600)))
    return path


def _log_in(page: Page, email: str) -> None:
    page.goto("/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Log in").click()
    expect(page.get_by_role("heading", name="Find a room")).to_be_visible()


def test_new_member_signs_up_and_gets_a_verified_id(
    page: Page, other_page: Page, site: Site, photo_file: Path
) -> None:
    _sign_up(page, site)
    _complete_profile(page, photo_file)
    _answer_lifestyle_questions(page)
    _upload_id(page, photo_file)
    _approve_id_as_admin(other_page)

    page.goto("/home")
    expect(page.get_by_text("ID verified", exact=True)).to_be_visible()


def _sign_up(page: Page, site: Site) -> None:
    page.goto("/signup")
    page.get_by_label("Full name").fill("Nina Newcomer")
    page.get_by_label("Email").fill("nina@example.com")
    page.get_by_label("Mobile number").fill("9812345678")
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_label("Invite code").fill("test-invite")
    page.get_by_role("button", name="Create account").click()

    page.get_by_label("Code").fill(site.latest_email_code())
    page.get_by_role("button", name="Verify email").click()


def _complete_profile(page: Page, photo_file: Path) -> None:
    page.get_by_role("link", name="Finish setting up").click()
    page.get_by_role("link", name="Complete your profile").click()
    page.get_by_label("Date of birth").fill("1999-04-01")
    page.get_by_label("Gender").select_option("female")
    page.get_by_label("Photo of your face").set_input_files(photo_file)
    page.get_by_label("Occupation").select_option("student")
    page.get_by_label("Company or college").fill("Example College")
    page.get_by_label("Hometown").fill("Udaipur")
    page.get_by_label("Hindi").check()
    page.get_by_label("About you").fill("I study architecture.")
    page.get_by_role("button", name="Save profile").click()


def _answer_lifestyle_questions(page: Page) -> None:
    page.get_by_label("Food").select_option("veg")
    page.get_by_label("Do you smoke?").select_option("no")
    page.get_by_label("Do you drink?").select_option("no")
    page.get_by_label("Sleep schedule").select_option("early_bird")
    page.get_by_label("Cleanliness").fill("4")
    page.get_by_label("Overnight guests").select_option("ok")
    page.get_by_label("Pets").select_option("ok_with_pets")
    page.get_by_label("Preferred flatmate gender").select_option("any")
    page.get_by_label("Lowest monthly rent").fill("5000")
    page.get_by_label("Highest monthly rent").fill("12000")
    page.get_by_label("City").select_option(label="Jaipur")
    page.get_by_role("button", name="Save answers").click()


def _upload_id(page: Page, photo_file: Path) -> None:
    page.get_by_role("link", name="ID verification").click()
    page.get_by_label("ID type").select_option("pan")
    page.get_by_label("Photo of the sample ID").set_input_files(photo_file)
    page.get_by_role("button", name="Send for review").click()
    expect(page.get_by_text("An admin is checking your ID.")).to_be_visible()


def _approve_id_as_admin(page: Page) -> None:
    with Session(get_engine()) as session:
        add_admin(session, "admin")
    _log_in(page, "admin")
    page.get_by_role("link", name="ID queue").click()
    expect(page.get_by_role("heading", name="Nina Newcomer")).to_be_visible()
    page.get_by_role("button", name="Approve").click()
    expect(page.get_by_text("Nothing to review.")).to_be_visible()


def test_lister_publishes_a_room(page: Page, photo_file: Path) -> None:
    with Session(get_engine()) as session:
        add_member(session, "lister@example.com")
    _log_in(page, "lister@example.com")
    page.goto("/home")
    page.get_by_role("main").get_by_role("link", name="List a room").click()
    page.get_by_label("Title").fill("Room with a view")
    page.get_by_label("Locality").select_option(label="Raja Park")
    page.get_by_label("Exact address").fill("Flat 3, Hidden Lane")
    page.get_by_label("Monthly rent").fill("8500")
    page.get_by_label("Deposit").fill("17000")
    page.get_by_label("Monthly maintenance").fill("0")
    page.get_by_label("Available from").fill("2099-01-01")
    page.get_by_label("Room", exact=True).select_option("private")
    page.get_by_label("Flat", exact=True).select_option("2_bhk")
    page.get_by_label("Furnishing").select_option("semi_furnished")
    page.get_by_label("Wi-Fi").check()
    page.get_by_label("Who can move in?").select_option("any")
    page.get_by_label("House rules").fill("No smoking indoors")
    page.get_by_role("button", name="Save and continue").click()

    page.get_by_label("Add a photo").set_input_files([photo_file] * 5)
    page.get_by_role("button", name="Add photo").click()
    expect(page.get_by_text("5 of 5 to 10 photos.")).to_be_visible()

    page.get_by_role("link", name="Continue to residents").click()
    page.get_by_role("button", name="Publish listing").click()
    expect(page.get_by_text("30 days left")).to_be_visible()


def test_seeker_asks_and_lister_accepts(page: Page, other_page: Page) -> None:
    with Session(get_engine()) as session:
        lister = add_member(session, "owner@example.com", phone="9000000001")
        add_listing(session, lister, title="Room for the journey")
        add_member(session, "seeker@example.com", full_name="Sana Seeker", phone="9000000002")

    _log_in(page, "seeker@example.com")
    page.get_by_role("link", name="Room for the journey").click()
    page.get_by_label("Message").fill("Is it still free?")
    page.get_by_role("button", name="Send interest").click()
    expect(page.get_by_text("Pending")).to_be_visible()
    expect(page.get_by_text("9000000001")).to_have_count(0)

    _log_in(other_page, "owner@example.com")
    other_page.goto("/home")
    other_page.get_by_role("link", name="See all requests").click()
    expect(other_page.get_by_text("Is it still free?")).to_be_visible()
    other_page.get_by_role("button", name="Accept").click()
    expect(other_page.get_by_role("link", name="9000000002")).to_be_visible()

    page.reload()
    expect(page.get_by_role("link", name="9000000001")).to_be_visible()
    expect(page.get_by_text("Flat 12, Secret Street")).to_be_visible()


def test_guest_logs_in_only_to_contact_a_lister(page: Page) -> None:
    with Session(get_engine()) as session:
        lister = add_member(session, "host@example.com", phone="9000000003")
        add_listing(session, lister, title="Room for a guest")
        add_member(session, "guest@example.com", phone="9000000004")

    page.goto("/")
    # Other journeys leave rooms behind, so look inside this room's card only.
    card = page.get_by_role("listitem").filter(has_text="Room for a guest")
    card.get_by_role("button", name="Next photo").click()
    expect(card.get_by_role("img", name="Photo 2 of 5")).to_be_in_viewport()
    page.get_by_role("link", name="Room for a guest").click()
    page.get_by_role("link", name="Log in to contact").click()
    page.get_by_label("Email").fill("guest@example.com")
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Log in").click()

    expect(page.get_by_role("heading", name="Room for a guest")).to_be_visible()
    expect(page.get_by_role("button", name="Send interest")).to_be_visible()
