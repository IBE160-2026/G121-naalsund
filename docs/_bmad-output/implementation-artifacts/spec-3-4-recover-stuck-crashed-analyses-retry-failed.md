---
title: 'Story 3.4: Recover from stuck or crashed analyses and retry a failed one'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: 'c21da5f915fe568b95cd650afebe8866514eec19'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** After Story 3.3 an engine that hangs blocks the single worker forever (deferred from 3.3), a backend restart leaves `running` rows stuck as `running`, and a `failed` analysis cannot be re-run, so a system problem can leave the player waiting forever.

**Approach:** Add a per-job deadline (`ANALYSIS_TIMEOUT_SECONDS` from `started_at`) to the worker that kills and recreates the pool before writing `failed`/`timeout`; add `repo_system.fail_running_on_startup` to the lifespan between the orphan sweep and the worker start (`failed`/`restart`); add `POST /api/analyses/{id}/retry` that atomically resets a `failed` analysis with a clip back to `queued`; unify the failure log line.

## Boundaries & Constraints

**Always:**
- `AnalysisError` gains `TIMEOUT = "timeout"` and `RESTART = "restart"` (no migration: `error` is free text).
- Timeout: `AnalysisWorker(..., analysis_timeout: float | None = None)`; `None` → `get_settings().ANALYSIS_TIMEOUT_SECONDS`. The deadline is `ANALYSIS_TIMEOUT_SECONDS` after the claim (`started_at`), measured with the loop's monotonic clock, and covers the engine call (`_drain` + the pool future). When it passes: (1) `_shutdown_pool()` (terminates the child), (2) `_ensure_pool()` creates the new one-process pool, (3) only then `_fail(..., error=timeout)` — running step `stopped`, scratch and key-frame folders deleted, conditional `finish_job` (`WHERE status='running'`). The next `run_once` uses the new pool normally.
- `repo_system.fail_running_on_startup(session, now) -> list[tuple[UUID, str | None]]`: every `running` row becomes `failed`, `error='restart'`, `finished_at=now`, `result` SQL NULL, its `running` step(s) in `progress` set to `stopped`; each update is conditional on `status='running'`; returns `(analysis_id, stopped_step_id|None)` per row changed. `queued` rows untouched. No commit inside (caller commits).
- `swings/startup.py` gains `async def fail_running_analyses() -> int` (own session, commit, deletes each failed row's `tmp/{aid}/` scratch via FileStore with errors logged, one failure log line per row). Lifespan order is exactly: JWT secret → rules → migrations → `run_startup_sweep()` → `fail_running_analyses()` → worker start. It runs even when `start_worker=False`.
- Retry: `POST /api/analyses/{analysis_id}/retry` (auth; CSRF header enforced by the existing middleware; `operation_id="retry_analysis"`; `responses=error_responses(401, 403, 404, 409, 422, 500)`; 200 with `AnalysisView`). `repo.reset_for_retry(session, *, user_id, analysis_id, progress) -> bool` is ONE `UPDATE analyses SET status='queued', progress=:initial, result=NULL, error=NULL, started_at=NULL, finished_at=NULL WHERE id=:id AND user_id=:uid AND status='failed' AND clip_id IS NOT NULL`. 0 rows → if the player owns the analysis `409 retry_not_allowed`, else `404 not_found`; nothing changes. On success commit, then return `get_analysis_view`. `progress` = `swings_service.initial_progress()`.
- New `ErrorCode.RETRY_NOT_ALLOWED = "retry_not_allowed"`, message "This analysis can't be run again. Send the clip as a new swing.", listed in the 409 description of `ERROR_RESPONSES`.
- The worker's existing run start already deletes the old key-frame folder and stale scratch; a retried job relies on it.
- Every failure path logs exactly one line: `event=analysis_failed analysis_id=<id> error=<engine_error|timeout|restart> step=<step id|none> exc=<type name|none>` — never a file name, email, exception message or file contents.
- `repo_system` stays importable only by `swings/startup.py` and `swings/analysis/worker.py`; the retry uses `repo.py` (user-scoped).

**Never:**
- No frontend UI change (the Try again button is Story 3.9); no `slow` flag (3.5); no new settings variable; no new migration.
- Never write `failed` before the old pool is killed and the new one exists; never write a terminal status on a row that is no longer `running`.
- Never re-upload or copy the clip on retry; never allow retry from `queued|running|result|rejection` or with `clip_id` null.
- Never touch `EVAL_DATA_DIR`; never print `.env`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Engine hangs | stub engine sleeps 60 s after `pose` running; `analysis_timeout=1` | within a few s: `failed`, `error=timeout`, `pose` stopped, `result` null, no scratch/key frames; pool object replaced (new one exists) before `finish_job` is called (spy order) | one `analysis_failed … error=timeout step=pose` line |
| Next job after timeout | second queued row, fault stub | `run_once` → `result` on the new pool | — |
| Restart | rows: A `running` (`events` running), B `queued`, C `result` | `fail_running_analyses()` → A `failed`/`restart`, `events` stopped, `finished_at` set, A's `tmp/{aid}` gone; B still `queued`; C unchanged; returns 1 | one `analysis_failed … error=restart step=events` line |
| Lifespan order | `create_app(start_worker=True)` with spies | `["sweep", "fail_running", "start"]`, then `stop` | — |
| Queued after restart | B queued at startup | the started worker runs B to a terminal status | — |
| Retry ok | own `failed` analysis with clip, old key frames on disk | 200 view: `queued`, 5 pending steps, no evidence, `result`/`error`/`started_at`/`finished_at` null, fps null; worker re-runs it → `result`; old key-frame files gone/replaced | — |
| Retry refused | `queued`, `running`, `result`, `rejection`, or `failed` with `clip_id` null | `409 retry_not_allowed`; row byte-identical before/after | — |
| Retry other / unknown | another player's id, random uuid | `404 not_found`, other row unchanged | — |
| Retry no CSRF header | own failed analysis, no `X-Requested-With` | `403 csrf_header_missing`, row unchanged | — |
| Engine exception | existing raising stub | log line now `error=engine_error step=events exc=StubEngineError` | — |

</intent-contract>

## Code Map

- `backend/app/modules/swings/analysis/worker.py` -- `AnalysisWorker.__init__` (add `analysis_timeout`), `run_once` (claim time), `_run` (catches engine exceptions → `_fail`), `_run_engine` (submit + `_drain` + `wrap_future`; add the deadline here, e.g. `asyncio.timeout_at` around drain + future, catch `TimeoutError` → shutdown + ensure pool + raise an internal `_Timeout`), `_drain` loops forever while the future is pending (root cause of the 3.3 deferral), `_shutdown_pool` (`terminate_workers`), `_ensure_pool` (lazy), `_fail` (hard-codes `ENGINE_ERROR`; take an error code; find the running step before stopping it for the log).
- `backend/app/modules/swings/analysis/runner.py` -- child side; unchanged.
- `backend/app/modules/swings/repo_system.py` -- add `fail_running_on_startup` next to `finish_job` (same `null()` for result, `synchronize_session=False`).
- `backend/app/modules/swings/startup.py` -- `run_startup_sweep` pattern (own `get_sessionmaker()()` session, logs IDs only); add `fail_running_analyses`.
- `backend/app/main.py:47-62` -- lifespan: insert `await swings_startup.fail_running_analyses()` after the sweep, before the worker.
- `backend/app/modules/swings/repo.py` -- add `reset_for_retry` and `analysis_exists(session, *, user_id, analysis_id) -> bool`.
- `backend/app/modules/swings/analysis/service.py` -- add `retry_analysis(session, *, user_id, analysis_id) -> AnalysisView`; reuse `get_analysis_view`.
- `backend/app/modules/swings/analysis/routes.py` -- add the POST route (pattern of `get_analysis`).
- `backend/app/modules/swings/models.py:33` -- `AnalysisError`.
- `backend/app/modules/swings/service.py:33` -- `initial_progress()`.
- `backend/app/core/errors.py` -- `ErrorCode`, `MESSAGES`, `ERROR_RESPONSES[409]` description at :190.
- `backend/app/core/settings.py:45` -- `ANALYSIS_TIMEOUT_SECONDS: int = 600` exists (also in `.env.example`).
- `backend/tests/swings_stub_engine.py` -- add a module-level `hanging` stub: `on_step("pose","running",…)` then `time.sleep(60)`.
- `backend/tests/test_analysis_worker.py` -- fixtures `make_worker` (extend with `analysis_timeout`), `_queue`, `_row`, `_states`, `_scratch`, `_keyframes`; lifespan order test at :492 (extend with `fail_running`); existing crash test at :250 is the "fresh pool" pattern.
- `backend/tests/test_analysis_read.py` -- read-route test patterns; `conftest.py` `player_client`, `CSRF`, `pg_client`.
- `backend/tests/test_architecture.py:191` -- `REPO_SYSTEM_IMPORTERS` (no new importer).
- `backend/tests/test_pg.py` -- pg patterns.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate (`retry_analysis`, new error code); check any exhaustive `ErrorCode` maps in the frontend still type-check.

## Tasks & Acceptance

**Execution:**
- `backend/app/core/errors.py` -- add `RETRY_NOT_ALLOWED` + message + 409 description.
- `backend/app/modules/swings/models.py` -- `TIMEOUT`, `RESTART`; update docstring.
- `backend/app/modules/swings/repo_system.py` -- `fail_running_on_startup`.
- `backend/app/modules/swings/repo.py` -- `reset_for_retry`, `analysis_exists`.
- `backend/app/modules/swings/startup.py` -- `fail_running_analyses`.
- `backend/app/main.py` -- lifespan order.
- `backend/app/modules/swings/analysis/worker.py` -- deadline, pool kill + recreate before `failed`/`timeout`, error code through `_fail`, unified log line; update module docstring (remove "Story 3.4 handles it").
- `backend/app/modules/swings/analysis/{service.py,routes.py}` -- retry service + route.
- `backend/tests/swings_stub_engine.py` -- `hanging` stub.
- `backend/tests/test_analysis_worker.py` -- timeout test (1 s, order spy: new pool created before `finish_job`), next-job-after-timeout, log-line tests for engine_error/timeout, lifespan order with `fail_running`.
- `backend/tests/test_analysis_recovery.py` (new) -- restart rows (A/B/C), startup log line, queued row picked up by a worker after `fail_running_analyses`, retry rows of the matrix (ok + worker re-run with old key frames removed, each refused status, clip null, other player, unknown, missing CSRF header), OpenAPI contract for `retry_analysis`.
- `backend/tests/test_pg.py` -- `fail_running_on_startup` and `reset_for_retry` on Postgres (JSONB progress, NULL result).
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- append the D2 line.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest -q` and `uv run lint-imports` run, then all pass and `frontend/openapi.json` is fresh.
- Given Postgres (`TEST_DATABASE_URL`), when `uv run pytest -m pg -q` runs, then the new pg tests pass with the existing ones.
- Given the frontend, when `npm test`, `npx tsc --noEmit` and `npm run build` run, then all are clean.
- Given the running app (`LLM_MODE=mock`, real models), when an uploaded tuning clip is mid-run and the backend is stopped and started again, then `GET /api/analyses/{id}` shows `failed` with the step that was running `stopped`, and `POST /api/analyses/{id}/retry` from the browser context returns `queued` and the analysis then ends in `result` or `rejection`.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 28 findings — high 0, medium 0, low 20, false 8, maybe-false 0
- findings:
  - `[false]` `[reject]` (intent) Deadline uses the loop's monotonic clock taken at claim, not the stored `started_at` — both are taken at the same instant before the claim; the budget is the same.
  - `[low]` `[reject]` (intent) 600 s only checked as "equals the setting" — the default lives in `Settings` and `.env.example` (unchanged); a real 600 s hang is a manual check.
  - `[false]` `[reject]` (intent) `openapi.json`/`schema.d.ts` missing from the patch — left out of the review diff on purpose; they are in the change set and `test_openapi_is_fresh` passes.
  - `[low]` `[reject]` (intent) Lifespan test spies on the `fail_running_analyses` wrapper — the wrapper is tested directly against real rows in `test_analysis_recovery.py`.
  - `[low]` `[reject]` (intent) No player-facing surface — the Try again UI is Story 3.9; the browser check exercised restart → failed → retry via the browser context.
  - `[low]` `[patch]` (blind) `fail_running_analyses` docstring claims a failed scratch delete "is retried here" — docstring corrected (removed on retry or analysis delete).
  - `[low]` `[reject]` (blind) Restart path does not delete partial key frames — the read model never shows key frames of a `failed` row and a retry deletes them at run start; the fix needs a new return field.
  - `[low]` `[reject]` (blind) Restart rule assumes one backend process — single Uvicorn process is an architecture rule (AR-16, "never `--workers`").
  - `[low]` `[reject]` (blind) `retry_not_allowed` message reads oddly for queued/running/result — the copy is fixed in the spec's intent contract (D1.7); changing it would edit the spec. The UI copy is Story 3.9's.
  - `[low]` `[patch]` (blind) Retry leaves no log line; no attempt limit — `event=analysis_retried analysis_id=…` added and asserted; an attempt limit is not in the ACs (rejected part).
  - `[low]` `[reject]` (blind) Retried job keeps `created_at` and jumps the queue — single-player local app; harmless ordering, a new column is out of scope.
  - `[low]` `[reject]` (blind) Deadline includes pool spawn; recreated pool is lazy — a few seconds out of 600 s; the executor object exists before `failed` is written as the AC asks.
  - `[false]` `[reject]` (blind) Non-dict progress overwritten with `{}`; `step=None` — `progress` is NOT NULL and only written by 3.2/3.3/3.4 code as the full dict with step ids; unreachable.
  - `[false]` `[reject]` (blind) Diff missing generated files/screenshots — excluded from the review diff on purpose; present in the change set.
  - `[low]` `[patch]` (blind) Untested branches (engine `TimeoutError`, startup `OSError`) — tests added (same as verification-gap 1–2); retry of timeout/restart rows and a clip missing on disk rejected (same query; pre-existing worker path).
  - `[low]` `[reject]` (blind) 404/409 decided by a second query (race) — only a concurrent account delete could flip it; both answers are correct refusals.
  - `[low]` `[reject]` (blind) pg test resets its rows at the end — follows the existing scratch-database pattern in `test_pg.py`.
  - `[low]` `[patch]` (blind) Manual-check line contradicts itself — reworded in `manual-checks.md` and the spec's result.
  - `[false]` `[reject]` (edge) Non-dict progress → 500 — unreachable, see above.
  - `[false]` `[reject]` (edge) Running step without id logs `step=None` — every stored step has an id (`initial_progress`).
  - `[low]` `[reject]` (edge) Several processes share the DB — single process by architecture, see above.
  - `[low]` `[reject]` (edge) Orphan key frames after restart — see above.
  - `[false]` `[reject]` (edge) `delete_tree` raises ValueError/TypeError — the path is built from a database UUID by `scratch_dir`; `_check` cannot fail for it.
  - `[low]` `[reject]` (edge) Zero/negative `ANALYSIS_TIMEOUT_SECONDS` — operator misconfiguration; a validation guard adds surface beyond the ACs.
  - `[low]` `[reject]` (edge) `_ensure_pool` raising on the timeout path → `engine_error` — creating an executor object does not spawn; practically unreachable.
  - `[false]` `[reject]` (edge) Claim latency shrinks the budget — the deadline and `started_at` are taken together, which is the AC's "since `started_at`".
  - `[low]` `[patch]` (verification-gap 1) Startup scratch-delete `OSError` branch untested — `test_a_failed_scratch_delete_at_startup_is_logged_and_never_raises` added.
  - `[low]` `[patch]` (verification-gap 2) Engine-raised `TimeoutError` branch untested — `timing_out` stub and `test_an_engine_timeout_error_is_an_engine_error_and_keeps_the_pool` added.

## Design Notes

- **Where the deadline lives.** Only the engine call can hang (the explanation has its own 20 s timeout, file moves are local). Wrapping `_drain` + the future in one `asyncio.timeout_at(claim_monotonic + timeout)` is enough; `_drain` already polls the queue in 0.2 s slices on a thread, so cancellation is prompt. `started_at` and the monotonic clock are taken together at claim.
- **Kill then recreate eagerly.** AR-16 says the pool is recreated "then" `failed` is written; creating it eagerly (rather than lazily on the next job) makes that order observable and testable.
- **`error` is not in the read model.** `AnalysisView` has no `error` field and none is added (the failure UI in 3.9 only needs `status=failed`); the stopped step shows where it stopped. Recorded as the conservative reading.
- **Retry 409 vs 404.** The single conditional UPDATE does the reset; only on 0 rows does a user-scoped existence check pick 409 (own) or 404 (not own), so another player's analysis never leaks.
- **Restart scratch cleanup.** The sweep keeps `tmp/{aid}` of an existing analysis; `fail_running_analyses` removes it for the rows it fails so no scratch outlives a failed job.

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval skipped).
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `docker compose up -d db`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q` -- expected: pass.
- `cd frontend; npm test; npx tsc --noEmit; npm run build` -- expected: clean.

**Browser check (D12, story key `3-4-recover-stuck-crashed-analyses-retry-failed`):** backend story with no page change; checked through the browser context like 3.3, because restart → failed → retry is the flow Story 3.9 renders.
- Start: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR` in a scratch folder; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=3-4`, 1344×900: sign up `d12-34-…@example.com`; upload a tuning clip (`EVAL_DATA_DIR/tuning/...`, read only) via page file input + `fetch('/api/clips')` → 201; poll until `running`; stop uvicorn and start it again (same env); `GET /api/analyses/{id}` → `failed`, the running step `stopped`; backend log has `event=analysis_failed … error=restart step=…` with no file name/email. `POST /api/analyses/{id}/retry` with `X-Requested-With: aicoach` → 200 `queued`; poll to `result`/`rejection`; a second retry → 409 `retry_not_allowed`; retry without the header → 403. Screenshot the JSON views. Console: no app errors.
- Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/3-4-recover-stuck-crashed-analyses-retry-failed/`.
- Clean up: `playwright-cli -s=3-4 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).

