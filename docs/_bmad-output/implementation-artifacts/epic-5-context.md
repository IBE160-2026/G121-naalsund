# Epic 5 Context: Keep, rewatch and delete my swings

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A signed-in player keeps every swing clip they send (including rejections and failed analyses) in a private swing library: they browse it newest first at `/library` and in the rail's recent swings, play any clip on phone and laptop at `/library/[clipId]` (H.264 playback copy made after the analysis, served with Range requests for iOS Safari), open its analysis, delete a clip (keeping or deleting its analysis), delete individual analyses from `/account`, and delete the whole account with every file removed. The epic ends with test suites proving cross-player isolation (SM-9) and retention until the player deletes (SM-11), which is the privacy promise the library consent makes.

## Stories

- Story 5.1: Make every clip playable after its analysis
- Story 5.2: Browse my swing library
- Story 5.3: See my recent swings in the rail
- Story 5.4: Rewatch a swing clip
- Story 5.5: Delete a clip, keeping or deleting its analysis
- Story 5.6: Delete an analysis from my account or library
- Story 5.7: Delete my account and every file with it
- Story 5.8: Prove my swings stay private and are kept until I delete them

## Requirements & Constraints

- **Retention:** every uploaded clip (result, rejection or failed) lands in the library automatically and stays until the player deletes it. No save toggle, save button or the word "Saved" anywhere.
- **Limit:** at most 50 clips per player (`MAX_CLIPS_PER_PLAYER`). The count is the number of `clips` rows; `clip_deleted` analysis rows never count. Library `count` must equal what the upload limit check uses.
- **Privacy:** another player's ID (or an unknown one) always returns `404 not_found` with no data; no session → `401`. Applies to every ID-taking `/api/clips` and `/api/analyses` route, enforced by a route-table-driven isolation suite that fails if a new `{id}` route is missing.
- **Deletion semantics:**
  - Delete clip, keep analysis → clip row deleted, `analyses.clip_id` set NULL (FK `ON DELETE SET NULL`); files `original.*`, `playback.mp4`, `thumb.jpg` removed after commit.
  - Delete clip and analysis → both rows (chat cascades); clip files + key frames removed.
  - Delete analysis → analysis row (chat cascades); clip stays; key frames removed.
  - Delete account → `users` row; everything cascades; `purge_user_files` removes `users/{user_id}/`.
  - Clip/analysis delete while analysis is `queued`/`running` → `409 analysis_in_progress`, nothing changes. Account delete is always allowed.
  - A file delete failing after commit (e.g. Windows lock) still returns success, logs only IDs, and the startup orphan sweep (walks only `users/` and `tmp/`) removes leftover folders that have no row.
- **No migrations** in this epic: `clips.playback_state` and the FKs already exist.
- **Repo hygiene:** only `samples/` may contain committed `.mp4`/`.mov`; `data/users/...` and `.env` must be git-ignored; test `DATA_DIR` is a temp folder outside the repo. Tests make clips with an `ffmpeg testsrc` fixture (H.264 mp4 and HEVC mov), never `samples/`.
- **Mobile/accessibility:** playback works on phone Safari/Chrome and desktop; WCAG 2.2 AA (visible focus ring, 44px targets, 200% text without horizontal scroll, disabled controls use `aria-disabled` and stay focusable).
- **Logging:** never log `original_filename` or file contents/names; log `clip_id`/`analysis_id` and exit codes only.

## Technical Decisions

