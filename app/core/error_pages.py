from http import HTTPStatus

from fastapi import Request, Response, status
from starlette.exceptions import HTTPException

from app.core.templating import templates


class NotFound(Exception):
    """Something does not exist, or this visitor must not learn that it does."""


async def show_not_found_page(request: Request, error: Exception) -> Response:
    problem = HTTPException(status.HTTP_404_NOT_FOUND, "This page does not exist.")
    return await show_error_page(request, problem)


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
