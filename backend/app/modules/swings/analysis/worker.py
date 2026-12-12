"""The analysis worker: one in-process job loop that runs the engine off the event loop (AR-16, AD-5, AD-6).

The `analyses` row is the job. The loop claims the oldest `queued` row with `FOR UPDATE SKIP LOCKED`
(`repo_system.claim_next_queued`), polling about every second when idle. Per job, in order:

1. delete the analysis's old `keyframes/` folder and any stale engine scratch `tmp/{analysis_id}/`;
2. run the engine on the stored clip in a one-process spawn pool (`runner.run_engine`), with
   `out_dir = tmp/{analysis_id}/`; every `on_step` arrives through a multiprocessing queue and is
   written to `analyses.progress` while the row is still `running`; the queue is drained up to the
   child's `end` message, so no progress write comes after the terminal write;
3. a result (not a rejection) gets its explanation: the registered `ExplanationWriter` under
   `LLM_TIMEOUT_SECONDS + WRITER_GRACE_SECONDS` (the grace lets a writer's own `LLM_TIMEOUT_SECONDS`
   fallback fire first), with `swings.service.current_analysis_id()` set for its log lines; the
   template writer on any error or timeout is the last net (the step never fails);
4. import `tmp/{analysis_id}/keyframes/*.jpg` to `users/{uid}/analyses/{aid}/keyframes/`, delete
   the scratch folder;
5. one conditional terminal `UPDATE … WHERE status='running'` (`repo_system.finish_job`); if it
   matched no row (the player or the analysis was deleted meanwhile), delete everything imported
   for the job (the whole `users/{uid}/` folder when the player's `users` row is gone, Story 5.7);
   else await the after-terminal hooks (each in its own try/except).

An engine exception (anything the pool future raises, `BrokenProcessPool` included) is `failed` with
`error="engine_error"`: the running step is `stopped`, no result, the scratch deleted, the clip kept.

The engine call has a deadline `ANALYSIS_TIMEOUT_SECONDS` after the claim (`started_at`, on the loop's
monotonic clock). When it passes, the pool is terminated (killing the child) and a new one-process
pool is created, and only then is the job written `failed` with `error="timeout"` (same cleanup as an
engine exception), so a hanging engine never blocks the next job.

Every failure path logs exactly one line,
`event=analysis_failed analysis_id=<id> error=<code> step=<step id|none> exc=<type name|none>`.
Logs carry IDs only, never a file name, an email, file contents or an exception message.

Stopping the worker cancels the loop and terminates the pool; a job still running keeps its
`running` row, and the next start turns it into `failed`/`restart` (`swings/startup.py`).
"""

import asyncio
import logging
import multiprocessing
import queue as queue_module
import re
from concurrent.futures import Future, ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import UUID

from aicoach_engine import AnalysisResult, RuleTable, analyse
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import utcnow
from app.core.files import FileStore
from app.core.settings import get_settings
from app.modules.swings import repo_system
from app.modules.swings import service as swings_service
from app.modules.swings.analysis import runner
from app.modules.swings.analysis.explanation import TemplateExplanationWriter
from app.modules.swings.analysis.schemas import ExplanationOut
from app.modules.swings.models import AnalysisError, AnalysisStatus

log = logging.getLogger("app.swings.analysis")

# The engine reads these from `os.environ` only; the pool initializer sets them from `Settings`.
ENGINE_ENV = ("POSE_BACKEND", "MODELS_DIR", "EVENT_DETECTOR")
CANNOT_ANALYSE = "cannot_analyse"
QUEUE_POLL_SECONDS = 0.2
# After the engine future resolved, how long to wait for the child's `end` message.
END_GRACE_SECONDS = 10.0
# Added to `LLM_TIMEOUT_SECONDS` for the worker's outer timeout around the writer, so the writer's own
# timeout (and its reason-coded fallback) wins the race (Story 4.3).
WRITER_GRACE_SECONDS = 5.0
_KEYFRAME_FILE = re.compile(r"^[a-z_]+\.jpg$")


class _NoClip(Exception):
    """The analysis's clip row is gone, so there is nothing to run."""


class _Timeout(Exception):
    """The engine call ran past the job's deadline; the pool was already killed and recreated."""


