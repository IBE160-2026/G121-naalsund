## Epic 3: Film, send, and watch the coach analyse the swing

A player reads the filming guide, sends a clip from phone or desktop, and watches the step log in one thread at one URL. The thread ends in a rejection (reasons linked to guide steps), a failure with "Try again", or a plain verdict summary. Every clip lands in the swing library, and the 50-clip limit is enforced.

### Story 3.1: Read the filming guide on a phone before filming

As a player at the range,
I want a six-step filming guide I can read on my phone, signed in or not,
So that I film a clip AIcoach can analyse the first time.

**Slice:** backend `app/modules/system/` (extends `/api/config`); frontend `src/modules/guide/`, routes `src/app/guide/` and `src/app/guide/[slug]/`
**Requirements:** FR-4, NFR-5, NFR-6, AR-7, AR-24, AR-28, UX-DR37, UX-DR49

**Acceptance Criteria:**

**Given** the app has started with `config/rules.yaml` loaded by `load_rules()` (Epic 2)
**When** anyone, signed in or not, calls `GET /api/config`
**Then** the response also contains `guide_steps`: the ordered list of the six slugs from `rules.yaml` `guide_steps`, typed in OpenAPI and regenerated into `frontend/openapi.json` and `src/shared/api/schema.d.ts` (AR-24, AR-23)
**And** a pytest asserts the `guide_steps` value equals `load_rules().guide_steps` and that every `reasons` entry in `rules.yaml` maps to a slug in that list (AR-7)

**Given** a visitor who is signed out
**When** they open `/guide`
**Then** the page renders with the landing header, and a signed-in player sees the same page inside the app shell with the rail or menu (UX-DR5, UX-DR37)
**And** the overview shows six numbered rows (paper-2 number circle, the rule in one line, a chevron), each row a single link target to its step page `/guide/{slug}` (UX-DR37)
**And** under the rows one mono meta line reads exactly "AIcoach reads right-handed swings for now." (FR-4)
**And** a primary "I'm ready to film" button links to `/swing/new`; a signed-out visitor goes through sign-in and back there (Epic 1 protected-route behaviour)

**Given** the six steps
**When** their text is checked against FR-4
**Then** together they state: down the line (DTL) view only; camera at hand height at address, level, on or parallel to the hands line; about 2.4–3.7 m (8–12 ft) away; on a tripod or stable surface; 120 fps or higher recommended; whole body and club in frame for the full swing; one swing per clip; good light (FR-4)
**And** `[ASSUMPTION]` the steps are, in order: 1 view (down the line only), 2 position (hand height, level, on the hands line), 3 distance (2.4–3.7 m, tripod or stable surface), 4 frame rate (120 fps or higher), 5 framing (whole body and club in frame), 6 one swing and good light — matching EXPERIENCE Flow 2 (face-on → step 1, fps → step 4, feet out of frame → step 5); the slugs themselves are whatever `rules.yaml` `guide_steps` defines
**And** `[ASSUMPTION]` the step headline and reason lines live in the guide module keyed by slug (guide copy is UI copy, not rule-table coaching copy)

**Given** a step page `/guide/{slug}` for a slug in `guide_steps`
**When** it renders
**Then** it shows "Step n of 6" in clay, the rule as the headline, a card with the top-down placement diagram (dashed target line with arrow, phone block, ghost-body player ellipse, teal mono "2.4–3.7 m · 8–12 ft"), two to four lines of reason in ink-2, six 8px step dots with the current one clay, and Back (secondary) / Next step (primary) side by side (UX-DR37, UX-DR43)
**And** the step's root element has `id="{slug}"`, and each overview row has the same slug as its `id` (AR-28)
**And** Back on step 1 returns to `/guide`; `[ASSUMPTION]` on step 6 the primary reads "I'm ready to film" and links to `/swing/new`

**Given** a URL `/guide/{slug}` whose slug is not in `guide_steps`
**When** it is opened
**Then** the Epic 1 not-found page is shown, never an empty step

**Given** the guide module's ordered slug list
**When** the Vitest suite runs
**Then** a test asserts the list equals the guide-step slugs exposed in the committed `frontend/openapi.json` (same values, same order), so a renamed slug in `rules.yaml` fails the build (AR-28, AR-32)

**Given** a phone viewport of 360px width and text zoomed to 200 %
**When** the overview and every step page are viewed
**Then** nothing scrolls horizontally (the diagram is an SVG with a `viewBox` that scales to the column), all text remains readable, Back / Next sit in the bottom third, and every control has a 44×44px hit area and the teal focus ring (FR-4, NFR-5, UX-DR49) — checked manually and recorded in the story notes

### Story 3.2: Store an uploaded clip in the swing library and queue its analysis

