# Epic 3 Context: Film, send, and watch the coach analyse the swing

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Connect the Epic 2 engine to the web app so a player can read the filming guide, send one swing clip from phone or desktop, and watch the analysis live in one thread at `/swing/{analysisId}`. The thread ends in one of three outcomes: a rejection whose reasons link to guide steps, a system failure with "Try again", or a plain verdict summary (main finding and confidence band). Every accepted clip is stored in the player's swing library, and the 50-clip limit is enforced. This is the first slice that writes player files and runs background jobs. Epic 4 later replaces the summary with the full result view.

## Stories

- Story 3.1: Read the filming guide on a phone before filming
- Story 3.2: Store an uploaded clip in the swing library and queue its analysis
- Story 3.3: Run the analysis in the background worker and report progress
- Story 3.4: Recover from stuck or crashed analyses and retry a failed one
- Story 3.5: Watch the coach analyse my swing in its thread
- Story 3.6: Send a swing clip from the New swing page, on desktop or phone
- Story 3.7: See the Evidence panel, drawer and tray fill in while the swing is analysed
- Story 3.8: See the outcome in the thread — rejection with guide links or a plain verdict summary
- Story 3.9: Try again after an analysis fails on our side

## Requirements & Constraints

**Build-run decisions (these win over every other source):**
- Accept every `[ASSUMPTION]` as written, including invented error codes and copy. Desktop sends a clip as soon as it is dropped, with no ready-to-send step. Only the phone has the ready-to-send preview. UI is English only and light mode only. The mock-mode label is visible.
- Manual checks (phone on Wi-Fi, 360px width with text at 200 %, visual sign-off) never block a story. Implement as much as code allows, then record each check under "Manual checks pending" in the spec and in `implementation-artifacts/manual-checks.md`.
- Every user-facing story in this epic needs a `playwright-cli` browser check against the running app with `LLM_MODE=mock`, at 1344×900 and, where phone rules apply, 390×844. Save 1–3 screenshots to `implementation-artifacts/screenshots/<story-key>/`. Upload clips come from the tuning set in `EVAL_DATA_DIR`, which is read-only. Afterwards stop everything the check started with `docker compose stop`. Never use `down -v` and never delete volumes or images. Backend-only stories (3.2–3.4) state in the spec why they skip the browser check.
- Branch `epic-3`, stacked on `epic-1`. Never push to `main`, force-push or merge. Never print or commit `.env`; only append new variables to it. Never edit the PRD, UX docs, brief or research. A blocked story is resolved through `implementation-artifacts/blocked-issues.md` (at most two attempts). Never weaken a test just to make it pass.

**Functional:**
- **Filming guide:** six steps covering:
  - down-the-line (DTL) view only
  - camera at hand height, level, on or parallel to the hands line
  - 2.4–3.7 m (8–12 ft) away, on a tripod or stable surface
  - 120 fps or higher recommended
  - whole body and club in frame
  - one swing per clip, in good light

  The guide is public, readable on a phone with no horizontal scroll, and states "AIcoach reads right-handed swings for now."
- **Upload:** mp4 or mov, at most 15 s, at most 300 MB (decimal), one clip at a time, at most 50 clips per player. A refused upload creates no database row and leaves no file. An unusable clip is not refused at upload; it becomes a stored `rejection`.
- **Rejection:** shows "Cannot analyse" with one row per reason. Each row links to `/guide/{guide_step}`. A rejection keeps its clip in the library. A 30–119 fps clip is analysed with a warning. Under 30 fps it is a rejection.
- **Failure:** a system failure ("Something went wrong on my side…") must never look like a rejection or a verdict. Retry re-runs the stored clip without a new upload.
- **Privacy:** a player sees only their own data. Another player's ID returns `404 not_found`. Clips never leave the laptop and no outbound call is made. Logs carry `analysis_id`/`clip_id` only, never the file name, email or file contents.

**Non-functional:**
- **Speed:** a 10 s clip finishes in under 2 min and a 15 s clip in under 3 min, measured as `finished_at − started_at` (upload, queue and transcode excluded).
- **Phone:** upload works from a phone on the same Wi-Fi via `http://<laptop-ip>:8080`.
- **Accessibility:** WCAG 2.2 AA, 44px touch targets, teal focus ring, polite live regions.

## Technical Decisions

**Slices:**
- `swings` owns `clips` and `analyses`. It has sub-slices `swings/upload/` and `swings/analysis/` that share its models and `repo.py`/`repo_system.py`.
- Every `repo.py` function takes a required `user_id`.
- The cross-user functions `claim_next_queued`, `fail_running_on_startup`, `finish_job` and `list_ids_for_sweep` live only in `repo_system.py`. Only `worker.py` and the startup hook may import that file (a test asserts this).
- `swings` imports nothing from `coach`.
- The engine imports nothing from `app`.

