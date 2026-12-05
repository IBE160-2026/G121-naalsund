---
title: 'Story 5.1: Make every clip playable after its analysis'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: 'dee9151279461f099186224a1f4744d744736e52'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-5-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The video stream may keep its file handle open after a client disconnects mid-stream.
    evidence: |-
      StreamingResponse iterates a sync generator in a threadpool; whether its finally (handle.close) runs promptly on disconnect is unverified. On Windows an open handle would make Story 5.5's clip delete fail (logged, swept on next start). Settle with a disconnect test that checks the handle is closed.
    location: >-
      backend/app/modules/swings/library/service.py VideoBody.chunks
    severity: medium (unverified)
---

<intent-contract>

## Intent

**Problem:** Clips are stored as uploaded (`original.mp4|mov`, often HEVC from iPhones) and `clips.playback_state` stays `pending` forever, so no browser can reliably play a swing back and there is no way to fetch a clip or its thumbnail.

**Approach:** A new `swings/library/` sub-slice registers a playback transcode as the worker's after-terminal hook (ffmpeg CLI → H.264 `playback.mp4` + `thumb.jpg`, with an H.264-original fallback), catches up pending clips at startup before the worker claims jobs, and serves `GET /api/clips/{id}/video` (with HTTP Range) and `GET /api/clips/{id}/thumb`, cookie-authenticated and owner-only.

## Boundaries & Constraints

**Always:**
- Transcode only through the hook registered with `swings.service.register_after_terminal_hook` (registration idempotent, done at app start). It runs after `result`, `rejection` and `failed`, in the worker slot; it never touches `analyses` (status, result, `step_timings`, `finished_at`).
- ffmpeg/ffprobe via the CLI in `asyncio.to_thread` with a 120 s kill timeout per ffmpeg command. `playback.mp4`: `libx264`, `-pix_fmt yuv420p`, `-movflags +faststart`, rotation applied (ffmpeg autorotate, no rotation metadata left), audio dropped (`-an`), even dimensions. `thumb.jpg`: frame at the result's `address` event `t_ms` if the stored result has events, else the first frame; `scale=320:-2`, never cropped, upright.
- Outputs are written to a per-clip scratch `DATA_DIR/tmp/playback/{clip_id}/` and moved in with `FileStore.move_in` to `users/{uid}/clips/{cid}/playback.mp4|thumb.jpg`. All paths come from FileStore (UUIDs only).
- Before moving in, re-read the clip row with `repo` (scoped to `user_id`); if gone, delete scratch and write nothing under `users/`. The state write is a conditional UPDATE on `(id, user_id)`; if it matches 0 rows, delete what was moved in.
- Failure (non-zero exit or timeout) → ffprobe the original: codec `h264` → `ready` (serve the original); else `failed`. Either way delete scratch and log one line `event=playback_transcode outcome=<fallback|failed> clip_id=… analysis_id=…|none exit=<code|timeout>`. Success logs `event=playback_transcode outcome=ready clip_id=… analysis_id=…`. Never log `original_filename`, paths or file contents.
- Skip when the clip is already `ready`, or the analysis has no clip.
- Startup catch-up: a new cross-user `repo_system.list_pending_playback(session)` (clips `pending` whose analysis is not `queued`/`running`, or that have no analysis), called only from `swings/startup.py`; the lifespan runs it after `fail_running_analyses` and before `worker.start()`, inside a background task so requests are served meanwhile. Cancelled cleanly on shutdown.
- Media endpoints: `CurrentUser` (no session → 401), clip not found or another player's → `404 not_found` with no bytes; `Cache-Control: private, no-cache`. New `ErrorCode`s `playback_not_ready`, `playback_unavailable` and `range_not_satisfiable` in the envelope; `ERROR_RESPONSES` gets a `416` entry and its `409` description lists the two playback codes. Regenerate `frontend/openapi.json` and `frontend/src/shared/api/schema.d.ts`; add both operations to the binary allow-list in `test_openapi.py`.
- Range: single `bytes=` range (`a-b`, `a-`, `-n`); body streamed from disk in chunks (never the whole file in memory). Multi-range or malformed header → full `200`.

