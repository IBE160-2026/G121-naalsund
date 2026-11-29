## Epic 7: See my progress across swings (P3, stretch)

A player can list every past analysis newest first, including analyses whose clip was deleted, and compare two analyses on the same measurement with both confidence bands, with different bands visibly marked so a change is not read into noise. Everything new is behind `FEATURE_HISTORY` (default `false`); `GET /api/analyses` (the Account list from Epic 5) stays P1 and ungated. Builds on Epics 1–5 only.

### Story 7.1: Browse my analysis history

As a player,
I want to open a list of all my past analyses, newest first, including the ones whose clip I deleted,
So that I can go back to any result I have had.

**Slice:** backend `app/modules/system/` (config flag only); frontend `src/modules/history/`, `src/app/history/page.tsx` and the Account route `src/app/account/page.tsx` (composition only); the analysis row moves from `src/modules/account/` to `src/shared/ui/` (second use, Rule 3); tests `backend/tests/history/`, `frontend/src/modules/history/*.test.tsx`
**Requirements:** FR-16, FR-2, AR-24, AR-28, UX-DR40, UX-DR45

**Acceptance Criteria:**

**Given** `FEATURE_HISTORY=false` (the default in `.env.example`)
**When** the frontend calls `GET /api/config`
**Then** the response contains `history_enabled: false` (added to the config response model if Epic 1 did not already expose the flag) [AR-24] `[ASSUMPTION: field name history_enabled]`
**And** the Account page shows no "See all n analyses" link [UX-DR40]
**And** opening `/history` shows the existing not-found state "This analysis doesn't exist or isn't yours." with a link to the swings [UX-DR45] `[ASSUMPTION: flag off reuses the not-found page]`
**And** `GET /api/analyses` still returns the Account list unchanged [AR-24]

**Given** `FEATURE_HISTORY=true` and a signed-in player whose `GET /api/me` returns `analyses_count: 3`
**When** the player opens Account
**Then** a link "See all 3 analyses" is shown under "Your analyses" and navigates to `/history` [FR-16, UX-DR40]
**And** the count comes from `analyses_count`, never from counting rows in the browser

**Given** `FEATURE_HISTORY=true` and `analyses_count: 0`
**When** the player opens Account
**Then** the "See all n analyses" link is hidden and "No analyses yet." is shown as before `[ASSUMPTION: link hidden at 0]`

**Given** `FEATURE_HISTORY=true` and a player with two completed analyses
**When** the player opens `/history`
**Then** both analyses are listed in the order `GET /api/analyses` returns them, newest first by `created_at`, and the frontend does not re-sort them [FR-16]
**And** each row shows the local date and the main finding label and band exactly as the Account list shows them for the same analysis, with the band drawn by the `shared/evidence` confidence band component (word + bars, never colour only) [AR-29, UX-DR19]
**And** activating a row opens `/swing/[analysisId]` for that analysis [FR-16]

**Given** `FEATURE_HISTORY=true` and an analysis whose clip was deleted with "Delete clip, keep analysis"
**When** the player opens `/history`
**Then** the analysis is still listed, with the meta "clip deleted", and opening it shows the result with the header "Clip deleted" (not a link) [FR-16, FR-19, UX-DR12]
**And** rows whose clip still exists show the meta "clip in swing library" [UX-DR40]

**Given** the Account list and the history list both need the same analysis row
**When** this story is merged
**Then** the row component lives in `frontend/src/shared/ui/` and is imported by both `src/modules/account/` and `src/modules/history/`, and neither module imports the other (ESLint boundaries rule passes) [Code Organisation Rules 1–4]

**Given** two players A and B, each with analyses, and `FEATURE_HISTORY=true`
**When** A opens `/history`
**Then** none of B's analyses appear, and an API test asserts `GET /api/analyses` as A contains no row with B's `analysis_id` [FR-2]

**Given** a signed-out visitor
**When** they open `/history`
**Then** they are sent to `/signin?next=/history` and land back on `/history` after signing in [AR-28]

