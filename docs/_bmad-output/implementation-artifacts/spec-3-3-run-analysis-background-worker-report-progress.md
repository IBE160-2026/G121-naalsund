---
title: 'Story 3.3: Run the analysis in the background worker and report progress'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: 'a4994e01144971b3d2c313e6c27944c7ed7f1af6'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: [oversized]
deferred:
  - summary: >-
      An engine that hangs without crashing blocks the single worker, so later queued jobs never start.
    evidence: |-
      `_drain` waits for the child's `end` message with no overall deadline; the 600 s timeout with pool kill and `failed`/`timeout` is Story 3.4's acceptance criterion.
    location: >-
      backend/app/modules/swings/analysis/worker.py _drain
    severity: low
---

<intent-contract>

## Intent

**Problem:** Story 3.2 leaves every uploaded clip as a `queued` analysis row that nothing ever runs, and there is no way to read an analysis. The thread page (3.5) and outcomes (3.8) need a worker that runs the engine off the event loop, writes live step progress, stores the terminal outcome exactly once, and a `GET /api/analyses/{id}` read model.

**Approach:** Add the `swings/analysis/` sub-slice: an in-process worker (started in the lifespan after the orphan sweep) that claims jobs with `FOR UPDATE SKIP LOCKED`, runs `aicoach_engine.analyse` in a one-process spawn pool with `on_step` relayed through a `multiprocessing` queue into `analyses.progress`, runs the registered `ExplanationWriter` (template default) with a timeout and template fallback, imports key frames through FileStore and does one conditional terminal `UPDATE`; plus the typed read route.

## Boundaries & Constraints