**Never:** edit `worker.py`; add a migration; import `repo_system` outside `startup.py`/`worker.py`; a second transcode path; any frontend UI (Story 5.4 builds the clip page); use `samples/` or `EVAL_DATA_DIR` in tests; write to `EVAL_DATA_DIR`; touch `.env`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Transcode ok | terminal write done, HEVC mov or H.264 mp4 original | `playback.mp4` (h264, yuv420p, faststart) + `thumb.jpg` (320 wide) under clip dir; `ready` | — |
| Transcode fails, h264 original | ffmpeg non-zero/timeout | `ready`; video serves original (`video/mp4`/`video/quicktime`) | one log line, scratch deleted |
| Transcode fails, other codec | same, HEVC original | `failed` | one log line, scratch deleted; analysis untouched |
| Clip deleted mid-transcode | clip row gone at move-in | nothing under `users/`, scratch deleted | — |
| Retry | clip already `ready` | no ffmpeg run | — |
| Startup catch-up | `pending` clips, analysis terminal or absent | transcoded before the worker's first claim | per-clip failure logged, next clip continues |
| Video full | `ready`, no Range | `200`, whole file, `video/mp4`, `Accept-Ranges: bytes`, `Content-Length` | — |
| Video ranged | `bytes=0-1`, `bytes=1000-`, `bytes=-500` | `206`, right `Content-Range`/`Content-Length`/bytes | — |
| Unsatisfiable | start ≥ size (or `-0`) | `416 range_not_satisfiable`, `Content-Range: bytes */<size>`, envelope body | — |
| Pending | `playback_state=pending` | video and thumb → `409 playback_not_ready` | — |
| Failed / no thumb | `failed` (no playback file); or `ready` without `thumb.jpg` | `409 playback_unavailable` | — |
| Not yours / unknown / no session | — | `404 not_found` / `401` | no bytes |

</intent-contract>

## Code Map

- `backend/app/modules/swings/service.py` -- `register_after_terminal_hook`, `after_terminal_hooks`; hook signature `(analysis_id, user_id, status)`.
- `backend/app/modules/swings/analysis/worker.py:_finish` -- READ ONLY: awaits hooks after a matched terminal write, each in try/except.
- `backend/app/modules/swings/repo.py` -- add `get_clip(session, *, user_id, clip_id)`, `set_playback_state(session, *, user_id, clip_id, state) -> bool` (conditional UPDATE); reuse `get_analysis_with_clip` to get the clip and the stored `result` (events: `result["events"][i] = {event, t_ms, …}`). Every function keeps keyword `user_id` (test enforces).
- `backend/app/modules/swings/repo_system.py` -- add `list_pending_playback(session) -> list[(clip_id, user_id, analysis_id | None)]`, oldest first.
- `backend/app/modules/swings/startup.py` -- add `transcode_pending_playback()` (own session for the list; calls the library transcode per clip).
- `backend/app/modules/swings/models.py` -- `ClipPlayback`, `Clip.ext`; no change.
- `backend/app/modules/swings/upload/probe.py` -- reuse `run_ffprobe` for the codec check (first non-attached-pic video stream `codec_name`).
- `backend/app/core/files.py` -- add `clip_playback(uid, cid)`, `clip_thumb(uid, cid)`, `playback_scratch(cid)` (`tmp/playback/{cid}/`). The startup sweep already removes `tmp/playback` (not a UUID) before catch-up runs.
- `backend/app/core/errors.py` -- add `PLAYBACK_NOT_READY` ("This clip is still being prepared for playback."), `PLAYBACK_UNAVAILABLE` ("This clip can't be played back."), `RANGE_NOT_SATISFIABLE` ("The requested byte range is outside the file."); `ERROR_RESPONSES[416]`; `error_responses(...)` looks statuses up in that table.
- `backend/app/modules/swings/analysis/routes.py:get_key_frame` -- pattern for a binary, cookie-auth route with `error_responses`.
- `backend/app/main.py` -- lifespan: register the hook (next to the coach writer), include the library router, start the worker after catch-up in a task.
- `backend/tests/conftest.py:clip_files` -- ffmpeg testsrc fixture pattern; `player_client`, `CSRF`.
- `backend/tests/test_analysis_worker.py` -- `make_worker`, `stub` engines, `_queue`; `test_the_lifespan_fails_running_rows_after_the_sweep_then_starts_the_worker` asserts lifespan order.
- `backend/tests/test_architecture.py:REPO_SYSTEM_IMPORTERS` -- keep as is.

