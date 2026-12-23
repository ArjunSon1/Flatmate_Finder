from http import HTTPStatus

from fastapi import Request, Response
from starlette.exceptions import HTTPException

from app.core.templating import templates


async def show_error_page(request: Request, error: Exception) -> Response:
    if not isinstance(error, HTTPException):
        raise error
    return templates.TemplateResponse(
        request,
        "error.html",
        {"title": HTTPStatus(error.status_code).phrase, "detail": error.detail},
        status_code=error.status_code,
        headers=error.headers,
    )
