import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.database import DbSession

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/healthz")
def report_process_is_up() -> dict[str, str]:
    """Skips the database on purpose: a sleeping one must not fail a deploy."""
    return {"status": "ok"}


@router.get("/readyz")
def report_database_is_reachable(session: DbSession) -> JSONResponse:
    try:
        session.execute(text("SELECT 1"))
    except SQLAlchemyError:
        logger.exception("Readiness check could not reach the database")
        return JSONResponse({"status": "database unavailable"}, status_code=503)
    else:
        return JSONResponse({"status": "ok"})
