from collections.abc import Mapping
from typing import Any

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.core.database import DbSession, RecordId
from app.core.forms import FormError, SubmittedForm
from app.core.templating import redirect_to, templates
from app.integrations.photos import PhotoCleanupDep
from app.listings import models, service
from app.listings.service import ListingRuleBroken, OwnListings, OwnListingsDep
from app.locations.repository import list_active_cities
from app.profiles.dependencies import CurrentMember

MY_LISTINGS = "/my-listings"

router = APIRouter(prefix=MY_LISTINGS, default_response_class=HTMLResponse)


@router.get("")
def show_my_listings(request: Request, listings: OwnListingsDep) -> Response:
    return _render_my_listings(request, listings)


@router.get("/new")
def show_new_listing(request: Request, session: DbSession, member: CurrentMember) -> Response:
    return _render_details(request, session, None, {})


@router.post("/new")
def create_listing(
    request: Request, session: DbSession, listings: OwnListingsDep, submission: SubmittedForm
) -> Response:
    try:
        listing = listings.create_draft(submission)
    except FormError as error:
        fields = submission.fields_with_choices("amenities")
        return _render_details(request, session, None, fields, error.messages)
    return redirect_to(f"{MY_LISTINGS}/{listing.id}/photos")


@router.get("/{listing_id}/edit")
def show_details(
    listing_id: RecordId, request: Request, session: DbSession, listings: OwnListingsDep
) -> Response:
    listing = listings.get(listing_id)
    return _render_details(request, session, listing, service.listing_fields(listing))


@router.post("/{listing_id}/edit")
def save_details(
    listing_id: RecordId,
    request: Request,
    session: DbSession,
    listings: OwnListingsDep,
    submission: SubmittedForm,
) -> Response:
    try:
        listings.update_details(listing_id, submission)
    except FormError as error:
        fields = submission.fields_with_choices("amenities")
        listing = listings.get(listing_id)
        return _render_details(request, session, listing, fields, error.messages)
    return redirect_to(f"{MY_LISTINGS}/{listing_id}/photos")


@router.get("/{listing_id}/photos")
def show_photos(listing_id: RecordId, request: Request, listings: OwnListingsDep) -> Response:
    return _render_photos(request, listings.get(listing_id))


@router.post("/{listing_id}/photos")
def add_photo(
    listing_id: RecordId, request: Request, listings: OwnListingsDep, submission: SubmittedForm
) -> Response:
    try:
        listings.add_photo(listing_id, submission.image)
    except FormError as error:
        return _render_photos(request, listings.get(listing_id), error.messages)
    return redirect_to(f"{MY_LISTINGS}/{listing_id}/photos")


@router.post("/{listing_id}/photos/{photo_id}/delete")
def remove_photo(
    listing_id: RecordId,
    photo_id: RecordId,
    request: Request,
    listings: OwnListingsDep,
    cleanup: PhotoCleanupDep,
) -> Response:
    try:
        cleanup.delete_later([listings.remove_photo(listing_id, photo_id)])
    except ListingRuleBroken as error:
        return _render_photos(request, listings.get(listing_id), {"form": str(error)})
    return redirect_to(f"{MY_LISTINGS}/{listing_id}/photos")


@router.get("/{listing_id}/residents")
def show_residents(listing_id: RecordId, request: Request, listings: OwnListingsDep) -> Response:
    return _render_residents(request, listings.get(listing_id), {})


@router.post("/{listing_id}/residents")
def add_resident(
    listing_id: RecordId, request: Request, listings: OwnListingsDep, submission: SubmittedForm
) -> Response:
    try:
        listings.add_resident(listing_id, submission)
    except FormError as error:
        listing = listings.get(listing_id)
        return _render_residents(request, listing, submission.fields, error.messages)
    return redirect_to(f"{MY_LISTINGS}/{listing_id}/residents")


@router.post("/{listing_id}/residents/{resident_id}/delete")
def remove_resident(
    listing_id: RecordId, resident_id: RecordId, listings: OwnListingsDep, cleanup: PhotoCleanupDep
) -> Response:
    cleanup.delete_later([listings.remove_resident(listing_id, resident_id)])
    return redirect_to(f"{MY_LISTINGS}/{listing_id}/residents")


@router.post("/{listing_id}/publish")
def publish(listing_id: RecordId, request: Request, listings: OwnListingsDep) -> Response:
    try:
        listings.publish(listing_id)
    except ListingRuleBroken as error:
        return _render_my_listings(request, listings, str(error))
    return redirect_to(MY_LISTINGS)


@router.post("/{listing_id}/renew")
def renew(listing_id: RecordId, request: Request, listings: OwnListingsDep) -> Response:
    try:
        listings.renew(listing_id)
    except ListingRuleBroken as error:
        return _render_my_listings(request, listings, str(error))
    return redirect_to(MY_LISTINGS)


@router.post("/{listing_id}/fill")
def mark_filled(listing_id: RecordId, request: Request, listings: OwnListingsDep) -> Response:
    try:
        listings.mark_filled(listing_id)
    except ListingRuleBroken as error:
        return _render_my_listings(request, listings, str(error))
    return redirect_to(MY_LISTINGS)


@router.post("/{listing_id}/list-again")
def list_again(listing_id: RecordId, request: Request, listings: OwnListingsDep) -> Response:
    try:
        listings.list_again(listing_id)
    except ListingRuleBroken as error:
        return _render_my_listings(request, listings, str(error))
    return redirect_to(MY_LISTINGS)


@router.post("/{listing_id}/delete")
def delete(listing_id: RecordId, listings: OwnListingsDep, cleanup: PhotoCleanupDep) -> Response:
    cleanup.delete_later(listings.delete(listing_id))
    return redirect_to(MY_LISTINGS)


def _render_my_listings(request: Request, listings: OwnListings, problem: str = "") -> Response:
    context = {"listings": listings.list_all(), "problem_text": problem}
    return templates.TemplateResponse(
        request, "listings/my_listings.html", context, status_code=_status_for(problem)
    )


def _render_details(
    request: Request,
    session: Session,
    listing: models.Listing | None,
    fields: Mapping[str, Any],
    messages: Mapping[str, str] | None = None,
) -> Response:
    context = {
        "listing": listing,
        "fields": fields,
        "messages": messages or {},
        "options": models,
        "cities": list_active_cities(session),
    }
    return templates.TemplateResponse(
        request, "listings/details_form.html", context, status_code=_status_for(messages)
    )


def _render_photos(
    request: Request, listing: models.Listing, messages: Mapping[str, str] | None = None
) -> Response:
    context = {
        "listing": listing,
        "messages": messages or {},
        "min_photos": service.MIN_PHOTOS,
        "max_photos": service.MAX_PHOTOS,
    }
    return templates.TemplateResponse(
        request, "listings/photos.html", context, status_code=_status_for(messages)
    )


def _render_residents(
    request: Request,
    listing: models.Listing,
    fields: Mapping[str, str],
    messages: Mapping[str, str] | None = None,
) -> Response:
    context = {"listing": listing, "fields": fields, "messages": messages or {}, "options": models}
    return templates.TemplateResponse(
        request, "listings/residents.html", context, status_code=_status_for(messages)
    )


def _status_for(problem: object) -> int:
    return status.HTTP_422_UNPROCESSABLE_CONTENT if problem else status.HTTP_200_OK
