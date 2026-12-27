"""Ids come from addresses and forms, so anyone can change them to something impossible."""

import pytest
from sqlalchemy.orm import Session

from app.profiles.models import LifestylePreferences
from tests.helpers import LIFESTYLE_FIELDS, Visitor, add_admin, add_member

TOO_BIG = 2**31  # One more than a PostgreSQL integer can hold.


@pytest.mark.parametrize("record_id", [TOO_BIG, 0, -1, "abc"])
@pytest.mark.parametrize("page", ["/rooms/{}", "/members/{}", "/my-listings/{}/edit"])
def test_page_with_an_impossible_id_does_not_exist(
    session: Session, visitor: Visitor, page: str, record_id: object
) -> None:
    add_member(session)
    visitor.log_in()
    response = visitor.open(page.format(record_id))
    assert response.status_code == 404
    assert "Go to the start page" in response.text


@pytest.mark.parametrize(
    "action",
    [
        f"/rooms/{TOO_BIG}/request",
        f"/requests/{TOO_BIG}/accept",
        f"/my-listings/{TOO_BIG}/delete",
    ],
)
def test_action_on_an_impossible_id_does_not_exist(
    session: Session, visitor: Visitor, action: str
) -> None:
    add_member(session)
    visitor.log_in()
    assert visitor.submit(action).status_code == 404


def test_admin_page_with_an_impossible_id_does_not_exist(
    session: Session, visitor: Visitor
) -> None:
    add_admin(session)
    visitor.log_in("admin@example.com")
    assert visitor.open(f"/admin/verifications/{TOO_BIG}/file").status_code == 404


@pytest.mark.parametrize(
    "query",
    [
        f"city_id={TOO_BIG}&budget_min=0&budget_max=9000",
        f"city_id=1&budget_min=0&budget_max=9000&locality_ids={TOO_BIG}",
    ],
)
def test_search_with_an_impossible_id_is_rejected(
    session: Session, visitor: Visitor, query: str
) -> None:
    add_member(session)
    visitor.log_in()
    assert visitor.open(f"/search?{query}").status_code == 422


@pytest.mark.parametrize("field", ["city_id", "locality_ids"])
def test_lifestyle_form_with_an_impossible_id_is_rejected(
    session: Session, visitor: Visitor, field: str
) -> None:
    member = add_member(session)
    visitor.log_in()
    answers = {
        **LIFESTYLE_FIELDS,
        "city_id": session.get_one(LifestylePreferences, member.id).city_id,
        field: TOO_BIG,
    }
    assert visitor.submit("/lifestyle", **answers).status_code == 422