**Files:**
- All files go through FileStore under `DATA_DIR`, with paths built from IDs only:
  - clip: `users/{user_id}/clips/{clip_id}/original.{mp4|mov}` (lowercase extension)
  - key frames: `users/{user_id}/analyses/{analysis_id}/keyframes/{event}.jpg`
  - engine scratch: `tmp/{analysis_id}/`
- `original_filename` is used for display only.
- Startup orphan sweep: walks only `users/` and `tmp/`, never `system/`.
- Account deletion: the existing account delete commits first, then calls the new `swings.service.purge_user_files(user_id)`. A failed folder delete is logged and swept on the next start.

**Database:**
- One Alembic migration for the epic, created in 3.2: `clips` and `analyses`.
- `analyses.clip_id` is nullable and unique, with `ON DELETE SET NULL`. Every user FK cascades on delete.
- `progress`/`result` columns use `JSON().with_variant(JSONB, "postgresql")`.
- Index on (`status`, `created_at`).
- Locks, claims and cascades are tested with `pytest -m pg`. SQLite tests set `PRAGMA foreign_keys=ON`.

**Upload contract:**
- `POST /api/clips` is multipart with field `file` and header `X-Requested-With: aicoach`. It is the only XHR call in the app (so it can show progress).
- Checks run in strict order and stop at the first failure:
  1. library count, as a fast pre-check before streaming (`409 library_full`)
  2. extension (`415 unsupported_format`)
  3. ffprobe finds a video stream (`422 no_video_stream`)
  4. duration ≤ 15.0 s (`422 clip_too_long`)

  The backend also stops reading at 300 MB (`413 upload_too_large`). Caddy can also answer with a bare `413`, which the client maps to `upload_too_large`.
- The file is streamed to a temp file outside the transaction. Then one short transaction takes `identity.service.lock_user`, re-checks the count, inserts the clip row (`playback_state=pending`) and a `queued` analysis, and moves the file.
- Returns `201 {analysis_id, clip_id}`.
- The route never checks fps, view or framing; the engine does.

**Job:**
- The `analyses` row is the job. Statuses: `queued → running → result | rejection | failed`, and `failed → queued` on retry.
- One in-process worker in a single Uvicorn process. It polls about every 1 s and claims with `FOR UPDATE SKIP LOCKED`. The engine runs in a one-process pool, never on the event loop.
- `on_step(step_id, state, detail, partial_evidence)` reaches the parent through a multiprocessing queue and is written to `progress {steps, partial_evidence}`.
  - `steps` always lists all five, in order: `pose, events, measurements, rules, explanation`.
  - States: `pending|running|done|skipped|stopped`.
  - When `pose` is done, its detail carries the engine-read `fps` and whether the fps warning applies.
- Terminal write:
  - Import the key frames, delete the scratch folder, then do one conditional `UPDATE … WHERE status='running'`.
  - If that update matches 0 rows, delete everything imported for the job.
  - Then call the hooks registered through `register_after_terminal_hook`. None exist in this epic, so `playback_state` stays `pending`.
- The `explanation` step:
  - Calls the registered `ExplanationWriter.write(result) -> ExplanationOut {explanation_text, observation_text|null, source}` with a 20 s timeout.
  - Any error falls back to the template writer; the step never produces `failed`.
  - The default writer in this epic uses the `rules.yaml` templates (`source: "template"`), with no database or network access.
  - `swings.service.register_explanation_writer` is the hook Epic 4 uses.
- Rejection: the step that found the problem is `stopped`, later steps are `skipped`, and the writer is not called.
- Engine exception: `failed` with an `error` code. The running step is `stopped` and the clip is kept.
- Timeout (`ANALYSIS_TIMEOUT_SECONDS`=600):
  1. kill the pool and recreate it
  2. only then write `failed`/`timeout`
- Startup order: orphan sweep → set `running` rows to `failed`/`restart` → start the worker.
- Retry: `POST /api/analyses/{id}/retry` resets the job atomically. It is allowed only for a `failed` analysis that still has its clip; otherwise it returns `409 retry_not_allowed`.

**Read model:**
- `GET /api/analyses/{id}` returns `id`, `status`, timestamps, `clip {clip_id, original_filename, duration_ms}|null`, `progress`, `fps|null`, `fps_warning`, `slow` (server clock, ≥180 s) and `result` (the typed engine `AnalysisResult`, or null while not terminal).
- A stale `schema_version` returns `409 result_outdated`.
- `step_timings` includes the explanation step. One log line per analysis records the total time.

**API contract and config:**
- Errors always use `{"error": {"code", "message"}}`, with codes defined only in `app/core/errors.py`.
- After API changes, regenerate `frontend/openapi.json` and `schema.d.ts`. Hand-written domain types fail lint.
- `/api/config` gains `guide_steps`: `view`, `position`, `distance`, `frame-rate`, `framing`, `one-swing-light`.
- The frontend reads limits from `/api/config`, never hard-coded.
- `GET /api/me` counts come from swings service functions.

