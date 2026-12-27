from collections.abc import Awaitable, Callable

from fastapi import Request, Response, status
from starlette.exceptions import HTTPException

from app.core.error_pages import show_error_page

# Above the 5 MB photo limit, so slightly too large photos still get a message next to the field.
MAX_REQUEST_BYTES = 10 * 1024 * 1024


async def limit_request_size(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Refuses huge uploads before they are read, because reading them fills the server's disk."""
    if "transfer-encoding" in request.headers:
        problem = HTTPException(status.HTTP_411_LENGTH_REQUIRED, "The upload has no size.")
        return await show_error_page(request, problem)
    if int(request.headers.get("content-length", 0)) > MAX_REQUEST_BYTES:
        problem = HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, "This file is too large. Photos can be 5 MB."
        )
        return await show_error_page(request, problem)
    return await call_next(request)