As a player,
I want the clip I send to be checked, stored in my swing library and queued for analysis,
So that every clip I send is kept and nothing unusable or oversized slips in.

**Slice:** backend `app/modules/swings/` (models, `repo.py`, `repo_system.py`, `service.py`), `app/modules/swings/upload/`, `app/core/` (FileStore paths, error codes), `app/modules/identity/service.py` (wiring only), one Alembic migration
**Requirements:** FR-2, FR-5, FR-18, NFR-2, NFR-8, AR-14, AR-15, AR-18, AR-19, AR-20, AR-21, AR-29, AR-30

**Acceptance Criteria:**

**Given** the migration of this story (the only one in it)
**When** `alembic upgrade head` runs
**Then** it creates `clips` (`id` UUID, `user_id` → `users` `ON DELETE CASCADE`, `original_filename`, `ext` mp4|mov, `size_bytes`, `duration_ms`, `playback_state` pending|ready|failed default `pending`, `created_at`) and `analyses` (`id` UUID, `user_id` → `users` `ON DELETE CASCADE`, `clip_id` → `clips` nullable, unique, `ON DELETE SET NULL`, `status` enum queued|running|result|rejection|failed, `progress` and `result` as `JSON().with_variant(JSONB, "postgresql")`, `error` nullable, `created_at`, `started_at`, `finished_at`), with an index on (`status`, `created_at`) (AR-30, AR-14, AR-29)
**And** the existing upgrade → downgrade → upgrade test passes on Postgres and the single-head test still passes (AR-30)

**Given** a signed-in player with fewer than 50 clips
**When** they `POST /api/clips` (multipart, field `file` `[ASSUMPTION]`, header `X-Requested-With: aicoach`) with a 4 s `.mp4` or `.MOV` clip
**Then** the file is streamed to a temp file outside any DB transaction, checked, and then in one short transaction `identity.service.lock_user` is taken, the clip count is re-checked, a `clips` row (`playback_state=pending`) and a `queued` `analyses` row are inserted together, and the file is moved to `users/{user_id}/clips/{clip_id}/original.{mp4|mov}` through FileStore (AR-19, AR-21, AR-15)
**And** the response is `201 {analysis_id, clip_id}`; the extension is stored lowercase, and the path is built from IDs only (AR-15)
**And** the new analysis has `progress = {steps: [pose, events, measurements, rules, explanation] all "pending", partial_evidence: []}` (AR-16)

**Given** an upload request
**When** the route checks it
**Then** the checks run in exactly this order and stop at the first failure: library count (fast pre-check before streaming) → extension mp4/mov (case-insensitive) → `ffprobe` finds a video stream → container duration ≤ 15.0 s (`MAX_CLIP_SECONDS`) (AR-20)
**And** the refusals return the error envelope with codes from `app/core/errors.py`: `409 library_full`, `415 unsupported_format`, `422 no_video_stream`, `422 clip_too_long` `[ASSUMPTION: code names and statuses; none are named in the sources]` (AR-21, AR-23)
**And** each refusal deletes the temp file and creates no `clips` or `analyses` row — a pytest per refusal asserts zero rows and an empty temp folder (AR-21)
**And** the route never checks fps, view or framing; those belong to the engine (AR-20)

**Given** a request body larger than `MAX_UPLOAD_MB` (300 decimal MB, 300,000,000 bytes)
**When** it reaches the backend directly (bypassing Caddy)
**Then** the backend stops reading, deletes the temp file and returns `413 upload_too_large` with no row created (AR-21)

**Given** a player who already has 50 `clips` rows
**When** they upload
**Then** the fast pre-check returns `409 library_full` before the body is streamed to disk (FR-5, AR-19)
**And** a `pytest -m pg` test with 49 clips and two concurrent uploads asserts exactly one is accepted and the other gets `409 library_full`, so the count never exceeds 50 (AR-19, AR-30)

**Given** player A's upload and the endpoint without a session
**When** an unauthenticated request posts to `/api/clips`, or a request omits `X-Requested-With`
**Then** it is refused by the Epic 1 auth dependency (`401`) or CSRF middleware respectively, and no file is written (AR-18, AR-22)
**And** every new `repo.py` function takes `user_id` as a required argument; `list_ids_for_sweep` lives only in `swings/repo_system.py` (AR-18)

**Given** a signed-in player
**When** they call `GET /api/me`
**Then** `clips_count` and `analyses_count` come from `swings.service` count functions (identity calls the swings public interface only) (AR-14, AR-25)

