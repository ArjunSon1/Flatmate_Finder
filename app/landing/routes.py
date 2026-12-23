from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse

from app.auth.dependencies import OptionalUser
from app.core.database import DbSession
from app.core.templating import templates
from app.locations.repository import list_active_cities

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
def show_landing_page(request: Request, session: DbSession, user: OptionalUser) -> Response:
    return templates.TemplateResponse(
        request, "landing.html", {"cities": list_active_cities(session)}
    )