**Given** `/history` is loading or the request fails
**When** the page renders
**Then** dashed placeholders stand in for the rows during load (no spinner), and a failed load shows "Couldn't load this. Try again." inline [UX-DR27, UX-DR45]
**And** a player with no analyses sees "No analyses yet."

**Given** a 375 px wide phone viewport
**When** `/history` renders
**Then** there is no horizontal scroll, the whole row is the target and each row's hit area is at least 44×44 px [UX-DR49]

### Story 7.2: Compare two analyses side by side

As a player,
I want to choose two of my analyses and see the same measurement side by side with both confidence bands,
So that I can see whether a drill is working.

**Slice:** backend `app/modules/swings/history/` (`routes.py`, `service.py`, `schemas.py`, using the shared `swings` models and `repo.py`); frontend `src/modules/history/`, `src/app/history/compare/page.tsx`; regenerated `frontend/openapi.json` and `src/shared/api/schema.d.ts`; tests `backend/tests/history/`, `frontend/src/modules/history/*.test.tsx`
**Requirements:** FR-17, SM-12, FR-2, AR-11, AR-18, AR-21, AR-23, AR-24, AR-29

**Acceptance Criteria:**

**Given** `FEATURE_HISTORY=true` and two analyses with status `result` owned by the signed-in player
**When** the client calls `GET /api/analyses/compare?a={analysis_id}&b={analysis_id}` `[ASSUMPTION: query parameter names a and b]`
**Then** the response is `200` with both sides (`analysis_id`, `created_at`, `main_finding_label`, whether the clip was deleted) ordered older first `[ASSUMPTION: older = left]`, and one entry per measurement key present in both stored results [FR-17, SM-12]
**And** each entry carries, for each side, the stored `label`, `display`, `band` and threshold `display` copied from that analysis's `AnalysisResult.measurements` without recomputation or reformatting [AR-11, AR-29]
**And** the response model references the engine's Pydantic measurement model (no `dict`/`Any`), `uv run python -m app.export_openapi` and `npm run gen:api` are re-run and the stale-`openapi.json` test passes [AR-23]

**Given** `FEATURE_HISTORY=false`
**When** the client calls `GET /api/analyses/compare`
**Then** it returns `404` with error code `feature_disabled` in the standard envelope [AR-24]

**Given** the route `GET /api/analyses/{id}` already exists
**When** `GET /api/analyses/compare?a=…&b=…` is called
**Then** the compare route is matched, not `GET /api/analyses/{id}` with `id="compare"` (route registered first; a test proves it)

**Given** player A and an analysis owned by player B
**When** A calls compare with one of A's IDs and B's ID (in either position), or with an ID that does not exist
**Then** the response is `404 not_found` and the body contains no data from either analysis, A's included [FR-2, AR-18]
**And** the lookup goes through the `user_id`-scoped `repo.py` functions; `swings/history/` does not import `repo_system.py` (the existing import test passes) [AR-18]

**Given** `a` and `b` are the same ID, a parameter is missing, or a value is not a UUID
**When** compare is called
**Then** the response is `422` in the standard envelope, with the code taken from the one list in `app/core/errors.py` `[ASSUMPTION: a new code compare_same_analysis for a == b]` [AR-23]

**Given** one of the two analyses has status `queued`, `running`, `rejection` or `failed`
**When** compare is called
**Then** the response is `409` with code `compare_not_available` and no measurements `[ASSUMPTION: code name, mirrors chat_not_available]` [AR-29]

**Given** one of the two stored results has an old `schema_version`
**When** compare is called
**Then** the response is `409 result_outdated` [AR-11]

**Given** two result analyses whose stored results share no measurement key (e.g. the rule table changed between them)
**When** the compare page renders
**Then** it shows "These two analyses have no measurement in common." and no empty columns `[ASSUMPTION: copy]`

**Given** `FEATURE_HISTORY=true` and the player is on `/history`
**When** the player ticks "Compare" on two rows with a result
**Then** the primary button "Compare these two" becomes enabled and opens `/history/compare?a=…&b=…` [FR-17] `[ASSUMPTION: selection UI and route; compare is spine-only in EXPERIENCE.md]`
**And** rows for rejections, failed or running analyses have no "Compare" control
**And** while two rows are ticked the other "Compare" controls are disabled until one is unticked, and the button is disabled with fewer than two
**And** each "Compare" control has a 44×44 px hit area and its own accessible name ("Compare analysis of {date}") [UX-DR49]