**Given** a player with stored clip files
**When** they delete their account through the Epic 1 `DELETE /api/me`
**Then** `identity.delete_account` commits the `users` row delete (clips and analyses cascade), then calls the new `swings.service.purge_user_files(user_id)`, which removes `DATA_DIR/users/{user_id}/` through FileStore (AR-14, AR-19)
**And** if the folder delete fails (e.g. a Windows file lock, simulated in the test), the failure is logged with the user ID only, the account delete still succeeds, and the startup orphan sweep added in this story removes the folder on the next start (AR-15)
**And** a `pytest -m pg` test asserts the cascade removes `clips` and `analyses` rows; SQLite tests run with `PRAGMA foreign_keys=ON` (AR-30)

**Given** the app starts
**When** the startup hook runs
**Then** an orphan sweep walks only `DATA_DIR/users/` and `DATA_DIR/tmp/`, removes folders with no matching `users` / `clips` / `analyses` row and all leftover temp uploads, and never touches `DATA_DIR/system/` (AR-15)

**Given** any accepted or refused upload
**When** it is logged
**Then** the log line carries `analysis_id`/`clip_id` and size, never `original_filename`, the email or file contents; the clip never leaves the laptop and no outbound network call is made (AR-15, AR-31, NFR-2)
**And** every stored clip belongs to an account that has a stored consent version (Epic 1 creates no account without it), asserted in the upload test via the signup fixture (FR-18)

### Story 3.3: Run the analysis in the background worker and report progress

As a player,
I want my queued clip analysed in the background with live step progress,
So that the app stays responsive and I end up with a stored result or rejection.

**Slice:** backend `app/modules/swings/analysis/` (`worker.py`, `routes.py`, `service.py`, `schemas.py`), `app/modules/swings/repo.py` / `repo_system.py`, app startup hook
**Requirements:** FR-2, FR-5, FR-8, FR-18, NFR-1, NFR-2, AR-14, AR-15, AR-16, AR-17, AR-18, AR-23, AR-31

**Acceptance Criteria:**

**Given** the backend starts as one Uvicorn process
**When** startup completes
**Then** the orphan sweep (Story 3.2) runs first and the in-process worker starts after it, with a one-process engine pool (AR-16)
**And** the worker claims jobs only with `UPDATE … SET status='running', started_at=now() WHERE id=(SELECT id … WHERE status='queued' ORDER BY created_at LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING id` in `repo_system.claim_next_queued`, checking for work about once a second `[ASSUMPTION: poll interval]` (AR-16)
**And** a `pytest -m pg` test with two concurrent claimers and two queued rows asserts each row is claimed exactly once (AR-30)

**Given** a claimed analysis
**When** the worker starts the run
**Then** it first deletes the analysis's key-frame folder, then calls `aicoach_engine.analyse(original_path, rules, DATA_DIR/tmp/{analysis_id}/, on_step)` in the pool process, never on the event loop (AR-16, AR-17)
**And** every `on_step(step_id, state, detail, partial_evidence)` reaches the parent through a `multiprocessing` queue and is written to `analyses.progress = {steps, partial_evidence}`, with `steps` always listing all five IDs in the fixed order `pose → events → measurements → rules → explanation` and states `pending | running | done | skipped | stopped` (AR-16, AR-17)
**And** `[ASSUMPTION]` when the `pose` step reports `done` its detail carries the engine-read `fps` and whether the 30–119 fps warning applies; the worker stores both in `progress` so the browser never computes or shows fps before the server has read it (AR-20)

