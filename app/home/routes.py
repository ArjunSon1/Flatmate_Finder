from fastapi import APIRouter, Request, Response
from fastapi.responses import HTMLResponse

from app.auth.dependencies import VerifiedUser
from app.core.templating import templates

router = APIRouter()


@router.get("/home", response_class=HTMLResponse)
def show_home(request: Request, user: VerifiedUser) -> Response:
    return templates.TemplateResponse(request, "home.html")