## Tasks & Acceptance

**Execution:**
- `backend/app/core/files.py`, `backend/app/core/errors.py` -- new paths, the three error codes + messages and the 416 response entry.
- `backend/app/modules/swings/repo.py`, `repo_system.py` -- functions above.
- `backend/app/modules/swings/library/__init__.py`, `playback.py` (new) -- ffmpeg/ffprobe command builders and runners (timeout kill), `transcode_clip(sessionmaker, store, *, user_id, clip_id, analysis_id | None)`, the hook `playback_after_terminal(analysis_id, user_id, status)` and idempotent `register_playback_hook()`.
- `backend/app/modules/swings/library/service.py`, `routes.py` (new) -- owner lookup, state → 409 mapping, file choice (`playback.mp4`, else original when `ready` and original is the fallback), Range parsing and a streamed `Response`; `GET /api/clips/{clip_id}/video` (`operation_id=get_clip_video`) and `/thumb` (`get_clip_thumb`), responses `error_responses(401, 404, 409, 422, 500)` (video also `416`), 200/206 documented with binary content (`video/mp4`, `video/quicktime` / `image/jpeg`).
- `backend/app/modules/swings/startup.py`, `backend/app/main.py` -- catch-up and lifespan wiring.
- `backend/tests/test_playback.py` (new) -- module fixture making H.264 mp4, HEVC mov (libx265, rotated via `-display_rotation 90` or `-metadata:s:v rotate=90`) and a 4 s clip; tests: hook transcodes after result, rejection and failed (stub engines) and output is h264 yuv420p with faststart (moov before mdat) and upright dimensions; thumb is 320 wide at the address frame / first frame; forced ffmpeg failure → `ready` for h264 / `failed` for HEVC with one log line without the file name; clip deleted before move-in → nothing under clip dir, scratch gone; already ready → ffmpeg not called; analysis status/result/`finished_at` unchanged; startup catch-up runs before worker start; `list_pending_playback` excludes queued/running.
- `backend/tests/test_clip_media.py` (new) -- httpx API tests: 200 full + headers, three 206 forms, 416, both 409s, thumb 200/409, H.264 fallback content types (mp4, mov), 404 for another player and unknown id, 401.
- `backend/tests/test_analysis_worker.py` -- `make_worker` clears `_after_terminal_hooks` after the lifespan; update the lifespan order test for the catch-up step. `backend/tests/test_openapi.py` -- allow-list the two binary operations (the allow-list maps an operation to a set of media types: video `{video/mp4, video/quicktime}`, thumb `{image/jpeg}`).
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate.