**Given** the engine returns an `AnalysisResult` with `main_finding` = a fault key or `no_fault`
**When** the `explanation` step runs
**Then** the worker marks `explanation` running, calls the registered `ExplanationWriter.write(result) -> ExplanationOut {explanation_text, observation_text|null, source}` with its own `LLM_TIMEOUT_SECONDS` (20 s) limit, and on **any** exception or timeout uses the template writer instead; the step never produces `failed` (AR-17)
**And** the default writer in this story is template-only: it takes the template explanation (and the observation's `template_text`, if any) snapshotted from `rules.yaml`, sets `source: "template"`, touches no database and makes no network call (AR-17, NFR-2)
**And** `swings.service.register_explanation_writer(writer)` is the public hook a later slice uses to replace it; `swings` imports nothing from `coach` (AR-14)

**Given** the run has finished
**When** the worker writes the outcome
**Then** it imports the key frames from the scratch folder to `users/{user_id}/analyses/{analysis_id}/keyframes/{event}.jpg` through FileStore, deletes the scratch folder, and does one terminal `UPDATE … SET status, result (ExplanationOut merged in), progress (final steps), finished_at WHERE id=:id AND status='running'` in `repo_system.finish_job` (AR-15, AR-17)
**And** if that update matches 0 rows (the row was deleted, e.g. account deleted mid-run), the worker deletes everything it imported for the job — a test deletes the row mid-run and asserts no key-frame files remain (AR-17, AR-19)
**And** `[ASSUMPTION]` after the terminal write the worker calls any hooks registered through `swings.service.register_after_terminal_hook` in the same slot; none are registered in this epic, so `clips.playback_state` stays `pending` (the transcode belongs to Epic 5)

**Given** the engine result is a rejection (`main_finding = cannot_analyse`)
**When** the worker finishes it
**Then** the status is `rejection`, the step that found the reason is `stopped` and later steps `skipped`, the writer is not called, the result carries `reasons [{code, guide_step, label}]` and no fault outcomes, and the clip row and file stay linked to the analysis (FR-8, FR-18, AR-17)

**Given** the engine raises an exception
**When** the worker catches it
**Then** the terminal write sets `failed` with an `error` code, marks the step that was running `stopped`, keeps the clip, and never writes `rejection` or a result (AR-17)

**Given** a finished `result`
**When** its timings are read
**Then** `result.step_timings` holds the engine steps plus the `explanation` step `[ASSUMPTION: the worker adds the explanation timing]`, and `started_at` / `finished_at` are stored so `finished_at − started_at` measures NFR-1 (upload, queue and transcode excluded); a log line per analysis records the total with `analysis_id` (NFR-1, AR-31)
**And** a pytest runs one bundled sample clip through the worker in mock mode and asserts it ends in `result` or `rejection`, never `failed`; the formal NFR-1 bench stays with `aicoach-engine bench` (Epic 2 / Epic 8)

**Given** a signed-in player and their analysis in any status
**When** they call `GET /api/analyses/{id}`
**Then** it returns the analysis view: `id`, `status`, `created_at`, `started_at`, `finished_at`, `clip {clip_id, original_filename, duration_ms} | null`, `progress`, `fps | null`, `fps_warning`, and `result` (the engine's `AnalysisResult` model, typed in OpenAPI, no `dict`/`Any`) or null while not terminal (AR-16, AR-23)
**And** another player's ID returns `404 not_found`, never the data (FR-2, AR-18)
**And** a stored result whose `schema_version` differs from the engine's returns `409 result_outdated` (AR-11)

**Given** the import-linter and boundary tests
**When** pytest runs
**Then** a test asserts `swings/repo_system.py` is imported only by `worker.py` and the startup hook, and the engine still imports nothing from `app` (AR-18, AR-6)

### Story 3.4: Recover from stuck or crashed analyses and retry a failed one

As a player,
I want an analysis that hangs or dies to end as "failed" and be re-runnable on the same clip,
So that a system problem never leaves me waiting forever or looks like a verdict.

**Slice:** backend `app/modules/swings/analysis/` (`worker.py`, `routes.py`, `service.py`), `app/modules/swings/repo.py` / `repo_system.py`, app startup hook
**Requirements:** FR-2, FR-5, AR-16, AR-17, AR-18, AR-31

**Acceptance Criteria:**

**Given** a running analysis whose engine call has not returned
**When** `ANALYSIS_TIMEOUT_SECONDS` (600) has passed since `started_at`
**Then** the worker kills the pool process, creates a new one-process pool, and only then writes `failed` with error code `timeout` through the conditional terminal write, deleting the scratch folder (AR-16)
**And** the next queued analysis is claimed and runs normally on the new pool — a pytest with a stub engine that sleeps and a timeout of 1 s proves both (AR-16)

**Given** the backend restarts while an analysis is `running`
**When** startup runs
**Then** the order is exactly: orphan sweep → `repo_system.fail_running_on_startup` sets every `running` row to `failed` (error `restart`, running step `stopped`) → the worker starts (AR-16)
**And** `queued` rows are left queued and are picked up by the worker

**Given** a `failed` analysis whose `clip_id` is not null
**When** its owner calls `POST /api/analyses/{id}/retry` (with `X-Requested-With: aicoach`)
**Then** in one statement the status goes back to `queued` and `progress` (all five steps `pending`, no partial evidence), `result`, `error`, `started_at` and `finished_at` are reset; the response returns the analysis view (AR-17)
**And** the worker re-runs it on the stored clip, deleting the old key-frame folder first (AR-17)

**Given** an analysis that is `queued`, `running`, `result` or `rejection`, or a `failed` one whose clip was deleted (`clip_id` null)
**When** retry is called
**Then** it returns `409 retry_not_allowed` and nothing changes (AR-17)
**And** another player's analysis ID returns `404 not_found` (FR-2, AR-18)

**Given** any failure path (exception, timeout, restart)
**When** it is logged
**Then** one line records `analysis_id`, the error code and the step that was running, without the file name or email (AR-31)

### Story 3.5: Watch the coach analyse my swing in its thread

As a player,
I want one thread per swing that shows my clip, the coach's frame-rate line and the step log filling in live,
So that I can see the analysis is progressing and can leave and come back to the same URL.

**Slice:** frontend `src/modules/upload/` (thread view, step log), `src/shared/conversation/` (created: coach message, player message, typing indicator), route `src/app/swing/[analysisId]/`; backend `app/modules/swings/analysis/` (adds `slow` to the analysis view)
**Requirements:** FR-5, AR-20, AR-28, UX-DR7, UX-DR8, UX-DR9, UX-DR32, UX-DR33, UX-DR45, UX-DR49

**Acceptance Criteria:**

**Given** the shared conversation folder
**When** this story creates it
**Then** `shared/conversation/` holds the coach message (coach mark + italic "Coach" + local time, Newsreader body, no bubble, arrives whole, announced politely), the player message (right-aligned ink bubble max 384px, meta "You · time" `[ASSUMPTION: the account has no display name]`, upload-echo variant with file name and length in mono, never fps) and the typing indicator (mark + three dots + "Coach is watching your swing…", not re-announced) (UX-DR8, UX-DR9)
**And** `shared/conversation/` imports no slice; ESLint boundary rules pass (AR-28)

**Given** a signed-in player opens `/swing/{analysisId}` for their `queued` or `running` analysis
**When** the page loads
**Then** the thread shows the coach's request for one down-the-line swing, the player's clip echo (file name and length "3.8 s" from `clip.original_filename` and `clip.duration_ms`), the step log card and the typing indicator (UX-DR7, UX-DR9)
**And** before the first response the layout shows dashed placeholders in the final positions, never a spinner; a load failure shows "Couldn't load this. Try again." inline (UX-DR45)
**And** the page polls `GET /api/analyses/{id}` about once a second through TanStack Query while the status is `queued` or `running`, and stops polling at a terminal status (AR-16, AR-28)

**Given** the step log
**When** progress arrives
**Then** it shows five rows Pose · Swing events · Measurements · Rule table · Explanation with 10px status circles joined by a line: done (high green + check), running (clay partial ring), pending (hairline ring), stopped (ink-2 ring + ×), skipped shown as pending; each row's mono detail right-aligned; a 4px clay progress bar with "n of 5" in mono (UX-DR32)
**And** the step states come only from `progress.steps`; the frontend never infers a step from time (AR-28)
**And** each change is announced once through a polite live region (e.g. "Pose done. 1 of 5.") without moving focus (UX-DR32, UX-DR49)

**Given** the server reports `fps` after the Pose step
**When** the next poll arrives
**Then** a coach message appears once: "Got it — a clean down-the-line clip at {fps} fps. Watching now." with the server's fps rounded to a whole number `[ASSUMPTION: rounding]`; before that no fps is shown anywhere (AR-20, UX-DR32)

**Given** an analysis still `running`
**When** the backend sees `now − started_at ≥ SLOW_ANALYSIS_SECONDS` (180)
**Then** the analysis view returns `slow: true` (server clock, so a phone's clock skew does not matter) `[ASSUMPTION: computed server-side]`
**And** the thread adds the coach line "This is taking longer than it should. I'm still watching." as an inline message, the step log keeps its place, the typing indicator stays, and no action is offered (UX-DR33, UX-DR46)

**Given** a player leaves the thread during analysis and comes back
**When** they reopen the same URL
**Then** the thread shows the current state from the server; the analysis kept running while they were away (UX-DR7)

**Given** an analysis ID that does not exist or belongs to another player
**When** the URL is opened
**Then** the page shows "This analysis doesn't exist or isn't yours." with a link to your swings, never the data (FR-2, UX-DR45)

**Given** a poll fails because the network dropped
**When** the next poll also fails
**Then** the last known state stays on screen with the inline message "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop." and "Try again"; polling resumes on success and the message clears `[ASSUMPTION: the network-lost line also covers polling, not only upload and chat]` (UX-DR45, UX-DR46)

**Given** a phone viewport (<768px)
**When** the thread renders
**Then** it is one column with a 20px gutter and no horizontal scroll, using the Epic 1 top bar (UX-DR4, NFR-5)
**And** Vitest tests cover the step-log state mapping (each of the five states, "n of 5") and the fps-line rule (shown only once fps is present)

### Story 3.6: Send a swing clip from the New swing page, on desktop or phone

As a player,
I want to drop or pick a clip and see it upload in the thread,
So that sending a swing is one action on the laptop and a deliberate send on the phone.

**Slice:** frontend `src/modules/upload/` (new-swing view, drop zone, ready-to-send preview, client pre-checks), `src/shared/api/` (upload XHR helper), `src/shared/conversation/` (adds the disabled composer line), route `src/app/swing/new/`
**Requirements:** FR-5, FR-18, NFR-2, NFR-5, AR-21, AR-24, UX-DR9, UX-DR29, UX-DR30, UX-DR31, UX-DR45, UX-DR46, UX-DR49

**Acceptance Criteria:**

**Given** a signed-in player with fewer than 50 clips opens `/swing/new`
**When** the page renders
**Then** the thread shows a coach message asking for one down-the-line swing with the filming checklist as the message (the six guide rules taken from the guide module's public `index.ts`) and a link to `/guide` (UX-DR29)
**And** below it the drop zone: 640px card, dashed ink-2 border (7 6), upload circle, "Drop your swing clip here", "or choose a file · mp4 or mov · max 15 s", a hairline, and the library note "Goes into your swing library" + "Stored on the AIcoach server until you delete it. Only you can see it." as information, not a control — no save toggle anywhere (UX-DR30, FR-18)
**And** the composer area shows only the disabled line "You can ask the coach once the result is ready." `[ASSUMPTION: a disabled-composer component in shared/conversation; the live composer is Epic 6]` (UX-DR29)
**And** the limits (15 s, mp4/mov, 300 MB, 50 clips) are read from `/api/config`, never hard-coded (AR-24)

**Given** a desktop viewport (≥768px)
**When** the player drops or chooses a valid clip
**Then** it sends at once — no ready-to-send step — and one clip at a time: the drop zone is disabled while an upload runs (UX-DR30)

**Given** a file that is not mp4/mov, or whose browser-read length is over 15 s
**When** it is dropped or chosen
**Then** nothing is uploaded and an inline coach-voice message appears under the drop zone: "I read mp4 or mov files." or "That clip is {n} s. I can read up to 15 s — trim it and send it again." (n = browser length, whole seconds); choosing another file clears it (FR-5, UX-DR30, UX-DR46)
**And** if the browser cannot read the length (e.g. an HEVC `.mov`), the client check passes and the server decides — the pre-check is advisory only (UX-DR30, AR-20)

**Given** the upload is running
**When** progress events arrive
**Then** the upload goes through the one XHR helper in `shared/api/` with `X-Requested-With: aicoach`, and the player message echo shows a first-frame thumbnail (captured in the browser), file name and length in mono, and a 4px clay progress bar along the bubble's bottom edge — never fps (AR-21, UX-DR9)
**And** on `201 {analysis_id, clip_id}` the page replaces the URL with `/swing/{analysis_id}` and the thread continues as in Story 3.5 (UX-DR7)

**Given** the server refuses the upload
**When** the response is `415 unsupported_format`, `422 clip_too_long`, `422 no_video_stream`, `409 library_full`, `413 upload_too_large` or Caddy's bare `413` (mapped to `upload_too_large` by the client)
**Then** the matching inline message appears under the drop zone and the player can choose another clip (AR-21, UX-DR30)
**And** `[ASSUMPTION: copy not in the sources]` `clip_too_long` uses the 15 s line (with the browser length if known, else "That clip is longer than 15 s…"), `no_video_stream` reads "I couldn't find a video in that file. Send an mp4 or mov clip.", and `upload_too_large` reads "That file is over 300 MB. Trim it and send it again."

**Given** the network drops during the upload
**When** the XHR errors
**Then** the inline message "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop." appears with "Try again", which re-sends the same file (UX-DR45, UX-DR46)

**Given** a player whose `GET /api/me` `clips_count` equals `max_clips_per_player` (50)
**When** `/swing/new` renders, or an upload returns `409 library_full`
**Then** the drop zone is disabled (paper-2 fill, ink-2 text) with the inline message "Your swing library is full (50 clips). Delete a clip before sending a new one." and a link to `/library` (FR-5, UX-DR30)

**Given** a phone viewport (<768px)
**When** the player taps "choose a file"
**Then** the native picker opens on Photos / Files (`accept` mp4/mov), and a valid clip goes to the ready-to-send preview: card on keyframe ground with the first frame and a play mark, file name, "{n} s of 15 s" in mono (browser length), the coach line "Looks right. Send it when you're ready.", the library note card, "Send to the coach" (primary, 56px) and "Choose a different clip" (text button, reopens the picker) (UX-DR31, UX-DR43)
**And** "Send to the coach" starts the same upload as on desktop

**Given** the app runs with `docker compose up` and a phone on the same Wi-Fi opens `http://<laptop-ip>:8080`
**When** the player sends a clip from the phone
**Then** the upload completes and the thread opens on the phone; the clip goes only to the laptop (manual check per setup-guide §6.3, recorded in the story notes) (NFR-2, NFR-5)
**And** Vitest tests cover the pre-check rules (extension case-insensitive, length over/under 15 s, unknown length passes) and the error-code → message mapping including the bare 413

### Story 3.7: See the Evidence panel, drawer and tray fill in while the swing is analysed

As a player,
I want an evidence area that shows where to put the phone before I send and pins the evidence live while the coach works,
So that I can see what is being measured without opening anything else.

**Slice:** frontend `src/shared/evidence/` (created: panel, drawer, tray shells, evidence chip, placeholder, pin, confidence band), `src/shared/ui/` (placement diagram moved from `src/modules/guide/`), `src/modules/upload/` (panel content for pre-upload and analysing), routes `src/app/swing/new/` and `src/app/swing/[analysisId]/` (fill the shell's evidence slot)
**Requirements:** UX-DR4, UX-DR19, UX-DR23, UX-DR26, UX-DR27, UX-DR28, UX-DR29, UX-DR49

**Acceptance Criteria:**

**Given** a viewport ≥1344px
**When** `/swing/new` or a thread is open
**Then** the Evidence panel is a sticky 408px card column beside the 640px thread with the title "Evidence", a teal pin icon, the pin count in mono teal and one ink-2 subtitle line (UX-DR4, UX-DR26)

**Given** a viewport of 768–1343px
**When** the page renders
**Then** the panel content lives in a right drawer (408px, over the scrim) opened from the header Evidence chip; the drawer traps focus, closes with Esc, the close button or a scrim tap, and returns focus to the chip (UX-DR4, UX-DR28, UX-DR49)

**Given** a phone viewport (<768px)
**When** the page renders
**Then** the Evidence chip sits at the top bar's right and opens a bottom-sheet tray with a 40×5 grab handle, the title "Evidence · pinned live" and a horizontal row of items; swipe down or a scrim tap closes it; during analysis the tray peeks at the bottom with the live pins (UX-DR28)

**Given** the Evidence chip
**When** there are no pins
**Then** it reads "Evidence · 0" in the idle style (paper-2); with n pins it reads "Evidence · n" teal on tint (UX-DR28)

**Given** `/swing/new` before any upload
**When** the evidence area renders
**Then** it shows the "Where to put the phone" top-down diagram (the guide's placement diagram, moved to `shared/ui/` because this is its second user), dashed placeholders labelled "Address frame", "Impact frame" and "Measurement", and "0 pins · Nothing measured yet." (UX-DR26, UX-DR27, UX-DR29)

**Given** a running analysis whose `progress.partial_evidence` grows
**When** a poll returns new items
**Then** each item appears as a pin (teal 18px square, white mono number from its `E<n>` ID, never renumbered) with its label in place of the matching placeholder; the subtitle reads "n pins so far" and the chip count updates (UX-DR23, UX-DR26, AR-12)
**And** placeholders not yet filled show a centred meta label — "drawing lines…" while Pose or Swing events run, "measuring…" while Measurements runs — and never a spinner (UX-DR26, UX-DR27)
**And** `[ASSUMPTION]` in this epic a pinned item shows its label and pin in the dashed box, not the key-frame image or the ruler; those are added by the Epic 4 key frame and measurement card
**And** each pin has an accessible name built from its ID and label (e.g. "Evidence 1, address frame"), and activating it highlights the item (tint + teal outline) and opens the drawer or tray at it (UX-DR23, UX-DR49)

**Given** the confidence band component in `shared/evidence/`
**When** it renders a band
**Then** it shows three 4×11px bars (high 3 lit, medium 2, low 1; unlit at 25 %) and the text "confidence: high|medium|low" in the same colour; screen readers read the word, never the bars; it has no "no band" variant and never shows a percentage (UX-DR19, NFR-11)
**And** Vitest tests cover the bar count per band, the text, and the chip's idle/active states

### Story 3.8: See the outcome in the thread — rejection with guide links or a plain verdict summary

As a player,
I want the thread to end with either the reasons my clip could not be analysed, each linked to the right guide step, or a short verdict with its confidence band,
So that I know what happened to my swing and what to do next.

**Slice:** frontend `src/modules/upload/` (outcome views, rejection reason row, verdict summary, fps warning), `src/shared/conversation/` (adds the collapsed system line), route `src/app/swing/[analysisId]/`
**Requirements:** FR-4, FR-5, FR-8, FR-18, UX-DR7, UX-DR8, UX-DR34, UX-DR35, UX-DR46, UX-DR49

**Acceptance Criteria:**

**Given** an analysis reaches `result` or `rejection`
**When** the poll returns the terminal status
**Then** polling stops, the typing indicator is removed, completion is announced once in the polite live region, and the coach's request and the upload echo fold into the collapsed system line: a 40px paper-2 pill "Clip received · {file name} · {3.8 s} · analysed in {n} s" (n = `finished_at − started_at`, whole seconds) with "Show" / "Hide" that expands and folds it in place (UX-DR7, UX-DR49)

**Given** a `rejection`
**When** the thread renders it
**Then** the step log stays with the stopped row (ink-2 ring + ×) and later rows pending, and a coach message says "Cannot analyse" + "I won't guess from this clip. {n} things got in the way:" `[ASSUMPTION: n written as a word, and "One thing got in the way:" for a single reason]` (FR-8, UX-DR34)
**And** one rejection reason row per `result.reasons` entry: an ink-2 × mark, the reason `label` from the result, one line of explanation, and a clay link "Filming guide · step {n} ›" to `/guide/{guide_step}`, where n is the slug's 1-based position in `/api/config` `guide_steps` — the frontend never maps reason codes itself (FR-4, FR-8, UX-DR34, AR-28)
**And** `[ASSUMPTION]` the one-line explanation comes from the reason entry snapshotted in `AnalysisResult` from `rules.yaml`; if Epic 2's reason entry carries only `label`, the row shows the label alone rather than copy written in a component
**And** a primary "Film again" links to `/swing/new`, the footer reads "No result was made. The clip is in your swing library; delete it there if you don't need it.", and no faults, verdict or composer are shown (FR-8, FR-18, UX-DR34)
**And** a component test with a three-reason rejection fixture (face-on, feet out of frame, 24 fps) asserts three rows linking to steps 1, 5 and 4 under the Story 3.1 slug order

**Given** a `result` whose `main_finding` is a fault key
**When** the thread renders it
**Then** a coach message gives a plain verdict summary: the main finding's `label` (from the matching `result.faults` entry) with that fault's confidence band component — no chain, practice, key frames or numbers without pins in this epic (UX-DR8, UX-DR19)

**Given** a `result` whose `main_finding` is `no_fault`
**When** the thread renders it
**Then** the coach message reads "No verified fault found" and names no fault (FR-12 wording; the full no-fault outcome is Epic 4)

**Given** the server reports the 30–119 fps warning (in `progress` during analysis, or `result.fps_warning` after it)
**When** the thread renders
**Then** an inline warning with a medium-coloured `!` reads "Filmed at {fps} fps — nothing can be rated 'high'." under the fps line, and it stays after the outcome (FR-8, UX-DR35, UX-DR46)
**And** a clip under 30 fps never shows this warning; it arrives as a rejection with its own reason row (FR-8)

**Given** a player reopens a finished thread later
**When** the page loads
**Then** it renders the stored outcome directly (collapsed system line, stopped step log for a rejection, summary for a result) without polling (UX-DR7)
**And** a `409 result_outdated` response shows the inline line "This result was made by an older version of AIcoach and can't be shown." `[ASSUMPTION: copy not in the sources]`

### Story 3.9: Try again after an analysis fails on our side

As a player,
I want a clear "something went wrong on my side" message with a way to re-run the same clip,
So that a system failure never looks like a verdict on my swing and I don't have to upload again.

**Slice:** frontend `src/modules/upload/` (failed outcome, retry action), route `src/app/swing/[analysisId]/`
**Requirements:** FR-5, AR-17, UX-DR33, UX-DR43, UX-DR45, UX-DR46, UX-DR49

**Acceptance Criteria:**

**Given** an analysis whose status becomes, or already is, `failed`
**When** the thread renders it
**Then** polling stops, the typing indicator is removed, the step log row that was running shows "stopped", and a coach message says "Something went wrong on my side, not with your clip. Nothing was analysed." with "Try again" and "New swing" (dark button linking to `/swing/new`) (UX-DR33, UX-DR43)
**And** no rejection reasons, filming tips, guide links, fault or band are shown — a failure never looks like a rejection or a result (UX-DR33)
**And** the failure is announced once in the polite live region (UX-DR49)

**Given** the failed analysis still has its clip (`clip` not null)
**When** the player activates "Try again"
**Then** the client calls `POST /api/analyses/{id}/retry`; on success the step log resets to five pending rows, the typing indicator returns, polling resumes, and the thread follows the new run as in Story 3.5 (AR-17)

**Given** the clip was deleted (`clip` is null)
**When** the failed thread renders
**Then** "Try again" is not offered; only "New swing" is (AR-17)
**And** if the server still answers `409 retry_not_allowed`, an inline message reads "I can't run this clip again. Send it as a new swing." `[ASSUMPTION: copy not in the sources]` (UX-DR46)

**Given** the network drops when "Try again" is pressed
**When** the request fails
**Then** the inline message "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop." appears with "Try again", and nothing else changes (UX-DR45, UX-DR46)
**And** Vitest tests cover the failed view (no reason rows, Try again shown only with a clip) and the retry state transition
