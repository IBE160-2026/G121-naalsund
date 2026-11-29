## Epic 5: Keep, rewatch and delete my swings

A player keeps every swing clip in a private swing library: they can browse it newest first (also from the rail's recent swings), play any clip on phone and laptop, open its analysis, delete a clip (keeping or deleting its analysis), delete an analysis from the account page, and delete the whole account with every file removed. The epic ends by proving isolation and retention (SM-9, SM-11).

### Story 5.1: Make every clip playable after its analysis

As a player,
I want every clip I send to become playable on my phone and laptop once its analysis ends,
So that I can rewatch any swing, including a rejected one, with an HEVC iPhone clip playing like any other.

**Slice:** `backend/app/modules/swings/library/` (routes, service, playback transcode registered as an after-terminal hook); `backend/app/modules/swings/repo.py`, `repo_system.py`; `backend/tests/`
**Requirements:** FR-18, FR-19, FR-2, NFR-5, AR-15, AR-18, AR-20, AR-25, AR-29, AR-31, AD-4, AD-7, AD-15, AD-21

**Acceptance Criteria:**

**Given** Epic 3 created `clips.playback_state` (default `pending`) and the worker calls hooks registered through `swings.service.register_after_terminal_hook` after every terminal write (Story 3.3)
**When** the backend starts
**Then** the library sub-slice registers its transcode as that hook, so `worker.py` itself is not edited and no second transcode path exists (AD-15, AR-20)
**And** the story adds no migration, because the column already exists (AR-30)

**Given** the worker has made the terminal write for an analysis (`result`, `rejection` or `failed`)
**When** the same worker slot continues
**Then** it runs the `ffmpeg` command line on `original.{mp4|mov}` and makes an H.264 `playback.mp4` (yuv420p, `+faststart`, upright with the rotation applied) and a `thumb.jpg` in scratch, then moves both in through FileStore to `users/{user_id}/clips/{clip_id}/` and sets `clips.playback_state=ready` (AD-4, AD-15, AR-15)
**And** the transcode time is not in `step_timings` and does not change `finished_at` (it is outside NFR-1) (AD-5)
**And** `[ASSUMPTION]` `thumb.jpg` is the frame at the address event's `t_ms` when the result has events, otherwise the first frame, scaled to 320 px wide and never cropped
**And** `[ASSUMPTION]` the transcode also runs after a `failed` terminal write, so a clip whose analysis failed can still be played (SM-11 "every uploaded clip")

**Given** `ffmpeg` exits non-zero, or hangs past `[ASSUMPTION]` 120 s and is killed
**When** the worker checks the original with `ffprobe`
**Then** if the original's video codec is `h264`, `playback_state` becomes `ready` and the video endpoint serves the original (AR-20)
**And** otherwise `playback_state` becomes `failed`, the scratch output is deleted, and one structured log line holds `clip_id`, `analysis_id` and the ffmpeg exit status, never `original_filename` or the file contents (AR-31)
**And** a transcode failure never changes the analysis `status` or `result`

**Given** the clip row (or the user) was deleted while the transcode was running
**When** the worker is about to move the outputs in
**Then** it finds no clip row, deletes the scratch outputs and writes nothing under `users/` (AD-8)

**Given** a retried analysis (`failed → queued`) reaches its terminal write again and the clip is already `ready`
**When** the worker reaches the transcode
**Then** it skips the transcode

**Given** the backend restarts while clips are `pending` and their analysis is no longer `queued` or `running` (or they have no analysis)
**When** the startup hook has run the orphan sweep and failed the `running` rows
**Then** `[ASSUMPTION]` the worker transcodes those clips before it claims new jobs, using a cross-user function in `repo_system.py` (for example `list_pending_playback`) that only `worker.py` and the startup hook import (AD-7, AR-18)

**Given** a signed-in player owns a clip with `playback_state=ready`
**When** the browser requests `GET /api/clips/{id}/video` with the session cookie and no Range header
**Then** the response is `200` with the whole `playback.mp4`, `Content-Type: video/mp4` and `Accept-Ranges: bytes` (AD-21)
**And** with `Range: bytes=0-1`, `bytes=1000-` or `bytes=-500` the response is `206` with the right `Content-Range`, `Content-Length` and bytes, which is what iOS Safari needs (AR-20)
**And** an unsatisfiable range returns `416` with `Content-Range: bytes */<size>`
**And** when the original is served (H.264 fallback), its `Content-Type` is `video/mp4` for mp4 and `video/quicktime` for mov

**Given** a clip exists but its `playback_state` is `pending`
**When** `GET /api/clips/{id}/video` or `GET /api/clips/{id}/thumb` is called
**Then** the response is `409 playback_not_ready` in the error envelope, never 404 (AD-15, AD-21)
**And** for `playback_state=failed` with no H.264 original, the response is `409 playback_unavailable`
**And** `GET /api/clips/{id}/thumb` returns `200 image/jpeg` when `thumb.jpg` exists, and `409 playback_unavailable` when the clip is `ready` but has no thumbnail `[ASSUMPTION]`

**Given** a clip ID that does not exist or belongs to another player
**When** either media endpoint is called
**Then** the response is `404 not_found` and no bytes are sent. Without a session cookie the response is `401` (FR-2, AD-7)
**And** pytest API tests on httpx AsyncClient cover: full and ranged reads, 416, both 409 codes, the H.264 fallback, 404 for another player's clip, and 401. Tests use small clips that an `ffmpeg testsrc` fixture makes (H.264 mp4 and HEVC mov), never `samples/` (AR-32)

### Story 5.2: Browse my swing library

As a player,
I want to see all my swing clips newest first, with date and main finding,
So that I can find any swing I have sent, including rejected ones and analyses whose clip I deleted.

**Slice:** `backend/app/modules/swings/library/` (routes, service, schemas); `backend/app/modules/swings/repo.py`; `frontend/src/modules/library/` (library page, list rows); `frontend/src/app/library/page.tsx` (route); `frontend/openapi.json` + `src/shared/api/schema.d.ts` (regenerated); `backend/tests/`, frontend Vitest
**Requirements:** FR-19, FR-18, FR-2, NFR-12, AR-25, AR-29, AD-9, AD-8, AD-21, AD-22, UX-DR38, UX-DR45, UX-DR49, UX-DR50

**Acceptance Criteria:**

**Given** a signed-in player
**When** the frontend calls `GET /api/clips`
**Then** the response is `{rows: [LibraryRow], count, limit}`, and `LibraryRow = {row_id, clip_id|null, analysis_id|null, created_at, state, main_finding_label|null, band|null, playback_state|null, thumbnail_url|null}` is a typed Pydantic response model (no `dict`/`Any`) exported to `frontend/openapi.json` (AD-9, AD-21, AR-25)
**And** rows are newest first by `created_at` (UTC ISO 8601 with `Z`), with `row_id` as the tie-break `[ASSUMPTION]` (AR-29)
**And** `limit` equals `MAX_CLIPS_PER_PLAYER` (50) from settings (AR-24)
**And** this story adds no migration (AR-30)

**Given** the player's clips and analyses in every combination
**When** the server builds the rows
**Then** `state` is worked out only on the server (AD-9):
- a clip whose analysis is `queued` or `running` → `analysing`
- a clip whose analysis is `result` → `result`
- `rejection` → `rejection`
- `failed` → `failed`
- an analysis with `clip_id` NULL → `clip_deleted`, with `row_id` = the analysis ID and `clip_id` null
- a clip with no analysis → `analysis_deleted`
**And** `main_finding_label` and `band` come from the stored `AnalysisResult` snapshot: the main-finding fault's label and band for `result`, "No verified fault found" with band null for `no_fault`, "Cannot analyse" for a rejection, null for `analysing`, `failed` and `analysis_deleted`. A `clip_deleted` row carries its analysis's finding (FR-12, FR-8, AD-9)
**And** `thumbnail_url` is `/api/clips/{clip_id}/thumb` only when the clip exists and `thumb.jpg` exists. Otherwise it is null
**And** a stored result with an old `schema_version` gives `state` from the status with `main_finding_label` null, and does not fail the list `[ASSUMPTION]`

**Given** a player with 3 clip rows and 1 `clip_deleted` row
**When** `GET /api/clips` is called
**Then** `rows` has 4 entries and `count` is 3, because `clip_deleted` rows don't count toward the limit (FR-19, NFR-12, AD-8)
**And** a pytest test asserts that `count` equals the `clips` row count that the upload limit check uses

**Given** two players with clips
**When** player A calls `GET /api/clips`
**Then** only A's rows come back, through `repo.py` functions that take `user_id`. Without a session cookie the response is `401` (FR-2, AD-7)

**Given** a signed-in player opens `/library` from the rail, the menu or a link
**When** the page loads
**Then** dashed placeholders in the final layout stand in for the rows, with no spinner. A load failure shows the inline "Couldn't load this. Try again." (UX-DR45)
**And** each row is one list-row target (card, chevron): a 46px thumbnail, the local date (for example "11 Nov 2026"), and the finding meta "Early extension" with the shared confidence band showing "confidence: high" (UX-DR38, UX-DR19)

**Given** rows in each state
**When** they render
**Then**:
- `result` shows the thumbnail and finding with band
- `rejection` shows a dashed "no thumbnail" tile and "Cannot analyse"
- `analysing` shows "Analysing…"
- `failed` shows "Not analysed"
- `analysis_deleted` shows "Analysis deleted"
- `clip_deleted` shows a dashed thumbnail, "date · main finding", the meta "clip deleted" and no play control
- a row with `playback_state=pending` shows a dashed "Preparing playback…" poster tile instead of the thumbnail
(UX-DR38)
**And** the frontend maps `state` and `playback_state` straight to this copy and never works out a state or finding itself (AD-9). A Vitest test covers all six states plus the pending poster

**Given** a row with a clip
**When** the player activates it
**Then** the clip detail opens at `/library/{clip_id}` (UJ-6). A `clip_deleted` row opens its analysis at `/swing/{analysis_id}` (UX-DR38)

**Given** the list contains an `analysing` row or a `pending` playback
**When** the page stays open
**Then** `[ASSUMPTION]` it refetches `GET /api/clips` about every 2 s until no row is `analysing` or `pending`

**Given** a player with no clips and no analyses
**When** `/library` loads
**Then** the page shows "No swings yet. Every clip you send lands here." and a "New swing" button to `/swing/new` (UX-DR38)
**And** the page never shows a save control or the word "Saved" (UX-DR50), every row has the visible focus ring, and the page reads at 200 % text size without horizontal scroll on a phone (UX-DR49, NFR-5)

### Story 5.3: See my recent swings in the rail

As a player,
I want my latest swings in the rail (or the phone menu), with an "Analysing…" line while one is running,
So that I can jump back to any recent thread without opening the library.

**Slice:** `frontend/src/modules/library/` (recent-swings component, exported from `index.ts`); `frontend/src/app/` signed-in layout (composes it into the Epic 1 rail and menu-sheet slot); frontend Vitest
**Requirements:** UX-DR5 (rail part), UX-DR7 (rail row "Analysing…"), FR-19, AD-2, AD-9, AD-22, UX-DR49

**Acceptance Criteria:**

**Given** the Epic 1 shell has a recent-swings slot in the rail and the ≡ menu sheet
**When** a signed-in page renders
**Then** the route layer in `frontend/src/app/` passes `RecentSwings` from `src/modules/library/index.ts` into that slot, and `src/shared/layout/` imports nothing from `src/modules/` (Code Organisation rule 2; checked by the ESLint boundary rule in the test suite)

**Given** the player has rows with an `analysis_id`
**When** the rail renders
**Then** it shows a "Swings" heading and the latest `[ASSUMPTION]` 5 rows from `GET /api/clips` (the same query key as the library). Each row has a 38px thumbnail, the local date as title (`[ASSUMPTION]` "today" / "11 Nov", since no club is recorded) and the finding meta (for example "Early extension · high") (UX-DR5)
**And** a `rejection` row shows a dashed paper tile (dash 3 3) with × and "Cannot analyse". An `analysing` row shows "Analysing…". A `failed` row shows "Not analysed" (UX-DR5, UX-DR7, UX-DR3)
**And** `[ASSUMPTION]` rows without an `analysis_id` (`analysis_deleted`) are left out, because the rail lists threads

**Given** a rail row
**When** the player activates it
**Then** it opens `/swing/{analysis_id}`. On the phone the menu sheet closes (UX-DR5)
**And** the row for the thread currently open is highlighted (on card, hairline border) and has `aria-current="page"` (UX-DR5)

**Given** the player sends a new clip and lands on its thread
**When** the pathname changes
**Then** the rail refetches, and the new row shows "Analysing…"
**And** `[ASSUMPTION]` while any listed row is `analysing`, the rail polls about every 2 s, and stops when none is left

**Given** a player with no swings (first visit)
**When** the rail renders
**Then** there is no "Swings" heading and no rows, and "New swing" is the only action (UX-DR5)

**Given** the player has at least one thread
**When** they activate the wordmark
**Then** `[ASSUMPTION]` it opens the newest row's `/swing/{analysis_id}`. With no thread it opens `/swing/new` (UX-DR5)
**And** Vitest covers the empty rail, the row cap, the active highlight, the "Analysing…" and "Cannot analyse" rows, and the wordmark target

### Story 5.4: Rewatch a swing clip

As a player,
I want to open a clip from my library and play it with normal video controls,
So that I can watch the swing again and jump to its analysis.

**Slice:** `backend/app/modules/swings/library/` (`GET /api/clips/{id}`); `frontend/src/modules/library/` (clip detail); `frontend/src/app/library/[clipId]/page.tsx` (route); regenerated API types; `backend/tests/`, frontend Vitest
**Requirements:** FR-19, FR-2, NFR-5, AR-20, AR-25, AD-7, AD-15, AD-22, UX-DR39, UX-DR45, UX-DR49, UX-DR50

**Acceptance Criteria:**

**Given** a signed-in player owns a clip
**When** the frontend calls `GET /api/clips/{id}`
**Then** `[ASSUMPTION]` the response is that clip's `LibraryRow` (the same model as the list, `state` worked out on the server) (AD-9, AR-25)
**And** another player's clip ID, an unknown ID, or the ID of an analysis whose clip was deleted returns `404 not_found`. Without a session cookie the response is `401` (FR-2, AD-7)
**And** this story adds no migration (AR-30)

**Given** the player opens `/library/{clipId}` for a clip with `playback_state=ready`
**When** the page loads (dashed placeholders while loading, no spinner, UX-DR45)
**Then** the page header shows the local date and the finding meta, as in the library row (UX-DR39)
**And** the clip plays in a `{rounded.md}` video frame on keyframe ground, using `<video controls playsInline preload="metadata">` with `src="/api/clips/{id}/video"` and the thumbnail as poster. There is no `autoplay` (UX-DR39, UX-DR49, UX-DR50)
**And** playback works through the cookie-authenticated, Range-capable endpoint from Story 5.1 on phone Safari/Chrome and desktop browsers (NFR-5, AR-20)
**And** "Open analysis" (primary) goes to `/swing/{analysis_id}` (UX-DR39)

**Given** the clip's `playback_state` is `pending`
**When** the page shows
**Then** a dashed poster tile reads "Preparing playback…" with no play control, and the page polls `GET /api/clips/{id}` about once a second until the state is `ready` or `failed`, then swaps in the video in place (UX-DR39, AD-15)
**And** "Open analysis" works while playback is being prepared

**Given** `playback_state` is `failed`
**When** the page shows
**Then** in place of the video it shows "This clip can't be played back.", and "Open analysis" still works (UX-DR39)

**Given** the browser fails to play the file (the video element's `error` event)
**When** the error fires
**Then** the frame is replaced with "This clip can't play in this browser.", and "Open analysis" still works (UX-DR39)

**Given** the clip's row state is `analysis_deleted`
**When** the page shows
**Then** the header meta reads "Analysis deleted", and `[ASSUMPTION]` "Open analysis" is not shown

**Given** the URL holds another player's clip ID or an unknown ID
**When** the page loads
**Then** it shows "This analysis doesn't exist or isn't yours." with a link to the swings, using the Epic 1 not-found pattern (FR-2, UX-DR45)

**Given** a result header links "In your swing library ›" to `/library/{clipId}` (Epic 4)
**When** the player follows it
**Then** this clip detail page opens (UX-DR12)
**And** Vitest covers the ready, pending (polling stops at ready), failed, browser-error and analysis-deleted states

### Story 5.5: Delete a clip, keeping or deleting its analysis

As a player,
I want to delete a swing clip and choose whether its analysis stays,
So that I can clear out bad clips and free library space without losing results I want.

**Slice:** `backend/app/modules/swings/library/` (`DELETE /api/clips/{id}?keep_analysis=`, service); `backend/app/modules/swings/repo.py`; orphan sweep check in `swings` (Epic 3 startup hook, only extended if needed); `frontend/src/modules/library/` (delete-clip sheet, trash on rows, "Delete clip" on clip detail); `backend/tests/` (incl. `-m pg`), frontend Vitest
**Requirements:** FR-19, FR-2, NFR-12, AR-19, AR-15, AR-29, AD-8, AD-4, AD-7, UX-DR41, UX-DR42, UX-DR38, UX-DR39, UX-DR43, UX-DR49

**Acceptance Criteria:**

**Given** a player's clip whose analysis is `result`, `rejection` or `failed`
**When** they send `DELETE /api/clips/{id}?keep_analysis=true` with `X-Requested-With: aicoach`
**Then** in one transaction the `clips` row is deleted and `analyses.clip_id` becomes NULL through the FK `ON DELETE SET NULL`. After commit, `original.*`, `playback.mp4` and `thumb.jpg` are removed with the `users/{user_id}/clips/{clip_id}/` folder, and the response is `204` `[ASSUMPTION]` (AD-8, AR-19)
**And** `GET /api/clips` then shows that analysis as a `clip_deleted` row, and `count` has gone down by one (FR-19, NFR-12)

**Given** the same clip
**When** the player sends `DELETE /api/clips/{id}?keep_analysis=false`
**Then** both the `clips` and the `analyses` rows are deleted in one transaction. Chat rows cascade through the FK that the chat table declares (AD-2). After commit, the clip folder and `users/{user_id}/analyses/{analysis_id}/` (key frames) are removed, and the row leaves the library (AD-8)

**Given** a clip with no analysis (`analysis_deleted`)
**When** the player deletes it with either value of `keep_analysis`
**Then** the clip row and its files are removed (AD-8)

**Given** the clip's analysis is `queued` or `running`
**When** either delete is called
**Then** the response is `409 analysis_in_progress`, and no row or file changes (AD-8, AR-19)
**And** a `pytest -m pg` test shows that a delete racing the worker's claim either succeeds before the claim, or gets 409 and leaves the job intact

**Given** `keep_analysis` is missing or not a boolean
**When** the request arrives
**Then** `[ASSUMPTION]` the response is `422` in the error envelope, and nothing is deleted (AD-21)

**Given** another player's clip ID
**When** either delete is called
**Then** the response is `404 not_found`, and that player's rows and files are untouched (FR-2, AD-7)

**Given** the database commit succeeds but a file delete fails (for example a locked file on Windows, simulated by a FileStore that raises)
**When** the request finishes
**Then** the response is still `204`, and one log line holds the `clip_id` (no file names) (AR-31)
**And** the next startup orphan sweep removes the left-over folder, because it walks `users/` and deletes clip and analysis folders that have no row (AD-8, AR-15). A pytest test proves this; if the Epic 3 sweep does not yet cover clip or analysis folders without a row, this story extends it

**Given** a player at 50 clips
**When** they delete one clip with `keep_analysis=true` and then upload
**Then** the upload is accepted, because the `clip_deleted` row doesn't count (FR-19, NFR-12, AD-8)

**Given** the swing library or the clip detail
**When** the player activates a row's trash icon or "Delete clip" (secondary)
**Then** a bottom sheet opens with the title "Delete this clip?" and two full-width stacked actions: "Delete clip, keep analysis" and "Delete clip and analysis" (`[ASSUMPTION]` both dark, as destructive confirmations). Focus moves into the sheet and returns on close. Esc, swipe down or a scrim tap closes it, except while the delete is running (UX-DR41, UX-DR42, UX-DR43)
**And** `[ASSUMPTION]` for a clip with no analysis, the sheet shows one action, "Delete clip"
**And** only one sheet level opens, never stacked (UX-DR42)

**Given** the delete succeeds
**When** the sheet closes
**Then** the `GET /api/clips` query is invalidated, so the library row turns into a "clip deleted" row (keep) or disappears (both), and the rail updates. From the clip detail, `[ASSUMPTION]` the player goes to `/library` (UX-DR41)

**Given** the delete fails (network error, 5xx or `409 analysis_in_progress`)
**When** the response arrives
**Then** the sheet stays open with the inline "Couldn't delete. Nothing was removed. Try again.", and the actions can be tried again (UX-DR41, UX-DR46)

**Given** a row or clip whose state is `analysing`
**When** it renders
**Then** the trash icon and "Delete clip" are disabled (`aria-disabled`, still focusable) with the meta "You can delete this once the analysis has finished." linked by `aria-describedby` (UX-DR41, UX-DR49)
**And** Vitest covers the sheet's actions, the disabled state, the failure message and the closing rules

### Story 5.6: Delete an analysis from my account or library

As a player,
I want to see my analyses on the account page and delete any of them,
So that I can remove a result I don't want while its swing clip stays in my library.

**Slice:** `backend/app/modules/swings/library/` (`GET /api/analyses`, `DELETE /api/analyses/{id}`, service, schemas); `backend/app/modules/swings/repo.py`; `frontend/src/modules/account/` ("Your analyses" list); `frontend/src/shared/ui/` (delete-analysis sheet, used by account and library, Code Organisation rule 3); `frontend/src/modules/library/` (trash on `clip_deleted` rows); `backend/tests/`, frontend Vitest
**Requirements:** FR-3, FR-2, FR-19, AR-19, AR-24, AR-25, AD-8, AD-7, AD-23, UX-DR40, UX-DR41, UX-DR42, UX-DR38, UX-DR49

**Acceptance Criteria:**

**Given** a signed-in player
**When** the frontend calls `GET /api/analyses`
**Then** the response lists only that player's analyses, newest first, as `[ASSUMPTION]` `{rows: [{analysis_id, clip_id|null, created_at, status, main_finding_label|null, band|null}]}`, a typed response model with the finding worked out on the server as in `LibraryRow` (AR-25, AD-9)
**And** the endpoint is P1 and is not gated by `FEATURE_HISTORY` (it answers with that flag false) (AR-24, AD-23)
**And** without a session cookie the response is `401`. This story adds no migration (AR-30)

**Given** a player's analysis in `result`, `rejection` or `failed`
**When** they send `DELETE /api/analyses/{id}` with `X-Requested-With: aicoach`
**Then** the `analyses` row is deleted (chat rows cascade through the FK the chat table declares), the clip row stays, and after commit `users/{user_id}/analyses/{analysis_id}/` (key frames) is removed. The response is `204` `[ASSUMPTION]` (FR-3, AD-8)
**And** afterwards `GET /api/analyses/{id}` and its key frames return `404 not_found`, its clip shows in `GET /api/clips` as `analysis_deleted`, and an analysis with no clip leaves the library completely (FR-3, FR-19)

**Given** the analysis is `queued` or `running`
**When** `DELETE /api/analyses/{id}` is called
**Then** the response is `409 analysis_in_progress`, and nothing changes (AD-8)

**Given** another player's analysis ID
**When** `DELETE /api/analyses/{id}` is called
**Then** the response is `404 not_found`, and that player's row and key frames are untouched (FR-2, AD-7)
**And** a failed key-frame delete after commit is logged and left for the startup sweep, as in Story 5.5 (AD-8)

**Given** the player opens `/account`
**When** the page loads (dashed placeholders, no spinner)
**Then** under the email, a "Your analyses" section lists one row per analysis: "date · main finding" ("Cannot analyse" for a rejection, "Not analysed" for failed, "Analysing…" while queued or running), a meta line "clip in swing library" or "clip deleted", and an ink-2 trash icon (UX-DR40)
**And** `[ASSUMPTION]` account rows are not links (no chevron, as DESIGN.md draws them)
**And** "See all n analyses" is not rendered (hidden until FR-16) (UX-DR40)
**And** sign out and "Delete account" (secondary) from Epic 1 stay on the page

**Given** a player with no analyses
**When** `/account` loads
**Then** "No analyses yet." shows under "Your analyses", and sign out and "Delete account" still show (UX-DR40)

**Given** an account row's trash icon, or the trash icon on a library `clip_deleted` row
**When** the player activates it
**Then** a bottom sheet opens with "Delete this analysis? Its result and key frames are removed. The swing clip stays in your swing library.", a dark confirm action and a way to cancel, with the Epic 1 sheet's focus and closing behaviour (UX-DR41, UX-DR42, UX-DR38)
**And** this sheet lives in `frontend/src/shared/ui/`, because two slices use it, and imports only `shared/` code (Code Organisation rule 3)

**Given** the delete succeeds
**When** the sheet closes
**Then** the account row disappears, and the `GET /api/analyses`, `GET /api/clips` and `GET /api/me` queries are invalidated, so the library row turns into "Analysis deleted" or disappears and the rail updates (UX-DR41)

**Given** the delete fails (network error, 5xx or 409)
**When** the response arrives
**Then** the sheet stays open with "Couldn't delete. Nothing was removed. Try again." (UX-DR41)

**Given** an analysis that is waiting or running
**When** its account row renders
**Then** the trash icon is disabled with the meta "You can delete this once the analysis has finished." (UX-DR41, UX-DR49)
**And** Vitest covers the account list states, the empty state, the disabled trash and the sheet's success and failure

### Story 5.7: Delete my account and every file with it

As a player,
I want the delete-account sheet to tell me exactly what will be removed, and then to remove all of it,
So that when I stop using AIcoach none of my swings, results or key frames remain.

**Slice:** `backend/app/modules/identity/` (`GET /api/me` counts via the swings public service); `backend/app/modules/swings/library/service.py` (count function, exposed through `swings/service.py`); `frontend/src/modules/account/` (delete-account sheet counts); `backend/tests/` (incl. `-m pg`), frontend Vitest
**Requirements:** FR-3, FR-18, NFR-12, AR-19, AR-14, AR-25, AD-2, AD-8, AD-6, UX-DR40, UX-DR41, UX-DR42

**Acceptance Criteria:**

**Given** a signed-in player with analyses and clips
**When** the frontend calls `GET /api/me`
**Then** the response holds `email`, `analyses_count` (the number of `analyses` rows) and `clips_count` (the number of `clips` rows, so `clip_deleted` analyses don't count). `identity` reads both through a `swings` public service function and never queries `swings` tables (AR-25, AD-2, AR-14)
**And** this replaces any placeholder counts from Epic 1. This story adds no migration (AR-30)

**Given** the player activates "Delete account"
**When** the sheet opens
**Then** it reads "Delete your account? This removes {analyses_count} analyses with their results and key frames, and {clips_count} swing clips. It cannot be undone, and you will not be able to sign in again.", with a dark "Delete everything" and "Keep my account" (UX-DR41)
**And** `[ASSUMPTION]` the counts read "1 analysis" and "1 swing clip" when the count is 1
**And** "Delete account" is never disabled, even while an analysis is waiting or running (AD-8, UX-DR41)

**Given** the player confirms "Delete everything"
**When** `DELETE /api/me` succeeds
**Then** the `users` row is deleted, `clips` and `analyses` (and chat) cascade, and after commit `swings.service.purge_user_files` removes `DATA_DIR/users/{user_id}/` (AD-2, AD-8)
**And** the player is signed out to the landing page. Signing in with the old email fails with "That email and password don't match.", and the old cookie gets `401 session_invalid` (FR-3, AD-7)
**And** if the delete fails, the sheet stays open with "Couldn't delete. Nothing was removed. Try again.", and it can't be closed while the delete is running (UX-DR41, UX-DR42)

**Given** the player has an analysis `running` in the worker
**When** they delete the account
**Then** the delete succeeds at once. The worker's conditional terminal write matches 0 rows, so it deletes everything it imported, and its transcode step finds no clip and writes nothing (AD-6, AD-8, Story 5.1)
**And** a `pytest -m pg` test shows that `DATA_DIR/users/{user_id}/` and `DATA_DIR/tmp/{analysis_id}/` do not exist once the worker has finished

**Given** `purge_user_files` fails on a locked file
**When** the account delete returns
**Then** the account is still gone, and the next startup sweep removes the left-over `users/{user_id}/` folder, because it has no `users` row (AD-8, AR-15). A pytest test proves this
**And** Vitest covers the sheet copy with the counts and the failure state

### Story 5.8: Prove my swings stay private and are kept until I delete them

As a player,
I want proof that nobody else can reach my swings and that nothing is lost or left behind,
So that I can trust the swing library with every clip I send.

**Slice:** `backend/tests/` (isolation suite, retention suite, repo hygiene check); no production code unless a test exposes a gap in this epic's endpoints
**Requirements:** FR-2, FR-18, FR-19, FR-3, NFR-8, NFR-12, SM-9, SM-11, AR-18, AR-32, AR-36, AD-7

**Acceptance Criteria:**

**Given** two players A and B, each with a clip (result), a rejection, a `clip_deleted` analysis and a clip whose analysis was deleted
**When** a parametrised pytest isolation suite has A call every ID-taking endpoint with B's IDs: `GET /api/clips/{id}`, `/video`, `/thumb`, `DELETE /api/clips/{id}?keep_analysis=true|false`, `GET /api/analyses/{id}`, `GET /api/analyses/{id}/keyframes/{event}`, `POST /api/analyses/{id}/retry`, `DELETE /api/analyses/{id}`
**Then** every call returns `404 not_found` with no data in the body, and B's rows and files are unchanged afterwards (FR-2, SM-9, AD-7)
**And** `GET /api/clips`, `GET /api/analyses` and `GET /api/me` for A contain none of B's IDs or counts
**And** the suite gets its endpoint list from the app's route table and fails if a route under `/api/clips` or `/api/analyses` with an `{id}` is missing from it, so a new endpoint can't skip the check (SM-9)
**And** every endpoint in the list returns `401` without a session cookie (AR-18)

**Given** a player who signed up with the library consent
**When** a pytest retention test uploads a valid clip and a clip that ends as a rejection, signs out, signs in again and calls `GET /api/clips` and `GET /api/clips/{id}/video` for both
**Then** both rows are listed (`result` and `rejection`), and both videos return `200`/`206` (FR-18, SM-11, NFR-12)
**And** the test makes its clips with an `ffmpeg testsrc` fixture and uses a stub engine to force the result and rejection outcomes `[ASSUMPTION]`, so it does not depend on Epic 8's `samples/`

**Given** the same player deletes one of the clips (either choice)
**When** the test checks the disk
**Then** no file under `DATA_DIR/users/{user_id}/clips/{clip_id}/` exists (FR-19, SM-11)

**Given** a sign-up request without `consent: true` or with an outdated `consent_version`
**When** it is posted
**Then** it is refused, no `users` row exists for that email, and nothing is created under `DATA_DIR/users/` (FR-1, FR-18, SM-11)

**Given** the repository
**When** a pytest repo-hygiene check runs (skipped if `git` is not available)
**Then** `git ls-files "*.mp4" "*.mov"` lists only paths under `samples/` (NFR-8, AR-36)
**And** `git check-ignore` confirms that `data/users/x/clips/y/original.mp4` and `.env` are ignored (NFR-8)
**And** the test settings' `DATA_DIR` is a temporary folder outside the repository, so no test ever writes a clip into the working tree (NFR-8, AD-4)