**Acceptance Criteria:**
- Given the backend starts, when the lifespan runs, then the transcode is registered once as an after-terminal hook, `worker.py` is unchanged, and no migration is added.
- Given a terminal write, when the hook runs, then `playback.mp4` and `thumb.jpg` exist under the clip folder and `playback_state=ready`, and `analyses` is byte-for-byte unchanged.
- Given pending clips at restart whose analysis is terminal or missing, when the lifespan starts the worker, then those clips are transcoded before the first claim.
- Given the running app in mock mode, when a player sends an iPhone (HEVC) clip and its analysis ends, then opening `/api/clips/{clipId}/video` in the browser plays an H.264 video and `/api/clips/{clipId}/thumb` shows the thumbnail.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 30 findings — high 1, medium 0, low 21, false 4, maybe-false 4
- findings:
  - `[high]` `[patch]` (blind) Playback copy keeps 4K/120 fps: no scale/fps cap or profile; long HEVC clips pass the 120 s kill and 4K level-6.0 H.264 may not decode on phones — confirmed in D12 (2160×3840, level 60, 16 s for 1.7 s). Patched: long side ≤ 1920 (no crop), `-fpsmax 60`, `-profile:v high`, test added.
  - `[low]` `[reject]` (blind) Startup catch-up holds back new jobs until all pending clips are done — the AC requires transcoding before the worker claims; with the size cap each clip is short. Accepted behaviour.
  - `[low]` `[reject]` (blind) `failed` is permanent, also for a missing original; no retry path — a missing original happens only with a wrong `DATA_DIR`; a retry path adds new surface, unlikely in everyday use.
  - `[false]` `[reject]` (blind) `list_pending_playback` duplicates / includes clips with an active analysis — `uq_analyses_clip_id` allows at most one analysis per clip, so the outer join yields one row per clip.
  - `[low]` `[reject]` (blind) No ETag/Last-Modified/If-Range validators — re-downloads only cost bandwidth; validators add branches; not met in normal use of a ≤15 s clip.
  - `[maybe-false]` `[defer]` (blind) StreamingResponse over a sync generator may keep the file handle open after a client disconnect (Windows lock vs Story 5.5 delete); HEAD not supported — settle by a disconnect test checking the handle is closed; HEAD part is low and rejected.
  - `[low]` `[patch]` (blind) File gone between `is_file()` and `open()` gives 404 for an existing clip — patched: `open_video` maps OSError to `409 playback_unavailable`.
  - `[low]` `[patch]` (blind) Thumbnail failure is silent (`outcome=ready` logged without thumb) — patched: `thumb=yes|no` in the log line. Double decode from the original: rejected (perf only, cap makes it cheap).
  - `[low]` `[patch]` (blind) Cancelling `_run` returns before ffmpeg is killed; scratch deleted while ffmpeg writes — patched: wait for the thread after `stop.set()`, test added.
  - `[low]` `[patch]` (blind) Lifespan catch-up test appends its marker before awaiting the real catch-up — patched: marker after `await real()`.
  - `[low]` `[reject]` (blind) Shared 409 description lists codes of other endpoints; 206/416 headers undeclared — same pattern as every existing route (`error_responses` is shared by design).
  - `[low]` `[reject]` (blind) `exit=0` logged when ffmpeg exits 0 with an empty output — not met in practice; would need a new reason value.
  - `[low]` `[reject]` (intent) Phone browsers / iOS Safari not exercised — needs a person and Story 5.4's page; recorded under Manual checks (D2).
  - `[low]` `[reject]` (intent) HEVC test skips without libx265 — the Docker image's Debian ffmpeg and the dev ffmpeg both have libx265; it ran here (53 passed, none skipped).
  - `[low]` `[patch]` (intent) No automated end-to-end test from transcode to the endpoint (media tests use synthetic bytes) — patched: test runs the hook on the HEVC fixture then GETs video and thumb.
  - `[false]` `[reject]` (intent) Catch-up serves requests (uploads) meanwhile; the story does not say so — Design Notes decide it; the AC only orders catch-up before the first claim, which holds.
  - `[low]` `[patch]` (verification-gap) No test where `transcode_pending_playback` raises and the worker still starts — patched: lifespan test added.
  - `[low]` `[patch]` (verification-gap) First-frame thumbnail fallback (address past the clip end) never runs — patched: test added.
  - `[low]` `[patch]` (verification-gap) Killing ffmpeg on cancel untested — grouped with the `_run` cancellation patch; test added.
  - `[maybe-false]` `[reject]` (edge) ffmpeg not on PATH → Popen OSError, clip stays `pending` — ffmpeg is in the image and uploads already need ffprobe; if true only low (retried next start).
  - `[maybe-false]` `[reject]` (edge) ffprobe missing → FileNotFoundError after a failed transcode — same as above; low if true.
  - `[low]` `[reject]` (edge) Scratch pre-clean `delete_tree`/`mkdir` raising leaves the clip `pending` — needs a Windows lock from an earlier killed ffmpeg (now awaited); `pending` is retried at the next start.
  - `[low]` `[patch]` (edge) Cancellation deletes scratch before ffmpeg is killed — same root cause as the `_run` cancellation entry; patched there.
  - `[low]` `[reject]` (edge) `move_in` raising after `playback.mp4` moved leaves a partial file with state `pending` — rare disk error; the clip is re-transcoded at the next start and the file overwritten.
  - `[false]` `[reject]` (edge) `worker.start()` raising inside the starter task goes unobserved — `AnalysisWorker.start` only creates a task and logs; it cannot raise on a running loop.
  - `[low]` `[patch]` (edge) PermissionError/other OSError opening the video → 500 — patched: `open_video` catches OSError → `409 playback_unavailable`.
  - `[low]` `[patch]` (edge) Same for `thumb.jpg` read → 500 — patched: `thumb_bytes` catches OSError → 409.
  - `[low]` `[patch]` (edge) Clip-delete race between `is_file()` and `open()` → 404 — same root cause as the blind entry; patched there.
  - `[false]` `[reject]` (intent) Diff touches files outside the story's Slice line (`core/errors.py`, `core/files.py`, `main.py`, generated API types) — required by the AC's error codes, FileStore paths and hook registration; not a defect.
  - `[maybe-false]` `[reject]` (intent) Range tests check header shape only as a stand-in for iOS Safari — what iOS needs is exactly correct 206/Content-Range; a real-device check is a D2 manual check; low if true.