**Given** the compare page has loaded
**When** the player reads it
**Then** each common measurement shows its label once and the two `display` values side by side in teal mono, each with its own confidence band from `shared/evidence` (word + bars) [FR-17, SM-12, UX-DR3, UX-DR19]
**And** no delta, percentage change, arrow, score or chart is computed or drawn; the frontend formats no number [AR-29, UX-DR50]
**And** each side's header shows its date and main finding and links to `/swing/[analysisId]`
**And** at 375 px width both columns stay side by side with wrapping text and no horizontal scroll [UX-DR49]

**Given** a player who opens `/history/compare?a=…&b=…` with another player's ID or with the flag off
**When** the page loads
**Then** it shows "This analysis doesn't exist or isn't yours." with a link to the swings [UX-DR45]

**Given** the API test fixtures of two result analyses for one player
**When** the test suite runs
**Then** an API test asserts at least one measurement is returned with both bands present (SM-12), and a Vitest test asserts both bands render as words [SM-12]

### Story 7.3: Mark comparisons whose confidence bands differ

As a player,
I want a comparison to tell me plainly when the two measurements have different confidence bands,
So that I don't read a change into what may be noise.

**Slice:** backend `app/modules/swings/history/` (`service.py`, `schemas.py`); frontend `src/modules/history/`, reusing the inline message from `src/shared/ui/` and the confidence band from `src/shared/evidence/`; regenerated `frontend/openapi.json` and `schema.d.ts`; tests `backend/tests/history/`, `frontend/src/modules/history/*.test.tsx`
**Requirements:** FR-17, SM-12, AR-23, AR-29, UX-DR3, UX-DR19, UX-DR46

**Acceptance Criteria:**

**Given** two compared analyses where a measurement has band `high` on one side and `low` on the other
**When** `GET /api/analyses/compare` returns
**Then** that measurement entry has `bands_differ: true`, computed in `swings/history/service.py`, and entries with equal bands have `bands_differ: false` [FR-17]
**And** the frontend uses `bands_differ` as given and does not compare the band values itself [AD-9 rule "the frontend never works out state or finding"]
**And** the OpenAPI export and generated types are refreshed and the stale-`openapi.json` test passes [AR-23]

**Given** a measurement row with `bands_differ: true`
**When** the compare page renders
**Then** the row shows an inline warning with the medium-coloured `!` and one line of ink text: "Different confidence (high vs low) — this difference may be noise, not a change." with the two band words taken from the response `[ASSUMPTION: copy, pending copy sign-off]` [FR-17, UX-DR46]
**And** the warning is text, not colour only, and is linked to the row with `aria-describedby` so a screen reader reads it with the values [UX-DR19, UX-DR49]
**And** it uses no new hue, no red fill, no modal and no banner [UX-DR3, UX-DR46]

**Given** a measurement row with `bands_differ: false`
**When** the compare page renders
**Then** no warning is shown for that row and both bands still show as words + bars [FR-17, SM-12]

**Given** a comparison where one clip was filmed under 120 fps (so its bands are never `high`) and the other at 120 fps with `high`
**When** the page renders
**Then** the affected rows carry the different-band warning like any other band difference, and the page states nothing about which swing is better [FR-7, FR-17]

**Given** the test suite
**When** it runs
**Then** an API test covers equal bands, each pair of different bands (high/medium, high/low, medium/low) and asserts `bands_differ`, and a Vitest test asserts the warning appears only on `bands_differ: true` rows [FR-17]

## Epic 8: The examiner runs AIcoach from the README, and the numbers are in

In the final week (2026-12-08 → 2026-12-15) the repo gets bundled author sample clips, a README that takes the examiner from clone to a complete mock-mode result (UJ-5), the one Playwright smoke test of that path, a clean-machine run, the evaluation-set SM report, the NFR-1 bench on the target laptop, the real-model grounding checks when a key is configured, and the hand-in checklist. Builds on Epics 1–6 and must work if Epic 6 was cut (`FEATURE_CHAT=false`) and if Epic 7 was never built.

