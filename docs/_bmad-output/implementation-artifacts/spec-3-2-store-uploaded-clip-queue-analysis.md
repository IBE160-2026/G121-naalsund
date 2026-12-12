---
title: 'Story 3.2: Store an uploaded clip in the swing library and queue its analysis'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: 'fdf7595527034d09203fcedc99f1afce13023cb4'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: [oversized]
deferred:
  - summary: >-
      display_name (base name, printable characters, 255-character cap) for clips.original_filename has no test.
    evidence: |-
      grep for display_name in backend/tests finds nothing; the happy-path test uses a plain name the three rules do not change. Display-only value, never used in paths or logs.
    location: >-
      backend/app/modules/swings/upload/service.py display_name
    severity: low
---

<intent-contract>

## Intent

**Problem:** There is no way to send a swing clip: no `clips`/`analyses` tables, no FileStore, no `POST /api/clips`. Epic 3's worker (3.3) and the upload page (3.6) need a stored clip plus a `queued` analysis row to work on, and the 50-clip library limit must hold even under concurrent uploads.

**Approach:** Create the `swings` slice (models, `repo.py`, `repo_system.py`, `service.py`, startup sweep) and its `upload/` sub-slice, a `FileStore` in `app/core/files.py`, one Alembic migration, and a streaming `POST /api/clips` that checks count → extension → ffprobe video stream → duration, then in one short transaction takes `identity.service.lock_user`, re-checks the count, inserts both rows and moves the file in. Wire `GET /api/me` counts and account-delete file purge to `swings.service`.

## Boundaries & Constraints

**Always:**
- Check order is exactly: library count (before any byte is written) → extension `mp4|mov` (case-insensitive, from the multipart filename) → `ffprobe` finds a video stream → container duration ≤ `MAX_CLIP_SECONDS` (15.0 s). Stop at the first failure. Body larger than `MAX_UPLOAD_MB` × 1,000,000 bytes → stop reading, `413 upload_too_large`.
- Every refusal deletes the temp file and creates no row. Every refusal and acceptance logs one line `event=upload outcome=<accepted|code> user_id=… [clip_id=… analysis_id=…] size_bytes=…`; never `original_filename`, email or file contents.
- Stream the body to `DATA_DIR/tmp/uploads/<uuid4>.part` outside any DB transaction: after the auth load and the count pre-check, end the request session's transaction (`await session.rollback()`) before reading the body.
- Short transaction: `lock_user` (False, i.e. the account was deleted mid-upload → `404 not_found`, temp deleted) → re-count → insert `clips` (`playback_state=pending`, `ext` lowercase, `duration_ms` rounded from ffprobe) + `analyses` (`status=queued`, `progress={steps:[{id,state:"pending",detail:null}×STEP_IDS], partial_evidence:[]}`) → move file to `users/{user_id}/clips/{clip_id}/original.{ext}` via FileStore → commit. If the commit fails, delete the moved file.
- Paths come from UUIDs and the validated `ext` only. All file writes/deletes under `DATA_DIR/users/` and `tmp/` go through FileStore and only from the `swings` slice (FileStore in core is the mechanism).
- Every `repo.py` function takes a keyword-required `user_id`. Cross-user functions (`list_ids_for_sweep`) live only in `repo_system.py`, imported only by `swings/startup.py` (later `analysis/worker.py`); a test asserts this.
- Error codes added only in `app/core/errors.py`; envelope as usual. Regenerate `frontend/openapi.json` and `frontend/src/shared/api/schema.d.ts`.
- Backend-only story with no page change except the counts the existing account delete dialog already shows (`/api/me`).

