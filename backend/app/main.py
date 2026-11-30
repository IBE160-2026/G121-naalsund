"""FastAPI application entry point: `uvicorn app.main:app`."""

import asyncio
import logging
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI

from app.core.db import dispose_engine
from app.core.settings import get_settings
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
    log.info("event=migrations_start")
    await asyncio.to_thread(run_migrations)
    log.info("event=migrations_done")
    try:
        yield
    finally:
        await dispose_engine()


def configure_logging() -> None:
    """Plain `key=value` lines to stdout. Never log env values."""
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO,
            stream=sys.stdout,
            format="ts=%(asctime)s level=%(levelname)s logger=%(name)s %(message)s",
        )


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
    app.include_router(system_router)
    return app


app = create_app()