### Story 8.1: Bundle the author's sample clips

As the examiner,
I want ready-made swing clips in the repository,
So that I can get a complete result without filming a swing myself.

**Slice:** repo level `samples/` (clips + `samples/README.md`), `.gitignore`, `.gitattributes` (only if LFS), `docker-compose.yml` (verify mount); backend `app/modules/system/` (startup sample check); tests `backend/tests/system/`
**Requirements:** FR-15, NFR-4, NFR-8, AR-33, AR-3 (`APP_ENV`)

**Acceptance Criteria:**

**Given** the author's own down-the-line, right-handed swing clips
**When** the samples are added
**Then** `samples/` contains `ee-01.mp4` (one swing, about 10 s, at most 15.0 s by `ffprobe`, filmed at 120 fps or higher) and one second clip whose `ffprobe` duration is between 14.0 and 15.0 s for the 15-s speed check, both mp4 or mov [FR-15, NFR-1] `[ASSUMPTION: two clips; the second clip's name is the author's choice]`
**And** every person visible in the clips is the author [NFR-8]

**Given** the samples are in place
**When** the author runs `cd backend; uv run aicoach-engine analyse ..\samples\ee-01.mp4 --out D:\tmp\ee-01`
**Then** the printed `AnalysisResult` is a result, not a rejection, with `main_finding` early extension as a verified fault, so the README demo shows a complete result (SM-4 data side) [FR-15]
**And** the second clip also produces a result, not a rejection

