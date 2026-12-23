from fastapi import Depends, FastAPI, Request, Response
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from app.auth.dependencies import LoginRequired, VerifiedEmailRequired
from app.auth.email_verification_routes import router as email_verification_router
from app.auth.routes import router as auth_router
from app.core.csrf import provide_csrf_token, verify_csrf_token
from app.core.error_pages import show_error_page
from app.core.paths import STATIC_DIR
from app.core.security_headers import add_security_headers
from app.core.templating import redirect_to
from app.health.routes import router as health_router
from app.home.routes import router as home_router
from app.landing.routes import router as landing_router

ROUTERS = [
    health_router,
    landing_router,
    auth_router,
    email_verification_router,
    home_router,
]


def create_app() -> FastAPI:
    app = FastAPI(
        title="Flatmate Finder",
        # API docs are off: this is a website, and the docs page would list every route publicly.
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        # Set here and not per route, so a new form cannot forget it.
        dependencies=[Depends(verify_csrf_token)],
    )
    app.middleware("http")(provide_csrf_token)
    app.middleware("http")(add_security_headers)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.add_exception_handler(HTTPException, show_error_page)
    app.add_exception_handler(LoginRequired, _send_to_login)
    app.add_exception_handler(VerifiedEmailRequired, _send_to_email_verification)
    for router in ROUTERS:
        app.include_router(router)
    return app


async def _send_to_login(request: Request, error: Exception) -> Response:
    return redirect_to("/login")


async def _send_to_email_verification(request: Request, error: Exception) -> Response:
    return redirect_to("/verify-email")


app = create_app()