**Always:**
- Claim only via `repo_system.claim_next_queued`: one `UPDATE analyses SET status='running', started_at=:now WHERE id=(SELECT id FROM analyses WHERE status='queued' ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING id` (SQLAlchemy `with_for_update(skip_locked=True)`; ignored on SQLite). Poll about every 1.0 s when idle (constructor parameter so tests can shorten it).
- Per run, in order: delete `users/{uid}/analyses/{aid}/keyframes/` and any stale `tmp/{aid}/` (FileStore) → run the engine in the pool on `users/{uid}/clips/{cid}/original.{ext}` with out_dir `DATA_DIR/tmp/{aid}/` → explanation (result only) → import `tmp/{aid}/keyframes/*.jpg` to `users/{uid}/analyses/{aid}/keyframes/{event}.jpg` → delete `tmp/{aid}/` → `repo_system.finish_job` (`UPDATE … SET status, result, progress, error, finished_at WHERE id=:id AND status='running'`, returns matched-or-not) → if 0 rows, delete `users/{uid}/analyses/{aid}/` → else call the after-terminal hooks (each in try/except, logged).
- Pool: `ProcessPoolExecutor(max_workers=1, mp_context=spawn)` created lazily on the first job, with an initializer that receives the progress `Queue` and sets `POSE_BACKEND`, `MODELS_DIR`, `EVENT_DETECTOR` in the child's `os.environ` from `Settings` when non-empty (the engine reads only `os.environ`; dev values may live only in `.env`). The pool-side function lives in a light module (`analysis/runner.py`, imports only `aicoach_engine` + stdlib) and takes the engine callable as a picklable argument (default `aicoach_engine.analyse`) so tests inject a module-level stub.
- Child messages are `(analysis_id, kind, payload)` with JSON-safe payloads (`EvidenceItem.model_dump(mode="json")`); the child always puts an `end` message in `finally`, and the parent drains the queue until that `end` before the terminal write, so no progress arrives after it. Every relayed step is written with `repo_system.update_progress(… WHERE id=:id AND status='running')`.
- `progress` = `{steps: [{id, state, detail}] ×5 in STEP_IDS order, partial_evidence: [EvidenceItem], fps: int|null, fps_warning: str|null}`. On `pose` `done` the child adds `fps` (= `ingest(path, rules).probe.fps`) and `fps_warning` (the engine's `IngestOutcome.fps_warning` text, null when ≥ 120 fps); the parent stores both. The step `detail` stays the engine's string.
- Explanation (only when `main_finding` is a fault key or `no_fault`): set `explanation` `running`, `await asyncio.wait_for(writer.write(result), LLM_TIMEOUT_SECONDS)`; on **any** exception or timeout use the template writer; set `explanation` `done`; append `StepTiming(step="explanation", ms=…)` to `result.step_timings`; merge `ExplanationOut` into the result: `explanation = {text: explanation_text, source}`, and `observation.text = observation_text` when both exist.
- `ExplanationWriter` is a Protocol with `async def write(result: AnalysisResult) -> ExplanationOut`; `ExplanationOut {explanation_text: str, observation_text: str|None, source: "llm"|"template"|"mock"}`. `swings.service.register_explanation_writer(writer)` and `register_after_terminal_hook(hook)` (async `hook(analysis_id, user_id, status)`) are the public hooks; the default writer is `TemplateExplanationWriter` (no DB, no network, `source="template"`).
- Rejection (`main_finding == "cannot_analyse"`): status `rejection`, the engine's own step states kept (stopping step `stopped`, later `skipped`), writer not called, result stored as the engine returned it, clip row/file untouched.
- Engine exception (anything raised by the pool future, including `BrokenProcessPool`): status `failed`, `error="engine_error"`, the step that was `running` → `stopped`, `result` null, scratch deleted, clip kept. Log `event=analysis_failed analysis_id=… exc=<type name>` (never the message).
- One log line per terminal write: `event=analysis_finished analysis_id=… status=… total_ms=<finished_at−started_at>`. Logs carry IDs only, never a file name, email or file contents.
- `GET /api/analyses/{analysis_id}` (auth, `operation_id="get_analysis"`, `responses=error_responses(401, 404, 409, 422, 500)`): `AnalysisView {id, status, created_at, started_at|null, finished_at|null, clip {clip_id, original_filename, duration_ms}|null, progress: AnalysisProgress, fps|null, fps_warning|null, result: AnalysisResult|null}`. `fps`/`fps_warning` from `progress`, else from a stored result (`clip.fps`, `fps_warning`). `result` is set only for `result`/`rejection`. Another player's or an unknown/malformed id → `404 not_found`. Stored `result.schema_version != SCHEMA_VERSION` → `409 result_outdated` (new code in `app/core/errors.py`).
- Lifespan order: JWT secret → rules → migrations → orphan sweep → worker start; shutdown stops the worker (cancel the loop, shut the pool down; a child still running is terminated and its row stays `running` for Story 3.4's restart rule). `create_app(*, start_worker: bool = True)`; the test conftest passes `False` so API tests never spawn engines.
- `repo_system` is imported only by `swings/startup.py` and `swings/analysis/worker.py` (test). `swings` imports nothing from `coach`; the engine imports nothing from `app`.

**Never:**
- No timeout kill, no `fail_running_on_startup`, no retry endpoint (Story 3.4); no `slow` flag (Story 3.5); no transcode or registered after-terminal hook (Epic 5); no LLM writer (Epic 4); no frontend UI change.
- Never run the engine or a blocking file probe on the event loop; never a second worker or Uvicorn `--workers`.
- Never write `rejection` or a result after an engine exception; the `explanation` step never ends `failed`.
- Never write to `EVAL_DATA_DIR`; never print `.env`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Verified fault | stub engine returns a result with `main_finding` a fault key and 3 key frames | `status=result`; 5 steps done; `result.explanation.source="template"`, text from `coach.templates.verified_fault`; `step_timings` ends with `explanation`; JPEGs under `users/{uid}/analyses/{aid}/keyframes/`; `tmp/{aid}/` gone; `finished_at ≥ started_at`; one `analysis_finished` log | — |
| No fault | `main_finding="no_fault"` | `status=result`, text from `coach.templates.no_fault` | — |
| Rejection | stub returns `cannot_analyse`, pose stopped, rest skipped | `status=rejection`, `reasons` stored, writer not called (spy), steps as engine sent, clip row and file still linked | — |
| Engine raises | stub raises after `events` running | `status=failed`, `error=engine_error`, `events` stopped, `result` null, clip kept, no JPEGs | logged with type only |
| Writer raises / hangs | registered writer raises, or sleeps past a 1 s timeout | `status=result`, `source="template"`, `explanation` done | fallback, never failed |
| Row deleted mid-run | delete the user while the stub waits after writing key frames | finish matches 0 rows; no files under `users/{uid}/analyses/{aid}/`; `tmp/{aid}/` gone; no hook called | — |
| Progress & fps | stub reports pose done | `progress.fps` set, `fps_warning` text when 30–119 fps else null, before the run ends (test reads it mid-run) | — |
| Stale key frames | old `users/{uid}/analyses/{aid}/keyframes/x.jpg` before the run | removed at run start | — |
| Read own | `GET /api/analyses/{id}` queued / result | queued: `result` null, 5 pending steps, `fps` null; result: typed result, clip block | — |
| Read other / unknown | another player's id, random uuid, `abc` | `404 not_found` (`abc` may be 404 or 422 per the existing path-param handling; assert no data) | — |
| Outdated | stored result with `schema_version: 0` | `409 result_outdated` | — |
| Concurrent claim (pg) | two queued rows, two claimers in parallel sessions | each row claimed exactly once, both `running` | — |

</intent-contract>

## Code Map

- `backend/app/modules/swings/models.py` -- `Analysis` (`progress`, `result`, `error`, `started_at`, `finished_at`), `AnalysisStatus`; add `AnalysisError` StrEnum (`engine_error`; 3.4 adds `timeout`, `restart`).
- `backend/app/modules/swings/repo.py` -- add `get_analysis_with_clip(session, *, user_id, analysis_id) -> (Analysis, Clip|None) | None`.
- `backend/app/modules/swings/repo_system.py` -- docstring already names the worker; add `claim_next_queued(session, now) -> (analysis_id, user_id, clip_id, ext)|None` (claim + one read), `update_progress(session, analysis_id, progress) -> bool`, `finish_job(session, analysis_id, *, status, result, progress, error, finished_at) -> bool`.
- `backend/app/modules/swings/service.py` -- `initial_progress()` (add `fps: None`, `fps_warning: None`), add `register_explanation_writer`, `get_explanation_writer`, `register_after_terminal_hook`, `after_terminal_hooks`.
- `backend/app/modules/swings/startup.py` -- pattern for an own session (`get_sessionmaker()()`), logs.
- `backend/app/core/files.py` -- add `analysis_dir(user_id, analysis_id)`, `keyframes_dir(...)`, `scratch_dir(analysis_id)` (= `tmp/{aid}`); `move_in` (dest must be under `users/`), `delete_tree`.
- `backend/app/core/errors.py` -- `ErrorCode`, `MESSAGES`, `ERROR_RESPONSES` 409 description; add `RESULT_OUTDATED`. `not_found()` helper at :95.
- `backend/app/core/settings.py` -- `LLM_TIMEOUT_SECONDS=20`, `POSE_BACKEND`, `MODELS_DIR`, `EVENT_DETECTOR`, `DATA_DIR`. No new variables.
- `backend/app/core/rules.py` -- `get_rule_table()` (cached `RuleTable`; pass it to the pool, it pickles).
- `backend/app/main.py` -- `lifespan` (sweep at the end), `create_app`, router includes.
- `backend/app/modules/swings/upload/routes.py` -- route pattern (`CurrentUser`, `get_session`, `error_responses`, `operation_id`).
- `backend/engine/src/aicoach_engine/pipeline.py:220` -- `analyse(video_path, rules, out_dir, on_step)`; step order and `partial_evidence` rules in the module docstring; key frames at `out_dir/keyframes/{address,top,impact}.jpg`; engine never reports `explanation` running/done.
- `backend/engine/src/aicoach_engine/ingest.py:166` -- `ingest(path, rules) -> IngestOutcome(probe, fps_warning)` (probe only, no pose).
- `backend/engine/src/aicoach_engine/result.py` -- `AnalysisResult`, `SCHEMA_VERSION`, `StepId`, `StepState`, `StepTiming`, `Explanation`, `ExplanationSource`, `EvidenceItem`, `ObservationItem`.
- `backend/engine/src/aicoach_engine/rules.py:174-198` -- `Templates` (`verified_fault`, `no_fault`), `Coach.band_phrases`; placeholders listed at :43-55.
- `config/rules.yaml:179-211` -- template copy (approved as written, D1.7).
- `backend/tests/conftest.py` -- `_app_for` (pass `start_worker=False`), `api_app`, `player_client`, `CSRF`, `clip_files`, `pg_client`, markers (`models` skips without `MODELS_DIR/pose_landmarker_full.task`).
- `backend/tests/test_architecture.py:191` -- `REPO_SYSTEM_IMPORTERS` set to extend with `app.modules.swings.analysis.worker`.
- `backend/tests/test_pg.py` -- pg patterns; `test_upload.py` -- how to create a clip + queued analysis via the API.
- `backend/tests/test_openapi.py` -- add a contract test for `get_analysis`; existing tests forbid untyped 2xx.

## Tasks & Acceptance

**Execution:**
- `backend/app/core/errors.py` -- add `RESULT_OUTDATED` ("This result was made by an older version of AIcoach and can't be shown."), list it in the 409 description.
- `backend/app/core/files.py` -- the three path helpers (UUIDs only).
- `backend/app/modules/swings/models.py`, `repo.py`, `repo_system.py`, `service.py` -- as in the Code Map.
- `backend/app/modules/swings/analysis/{__init__.py,schemas.py}` -- `StepProgress`, `AnalysisProgress` (fps/fps_warning default None so 3.2 rows validate), `ClipSummary`, `AnalysisView`, `ExplanationOut` (all typed, `AnalysisResult` referenced directly).
- `backend/app/modules/swings/analysis/explanation.py` -- `ExplanationWriter` Protocol, `TemplateExplanationWriter` (see Design Notes).
- `backend/app/modules/swings/analysis/runner.py` -- child initializer (queue + engine env) and `run_engine(engine_fn, analysis_id, video_path, rules, out_dir)`: wraps `on_step`, adds fps on pose done, puts `end` in `finally`, returns the `AnalysisResult`.
- `backend/app/modules/swings/analysis/worker.py` -- `AnalysisWorker(sessionmaker, store, rules, *, engine_fn=analyse, poll_interval=1.0)` with `start()`, `stop()`, `run_once() -> bool` (claim and run one job; used by tests), the run sequence, progress drain, terminal write, hooks, logs.
- `backend/app/modules/swings/analysis/{service.py,routes.py}` -- read model (`get_analysis_view`) and `GET /api/analyses/{analysis_id}`.
- `backend/app/main.py` -- include the analysis router; `create_app(start_worker=True)`; start the worker after the sweep, stop it on shutdown.
- `backend/tests/conftest.py` -- `_app_for` uses `create_app(start_worker=False)`.
- `backend/tests/swings_stub_engine.py` (new, importable by the spawn child) -- module-level stub engines (fault, no_fault, rejection, raising, slow-after-key-frames waiting on a flag file) that call `on_step` like the engine and write tiny JPEGs.
- `backend/tests/test_analysis_worker.py` (new) -- one test per I/O row on SQLite through `AnalysisWorker.run_once()` with stub engines and the real spawn pool; lifespan test: with `start_worker=True` and a spy, sweep runs before worker start; `register_explanation_writer` replaces the default and a template fallback on raise/timeout (`LLM_TIMEOUT_SECONDS=1`).
- `backend/tests/test_analysis_read.py` (new) -- read-model rows of the matrix, typed OpenAPI contract.
- `backend/tests/test_analysis_models.py` (new, `@pytest.mark.models`) -- the first `samples/*.mp4|mov` if present, else a 3 s 120 fps ffmpeg `testsrc` clip, uploaded and run through the worker with the real engine in mock mode → status in {`result`, `rejection`}, never `failed`.
- `backend/tests/test_pg.py` -- two concurrent `claim_next_queued` sessions over two queued rows → two distinct ids, each once; a third claim gives None.
- `backend/tests/test_architecture.py` -- importers set; also assert no `app.modules.coach` import under `app.modules.swings`.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- append the D2 line below.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest -q` and `uv run lint-imports` run, then all pass and `frontend/openapi.json` is fresh.
- Given `MODELS_DIR=../eval/spike/.models`, when `uv run pytest -m models -q tests/test_analysis_models.py` runs, then the real-engine run ends in `result` or `rejection`.
- Given Postgres (`TEST_DATABASE_URL`), when `uv run pytest -m pg -q` runs, then the concurrent-claim test passes with the existing pg tests.
- Given the frontend, when `npm test`, `npx tsc --noEmit` and `npm run build` run, then all are clean.
- Given the running app (`LLM_MODE=mock`, real models), when a tuning clip is uploaded from the browser context, then `GET /api/analyses/{id}` moves from `queued`/`running` with live steps to `result` or `rejection` and the key frames exist on disk.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 28 findings — high 0, medium 0, low 20, false 8, maybe-false 0
- findings:
  - `[false]` `[reject]` (blind) Template fallback can raise (`getattr(band_phrases, band)`, `format` KeyError) and fail the job — `Band` is the literal high/medium/low and `band_phrases` defines all three; the rule loader validates the template placeholders (`rules.py:43-55`), so neither error is reachable with a loaded rule table.
  - `[low]` `[patch]` (blind) Engine child keeps running when `_drain` raises (e.g. a DB error) and the next job queues behind it — `_run_engine` now shuts the pool down before re-raising; test added.
  - `[low]` `[reject]` (blind) Clip-gone and storage errors are also `engine_error` — the code is internal (not shown to the player in this epic); new codes add surface beyond the spec; Story 3.4 owns further codes.
  - `[false]` `[reject]` (blind) `main_finding is None` leaves `explanation` pending — the engine sets `main_finding` on every return path (`pipeline.py`: `cannot_analyse` or `decision.main_finding`), so the branch is unreachable.
  - `[false]` `[reject]` (blind) `409 result_outdated` hides the whole view; corrupt stored result → 500 — the 409 is the AC (AR-11); results are written only by the worker after `AnalysisResult` validation, so a corrupt current-version result is not reachable.
  - `[low]` `[reject]` (blind) After-terminal hooks run inline with no timeout — none are registered in this epic; Epic 5 decides how its transcode hook runs.
  - `[low]` `[patch]` (blind) Missing worker tests (stop while running, key-frame import failure, observation merge, NoClip, symlink filter, stale messages, grace path) — the first three patched (same as verification-gap 1-3); the rest are narrow defensive branches, rejected as unlikely.
  - `[low]` `[patch]` (blind) Claim has no tie-breaker and no outer status re-check — ordered by `(created_at, id)`; the outer WHERE re-checks `status='queued'`.
  - `[false]` `[reject]` (blind) Regenerated `openapi.json`/`schema.d.ts` missing from the diff — they are in the change set; the review diff left generated files out on purpose; `test_openapi_is_fresh` passes.
  - `[low]` `[reject]` (blind) Browser check did not test another account's id — `test_another_players_or_an_unknown_analysis_is_not_found` covers it in pytest; the browser check tested an unknown id.
  - `[low]` `[reject]` (blind) Default writer and fallback may use different rule tables — both resolve to the cached `get_rule_table()` in the app; only a test-built worker could differ.
  - `[false]` `[reject]` (blind) `fps` duplicated at top level and in `progress`; `type: ignore` on status — the read-model shape is the AC; `status` is constrained by `ck_analyses_status`.
  - `[low]` `[patch]` (edge) DB error in `_write_progress` leaves the child running — same root cause and fix as the blind finding above.
  - `[low]` `[defer]` (edge) A hanging engine blocks the single worker forever — the 600 s timeout with pool kill is Story 3.4's AC; deferred to it.
  - `[low]` `[reject]` (edge) `finish_job` raising leaves the row `running` until restart — Story 3.4's restart rule sets it `failed`; a database outage mid-write is rare.
  - `[false]` `[reject]` (edge) Result with `main_finding` None keeps explanation pending — unreachable, see above.
  - `[low]` `[reject]` (edge) Deleted account mid-run leaves an empty `users/{uid}/analyses/` tree — the startup sweep removes `users/<unknown>`; parent cleanup adds branches.
  - `[low]` `[reject]` (edge) Current-version result failing validation → 500 — not reachable (the worker validates before writing).
  - `[false]` `[reject]` (edge) Null/malformed `progress` → 500 — the column is NOT NULL and only 3.2/3.3 code writes it; 3.2 rows without fps keys read fine (`test_a_3_2_row_without_fps_keys_still_reads`).
  - `[low]` `[patch]` (verification-gap 1) `observation_text` merge never tested — stub with an observation, registered-writer test and template-writer assertion added.
  - `[low]` `[patch]` (verification-gap 2) `stop()` while a child runs never tested — test added (row stays `running`, child gone, `stop()` returns promptly).
  - `[low]` `[patch]` (verification-gap 3) Key-frame import failure → `failed` never tested — test added with `move_in` raising `OSError`.
  - `[low]` `[patch]` (verification-gap 4) Read-model `fps_warning` fallback only tested with None — test with a 60 fps result and warning text added.
  - `[low]` `[reject]` (intent) No player-facing surface shows the progress — the story's slice is backend; the thread page is Story 3.5.
  - `[low]` `[reject]` (intent) The real-engine pytest is `models`-marked and uses a synthetic clip — `samples/` is empty until Story 8.1 and the models are not in the repo; the test prefers `samples/*` once they exist and was run with `MODELS_DIR` set.
  - `[false]` `[reject]` (intent) Rejection step states are passed through, not enforced — the engine guarantees the stopped/skipped pattern (engine `test_analyse.py`); storing them as sent is the AC.
  - `[low]` `[reject]` (intent) fps is stored in `progress.fps`/`fps_warning`, not inside the step detail — the AC's purpose (fps in `progress` so the browser never computes it) is met; recorded in Design Notes.
  - `[low]` `[reject]` (intent) Lifespan test uses spies for sweep/start/stop — the real loop is tested separately (`test_the_started_worker_loop_runs_queued_jobs`) and the browser check ran the real startup.

## Design Notes

- **fps in progress.** The engine's `on_step` detail is a display string. Rather than parse it or change the engine API, the child calls the engine's own `ingest()` (a probe, no pose) when `pose` reports `done`; it returns the same `probe.fps` and `fps_warning` text the result will carry. `fps_warning` is the server-written text (not a bool) so the frontend never builds the copy; non-null means the warning applies.
- **Template writer.** `verified_fault` (main finding = fault key): `fault_label` = fault label; `band_phrase` = `coach.band_phrases[band]`; `cause`/`mechanism` = chain links with that role; `display` = the deciding measurement's `display`; `evidence_id` = `[E<n>]` of that measurement's evidence item (AD-10 citation form); `drill_name`/`mobility_name` from the fault. `no_fault`: `checked_faults` = labels of `result.faults` in order, first letter lower-cased, joined "a, b and c". If any placeholder value is missing, the text is `"{fault_label}, {band_phrase}."` (or `ui_copy.no_fault_title` + "." for no_fault) — conservative, recorded here. `observation_text` = `observation.template_text`. Rules come from `get_rule_table()` (the loaded snapshot).
- **Why spawn + initializer queue.** A plain `multiprocessing.Queue` can only reach a pool child through the initializer; spawn is the Windows default and avoids forking an asyncio process on Linux. The `end` sentinel removes the race between the future resolving and the queue feeder thread.
- **Worker off in API tests.** Starting it in every test app would spawn engine processes and race the upload tests' rows; the worker has its own tests.
- **Browser check scope.** Backend story: no page changes. D12 is still run through the browser context (as in 3.2), because the upload → worker → read model flow is the user path Story 3.5 will render.

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval skipped).
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `cd backend; MODELS_DIR=../eval/spike/.models uv run pytest -m models -q tests/test_analysis_models.py` -- expected: pass.
- `docker compose up -d db`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q` -- expected: pass.
- `cd frontend; npm test; npx tsc --noEmit; npm run build` -- expected: clean.

**Browser check (D12, story key `3-3-run-analysis-background-worker-report-progress`):**
- Start: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock` and `MODELS_DIR=../eval/spike/.models`; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=3-3`, 1344×900: sign up `d12-33-…@example.com`; in the page, upload `EVAL_DATA_DIR/tuning/...` (≤15 s, read only) with `fetch('/api/clips', FormData, X-Requested-With: aicoach)` → 201; poll `GET /api/analyses/{id}` about once a second and record the status/steps sequence (expect `running` with steps advancing, `fps` set after pose) until terminal (`result` or `rejection`, never `failed`). Open `/api/analyses/{id}` in the tab and screenshot the JSON; `GET` another account's id → 404. Check the key frames exist under `DATA_DIR/users/<uid>/analyses/<aid>/keyframes/` and `DATA_DIR/tmp/<aid>/` is gone; backend log has `event=analysis_finished … total_ms=…` with no file name or email. Console: no app errors.
- Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/3-3-run-analysis-background-worker-report-progress/`.
- Clean up: `playwright-cli -s=3-3 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).

**Manual checks (D2):**
- Remove the test account `d12-33-…@example.com` if it remains; the live step log is seen in the UI in Story 3.5.

## Verification Result

- `cd backend; uv run pytest -q` -- 948 passed, 33 skipped (pg/models/eval need env). `uv run lint-imports` -- 4 kept, 0 broken. `frontend/openapi.json` fresh.
- `MODELS_DIR=../eval/spike/.models uv run pytest -m models -q tests/test_analysis_models.py` -- 1 passed.
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q` -- 10 passed (incl. two concurrent-claim tests); `docker compose stop` afterwards.
- `cd frontend; npm test` 531 passed; `npx tsc --noEmit` and `npm run build` clean (types regenerated).
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams; uvicorn with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR` in a scratch folder; `npm run dev`), `playwright-cli -s=3-3` at 1344×900:
  - Signed up `d12-33-1796390215811@example.com`; uploaded `tuning/ren/IMG_3373.MOV` (read only) through a page file input + `fetch('/api/clips')` → 201.
  - Polling `GET /api/analyses/{id}` once a second saw: `queued` (5 pending) → `running` → `pose running` → `pose done, events running, fps=120` → `result` (all 5 done, 7 partial evidence items). `main_finding: no_fault`, explanation `source: template` ("No verified fault found. I checked early extension, loss of posture and over the top, …"), `step_timings` ends with `explanation`, `fps_warning` null; `finished_at − started_at` = 33.2 s.
  - Unknown analysis id → 404. Key frames `address/top/impact.jpg` under `users/<uid>/analyses/<aid>/keyframes/`; no `tmp/<aid>/` left.
  - Backend log: `event=analysis_started`, `event=analysis_finished … status=result total_ms=33190`; no email or file name in the log. Console: 0 messages.
  - Screenshot: [analysis view JSON after the run](screenshots/3-3-run-analysis-background-worker-report-progress/01-analysis-view-result-1344.png).
  - Cleaned up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop` (no `down -v`).

**Manual checks pending (D2):** remove the test account `d12-33-1796390215811@example.com` from the dev database (its files were in a scratch `DATA_DIR`); the live step log in the UI is Story 3.5. Recorded in `manual-checks.md`.
- After the review patches: `uv run pytest -q` 953 passed, 33 skipped; `lint-imports` 4 kept; `pytest -m pg` 10 passed; `pytest -m models tests/test_analysis_models.py` 1 passed; `npm test` 531 passed. The patches change only backend internals and tests (no API change, `openapi.json` still fresh), so `tsc`/`build` and the browser check were not rerun.

## Auto Run Result

Status: done
Blocking condition: none

**Summary:** An in-process `AnalysisWorker` starts in the lifespan after the orphan sweep. It claims `queued` analyses with one `UPDATE … WHERE id=(SELECT … FOR UPDATE SKIP LOCKED)`, runs `aicoach_engine.analyse` in a lazy one-process spawn pool, relays every `on_step` through a multiprocessing queue into `analyses.progress` (with the engine-read `fps`/`fps_warning` on pose done), runs the registered `ExplanationWriter` (template default) under `LLM_TIMEOUT_SECONDS` with template fallback, imports key frames through FileStore, and does one conditional terminal write, cleaning up if the row is gone. `GET /api/analyses/{id}` returns the typed analysis view (404 for others, 409 `result_outdated`).

**Files changed:**
- `backend/app/core/errors.py` -- `result_outdated`.
- `backend/app/core/files.py` -- analysis, key-frame and scratch paths.
- `backend/app/modules/swings/{models,repo,repo_system,service}.py` -- `AnalysisError`, read query, claim/progress/finish, writer and hook registries, fps in initial progress.
- `backend/app/modules/swings/analysis/{schemas,explanation,runner,worker,service,routes}.py` (new) -- the worker, template writer, pool runner and read route.
- `backend/app/main.py` -- `create_app(start_worker=True)`, worker after the sweep.
- `backend/tests/{swings_stub_engine,test_analysis_worker,test_analysis_read,test_analysis_models}.py` (new), `conftest.py`, `test_pg.py`, `test_architecture.py`, `test_upload.py` -- coverage.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`, `screenshots/3-3-run-analysis-background-worker-report-progress/` -- D2 line, D12 evidence.

**Review:** 28 findings (0 high, 0 medium, 20 low, 8 false). Patched 6 low entries (pool shut down when progress draining fails; claim tie-breaker and status re-check; tests for observation merge, stop while running, key-frame import failure, fps_warning fallback). Deferred 1 (hanging engine → Story 3.4 timeout). Rejected the rest with reasons in the Review Triage Log.

**Follow-up review:** not recommended (patched: 0 high, 0 medium, 6 low).

**Verification:** see Verification Result (backend, lint, pg, models, frontend, D12 browser check passed).

**Residual risks:** a hanging engine blocks the worker until Story 3.4 adds the timeout; non-engine failures (clip gone, storage error) are also recorded as `engine_error`; the `stop()` test reads the pool's private `_processes`.
