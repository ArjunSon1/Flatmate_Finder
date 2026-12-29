from collections.abc import Mapping
from typing import Any

from fastapi import Request, Response, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.labels import label, rupees
from app.core.paths import TEMPLATES_DIR
from app.core.settings import get_settings


def _values_for_every_page(request: Request) -> dict[str, Any]:
    return {
        "csrf_token": request.state.csrf_token,
        "current_user": getattr(request.state, "current_user", None),
        "contact_email": get_settings().contact_email,
    }


templates = Jinja2Templates(directory=TEMPLATES_DIR, context_processors=[_values_for_every_page])
templates.env.filters["label"] = label
templates.env.filters["rupees"] = rupees


def render_invalid_form(
    request: Request, template: str, fields: Mapping[str, Any], messages: Mapping[str, str]
) -> Response:
    return templates.TemplateResponse(
        request,
        template,
        {"fields": fields, "messages": messages},
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
    )


def redirect_to(path: str) -> RedirectResponse:
    """Redirects with GET, so reloading the next page never submits a form twice."""
    return RedirectResponse(path, status_code=status.HTTP_303_SEE_OTHER)
