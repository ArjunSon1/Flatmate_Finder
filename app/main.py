from fastapi import Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

from app.admin.overview_routes import router as admin_overview_router
from app.admin.routes import router as admin_router
from app.auth.dependencies import LoginRequired, VerifiedEmailRequired
from app.auth.email_verification_routes import router as email_verification_router
from app.auth.password_routes import router as password_router
from app.auth.routes import router as auth_router
from app.core.csrf import provide_csrf_token, verify_csrf_token
from app.core.error_pages import NotFound, show_error_page, show_not_found_page
from app.core.paths import LOCAL_IMAGES_DIR, STATIC_DIR
from app.core.request_size import limit_request_size
from app.core.security_headers import add_security_headers
from app.core.settings import ImageStoreProvider, get_settings
from app.core.templating import redirect_to, templates
from app.health.routes import router as health_router
from app.home.routes import router as home_router
from app.integrations.image_store import LOCAL_IMAGES_URL, image_url
from app.landing.routes import router as landing_router
from app.listings.routes import router as listings_router
from app.profiles.dependencies import LifestyleRequired, ProfileRequired
from app.profiles.public_routes import router as public_profiles_router
from app.profiles.routes import router as profiles_router
from app.requests.routes import router as requests_router
from app.search.routes import router as search_router
from app.verification.routes import router as verification_router

ROUTERS = [
    health_router,
    landing_router,
    auth_router,
    email_verification_router,
    password_router,
    home_router,
    profiles_router,
    verification_router,
    listings_router,
    search_router,
    public_profiles_router,
    requests_router,
    admin_router,
    admin_overview_router,
]

# Where to send someone who first has to complete an earlier step.
PAGES_BY_MISSING_STEP: dict[type[Exception], str] = {
    LoginRequired: "/login",
    VerifiedEmailRequired: "/verify-email",
    ProfileRequired: "/profile",
    LifestyleRequired: "/lifestyle",
}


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
    # The last one added runs first.
    app.middleware("http")(limit_request_size)
    app.middleware("http")(provide_csrf_token)
    app.middleware("http")(add_security_headers)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.add_exception_handler(HTTPException, show_error_page)
    app.add_exception_handler(NotFound, show_not_found_page)
    # Forms check their own fields, so FastAPI itself only ever rejects an id in the address.
    app.add_exception_handler(RequestValidationError, show_not_found_page)
    for missing_step in PAGES_BY_MISSING_STEP:
        app.add_exception_handler(missing_step, _send_to_missing_step)
    templates.env.filters["image_url"] = image_url
    if get_settings().image_store is ImageStoreProvider.LOCAL:
        LOCAL_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
        app.mount(LOCAL_IMAGES_URL, StaticFiles(directory=LOCAL_IMAGES_DIR), name="media")
    for router in ROUTERS:
        app.include_router(router)
    return app


async def _send_to_missing_step(request: Request, error: Exception) -> Response:
    return redirect_to(PAGES_BY_MISSING_STEP[type(error)])


app = create_app()