class AnalysisWorker:
    def __init__(
        self,
        sessionmaker: async_sessionmaker[AsyncSession],
        store: FileStore,
        rules: RuleTable,
        *,
        engine_fn: runner.EngineFn = analyse,
        poll_interval: float = 1.0,
        analysis_timeout: float | None = None,
    ) -> None:
        self._sessionmaker = sessionmaker
        self._store = store
        self._rules = rules
        self._engine_fn = engine_fn
        self._poll_interval = poll_interval
        self._analysis_timeout = (
            float(get_settings().ANALYSIS_TIMEOUT_SECONDS) if analysis_timeout is None else analysis_timeout
        )
        self._pool: ProcessPoolExecutor | None = None
        self._queue: Any = None
        self._task: asyncio.Task[None] | None = None

    # --- Lifecycle -----------------------------------------------------------------------------

    def start(self) -> None:
        """Start the job loop on the running event loop (once)."""
        if self._task is None:
            self._task = asyncio.get_running_loop().create_task(self._loop(), name="analysis-worker")
            log.info("event=worker_started")

    async def stop(self) -> None:
        """Cancel the loop and shut the pool down; a child still running is terminated."""
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self._shutdown_pool()
        log.info("event=worker_stopped")

    async def _loop(self) -> None:
        while True:
            try:
                ran = await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - the loop survives a database hiccup
                log.error("event=worker_error exc=%s", type(exc).__name__)
                ran = False
            if not ran:
                await asyncio.sleep(self._poll_interval)

    def _ensure_pool(self) -> tuple[ProcessPoolExecutor, Any]:
        if self._pool is None:
            context = multiprocessing.get_context("spawn")
            self._queue = context.Queue()
            settings = get_settings()
            env = {key: str(getattr(settings, key) or "") for key in ENGINE_ENV}
            self._pool = ProcessPoolExecutor(
                max_workers=1, mp_context=context, initializer=runner.init_child, initargs=(self._queue, env)
            )
        return self._pool, self._queue

    def _shutdown_pool(self) -> None:
        pool, queue, self._pool, self._queue = self._pool, self._queue, None, None
        if pool is not None:
            try:
                # Python 3.14: terminate the child (a running engine) and shut the executor down.
                pool.terminate_workers()
            except Exception:  # noqa: BLE001 - already broken or gone
                pool.shutdown(wait=False, cancel_futures=True)
        if queue is not None:
            queue.close()
            queue.cancel_join_thread()

    # --- One job -------------------------------------------------------------------------------

    async def run_once(self) -> bool:
        """Claim and run one job; False when nothing was queued."""
        # `started_at` and the monotonic clock together: the job's deadline counts from the claim.
        started_at = utcnow()
        deadline = asyncio.get_running_loop().time() + self._analysis_timeout
        async with self._sessionmaker() as session:
            job = await repo_system.claim_next_queued(session, started_at)
            await session.commit()
        if job is None:
            return False
        log.info("event=analysis_started analysis_id=%s", job.analysis_id)
        await self._run(job, started_at, deadline)
        return True

    async def _run(self, job: repo_system.ClaimedJob, started_at: datetime, deadline: float) -> None:
        store = self._store
        progress = swings_service.initial_progress()
        scratch = store.scratch_dir(job.analysis_id)
        keyframes = store.keyframes_dir(job.user_id, job.analysis_id)
        try:
            await asyncio.to_thread(self._delete_trees, keyframes, scratch)
            if job.clip_id is None or job.ext is None:
                raise _NoClip
            video = store.clip_original(job.user_id, job.clip_id, job.ext)
            result = await self._run_engine(job.analysis_id, video, scratch, progress, deadline)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - every engine error is `failed`, never a result
            await self._fail(job, started_at, progress, exc, scratch, keyframes)
            return

        try:
            if result.main_finding == CANNOT_ANALYSE:
                # The engine's own step states stay as sent; the writer is not called.
                status = AnalysisStatus.REJECTION
            else:
                status = AnalysisStatus.RESULT
                if result.main_finding is not None:
                    result = await self._explain(job.analysis_id, result, progress)
            await asyncio.to_thread(self._import_key_frames, scratch, keyframes)
            await asyncio.to_thread(self._delete_trees, scratch)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - e.g. a file error while importing the key frames
            await self._fail(job, started_at, progress, exc, scratch, keyframes)
            return
        await self._finish(job, started_at, status, result.model_dump(mode="json"), progress, None)

    async def _run_engine(
        self, analysis_id: UUID, video: Path, scratch: Path, progress: dict[str, Any], deadline: float
    ) -> AnalysisResult:
        pool, queue = self._ensure_pool()
        concurrent = pool.submit(
            runner.run_engine, self._engine_fn, str(analysis_id), str(video), self._rules, str(scratch)
        )
        limit = asyncio.timeout_at(deadline)
        try:
            async with limit:
                try:
                    await self._drain(analysis_id, queue, concurrent, progress)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    # The child may still be running this job: kill it so the next job does not queue behind it.
                    self._shutdown_pool()
                    raise
                try:
                    return await asyncio.wrap_future(concurrent)
                except BrokenProcessPool:
                    # The child died: this pool can run nothing more; the next job gets a fresh one.
                    self._shutdown_pool()
                    raise
        except TimeoutError:
            if not limit.expired():
                raise  # the engine itself raised a TimeoutError: an ordinary engine error
            # The deadline passed: kill the child, create the new pool, only then may `failed` be written.
            self._shutdown_pool()
            self._ensure_pool()
            raise _Timeout from None

    async def _drain(
        self, analysis_id: UUID, queue: Any, concurrent: "Future[AnalysisResult]", progress: dict[str, Any]
    ) -> None:
        """Relay the child's messages into `progress` until its `end` (or the child is gone)."""
        loop = asyncio.get_running_loop()
        deadline: float | None = None
        wanted = str(analysis_id)
        while True:
            message = await asyncio.to_thread(_get, queue)
            if message is not None:
                sender, kind, payload = message
                if sender != wanted:
                    continue
                if kind == "end":
                    return
                if kind == "step" and isinstance(payload, dict):
                    _apply_step(progress, payload)
                    await self._write_progress(analysis_id, progress)
                continue
            if concurrent.done():
                if concurrent.cancelled() or isinstance(concurrent.exception(), BrokenProcessPool):
                    return  # no `end` will come
                if deadline is None:
                    deadline = loop.time() + END_GRACE_SECONDS
                elif loop.time() > deadline:
                    return

    async def _write_progress(self, analysis_id: UUID, progress: dict[str, Any]) -> bool:
        async with self._sessionmaker() as session:
            written = await repo_system.update_progress(session, analysis_id, deepcopy(progress))
            await session.commit()
        return written

    async def _explain(self, analysis_id: UUID, result: AnalysisResult, progress: dict[str, Any]) -> AnalysisResult:
        """The explanation step: the registered writer under a timeout, the template on any error.

        The outer timeout is `LLM_TIMEOUT_SECONDS + WRITER_GRACE_SECONDS`; `current_analysis_id()` is
        set for the writer (the `wait_for` task copies the context) and reset afterwards.
        """
        _set_step(progress, "explanation", "running")
        await self._write_progress(analysis_id, progress)
        writer = swings_service.get_explanation_writer()
        started = perf_counter()
        token = swings_service.set_current_analysis_id(analysis_id)
        try:
            out = await asyncio.wait_for(
                writer.write(result.model_copy(deep=True)),
                get_settings().LLM_TIMEOUT_SECONDS + WRITER_GRACE_SECONDS,
            )
            merged = _merge(result, ExplanationOut.model_validate(out), started)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - any writer error or timeout falls back to the template
            log.warning("event=explanation_fallback analysis_id=%s exc=%s", analysis_id, type(exc).__name__)
            merged = _merge(result, TemplateExplanationWriter(self._rules).render(result), started)
        finally:
            swings_service.reset_current_analysis_id(token)
        _set_step(progress, "explanation", "done")
        await self._write_progress(analysis_id, progress)
        return merged

    async def _fail(
        self,
        job: repo_system.ClaimedJob,
        started_at: datetime,
        progress: dict[str, Any],
        exc: Exception,
        scratch: Path,
        keyframes: Path,
    ) -> None:
        timed_out = isinstance(exc, _Timeout)
        error = AnalysisError.TIMEOUT if timed_out else AnalysisError.ENGINE_ERROR
        stopped: str | None = None
        for step in progress["steps"]:
            if step["state"] == "running":
                step["state"] = "stopped"
                stopped = stopped or step["id"]
        log.warning(
            "event=analysis_failed analysis_id=%s error=%s step=%s exc=%s",
            job.analysis_id,
            error.value,
            stopped or "none",
            "none" if timed_out else type(exc).__name__,
        )
        try:
            await asyncio.to_thread(self._delete_trees, scratch, keyframes)
        except Exception as cleanup:  # noqa: BLE001 - the startup sweep retries
            log.warning("event=analysis_cleanup outcome=failed analysis_id=%s exc=%s", job.analysis_id, type(cleanup).__name__)
        await self._finish(job, started_at, AnalysisStatus.FAILED, None, progress, error.value)

    async def _finish(
        self,
        job: repo_system.ClaimedJob,
        started_at: datetime,
        status: AnalysisStatus,
        result: dict[str, Any] | None,
        progress: dict[str, Any],
        error: str | None,
    ) -> None:
        finished_at = utcnow()
        async with self._sessionmaker() as session:
            matched = await repo_system.finish_job(
                session,
                job.analysis_id,
                status=status,
                result=result,
                progress=progress,
                error=error,
                finished_at=finished_at,
            )
            await session.commit()
            # A deleted player cannot upload again, so this check cannot race a new clip's folder.
            user_gone = not matched and not await repo_system.user_exists(session, job.user_id)
        if not matched:
            # The row is gone (or no longer running): nothing imported for it may stay. When the
            # player's account is gone too, their whole folder goes (the purge may have run before
            # the key-frame import, or failed on a file the engine still held open).
            target = (
                self._store.user_dir(job.user_id)
                if user_gone
                else self._store.analysis_dir(job.user_id, job.analysis_id)
            )
            try:
                await asyncio.to_thread(self._delete_trees, target)
            except OSError as exc:
                log.warning("event=analysis_cleanup outcome=failed analysis_id=%s exc=%s", job.analysis_id, type(exc).__name__)
            log.info("event=analysis_discarded analysis_id=%s", job.analysis_id)
            return
        total_ms = round((finished_at - started_at).total_seconds() * 1000)
        log.info(
            "event=analysis_finished analysis_id=%s status=%s total_ms=%d", job.analysis_id, status.value, total_ms
        )
        for hook in swings_service.after_terminal_hooks():
            try:
                await hook(job.analysis_id, job.user_id, status.value)
            except Exception as exc:  # noqa: BLE001 - one failing hook never undoes the result
                log.warning("event=after_terminal_hook outcome=failed analysis_id=%s exc=%s", job.analysis_id, type(exc).__name__)

    # --- Files (run in a worker thread) ------------------------------------------------------------

    def _delete_trees(self, *paths: Path) -> None:
        for path in paths:
            self._store.delete_tree(path)

    def _import_key_frames(self, scratch: Path, keyframes: Path) -> None:
        source = scratch / "keyframes"
        if not source.is_dir():
            return
        for jpeg in sorted(source.iterdir()):
            if jpeg.is_file() and not jpeg.is_symlink() and _KEYFRAME_FILE.fullmatch(jpeg.name):
                self._store.move_in(jpeg, keyframes / jpeg.name)


