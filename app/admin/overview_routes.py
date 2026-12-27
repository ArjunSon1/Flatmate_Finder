"""Everything on the site, for admins. They see contact details that members have to ask for."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import HTMLResponse

from app.admin import repository
from app.admin.dependencies import require_admin
from app.admin.moderation import ModerationDep
from app.core.database import DbSession, RecordId
from app.core.error_pages import NotFound
from app.core.templating import redirect_to, templates
from app.integrations.photos import PhotoCleanupDep
from app.listings.models import Listing
from app.profiles.models import Profile

PageNumber = Annotated[int, Query(ge=1, le=10_000)]

router = APIRouter(
    prefix="/admin", default_response_class=HTMLResponse, dependencies=[Depends(require_admin)]
)


@router.get("/listings")
def show_listings(request: Request, session: DbSession, page: PageNumber = 1) -> Response:
    context = {"page": repository.list_listings(session, page)}
    return templates.TemplateResponse(request, "admin/listings.html", context)


@router.get("/listings/{listing_id}")
def show_listing(listing_id: RecordId, request: Request, session: DbSession) -> Response:
    listing = session.get(Listing, listing_id)
    if listing is None:
        raise NotFound
    return templates.TemplateResponse(request, "admin/listing.html", {"listing": listing})


@router.post("/listings/{listing_id}/remove")
def remove_listing(
    listing_id: RecordId, moderation: ModerationDep, cleanup: PhotoCleanupDep
) -> Response:
    cleanup.delete_later(moderation.remove_listing(listing_id))
    return redirect_to("/admin/listings")


@router.get("/members")
def show_members(request: Request, session: DbSession, page: PageNumber = 1) -> Response:
    context = {"page": repository.list_members(session, page)}
    return templates.TemplateResponse(request, "admin/members.html", context)


@router.get("/members/{user_id}")
def show_member(user_id: RecordId, request: Request, session: DbSession) -> Response:
    member = repository.find_member(session, user_id)
    if member is None:
        raise NotFound
    context = {
        "member": member,
        "profile": session.get(Profile, user_id),
        "listings": repository.list_listings_of(session, member),
    }
    return templates.TemplateResponse(request, "admin/member.html", context)


@router.post("/members/{user_id}/shut-off")
def shut_off_member(user_id: RecordId, moderation: ModerationDep) -> Response:
    moderation.shut_off(user_id)
    return redirect_to(f"/admin/members/{user_id}")


@router.post("/members/{user_id}/restore")
def restore_member(user_id: RecordId, moderation: ModerationDep) -> Response:
    moderation.restore(user_id)
    return redirect_to(f"/admin/members/{user_id}")


@router.get("/requests")
def show_requests(request: Request, session: DbSession, page: PageNumber = 1) -> Response:
    context = {"page": repository.list_requests(session, page)}
    return templates.TemplateResponse(request, "admin/requests.html", context)
