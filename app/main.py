from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.core.paths import STATIC_DIR
from app.core.security_headers import add_security_headers
from app.health.routes import router as health_router
from app.landing.routes import router as landing_router


def create_app() -> FastAPI:
    # API docs are off: this is a website, and the docs page would list every route publicly.
    app = FastAPI(title="Flatmate Finder", docs_url=None, redoc_url=None, openapi_url=None)
    app.middleware("http")(add_security_headers)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.include_router(health_router)
    app.include_router(landing_router)
    return app


app = create_app()