## Design Notes

- Catch-up placement: the AC says "the worker transcodes those clips before it claims new jobs", but `worker.py` must not be edited, so the lifespan's worker-start task awaits `swings_startup.transcode_pending_playback()` and then calls `worker.start()`. Running it in a task (not awaited in the lifespan) keeps `/api/health` answering during a long catch-up. `start_worker=False` (API tests) skips catch-up.
- Range errors: the AC fixes only status and header for 416; every `/api` error must use the envelope with a listed code, so the story adds `range_not_satisfiable` (conservative reading of the error contract).
- Fallback serving: when `ready` and `playback.mp4` is absent, the original is served (`mp4` → `video/mp4`, `mov` → `video/quicktime`); `failed` → 409 even if files exist.
- Thumbnail on the fallback path is still attempted with its own ffmpeg command; if that also fails the clip is `ready` without a thumb (thumb → 409 `playback_unavailable`).
- HEVC test fixture: if `libx265` is missing, the HEVC tests skip (like `clip_files` skips without ffmpeg).

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval/llm skipped).
- `cd backend; uv run lint-imports` -- expected: 5 kept, 0 broken.
- `docker compose up -d db`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q` -- expected: pass.
- `cd frontend; npm run gen:api; npm test; npx tsc --noEmit` -- expected: clean.

**Browser check (D12, story key `5-1-make-every-clip-playable-after-analysis`):**
- Start: `docker compose up -d db proxy` with host upstreams as in earlier stories; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR` in the session scratchpad; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=5-1` at 1344×900: sign up `d12-51-a@example.com`; on `/swing/new` send a tuning-set iPhone `.MOV` (read only); wait for the result. Read the clip id from `GET /api/analyses/{id}`. Open `/api/clips/{clipId}/video`: the browser's player shows the video and `video.readyState ≥ 1`, `videoWidth > 0`, no error; screenshot. Open `/api/clips/{clipId}/thumb`: image shown; screenshot. In page `fetch` with `Range: bytes=0-1` → 206 + `Content-Range`. ffprobe the stored `playback.mp4` → `h264`, `yuv420p`. Console: no app errors. Backend log: `event=playback_transcode outcome=ready` with no file name.
- Clean up: `playwright-cli -s=5-1 close`, stop uvicorn and `next dev`, `docker compose stop` (never `down -v`).

**Manual checks (D2):** real-phone playback of a clip URL (iOS Safari, Android Chrome) lands with Story 5.4's clip page; remove test account `d12-51-a@example.com`.

## Verification Result

- `cd backend; uv run pytest -q` -- 1355 passed, 39 skipped (pg/models/eval/llm). `tests/test_playback.py`, `tests/test_clip_media.py`, `tests/test_openapi.py` -- 53 passed, none skipped (libx265 present). `uv run lint-imports` -- 5 kept, 0 broken.
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q` -- 11 passed.
- `cd frontend; npm run gen:api` (types unchanged from the committed regeneration); `npx tsc --noEmit` clean; `npx vitest run` 59 files, 1116 passed.
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams; uvicorn with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR`; `npm run dev`), `playwright-cli -s=5-1` at 1344×900:
  - Signed up `d12-51-a@example.com`; on `/swing/new` sent `tuning/ren/IMG_3373.MOV` (copy in the session scratchpad; HEVC 3840×2160, rotation −90, 120 fps) → `result` in 34 s. 16 s later the log had `event=playback_transcode outcome=ready clip_id=… analysis_id=…` (no file name).
  - Stored `playback.mp4`: h264 High, yuv420p, 2160×3840 (upright, no rotation side data), 1.70 s like the original; `thumb.jpg` 320×568.
  - `/api/clips/{clipId}/video` opened in the tab: the browser player plays it (`readyState 4`, `currentTime` advancing, no media error) -- [video playing](screenshots/5-1-make-every-clip-playable-after-analysis/01-video-playing-h264-1344.png). `/api/clips/{clipId}/thumb` shows the 320 px thumbnail -- [thumbnail](screenshots/5-1-make-every-clip-playable-after-analysis/02-thumbnail-320-1344.png).
  - In-page fetches: `Range: bytes=0-1` → 206 `bytes 0-1/2443542`, `bytes=-500` → 206, no Range → 200 `Accept-Ranges: bytes` with the full length, `bytes=99999999-` → 416 `bytes */2443542` `range_not_satisfiable`, unknown clip → 404. Console: only the two deliberate 416/404 load errors.
  - Finding: on start the catch-up ran over the 28 older `pending` clips in the dev database. Their originals live in another `DATA_DIR`, so ffmpeg failed and they were written `failed` (correct for a clip with no original). Those 28 rows were set back to `pending` afterwards (`UPDATE clips … WHERE id IN (…)`), so the author's real start transcodes them.
  - Clean-up: browser closed, uvicorn and `next dev` stopped (also a leftover `next` child on :3000), `docker compose stop` (no `down -v`).
- After the review patches: `uv run pytest -q -x` exited 0 (all passed; the new tests include the size/fps cap, cancel-kill, open-failure 409, thumbnail fallback, catch-up-raises and HEVC end-to-end); `uv run lint-imports` 5 kept; `frontend/openapi.json` re-exported unchanged. The patched `transcode_command` on the same real iPhone clip (`IMG_3373.MOV`, HEVC 3840×2160, 120 fps, rotation −90) gives h264 High level 4.2, yuv420p, 1080×1920 upright, 60 fps; thumbnail 320×568. Routes and frontend are unchanged by the patches, so `pytest -m pg`, the frontend checks and the browser run were not repeated.

**Manual checks pending (D2):** real-phone playback (iOS Safari, Android Chrome) of a clip through Story 5.4's clip page; remove the test account `d12-51-a@example.com` (1 clip and analysis) from the dev database (its files were in a scratch `DATA_DIR`). Recorded in `manual-checks.md`.

## Auto Run Result

Status: done
Blocking condition: none

**Summary:** A new `swings/library/` sub-slice registers the playback transcode as the worker's after-terminal hook (once, from the lifespan; `worker.py` unchanged, no migration). After `result`, `rejection` and `failed` it runs ffmpeg (120 s kill) to make an upright H.264 `playback.mp4` (yuv420p, `+faststart`, High profile, long side ≤ 1920, ≤ 60 fps, no audio) and a 320 px `thumb.jpg` (address-event frame, else first frame) in `tmp/playback/{clip_id}/`, moves them in through FileStore and sets `playback_state`; on failure an H.264 original becomes `ready` (served as is), anything else `failed`. Deleted clips get nothing; `ready` clips are skipped. At startup a background task transcodes clips left `pending` (via `repo_system.list_pending_playback`) before the worker starts. `GET /api/clips/{id}/video` (single-range 206, 416 with `Content-Range: bytes */size`, streamed from disk) and `/thumb` are cookie-authenticated and owner-only, with `409 playback_not_ready` / `playback_unavailable`.

**Files changed:**
- `backend/app/core/errors.py` -- `playback_not_ready`, `playback_unavailable`, `range_not_satisfiable`; 416 response entry.
- `backend/app/core/files.py` -- `clip_playback`, `clip_thumb`, `playback_scratch` paths.
- `backend/app/main.py` -- registers the hook and the library router; catch-up then worker start in a task.
- `backend/app/modules/swings/library/{__init__,playback,service,routes}.py` (new) -- transcode, media service with Range, routes.
- `backend/app/modules/swings/{repo,repo_system,startup}.py` -- `get_clip`, `set_playback_state`, `list_pending_playback`, `transcode_pending_playback`.
- `backend/tests/{test_playback,test_clip_media}.py` (new), `test_analysis_worker.py`, `test_openapi.py` -- coverage.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- `docs/_bmad-output/implementation-artifacts/epic-5-context.md`, `screenshots/5-1-make-every-clip-playable-after-analysis/` -- epic context, D12 evidence.

**Review:** 30 findings (high 1, medium 0, low 21, false 4, maybe-false 4). Patched 1 high (4K/120 fps copy: size/fps cap and profile) and 10 low rows (cancel waits for the ffmpeg kill, OSError → 409 on video/thumb, `thumb=yes|no` in the log, lifespan test marker, tests for catch-up raising, thumbnail fallback, cancel kill and transcode → endpoint end to end). Deferred 1 (possible file handle kept open after a client disconnect; unverified, medium if true). Rejected 18 with reasons in the Review Triage Log (catch-up blocking new jobs is what the AC asks; permanent `failed` for a missing original; no ETag; shared 409 description; ffmpeg/ffprobe missing; rare disk errors; phone checks are D2; false claims on duplicates, worker start and slice scope).

**Follow-up review:** recommended (patched: high 1, medium 0, low 10). Unverified risk: the capped transcode time of a full-length (≈15 s) 4K 120 fps HEVC clip against the 120 s kill was not measured — only a 1.7 s clip (≈12 s).

**Verification:** see Verification Result (backend suite, lint-imports, pg, frontend, D12 browser check passed; patched transcode re-checked on the real clip).

**Residual risks:** the startup catch-up runs every pending clip before the worker claims (a large backlog delays new analyses); a clip whose original is missing is written `failed` for good (seen with a mismatched `DATA_DIR` in D12; the 28 dev rows were reset to `pending`); no HTTP validators (ETag) on the media endpoints.
