import logging
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.models import City

logger = logging.getLogger(__name__)

APP_DIR = Path(__file__).parent
templates = Jinja2Templates(directory=APP_DIR / "templates")

SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' https://res.cloudinary.com; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    ),
    "Referrer-Policy": "same-origin",
    "X-Content-Type-Options": "nosniff",
}

# API docs are off: this is a website, and the docs page would list every route publicly.
app = FastAPI(title="Flatmate Finder", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")

DbSession = Annotated[Session, Depends(get_session)]


@app.middleware("http")
async def add_security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    response.headers.update(SECURITY_HEADERS)
    return response


@app.get("/", response_class=HTMLResponse)
def landing(request: Request, session: DbSession) -> Response:
    cities = session.scalars(select(City).where(City.is_active).order_by(City.name)).all()
    return templates.TemplateResponse(request, "landing.html", {"cities": cities})


@app.get("/healthz")
def healthz() -> dict[str, str]:
    """The process is up. Does not touch the database, so a sleeping one cannot fail a deploy."""
    return {"status": "ok"}


@app.get("/readyz")
def readyz(session: DbSession) -> JSONResponse:
    """The database answers too."""
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Database check failed")
        return JSONResponse({"status": "database unavailable"}, status_code=503)
    return JSONResponse({"status": "ok"})