**Never:**
- No fps, view, framing or rotation checks in the route (engine owns them). No worker, no `GET /api/analyses/{id}`, no retry, no `GET /api/clips` (later stories).
- No FastAPI `UploadFile`/`Form` parameters (they buffer the whole body before the handler and bypass the order and the 413 rule).
- Never delete or walk `DATA_DIR/system/`. Never touch `EVAL_DATA_DIR`. Never print `.env`.
- `swings` never imports `coach`; `app.core` never imports a slice.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Happy mp4 | signed in, 0 clips, 4 s `.mp4` | `201 {analysis_id, clip_id}`; rows inserted; file at `users/{uid}/clips/{cid}/original.mp4`; tmp/uploads empty | — |
| Upper-case ext | `swing.MOV` (4 s) | 201, `ext="mov"`, file `original.mov` | — |
| Library full | 50 clip rows | `409 library_full`; body not written | no temp file created |
| Wrong ext | `.avi` / no ext | `415 unsupported_format` | temp deleted, 0 rows |
| Not a video | text bytes named `.mp4`, or audio-only `.mp4` | `422 no_video_stream` | temp deleted, 0 rows |
| Too long | 16 s `.mp4` | `422 clip_too_long` | temp deleted, 0 rows |
| Unknown duration | ffprobe gives a video stream but no duration | `422 no_video_stream` | temp deleted, 0 rows |
| Too big | body > limit (test: `MAX_UPLOAD_MB=1`, ~1.2 MB body) | `413 upload_too_large`, reading stops | temp deleted, 0 rows |
| Missing / extra field | no `file` part, or two file parts, or not multipart | `422 validation_error` | temp deleted, 0 rows |
| Race at 49 | two concurrent valid uploads (pg) | one 201, one `409 library_full`; count = 50 | loser's temp deleted |
| No session / no CSRF | | `401 not_authenticated` / `403 csrf_header_missing` | nothing written |
| Account delete | player with clip files | 204; rows cascade; `users/{uid}/` removed | purge failure logged with user_id, still 204; next startup sweep removes it |
| Startup sweep | `users/<unknown>/`, `users/<uid>/clips/<unknown>/`, `users/<uid>/analyses/<unknown>/`, `tmp/uploads/x.part`, `tmp/<unknown>/`, `system/jwt_secret` | all orphans removed; rows' folders and `system/` untouched | a failed delete is logged and skipped |

</intent-contract>

## Code Map

- `backend/app/core/errors.py` -- `ErrorCode`, `MESSAGES`, `ERROR_RESPONSES` (409/413/415/422 descriptions list their codes). Add `LIBRARY_FULL`, `UNSUPPORTED_FORMAT`, `NO_VIDEO_STREAM`, `CLIP_TOO_LONG`, `UPLOAD_TOO_LARGE` (messages: `no_video_stream` "I couldn't find a video in that file. Send an mp4 or mov clip.", `upload_too_large` "That file is over 300 MB. Trim it and send it again.", `library_full` "Your swing library is full (50 clips). Delete a clip before sending a new one.", `clip_too_long` "That clip is longer than 15 s. Trim it to one swing and send it again.", `unsupported_format` "Send an mp4 or mov clip.").
- `backend/app/core/db.py` -- `Base`, `JSONType`, `UtcDateTime`, `utcnow`; SQLite FK pragma already on per connection.
- `backend/app/core/settings.py` -- `DATA_DIR`, `MAX_UPLOAD_MB=300`, `MAX_CLIP_SECONDS=15`, `MAX_CLIPS_PER_PLAYER=50`.
- `backend/app/core/security.py:102` -- JWT secret lives in `DATA_DIR/system/jwt_secret` (sweep must not touch).
- `backend/app/modules/identity/service.py` -- `me(user)` (counts hard-coded 0; make it `async me(session, user)` reading `swings.service.count_clips/count_analyses`), `delete_account` (post-commit comment marks where `swings.service.purge_user_files(user_id)` goes), `lock_user(session, user_id) -> bool`.
- `backend/app/modules/identity/routes.py` -- `signup`, `signin`, `get_me` call `service.me`; `get_me` needs the session dependency.
- `backend/app/main.py` -- `lifespan`: after `run_migrations`, run the swings startup sweep (`await swings_startup.run_startup_sweep()`); `create_app` includes routers.
- `backend/app/migrations/env.py` -- import `app.modules.swings.models` to register tables. `versions/0001_create_users.py` is the pattern (explicit constraint names `pk_*`).
- `backend/engine/src/aicoach_engine/__init__.py` -- `STEP_IDS` (pose, events, measurements, rules, explanation); importing it from app is allowed.
- `backend/.importlinter` -- slice-boundaries wildcard covers `app.modules.swings.*` sub-slices too; `swings.upload.service` importing `swings.repo`/`models` is cross-package within one slice — if the wildcard flags `app.modules.swings.upload -> app.modules.swings.repo`, add an `ignore_imports` for `app.modules.swings.** -> app.modules.swings.{repo,repo_system,models}` and say so in the Spec Change Log.
- `backend/tests/conftest.py` -- `player_client` factory, `CSRF`, `pg_client`, `_isolate_data` (DATA_DIR = tmp_path/data), `api_app`.
- `backend/tests/engine/conftest.py:28-84` -- ffmpeg-built synthetic clips pattern (`testsrc`, skip when ffmpeg missing).
- `backend/tests/test_db.py:25-52` -- head/base and `version == "0001"` assertions to extend to `0002` and the new tables.
- `backend/tests/test_pg.py` -- migration up/down/up test, `_signed_up_user_id`, `test_delete_account_on_postgres` to extend.
- `backend/tests/test_delete_account.py`, `backend/tests/test_openapi.py` -- extend for purge and the new route.
- `frontend/src/modules/account/*` delete dialog already renders `/api/me` counts (Story 1.8) -- no frontend code change expected.