**Frontend:**
- UI only. All data comes through TanStack Query from `/api`.
- Coaching copy (reason `label`/`detail`, templates) comes from `AnalysisResult` or `/api/config`, never from components. Guide copy lives in the guide module, keyed by slug.
- The frontend never maps reason codes itself. The step number is the slug's position in `guide_steps`.
- The frontend never computes or shows fps before the server reports it.
- New shared folders: `shared/conversation/` (coach message, player message, typing indicator, disabled composer, collapsed system line) and `shared/evidence/` (panel, drawer, tray, chip, pin, placeholder, confidence band). Shared folders import no slice (ESLint boundaries).
- The placement diagram moves from `modules/guide/` to `shared/ui/` in 3.7.
- Element IDs on guide pages equal the slugs. A Vitest test checks the slug list against `openapi.json`.

## UX & Interaction Patterns

- **One thread per swing.** `/swing/new` changes to `/swing/{analysisId}` after `201`. The player can leave and reopen the URL; the page rebuilds from the server. Polling stops at a terminal status. A finished thread renders without polling. After the outcome, the upload exchange folds into a 40px paper-2 pill: "Clip received · file · 3.8 s · analysed in n s", with Show/Hide.
- **Coach message:** coach mark + italic "Coach" + time, Newsreader body, no bubble. It arrives whole and is announced politely. Never show a number without a pin.
- **Player message:** right-aligned ink bubble with the upload echo: thumbnail, file name and length in mono (never fps), and a 4px clay progress bar.
- **Step log:** five rows: Pose · Swing events · Measurements · Rule table · Explanation.
  - Status circles: done = green check, running = clay partial ring, pending = hairline ring, stopped = ink-2 ×, skipped = shown as pending.
  - A clay progress bar with "n of 5".
  - Each change is announced once in a live region.
  - The fps coach line appears once, after Pose reports fps.
  - After 180 s, the line "This is taking longer than it should. I'm still watching." appears, with no action offered.
- **Drop zone:** 640px card with a dashed border (7 6) and the library note as information only (no save toggle).
  - Client pre-checks are advisory. If the browser cannot read the length, the check passes and the server decides.
  - Refusals appear as inline coach-voice messages.
  - At the limit the drop zone is disabled and links to `/library`.
  - Phone flow: native picker → ready-to-send preview → "Send to the coach" (56px primary button).
- **Evidence area by viewport:**
  - ≥1344px: sticky 408px panel beside the 640px thread.
  - 768–1343px: right drawer opened from the Evidence chip. It traps focus and closes with Esc.
  - <768px: bottom-sheet tray with a grab handle that peeks during analysis.
  - Chip: "Evidence · n", idle paper-2 at 0.
  - Before upload: the placement diagram plus dashed placeholders and "0 pins · Nothing measured yet."
  - During analysis: teal `E<n>` pins (never renumbered) replace placeholders in place, with "drawing lines…" / "measuring…" in the boxes still waiting. No spinners anywhere.
  - In this epic a pin shows only its label, not the image.
- **Confidence band:** three 4×11px bars plus "confidence: high|medium|low". Screen readers read the word. There is no "no band" variant and no percentage.
- **Inline messages:** one line under the related control, never a modal or banner. Fixed copy:
  - network: "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop." + "Try again"
  - load failure: "Couldn't load this. Try again."
  - not found / not yours: "This analysis doesn't exist or isn't yours." + a link to your swings
  - fps warning: "Filmed at {fps} fps — nothing can be rated 'high'." with a medium-coloured `!`
- **Outcomes:**
  - Rejection: rows + "Film again" + library footer; no verdict and no composer.
  - Result: the fault label with its band, or "No verified fault found".
  - Failed: "Try again" (only while the clip exists) and "New swing".
- **Composer:** shown only as the disabled line "You can ask the coach once the result is ready."
- **Layout:** phone is one column with a 20px gutter and actions in the bottom third. Signed-out guide pages use the landing header; signed-in pages use the app shell.

## Cross-Story Dependencies

- **From earlier epics:**
  - Epic 2: `analyse()`, `load_rules()`, `AnalysisResult` (with `reasons.detail`), `STEP_IDS`/`on_step`, key frames in `out_dir/keyframes/`, `rules.yaml` `guide_steps`/`reasons`/templates.
  - Epic 1: auth/CSRF, `lock_user`, account delete, `/api/config`, app shell, not-found page, tokens.
- **Within the epic:**
  - 3.2 must come before 3.3 and 3.6.
  - 3.3 must come before 3.4, 3.5 and 3.8; 3.5 adds `slow` to the read model.
  - 3.5 creates `shared/conversation/`, which 3.6, 3.8 and 3.9 extend.
  - 3.7 builds on the 3.5/3.6 routes and moves the 3.1 diagram.
  - 3.9 needs 3.4's retry endpoint.
- **Later epics:**
  - Epic 4 registers the LLM `ExplanationWriter` and replaces the verdict summary.
  - Epic 5 adds the playback transcode via the after-terminal hook, `GET /api/clips`, the library list and the rail's recent swings. Links to `/library` may exist now.
  - Epic 6 enables the composer.