**Manual checks (D2):**
- Remove the test account `d12-34-…@example.com` from the dev database; the Try again button is seen in the UI in Story 3.9; a real 600 s hang is only proven with the 1 s stub.

## Verification Result

- `cd backend; uv run pytest -q` -- 971 passed, 34 skipped (pg/models/eval need env). `uv run lint-imports` -- 4 kept, 0 broken. `frontend/openapi.json` regenerated and fresh.
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q` -- 11 passed (incl. the new `fail_running_on_startup` / `reset_for_retry` test).
- `cd frontend; npm run gen:api`; `npm test` 531 passed; `npx tsc --noEmit` and `npm run build` clean.
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams; uvicorn with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR` in a scratch folder; `npm run dev`), `playwright-cli -s=3-4` at 1344×900:
  - Signed up `d12-34-1796391961481@example.com`; uploaded `tuning/ren/IMG_3373.MOV` (read only) via a page file input + `fetch('/api/clips')` → 201 (twice: the first run reached `result` before the kill landed, so a second upload was killed while `pose` was running).
  - Killed the uvicorn process tree mid-run and started it again with the same env: `GET /api/analyses/{id}` → `failed`, `pose` `stopped`, `finished_at` set, `result` null; no `tmp/{id}/` left. Backend log: `event=analysis_failed analysis_id=… error=restart step=pose exc=none`, no email or file name anywhere in the log.
  - `POST …/retry` without the header → 403 `csrf_header_missing`; with `X-Requested-With: aicoach` → 200 `queued`, 5 pending steps, no evidence, `started_at`/`finished_at`/`fps`/`result` null. Polling saw `queued → running → pose running → pose done, events running → … → result` (`no_fault`, template explanation); log `event=analysis_finished … status=result total_ms=33576`. A second retry → 409 `retry_not_allowed`. Console: 0 messages.
  - Screenshots: [failed after restart](screenshots/3-4-recover-stuck-crashed-analyses-retry-failed/01-failed-after-restart-1344.png), [result after retry](screenshots/3-4-recover-stuck-crashed-analyses-retry-failed/02-result-after-retry-1344.png).
  - Cleaned up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop` (no `down -v`).

**Manual checks pending (D2):** remove the test account `d12-34-1796391961481@example.com` from the dev database; the Try again button is seen in the UI in Story 3.9; the 600 s timeout path with the real engine is unverified (only the 1 s stub timeout is tested). Recorded in `manual-checks.md`.
- After the review patches: `uv run pytest -q` 973 passed, 34 skipped; `lint-imports` 4 kept. The patches add tests, a log line and docstring/wording fixes only (no API change), so pg, frontend and the browser check were not rerun.

## Auto Run Result

Status: done
Blocking condition: none

**Summary:** The worker now gives each engine call a deadline of `ANALYSIS_TIMEOUT_SECONDS` (600) from the claim; on expiry it terminates the pool, creates a new one-process pool and only then writes `failed`/`timeout` through the conditional terminal write, so the next job runs normally (resolves the 3.3 deferral). At startup, after the orphan sweep and before the worker, `repo_system.fail_running_on_startup` turns every `running` row into `failed`/`restart` with its running step `stopped` (scratch removed). `POST /api/analyses/{id}/retry` resets the player's own `failed` analysis with a clip back to `queued` in one UPDATE (else `409 retry_not_allowed`; `404` for others). Every failure path logs one `event=analysis_failed analysis_id error step exc` line.

**Files changed:**
- `backend/app/core/errors.py` -- `retry_not_allowed`.
- `backend/app/main.py` -- lifespan: sweep → fail running → worker.
- `backend/app/modules/swings/models.py` -- `AnalysisError.TIMEOUT`, `RESTART`.
- `backend/app/modules/swings/repo.py` -- `reset_for_retry`, `analysis_exists`.
- `backend/app/modules/swings/repo_system.py` -- `fail_running_on_startup`.
- `backend/app/modules/swings/startup.py` -- `fail_running_analyses`.
- `backend/app/modules/swings/analysis/worker.py` -- deadline, pool kill + recreate, error codes, unified log line.
- `backend/app/modules/swings/analysis/{service,routes}.py` -- retry service and route, retry log line.
- `backend/tests/{swings_stub_engine,test_analysis_worker,test_analysis_recovery,test_pg}.py` -- hanging/warm/timing_out stubs; timeout, restart, retry and pg tests.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`, `screenshots/3-4-recover-stuck-crashed-analyses-retry-failed/` -- D2 line, D12 evidence.

**Review:** 28 findings (0 high, 0 medium, 20 low, 8 false). Patched 6 low entries (two missing tests, docstring correction, retry log line, manual-check wording, untested-branch group). Deferred none. Rejected the rest with reasons in the Review Triage Log (notably the `retry_not_allowed` copy, which the intent contract fixes).

**Follow-up review:** not recommended (patched: 0 high, 0 medium, 6 low).

**Verification:** see Verification Result (backend 973 passed, lint, pg 11 passed, frontend clean, D12 browser check passed: restart → `failed`/`restart` → retry → `result`).

**Residual risks:** the 600 s timeout is only proven with a 1 s stub (manual check); a retried job keeps its original `created_at`, so it runs before newer queued jobs; partial key frames of a restart-failed row stay until retry or delete.
