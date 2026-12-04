"""FastAPI application entry point: `uvicorn app.main:app`."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI

from app.core import auth, security
from app.core.csrf import CSRFMiddleware
from app.core.db import dispose_engine
from app.core.errors import UnhandledErrorMiddleware, install_error_handlers
from app.core.logging import RequestLogMiddleware, configure_logging
from app.core.rules import get_rule_table
from app.core.settings import get_settings
from app.modules.identity import service as identity_service
from app.modules.identity.routes import router as identity_router
from app.modules.swings import startup as swings_startup
from app.modules.swings.upload.routes import router as upload_router
from app.modules.system.routes import router as system_router

log = logging.getLogger("app")

BACKEND_DIR = Path(__file__).resolve().parent.parent


def run_migrations() -> None:
    """`alembic upgrade head` (AR-30). Runs in a worker thread: env.py uses asyncio.run."""
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "app" / "migrations"))
    command.upgrade(cfg, "head")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    # The JWT secret first: a refused secret stops startup before anything else runs (AR-22).
    security.init_jwt_secret(get_settings())
    # Then the rule table (AR-7): already loaded when the system schemas were imported (a bad
    # rules.yaml stops the app at import); kept here as an explicit startup step.
    get_rule_table()
    log.info("event=migrations_start")
    await asyncio.to_thread(run_migrations)
    log.info("event=migrations_done")
    # The orphan sweep runs after the migrations and before any request (AR-15).
    await swings_startup.run_startup_sweep()
    try:
        yield
    finally:
        await dispose_engine()


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    app = FastAPI(
        title="AIcoach",
        lifespan=lifespan,
        openapi_url="/api/openapi.json",
        # Interactive docs are off in the demo/examiner stack.
        docs_url=None if settings.APP_ENV == "demo" else "/api/docs",
        redoc_url=None,
    )
    install_error_handlers(app)
    # Starlette runs the last-added middleware first: request logging is outermost, then CSRF,
    # so CSRF refuses before routing and the refusal is still logged; unhandled errors innermost.
    app.add_middleware(UnhandledErrorMiddleware)
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(RequestLogMiddleware)
    app.include_router(system_router)
    app.include_router(identity_router)
    app.include_router(upload_router)
    # `app.core.auth.current_user` loads the caller through the identity slice (core never imports it).
    auth.set_user_loader(identity_service.load_user)
    return app


app = create_app()