- **Slices:** backend `app/modules/swings/library/` (own routes, service, schemas) sharing `swings` models, `repo.py` (every function takes `user_id`) and `repo_system.py` (cross-user functions, importable only by `worker.py` and the startup hook; a test asserts this). Frontend `src/modules/library/`, `src/modules/account/`; the delete-analysis sheet lives in `src/shared/ui/` (used by two slices). `src/shared/` never imports a slice; only `frontend/src/app/` composes slices (e.g. passes `RecentSwings` into the Epic 1 shell's rail slot). Boundaries enforced by import-linter and ESLint.
- **Table/file ownership:** only `swings` writes/deletes under `DATA_DIR/users/`. `identity` gets counts and purges files only through `swings` public service functions, never by querying `swings` tables.
- **File layout via FileStore (paths from IDs only):** `users/{user_id}/clips/{clip_id}/original.{mp4|mov}`, `playback.mp4`, `thumb.jpg`; `users/{user_id}/analyses/{analysis_id}/keyframes/{event}.jpg`; engine scratch `DATA_DIR/tmp/{analysis_id}/`.
- **Transcode:** registered as an after-terminal hook via `swings.service.register_after_terminal_hook` (do not edit `worker.py`; no second transcode path). Runs in the same worker slot after `result`, `rejection` and `failed`; ffmpeg CLI → H.264 yuv420p `+faststart` upright `playback.mp4` + `thumb.jpg` (address-event frame or first frame, 320px wide, never cropped); 120 s kill timeout. Not part of `step_timings`/`finished_at`/NFR-1. On failure: if original is h264 (ffprobe) → `ready` and serve original; else `failed`. Missing clip row at move-in → delete scratch, write nothing. Skip if already `ready`. On startup, pending clips with no active analysis are transcoded before new jobs are claimed.
- **`playback_state`:** `pending | ready | failed`. Media endpoints for an existing clip return `409 playback_not_ready` / `409 playback_unavailable`, never 404.
- **Media endpoints:** `GET /api/clips/{id}/video` and `/thumb`, cookie-authenticated so plain `<video>`/`<img>` work; Range support (`200` full with `Accept-Ranges: bytes`, `206` with correct `Content-Range`/`Content-Length`, `416` with `Content-Range: bytes */<size>`). Original fallback served as `video/mp4` or `video/quicktime`.
- **`LibraryRow`** is the single list row: `{row_id, clip_id|null, analysis_id|null, created_at, state, main_finding_label|null, band|null, playback_state|null, thumbnail_url|null}`; `state ∈ analysing|result|rejection|failed|clip_deleted|analysis_deleted`, computed only on the server; `row_id` = clip ID, or analysis ID when the clip is gone. `GET /api/clips` → `{rows, count, limit}`, newest first (UTC ISO 8601 `Z`, `row_id` tie-break). Finding label/band come from the stored `AnalysisResult` snapshot (`main_finding`); an old `schema_version` must not fail the list (label null). `GET /api/clips/{id}` returns the same `LibraryRow`.
- **`GET /api/analyses`** (account list) is P1 and not gated by `FEATURE_HISTORY`. `GET /api/me` returns `email`, `analyses_count`, `clips_count`.
- **API contract:** typed Pydantic response models (no `dict`/`Any`), regenerate `frontend/openapi.json` + `src/shared/api/schema.d.ts`; errors always `{"error": {"code", "message"}}` (422 too); all mutating requests need `X-Requested-With: aicoach`. Deletes return `204`.
- **Frontend:** UI only; TanStack Query against `/api`; no state/finding/number logic, maps `state`/`playback_state` straight to copy. Library and rail share one query key for `GET /api/clips`; on delete success invalidate `/api/clips`, `/api/analyses`, `/api/me` as relevant. Polling ~2 s while any row is `analysing`/`pending`; clip detail polls ~1 s while `pending`.
- **Concurrency:** account delete during a running analysis relies on the worker's conditional terminal write matching 0 rows (it then deletes what it imported) and the transcode hook finding no clip. Race tests use `pytest -m pg`.
- **Verification:** pytest (httpx AsyncClient), Vitest for UI states; user-visible stories also need a playwright-cli browser check in mock mode with screenshots under `implementation-artifacts/screenshots/<story-key>/`. Person-only checks (real phone playback, 200% text) go to `manual-checks.md` and do not block.

## UX & Interaction Patterns

- **Library list (`/library`):** each row is one list-row target with chevron: 46px thumbnail, local date ("11 Nov 2026"), finding meta with the shared confidence band ("confidence: high"). State copy: rejection → dashed "no thumbnail" tile + "Cannot analyse"; analysing → "Analysing…"; failed → "Not analysed"; analysis_deleted → "Analysis deleted"; clip_deleted → dashed thumbnail, "date · main finding", meta "clip deleted", no play control, opens `/swing/{analysis_id}`; pending playback → dashed "Preparing playback…" poster tile. Clip rows open `/library/{clip_id}`. Empty: "No swings yet. Every clip you send lands here." + "New swing".
- **Rail:** "Swings" heading + latest 5 threads (38px thumb, "today"/"11 Nov", meta "Early extension · high"); rejection tile dashed 3 3 with ×; `analysis_deleted` rows omitted; active thread on card with hairline border and `aria-current="page"`; phone menu sheet closes on navigate; empty → no heading, only "New swing". Wordmark opens newest thread or `/swing/new`.
- **Clip detail:** header date + finding meta; `{rounded.md}` video frame on keyframe ground, `<video controls playsInline preload="metadata">`, thumbnail poster, no autoplay; primary "Open analysis" (hidden when analysis deleted); secondary "Delete clip". Failed → "This clip can't be played back."; video `error` → "This clip can't play in this browser."; unknown/other → "This analysis doesn't exist or isn't yours." (Epic 1 not-found pattern).
- **Account:** "Your analyses" under the email: rows "date · main finding" + meta "clip in swing library"/"clip deleted" + ink-2 trash icon; rows are not links; "See all n analyses" hidden; empty "No analyses yet."; sign out and "Delete account" remain.
- **Bottom sheets (one level, never stacked):** focus moves in and returns on close; Esc, swipe down or scrim tap close — except while a delete runs. Delete clip: "Delete this clip?" with full-width stacked dark "Delete clip, keep analysis" / "Delete clip and analysis" (single "Delete clip" when no analysis). Delete analysis: "Delete this analysis? Its result and key frames are removed. The swing clip stays in your swing library." Delete account: "Delete your account? This removes {n} analyses with their results and key frames, and {m} swing clips. It cannot be undone, and you will not be able to sign in again." with dark "Delete everything" and "Keep my account" (singular "1 analysis"/"1 swing clip"); on success sign out to landing.
- **Failure/disabled:** any delete failure keeps the sheet open with "Couldn't delete. Nothing was removed. Try again."; while analysing, trash/"Delete clip" disabled with meta "You can delete this once the analysis has finished." via `aria-describedby`. "Delete account" is never disabled.
- **Loading:** dashed placeholders in final layout, never spinners; load failure "Couldn't load this. Try again." inline. All copy above is approved as written.

## Cross-Story Dependencies

- Builds on Epic 1 (shell with rail/menu recent-swings slot, account page, delete-account sheet, not-found pattern, auth/CSRF, `identity.delete_account` → `purge_user_files`), Epic 3 (`clips.playback_state`, upload + 50-clip check, worker terminal write and after-terminal hook registration, orphan sweep, retry) and Epic 4 (result header "In your swing library ›" link to `/library/{clipId}`, key-frame endpoint, confidence band component).
- 5.1 → 5.2 (thumbnail URLs, playback state) → 5.3 and 5.4 (reuse `LibraryRow` and the query key). 5.5 and 5.6 add delete endpoints and sheets used on library rows and clip detail; 5.6's shared sheet is also used on `clip_deleted` library rows. 5.7 replaces any placeholder counts in `GET /api/me` and depends on 5.1's transcode handling a missing clip. 5.8 tests every endpoint from 5.1–5.7 and may only add production code to close gaps.
- Hand-offs: Epic 6 chat rows cascade via the FK its own migration declares; Epic 7 history reuses `LibraryRow`/`GET /api/analyses` behind `FEATURE_HISTORY`.