def _get(queue: Any) -> Any:
    try:
        return queue.get(timeout=QUEUE_POLL_SECONDS)
    except queue_module.Empty:
        return None
    except (EOFError, OSError, ValueError):
        # The queue was closed (the worker is stopping).
        return None


def _set_step(progress: dict[str, Any], step_id: str, state: str, detail: str | None = None) -> None:
    for step in progress["steps"]:
        if step["id"] == step_id:
            step["state"] = state
            step["detail"] = detail


def _apply_step(progress: dict[str, Any], payload: dict[str, Any]) -> None:
    _set_step(progress, str(payload.get("id")), str(payload.get("state")), payload.get("detail"))
    progress["partial_evidence"] = list(payload.get("partial_evidence") or [])
    if "fps" in payload:
        progress["fps"] = payload["fps"]
        progress["fps_warning"] = payload.get("fps_warning")


def _merge(result: AnalysisResult, out: ExplanationOut, started: float) -> AnalysisResult:
    """The result with its explanation, the observation text and the `explanation` step timing."""
    data = result.model_dump(mode="json")
    data["explanation"] = {"text": out.explanation_text, "source": out.source}
    if out.observation_text and data.get("observation") is not None:
        data["observation"]["text"] = out.observation_text
    data["step_timings"].append({"step": "explanation", "ms": round((perf_counter() - started) * 1000, 1)})
    return AnalysisResult.model_validate(data)
