"""FastAPI application entry point: `uvicorn app.main:app`."""

import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI

from app.core import auth, security
from app.core.csrf import CSRFMiddleware
from app.core.db import dispose_engine, get_sessionmaker
from app.core.errors import UnhandledErrorMiddleware, install_error_handlers
from app.core.files import get_file_store
from app.core.logging import RequestLogMiddleware, configure_logging
from app.core.rules import get_rule_table
from app.core.settings import get_settings
from app.modules.coach.chat.routes import router as chat_router
from app.modules.coach.explanation import service as coach_explanation
from app.modules.identity import service as identity_service
from app.modules.identity.routes import router as identity_router
from app.modules.swings import startup as swings_startup
from app.modules.swings.analysis import worker as analysis_worker
from app.modules.swings.analysis.routes import router as analysis_router
from app.modules.swings.history.routes import router as history_router
from app.modules.swings.library import playback as swings_playback
from app.modules.swings.library.routes import router as library_router
from app.modules.swings.upload.routes import router as upload_router
from app.modules.system import samples as system_samples
from app.modules.system.routes import router as system_router

log = logging.getLogger("app")

BACKEND_DIR = Path(__file__).resolve().parent.parent


def run_migrations() -> None:
    """`alembic upgrade head` (AR-30). Runs in a worker thread: env.py uses asyncio.run."""
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "app" / "migrations"))
    command.upgrade(cfg, "head")


async def _catch_up_then_start(worker: analysis_worker.AnalysisWorker) -> None:
    """The startup playback catch-up, then the worker's first claim (it never fails the start)."""
    try:
        await swings_startup.transcode_pending_playback()
    except asyncio.CancelledError:
        raise
    except Exception as exc:  # noqa: BLE001 - the worker starts anyway
        log.error("event=playback_catchup outcome=failed exc=%s", type(exc).__name__)
    worker.start()


def make_lifespan(*, start_worker: bool) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # The JWT secret first: a refused secret stops startup before anything else runs (AR-22).
        security.init_jwt_secret(get_settings())
        # Then the rule table (AR-7): already loaded when the system schemas were imported (a bad
        # rules.yaml stops the app at import); kept here as an explicit startup step.
        rules = get_rule_table()
        # With `APP_ENV=demo`, log the bundled sample clips (Story 8.1); reads no DB, never raises.
        system_samples.log_bundled_samples(get_settings(), system_samples.SAMPLES_DIR)
        # The coach's grounded explanation writer replaces the template-only writer (Story 4.3); it
        # never raises because a key or model is missing (then it falls back to the template).
        coach_explanation.register_coach_explanation_writer(get_settings(), rules)
        # The playback transcode runs after every terminal write (Story 5.1); registered once.
        swings_playback.register_playback_hook()
        log.info("event=migrations_start")
        await asyncio.to_thread(run_migrations)
        log.info("event=migrations_done")
        # The orphan sweep runs after the migrations and before any request (AR-15).
        await swings_startup.run_startup_sweep()
        # Then the jobs a stopped process left `running` become `failed`/`restart`, before the worker
        # starts, so none of this process's jobs is touched (AR-16). Runs without the worker too.
        await swings_startup.fail_running_analyses()
        # Then the one analysis worker (AR-16); API tests run without it. In a background task, the
        # clips left `pending` get their playback copy first, then the worker starts (Story 5.1), so
        # requests are served during a long catch-up.
        worker = None
        starter: asyncio.Task[None] | None = None
        if start_worker:
            worker = analysis_worker.AnalysisWorker(get_sessionmaker(), get_file_store(), rules)
            starter = asyncio.create_task(_catch_up_then_start(worker), name="playback-catchup")
        try:
            yield
        finally:
            if starter is not None:
                starter.cancel()
                await asyncio.gather(starter, return_exceptions=True)
            if worker is not None:
                await worker.stop()
            await dispose_engine()

    return lifespan


def create_app(*, start_worker: bool = True) -> FastAPI:
    configure_logging()
    settings = get_settings()
    app = FastAPI(
        title="AIcoach",
        lifespan=make_lifespan(start_worker=start_worker),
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
    # Before `analysis_router`: `/api/analyses/compare` must never reach `/api/analyses/{analysis_id}`.
    app.include_router(history_router)
    app.include_router(analysis_router)
    app.include_router(library_router)
    app.include_router(chat_router)
    # `app.core.auth.current_user` loads the caller through the identity slice (core never imports it).
    auth.set_user_loader(identity_service.load_user)
    return app


app = create_app()