**Given** the samples are in place
**When** `samples/README.md` is read
**Then** it states that the clips show the author and that the author consents to publishing them in this repository [NFR-8, AR-33]
**And** for each clip it lists the file name, duration and fps (copied from the engine's `clip` output), the expected main finding in mock mode and the file's SHA-256

**Given** the total size of `samples/`
**When** it is about 20 MB or less
**Then** the clips are committed as plain Git files [AR-33]
**And** when it is larger, `.gitattributes` has `samples/*.mp4 filter=lfs diff=lfs merge=lfs -text` (and the same for `.mov` if used), the clips are committed through Git LFS, and `samples/README.md` records the measured size and the choice [AR-33]

**Given** LFS was chosen and a clone was made without Git LFS installed
**When** the examiner drops the pointer file `ee-01.mp4` on New swing
**Then** the upload is refused before analysis because `ffprobe` finds no video stream, and `samples/README.md` names `git lfs install` + `git lfs pull` as the fix [AR-20]

**Given** the `.gitignore` from the scaffold
**When** `git check-ignore -v samples/ee-01.mp4` and `git check-ignore -v data/x.mp4` are run
**Then** the sample is not ignored and the `data/` clip is ignored, and `git ls-files "*.mp4" "*.mov"` lists only paths under `samples/` [NFR-8, AR-36]

**Given** `docker compose up --build` is running
**When** `docker compose run --rm backend ls /app/samples` is run
**Then** it lists the sample clips (mounted read-only per the Compose file) [AR-33]

**Given** `APP_ENV=demo`
**When** the backend starts
**Then** it writes one structured log line listing the sample files found in `/app/samples`, or a warning line if none are found, and creates no user, clip or analysis row [AR-3] `[ASSUMPTION: "seeding of the sample clips" (setup-guide §3.1) means this check; no demo account or pre-loaded analysis, because no clip may be stored for a player without the library consent (FR-18) and the architecture review did not adopt demo accounts]`
**And** with `APP_ENV=local` the check is skipped
**And** a test starts the app with each value and asserts the row counts in `users`, `clips` and `analyses` are unchanged

### Story 8.2: Write the README so the examiner can run AIcoach

As the examiner,
I want a README that takes me from a fresh clone to a complete result with no keys or paid accounts,
So that I can assess AIcoach on an ordinary laptop.

**Slice:** repo level `README.md`
**Requirements:** FR-15, NFR-4, SM-10, AR-5, AR-36 (README links), NFR-2

**Acceptance Criteria:**

**Given** the README
**When** the examiner reads its first section, "Run AIcoach (examiner, mock mode)"
**Then** it lists the prerequisites (Docker Desktop with Engine 29.x and Compose, Git, and Git LFS only if Story 8.1 chose LFS) and says no API keys, paid accounts or network access to a language model are needed [NFR-4, FR-15]
**And** it gives exactly these steps: clone the repo; `copy .env.example .env` (Windows) or `cp .env.example .env` (macOS/Linux) with no edits; `docker compose up --build`; open `http://localhost:8080`; create an account and tick the library consent box; choose "New swing"; drop `samples/ee-01.mp4` [UJ-5, SM-10]
**And** it says what the examiner should see: a verified fault with its measurement and confidence band, key frames, the fault chain, the template explanation with a feel cue, one drill and one mobility exercise, and the "Mock mode" label [FR-15, SM-10]

**Given** the README
**When** the examiner follows its links
**Then** one link opens setup-guide §6.1 "Demo / examiner (UJ-5, the README path)" and one opens §6.3 "Phone on the same Wi-Fi (NFR-2)" in `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md`, both as relative links that resolve on GitHub [AR-36]

**Given** the README's "Open it from a phone" section
**When** it is read
**Then** it gives: find the laptop IPv4 with `ipconfig` → "Wireless LAN adapter Wi-Fi"; run once in an administrator PowerShell `New-NetFirewallRule -DisplayName "AIcoach 8080" -Direction Inbound -LocalPort 8080 -Protocol TCP -Action Allow -Profile Private`; set the Wi-Fi profile to Private; open `http://<laptop-ip>:8080` on the phone; and the phone-hotspot workaround for client isolation [AR-5, NFR-2]
**And** it notes `DEV_LAN_ORIGIN` is needed only for `npm run dev`

**Given** the README's "Develop" section
**When** it is read
**Then** it gives the dev path of setup-guide §6.2 (`.env` with `localhost:5432`, a `DATA_DIR` outside the repo and the `host.docker.internal` upstreams; `docker compose up db proxy`; `uv run alembic upgrade head`; `uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`; `npm run dev`) and says to browse through `http://localhost:8080`, not port 3000 [AR-3]

**Given** the README's "Engine and evaluation" section
**When** it is read
**Then** it gives `uv run aicoach-engine analyse ..\samples\ee-01.mp4 --out D:\tmp\ee-01`, `uv run pytest` (and `-m pg`), the two `docker compose run --rm -v "${env:EVAL_DATA_DIR}:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split tuning|evaluation` commands and `docker compose run --rm backend aicoach-engine bench /app/samples/ee-01.mp4 --runs 5`, and states that `EVAL_DATA_DIR` is outside Git and must be backed up [AR-33]

**Given** the README's "Options" section
**When** it is read
**Then** it explains that setting `OPENROUTER_API_KEY` in `.env` switches to the real model (`LLM_MODE=auto`), that `.env` must never be committed, that `FEATURE_CHAT` may be `false` (then no chat appears) and that `FEATURE_HISTORY` defaults to `false` [AR-24, NFR-8]

**Given** the author's own laptop after `docker compose down -v`
**When** the author follows only the README's first section, word for word
**Then** a complete mock result appears, and any step that needed knowledge not in the README is fixed in the README before the story is done [SM-10, NFR-4]
**And** a phone on the same Wi-Fi opens `http://<laptop-ip>:8080` and reaches the sign-in page [NFR-2]

### Story 8.3: Automate the examiner path as the one Playwright smoke test

As the author,
I want UJ-5 to run as one automated browser test in mock mode,
So that I know the examiner path still works after every change in the final week.

**Slice:** frontend `frontend/e2e/uj5-smoke.spec.ts`, `frontend/playwright.config.ts`, `frontend/package.json` (script); `README.md` (test command)
**Requirements:** AR-32, SM-10, SM-4, FR-15, NFR-4, AR-24

**Acceptance Criteria:**

**Given** the stack is started with `docker compose up --build` from a `.env` copied unchanged from `.env.example` (mock mode, no key)
**When** the author runs `cd frontend; npx playwright install chromium; npm run test:e2e` `[ASSUMPTION: script name test:e2e; base URL from PLAYWRIGHT_BASE_URL, default http://localhost:8080]`
**Then** exactly one spec runs: it opens `/`, creates an account with a unique email, ticks the consent box, lands on New swing, sets `../samples/ee-01.mp4` on the drop zone's file input, and waits for the step log to reach "5 of 5" with a 180 s timeout [AR-32, NFR-1]
**And** it asserts the result shows "Verified fault" with the fault name, a "confidence: high|medium|low" band, at least one key frame whose alt text contains the event time, a "Likely cause" chain link, a drill and a mobility exercise with the notice "Generic guidance, not medical advice — see a physiotherapist if you feel pain.", the "Read my full explanation" row, "In your swing library", and the "Mock mode" label [SM-4, SM-10, FR-15]

**Given** `GET /api/config` returns `chat_enabled: true`
**When** the test reaches the result
**Then** it sends the first suggested prompt and asserts a coach answer appears with a "Based on:" footnote (a fixed mock answer) [FR-15, UJ-5 step 5]

**Given** `FEATURE_CHAT=false` (or Epic 6 never shipped) and the stack restarted
**When** the same test runs
**Then** it passes, asserting there is no composer and no "Ask the coach" chip, and does not fail on the missing chat [AR-24]
**And** the result of a run with chat on and a run with chat off are both recorded in the story's dev notes

**Given** `FEATURE_HISTORY` is `true`, `false`, or the history slice was never built
**When** the test runs
**Then** its outcome does not change; the test touches no history UI

**Given** the analysis ends in a rejection or `failed`
**When** the test waits for the result
**Then** it fails at once with a message naming the state ("Cannot analyse" or "Not analysed"), not after a timeout

**Given** the test has finished, pass or fail
**When** cleanup runs
**Then** it deletes the test account with `DELETE /api/me` (header `X-Requested-With: aicoach`) so repeated runs do not fill the database or the swing library `[ASSUMPTION: cleanup through the API]`

**Given** the repository
**When** `frontend/e2e/` is listed
**Then** it holds this single spec only, and the README's test section gives the commands above [AR-32]

### Story 8.4: Run the evaluation set and record SM-1 to SM-6

As the author,
I want to run the held-back evaluation set once in the backend container and record the report,
So that the course report has honest detection numbers that were never used for tuning.

**Slice:** repo level `docs/evaluation/` (report + summary) `[ASSUMPTION: location]`; `config/rules.yaml` (fault `status` only, if the FR-9 fallback applies); `eval/labels.yaml` read only; `samples/README.md` and `frontend/e2e/uj5-smoke.spec.ts` only if the fallback changes the sample's outcome
**Requirements:** SM-1, SM-2, SM-3, SM-4, SM-5, SM-6, FR-9, AR-33, AR-36, NFR-3

**Acceptance Criteria:**

**Given** `config/rules.yaml` with thresholds frozen after tuning, `eval/labels.yaml` with the `evaluation` split, and `EVAL_DATA_DIR` holding those clips
**When** the author runs `docker compose run --rm -v "${env:EVAL_DATA_DIR}:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split evaluation`
**Then** the report covers SM-1 to SM-6 with counts per item and records `rules_hash` and `pose_backend` [AR-33, SM-1–SM-6]
**And** it is saved verbatim under `docs/evaluation/` with the run date and the Git commit hash, plus a short summary for the course report

**Given** the report
**When** SM-1 is read
**Then** each verified fault shows detected / total evaluation clips, passes at 75 % or more with at least 4 clips, and is marked "not testable (n clips)" with fewer than 4 [SM-1]
**And** possible faults are not counted as reported faults in SM-1 to SM-3 [FR-9]

**Given** the report
**When** SM-2, SM-3, SM-5 and SM-6 are read
**Then** SM-2 shows "No verified fault found" count on the clean clips (pass: at least 2 of at least 3) [SM-2]
**And** SM-3 shows that none of the three faults was reported on the clips outside the three, and that any observation is labelled unverified [SM-3]
**And** SM-5 compares how often "high" and "low" verified faults are correct when each band has at least 3, else reports the counts descriptively [SM-5]
**And** SM-6 shows a face-on clip and an out-of-frame clip each ending in a rejection with reasons and filming tips (`reasons` with `guide_step`), or "not tested" if the evaluation split has no such clip [SM-6] `[ASSUMPTION: the face-on and out-of-frame clips are labelled in the evaluation split]`

**Given** the clear early-extension evaluation clip
**When** SM-4 is assessed
**Then** the summary records the engine's fault, measurement, band, chain, key frame, drill and mobility exercise from the report, and cites the Story 8.3 smoke test for the explanation part (the engine produces no explanation) [SM-4]

**Given** the evaluation run is done
**When** `git diff` is taken on `config/rules.yaml` after the run
**Then** no threshold, unit or measurement changes; only the FR-9 `status` edit below is allowed, and the over the top vs sway choice is not revisited [FR-9, AD-24]
**And** the tuning tools still refuse `--split evaluation` [AR-33]

**Given** two of the three active faults fail SM-1
**When** the FR-9 fallback is applied
**Then** those two faults get `status: possible_only` in `config/rules.yaml` and nothing else changes [FR-9]
**And** `uv run pytest` passes, the summary documents the shortfall (which faults, their detection rates, the `rules_hash` before and after) for the course report, and the SM figures reported are those of the run before the edit
**And** if early extension is one of the demoted faults, the expected outcome in `samples/README.md` and the smoke test's assertions are updated to the new outcome and the smoke test passes again

**Given** exactly one active fault fails SM-1
**When** the result is recorded
**Then** the shortfall is documented in the summary and no `status` is changed `[ASSUMPTION: the PRD fallback names only the two-fault case]`

### Story 8.5: Measure speed on the target laptop and check grounding against the real model

As the author,
I want the NFR-1 timing measured on my target laptop and the grounding checks run against the real model when I have a key,
So that the course report states real speed and grounding results.

**Slice:** repo level `docs/evaluation/` (bench and grounding records); no code changes expected
**Requirements:** NFR-1, SM-8, SM-7, SM-13, NFR-10, AR-36

**Acceptance Criteria:**

**Given** the target laptop with the Compose images built and no other heavy load
**When** the author runs `docker compose run --rm backend aicoach-engine bench /app/samples/ee-01.mp4 --runs 5` and the same command on the 14–15 s sample
**Then** the median of 5 runs is recorded for each clip, with the laptop's CPU, RAM, OS, `pose_backend` and the commit hash [NFR-1, SM-8]
**And** the 10 s clip passes under 120 s and the 15 s clip under 180 s [NFR-1]

**Given** NFR-1 is defined as `finished_at − started_at` including the mock explanation and excluding upload, queue and transcode
**When** the author uploads each sample once through the app in mock mode
**Then** that span (from the analysis row or `step_timings`) is recorded next to the bench median, so the bench is cross-checked against the NFR-1 definition [NFR-1]

**Given** a clip misses its limit
**When** the result is recorded
**Then** the measured medians are recorded as "not met" with the numbers, and no threshold or evaluation result is changed to make it pass `[ASSUMPTION: a miss is documented, not hidden]`

**Given** mock mode (no key)
**When** `cd backend; uv run pytest` runs
**Then** the SM-7 explanation grounding tests and, if chat is shipped, the SM-13 chat grounding tests pass on the template and fixed mock outputs [SM-7, SM-13]

**Given** an `OPENROUTER_API_KEY` set only in the local `.env` or the shell and `LLM_MODE=auto`
**When** the author runs the SM-7 and SM-13 fixed-input suites built in Epics 4 and 6 against the real model `[ASSUMPTION: the suites can be pointed at the real adapter as built in those epics]`
**Then** pass or fail per fixed input is recorded with the `OPENROUTER_MODEL` name and the logged tokens and cost per call (NOK via `AI_USD_NOK`) [SM-7, SM-13, NFR-10]
**And** after the run `git status` shows no `.env` and the key appears in no tracked file [NFR-8]

**Given** no key is configured
**When** the record is written
**Then** SM-7 and SM-13 are recorded as "mock mode only; real model not run", which is not a failure [SM-7]

**Given** `FEATURE_CHAT=false` at the 2026-12-08 checkpoint or Epic 6 not shipped
**When** the record is written
**Then** SM-13 is recorded as "not applicable: chat cut", and SM-7 is still run [SM-13, AR-24]

### Story 8.6: Hand in: clean-machine run and the checklist

As the examiner,
I want the handed-in repository to start cleanly on a machine that has never run it and to contain no clips or secrets beyond the samples,
So that I can run and assess it exactly as the README says.

**Slice:** repo level `README.md` (Licences and Next phase sections), `.env.example`, `docs/evaluation/` (results table); backend `backend/tests/test_env_example.py` `[ASSUMPTION: automated check]`
**Requirements:** AR-36, SM-10, NFR-4, NFR-7, NFR-8, SM-9, SM-11, SM-12, SM-1–SM-13 (summary)

**Acceptance Criteria:**

**Given** a machine that has never built AIcoach `[ASSUMPTION: if no second machine is available, the target laptop after removing all AIcoach containers, images, volumes and build cache and cloning into a new folder]`
**When** the author clones the hand-in commit, runs `copy .env.example .env` with no edits and `docker compose up --build`, and follows only the README
**Then** a complete result appears in mock mode for `samples/ee-01.mp4` [SM-10, NFR-4, FR-15]
**And** the Playwright smoke test from Story 8.3 passes against that stack
**And** the date, machine, OS and commit hash are recorded in `docs/evaluation/`

**Given** the hand-in commit
**When** `git ls-files "*.mp4" "*.mov"` is run
**Then** it lists only paths under `samples/` [AR-36, NFR-8]

**Given** `.env.example`
**When** `uv run pytest backend/tests/test_env_example.py` runs
**Then** every variable from setup-guide §3 and every field of the app settings has a key in `.env.example` with a safe default, `JWT_SECRET` and `OPENROUTER_API_KEY` are empty, `LLM_MODE=auto`, `EVENT_DETECTOR=wrist`, `FEATURE_HISTORY=false`, and `FEATURE_CHAT` matches the 2026-12-08 decision [AR-36, AR-4, NFR-8]
**And** `git log -p --all` contains no OpenRouter key string `[ASSUMPTION: checked by searching for the key prefix sk-or-]`

**Given** the README's "Licences" section
**When** it is read
**Then** it lists the bundled pose backend and model files with their licences as recorded in `backend/models/MANIFEST.yaml`, states that YOLO-pose is not used, lists SwingNet (CC BY-NC 4.0, off by default via `EVENT_DETECTOR=wrist`) for removal before a paid launch, and lists FFmpeg/x264 (GPL, used as a separate CLI) and, if RTMPose was chosen, the RTMPose body7 weights for licence review before a paid launch [NFR-7]

**Given** the README
**When** the hand-in checklist is ticked
**Then** it links setup-guide §6.1 and §6.3 [AR-36] and has a one-line Next phase pointer to technology.md §5–§8 for public hosting (setup-guide §9)

**Given** the hand-in commit
**When** `uv run pytest`, `uv run pytest -m pg`, the Vitest suite, ESLint and the Playwright smoke test run
**Then** all pass, and the isolation tests (SM-9) and the swing library retention tests (SM-11) from Epic 5 are named in the record with their pass status [SM-9, SM-11]

**Given** `docs/evaluation/` after Stories 8.3–8.5 and this story
**When** the results table is completed
**Then** SM-1 to SM-13 each have one status (pass, fail, not testable, not applicable or not built) and a pointer to their evidence: SM-1–SM-6 from Story 8.4, SM-4's explanation part and SM-10 from Stories 8.3 and 8.6, SM-7, SM-8 and SM-13 from Story 8.5, SM-9 and SM-11 from this story [AR-36]
**And** SM-12 is "pass" with the Epic 7 tests named if `FEATURE_HISTORY` shipped, otherwise "not built (P3 stretch)" [SM-12]
**And** re-checking the competitive claims (PRD OQ5) is not part of this story