## Tasks & Acceptance

**Execution:**
- `backend/app/core/errors.py` -- add the five codes, messages and `ERROR_RESPONSES` entries (413, 415; extend 409/422 descriptions).
- `backend/app/core/files.py` -- `FileStore(root)` + `get_file_store()` from settings: `clip_original(user_id, clip_id, ext)`, `user_dir(user_id)`, `new_upload_temp()`, `move_in(src, dest)` (mkdir parents, `os.replace`), `delete_file`, `delete_tree` (raises `OSError` to caller), `users_root`, `tmp_root`; `ext` must be `mp4|mov`.
- `backend/app/modules/swings/{__init__.py,models.py}` -- `Clip`, `Analysis` (+ `ClipPlayback`, `AnalysisStatus` string enums) as in the AC columns.
- `backend/app/migrations/versions/0002_create_clips_analyses.py` + `env.py` import -- tables, FKs (`ON DELETE CASCADE` users, `SET NULL` clip), unique `clip_id`, enums as `sa.Enum(..., native_enum=False)` or check constraints, `ix_analyses_status_created_at`; clean downgrade.
- `backend/app/modules/swings/repo.py` -- `count_clips`, `count_analyses`, `insert_clip_and_analysis` (all `*, user_id`).
- `backend/app/modules/swings/repo_system.py` -- `list_ids_for_sweep(session) -> (user_ids, clip_ids, analysis_ids)`.
- `backend/app/modules/swings/service.py` -- `count_clips`, `count_analyses`, `purge_user_files(user_id)` (logs and swallows `OSError`), `initial_progress()`.
- `backend/app/modules/swings/startup.py` -- `run_startup_sweep()`: own session, `list_ids_for_sweep`, walk `users/` and `tmp/` only.
- `backend/app/modules/swings/upload/{__init__.py,routes.py,service.py,schemas.py,probe.py}` -- `UploadOut {analysis_id, clip_id}`; streaming multipart parser (python-multipart push parser fed from `request.stream()`), `probe.py` runs `ffprobe -v error -print_format json -show_streams -show_format` in a thread with a timeout; route `POST /api/clips` 201 with `openapi_extra` multipart `file` binary request body and `responses=error_responses(401,403,409,413,415,422,500)`, `operation_id="upload_clip"`.
- `backend/app/modules/identity/{service.py,routes.py}` -- counts from swings service; purge after commit.
- `backend/app/main.py` -- include upload router; sweep in lifespan after migrations.
- `backend/tests/test_upload.py` (new) -- one test per I/O row (0 rows + empty `tmp/uploads` on each refusal; order tests: a `.avi` at 50 clips gives 409, a 16 s `.avi` gives 415, a text `.mp4` gives 422 `no_video_stream`), logs without filename/email, no outbound socket (monkeypatch `socket.socket.connect` to fail), consent version stored for the uploader, progress shape, no-auth/no-CSRF leave no file.
- `backend/tests/test_swings_files.py` (new) -- FileStore path rules, sweep matrix row, purge success and simulated failure (monkeypatched `delete_tree` raising `PermissionError`) → 204 + log with user_id only + next sweep removes it.
- `backend/tests/test_architecture.py` -- `repo_system` imported only by `app.modules.swings.startup` (and future `swings.analysis.worker`).
- `backend/tests/test_db.py`, `test_openapi.py`, `test_delete_account.py`, `test_pg.py` -- head `0002`; tables/columns/index/FKs; `/api/clips` in the contract; `/api/me` counts; pg: 49 clips + two concurrent uploads → `[201, 409]`, count 50; cascade removes clips/analyses rows.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate (`uv run python -m app.export_openapi`; `npm run gen:api`).
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- append the D2 line below.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest -q` and `uv run lint-imports` run, then all pass and `frontend/openapi.json` is fresh.
- Given Postgres (`TEST_DATABASE_URL`), when `uv run pytest -m pg -q` runs, then upgrade → downgrade → upgrade, the 49-clip race and the cascade test pass.
- Given the frontend, when `npm test`, `npx tsc --noEmit` and `npm run build` run, then all are clean.
- Given the running app with `LLM_MODE=mock`, when the browser check below runs, then the account delete dialog counts the uploaded clip and the deleted account's folder is gone.

## Spec Change Log

- No `.importlinter` change: the slice-boundaries wildcard did not flag `app.modules.swings.upload -> app.modules.swings.{repo,models}` (`lint-imports`: 4 kept), so no `ignore_imports` was added.
- Design choices within the spec: a multipart part named `file` without a `filename` (or any other part) is `422 validation_error`; `ffprobe` exit failure or timeout counts as `no_video_stream`; a video stream that is only cover art (`attached_pic`) is not a video; extra indexes `ix_clips_user_id` and `ix_analyses_user_id` back the per-player counts; enums are text columns with named check constraints.

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 36 findings — high 0, medium 2, low 25, false 9, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) Error messages hard-code 50 clips / 15 s / 300 MB while limits are settings — the copy is approved as written (D1.7) and the limits are fixed defaults; the frontend maps codes to its own copy (3.6).
  - `[low]` `[patch]` (blind) `POST /api/clips` contract omits the 404 it returns when the account is gone at lock time — added 404 to `error_responses`, regenerated `openapi.json`/`schema.d.ts`.
  - `[low]` `[reject]` (blind) Shared 409/422 descriptions now list upload codes on signup/signin — description text only; per-route descriptions would add new plumbing to `ERROR_RESPONSES` for a doc nicety.
  - `[low]` `[reject]` (blind) Missing `ffprobe` gives a 500 — ffmpeg is in the image and a setup-guide prerequisite; `log_unhandled` logs the type.
  - `[low]` `[patch]` (blind) Large file deletes block the event loop — `purge_user_files` now runs via `asyncio.to_thread`; per-chunk writes are small and the sweep runs before serving.
  - `[false]` `[reject]` (blind) FileStore path check doesn't follow symlinks — nothing in the app creates symlinks under `users/`/`tmp/`, and paths are built from UUIDs only.
  - `[false]` `[reject]` (blind) Startup sweep deletes in-flight `.part` files with several workers — the backend always runs one Uvicorn process (AD-5); the sweep runs in its lifespan before it serves.
  - `[low]` `[reject]` (blind) Sweep leaves unknown entries directly in `users/<uid>/` — only swings writes there, and only into `clips/`/`analyses/`; unlikely and needs new branches.
  - `[low]` `[reject]` (blind) A 500 path writes no `event=upload` line — the unhandled-error middleware logs it; the spec's one-line rule covers refusals and acceptances.
  - `[low]` `[reject]` (blind) Commit acknowledged but connection dropped → rows without a file — rare; needs reconciliation machinery beyond this story.
  - `[low]` `[reject]` (blind) Part header bytes unbounded until the 300 MB limit — authenticated LAN users only; a cap adds a new guard.
  - `[low]` `[reject]` (blind) No early `Content-Length` refusal; limit counts multipart framing — framing is a few hundred bytes, Caddy counts the same way, and the stop-at-limit rule bounds disk use.
  - `[false]` `[reject]` (blind) identity and swings import each other — both directions are the two documented AD-2 exceptions (`lock_user`, `purge_user_files`), and import-linter keeps all contracts.
  - `[low]` `[patch]` (blind) 413 test doesn't prove reading stopped — test now records the `.part` size at deletion and asserts ≤ limit (same as verification-gap 3).
  - `[low]` `[reject]` (blind) `test_purge_of_a_player_without_files_is_quiet` has no assertion — it asserts by not raising; no user harm.
  - `[low]` `[reject]` (blind) No test for RFC 5987 `filename*=` — browsers send `filename=` for multipart uploads.
  - `[low]` `[reject]` (blind) No test that a sweep listing failure is logged — negligible.
  - `[false]` `[reject]` (blind) Review Triage Log empty while in review — this entry is that log; the review was in progress.
  - `[low]` `[patch]` (verification-gap 1) Re-count under `lock_user` only covered by the skipped pg test — added `test_the_count_is_rechecked_under_the_lock` (SQLite, probe monkeypatched to fill the library) asserting 409, no rows, empty `tmp/uploads`.
  - `[low]` `[patch]` (verification-gap 2) Failed-commit test ignores an empty clip folder — test now asserts `users/{uid}/clips/` is missing or empty.
  - `[low]` `[patch]` (verification-gap 3) Nothing tests reading stops at the size limit — see the 413 test patch above.
  - `[low]` `[patch]` (verification-gap 4) Cover-art rule untested — added parametrized `test_read_probe_ignores_cover_art`.
  - `[low]` `[defer]` (verification-gap 5) `display_name` cleaning untested — display-only value; pin it when a page first shows it (deferred).
  - `[low]` `[reject]` (verification-gap other) Shared 409/422 descriptions — same as the blind finding above.
  - `[medium]` `[patch]` (edge) Non-Latin-1 file name (CJK, emoji) → `parse_options_header` latin-1 encode error → 422 for a valid clip — header values kept as raw bytes, filename decoded as UTF-8; test `test_non_ascii_file_names_are_stored_exactly`.
  - `[medium]` `[patch]` (edge) Latin-1 letters ("Sving ø.mov") stored as mojibake — same root cause and fix as above.
  - `[low]` `[reject]` (edge) Limit counts multipart framing, so a file of exactly 300 MB gets 413 — same as the blind framing finding.
  - `[low]` `[patch]` (edge) `OSError` from the temp write reported as 422 — `_stream_to` now re-raises `OSError` (500); the temp is still deleted.
  - `[low]` `[reject]` (edge) Missing ffprobe → unlogged 500 — same as the blind finding.
  - `[low]` `[reject]` (edge) Request cancelled between move and commit leaves a file without a row — the next startup sweep removes it (AD-8).
  - `[low]` `[reject]` (edge) Windows ffprobe holding the temp on client disconnect — the delete failure is logged and the sweep removes it.
  - `[false]` `[reject]` (edge) Zero-duration video stored with `duration_ms=0` — the route checks only container/video presence (AR-20); an unusable clip becomes an engine `rejection`, not a 4xx (AD-16).
  - `[false]` `[reject]` (edge) Sweep races uploads with several processes — one Uvicorn process (AD-5).
  - `[false]` `[reject]` (edge) Broken symlink orphan never removed — nothing creates symlinks there.
  - `[false]` `[reject]` (intent) Edits to `identity/routes.py`, `main.py`, `env.py` outside the Slice line — required wiring for `/api/me` counts, router and sweep; the AC asks for these behaviours.
  - `[false]` `[reject]` (intent) "Stops reading" and "no outbound call" only shown in-process — the 413 test now measures the bytes written; ffprobe reads a local file and makes no network call.

## Design Notes

- **Streaming parser, not `UploadFile`.** FastAPI parses `UploadFile` before the handler runs, so the count pre-check could not come before streaming and the 300 MB stop could not happen. The handler takes `Request`, does the count, ends the read transaction, then feeds `request.stream()` chunks into python-multipart's `MultipartParser`; the filename extension is checked when the part headers arrive (stop reading on 415), and the byte counter covers the whole body.
- **Unknown duration → `no_video_stream`.** The browser pre-check passes when it cannot read a length and "the server decides"; a container with no readable duration cannot be shown to be ≤ 15 s, so the conservative answer is refusal under the code for an unreadable video.
- **`lock_user` returning False** (account deleted mid-upload) → `404 not_found`, temp deleted, no rows.
- **Sweep scope.** Startup has no running job yet, so every `tmp/uploads/*` leftover is stale; `tmp/<name>` survives only if `<name>` is an existing analysis id. Under `users/`, a folder whose name is not a UUID with a matching row is an orphan.

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval skipped).
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `docker compose up -d db`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q` -- expected: pass.
- `cd frontend; npm test; npx tsc --noEmit; npm run build` -- expected: clean.

**Browser check (D12, story key `3-2-store-uploaded-clip-queue-analysis`):** the story has no new page; its user-visible effect is the `/api/me` counts on the account page and the upload API flow.
- Start as in Story 1.8: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=3-2`, 1344×900: sign up a fresh account `d12-32-…@example.com`; upload a ≤15 s tuning clip from `EVAL_DATA_DIR` (read only) with the browser context's request API (`run-code`: `page.request.post('/api/clips', {multipart: {file: …}, headers: {'X-Requested-With':'aicoach'}})`) → 201 with both ids; upload a `.txt` → 415. Open `/account` → "Delete account": dialog says it removes 1 analysis and 1 swing clip (wording as the 1.8 dialog renders it). Screenshot. Confirm the file exists under `DATA_DIR/users/<id>/clips/<clip_id>/original.*`, then "Delete everything" → landing; the `users/<id>/` folder is gone. Console: no app errors.
- Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/3-2-store-uploaded-clip-queue-analysis/`.
- Clean up: `playwright-cli -s=3-2 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).

**Manual checks (D2):**
- Upload through Caddy from a phone on the same Wi-Fi is covered by Story 3.6; nothing extra here except removing the test account `d12-32-…@example.com` if it remains.

## Verification Result

- `cd backend; uv run pytest -q` -- 911 passed, 30 skipped (pg/models/eval need env).
- `uv run lint-imports` -- 4 kept, 0 broken.
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q` -- 8 passed (migration up/down/up, 49-clip race, cascade, clip SET NULL).
- `cd frontend; npm test` -- ESLint clean, Vitest 531 passed (33 files); `npx tsc --noEmit` clean; `npm run build` clean.
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams, uvicorn with `LLM_MODE=mock`, `npm run dev`), `playwright-cli -s=3-2` at 1344×900:
  - Signed up `d12-32-100514@example.com` → `/swing/new`.
  - In the page, a file input + `fetch('/api/clips', FormData, X-Requested-With: aicoach)`: tuning clip `tuning/early-extension/IMG_3359.MOV` (2.08 s, 34.3 MB, read only) → `201 {analysis_id, clip_id}`; `notes.txt` → `415 unsupported_format` "Send an mp4 or mov clip."; `GET /api/me` → `clips_count 1, analyses_count 1`.
  - `DATA_DIR/users/<uid>/clips/<clip_id>/original.mov` exists (34,343,302 bytes, lowercase ext); `tmp/uploads/` empty.
  - `/account` → "Delete account": "This removes 1 analysis with their results and key frames, and 1 swing clip. …". "Delete everything" → `/`; `users/<uid>/` is gone.
  - Backend log: `event=upload outcome=accepted user_id=… clip_id=… analysis_id=… size_bytes=34343302`, `event=upload outcome=unsupported_format … size_bytes=0`, `event=delete_account`, `event=purge_user_files outcome=purged`; no email or file name anywhere in the log.
  - Console: only the browser's own line for the expected `/api/me` 401 after deletion.
  - Screenshots: [delete dialog counts the clip](screenshots/3-2-store-uploaded-clip-queue-analysis/01-delete-dialog-counts-1344.png), [landing after deletion](screenshots/3-2-store-uploaded-clip-queue-analysis/02-landing-after-delete.png).
  - Cleaned up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop` (no `down -v`).
- After the review patches: `uv run pytest -q` 919 passed, 30 skipped; `lint-imports` 4 kept; `pytest -m pg` 8 passed; `npm test` 531 passed, `tsc` and `npm run build` clean. The patches (file-name decoding, 404 in the contract, OSError → 500, purge in a thread, tests) do not change the browser-checked paths, so the browser check was not rerun.

**Manual checks pending (D2):** remove the test account `d12-32-…@example.com` if it remains (it was deleted during the check); phone upload over Wi-Fi is Story 3.6. Recorded in `manual-checks.md`.

## Auto Run Result

Status: done
Blocking condition: none

**Summary:** `POST /api/clips` streams one mp4/mov clip (python-multipart push parser, no `UploadFile`), checks library count → extension → ffprobe video stream → duration ≤ 15 s, stops at `MAX_UPLOAD_MB` (413), then in one short transaction takes `identity.service.lock_user`, re-counts, inserts the `clips` row (`pending`) and a `queued` analysis (five pending steps) and moves the file to `users/{uid}/clips/{cid}/original.{ext}` via the new FileStore. `/api/me` counts come from `swings.service`; account delete purges `users/{uid}/` after commit; a startup sweep removes orphans under `users/` and `tmp/` only.

**Files changed:**
- `backend/app/core/errors.py` -- five upload error codes and messages.
- `backend/app/core/files.py` -- FileStore rooted at `DATA_DIR`, paths from UUIDs, never `system/`.
- `backend/app/migrations/versions/0002_create_clips_analyses.py`, `env.py` -- `clips`, `analyses`, FKs, index.
- `backend/app/modules/swings/{models,repo,repo_system,service,startup}.py` -- the slice, counts, purge, sweep.
- `backend/app/modules/swings/upload/{routes,service,schemas,probe}.py` -- the upload route, streaming, checks, transaction.
- `backend/app/modules/identity/{service,routes,schemas}.py` -- async `me` with real counts; purge after delete.
- `backend/app/main.py` -- upload router; sweep after migrations.
- `backend/tests/{test_upload,test_swings_files}.py` (new), `conftest.py`, `test_architecture.py`, `test_db.py`, `test_openapi.py`, `test_delete_account.py`, `test_pg.py` -- coverage.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`, `screenshots/3-2-store-uploaded-clip-queue-analysis/` -- D2 line, D12 evidence.

**Review:** 36 findings. Patched 9 rows (one medium entry: non-ASCII file-name decoding; low: 404 in contract, purge off the event loop, OSError → 500, four test gaps). Deferred 1 (`display_name` test). Rejected 26 with reasons in the Review Triage Log.

**Follow-up review:** not recommended (patched: 1 medium entry, 0 high).

**Verification:** see Verification Result (backend, pg, lint, frontend, D12 browser check passed).

**Residual risks:** shared 409/422 OpenAPI descriptions list upload codes for auth routes (docs only); error messages name the default limits; ffprobe must be on PATH in dev.
