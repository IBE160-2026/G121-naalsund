---
title: 'Story 3.5: Watch the coach analyse my swing in its thread'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: 'b0450fa9dfac5779166ed5f849f2ab9d744e0d68'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred:
  - summary: >-
      No SwingThread test pins that a signed-out 401 during polling shows no load-failure or network line.
    evidence: |-
      SwingThread.tsx guards with `!isSignedOutError(query.error)`; no test replies 401 to the thread. The global unauthorized handler redirects anyway, so the risk is a brief flash of wrong copy if the guard is removed.
    location: >-
      frontend/src/modules/upload/SwingThread.tsx
    severity: low
---

<intent-contract>

## Intent

**Problem:** A player who sent a clip has no page that shows their analysis: `GET /api/analyses/{id}` exists (3.3/3.4) but there is no `/swing/{analysisId}` thread, no shared conversation components, and the read model has no server-side `slow` flag.

**Approach:** Add `slow` to the analysis view (server clock, `SLOW_ANALYSIS_SECONDS`), create `src/shared/conversation/` (coach message, player message, typing indicator, polite announcer), and build the thread view and step log in a new `src/modules/upload/` slice, mounted at `src/app/(app)/swing/[analysisId]/page.tsx`, polling the view about once a second via TanStack Query until a terminal status.

## Boundaries & Constraints

**Always:**
- Step states come only from `progress.steps`; fps only from the view's `fps` (never computed, never shown before the server reports it); `slow` only from the server.
- Polling: `refetchInterval` 1000 ms while the last known status is `queued`/`running`, `false` otherwise (also while there is no data yet). Errors keep the last data on screen.
- Copy exactly as written: request line "Ready when you are. Send me one swing, filmed down the line, from behind." (mockup 02-upload); fps line "Got it — a clean down-the-line clip at {fps} fps. Watching now." (`Math.round(fps)`); slow line "This is taking longer than it should. I'm still watching."; typing "Coach is watching your swing…"; network "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop." + "Try again"; load failure via shared `LoadFailed`; step names Pose · Swing events · Measurements · Rule table · Explanation; progress "n of 5" (n = steps with state `done`). Module copy lives in `src/modules/upload/copy.ts`.
- Player meta "You · HH:MM"; coach meta "Coach" (italic, Newsreader) + local "HH:MM" (24 h, zero-padded). Times: request and clip echo = `created_at`; fps line and slow line = `started_at` (fallback `created_at`).
- Clip echo: file name and length "3.8 s" (`duration_ms/1000`, one decimal) in mono meta; never fps. When `clip` is null the echo is omitted.
- Dashed `Placeholder`s in the final positions before the first response; no spinner anywhere. Tokens/utility classes only (style-rules test).
- `shared/conversation/` imports no slice and no `src/app`; the upload slice is consumed only through `@/modules/upload` (index). Generated API types only (`npm run gen:api`), no hand-written domain types.
- Live announcements go through one visually hidden polite region (`role="status"`, `aria-live="polite"`) and never move focus; nothing is announced for the state already present on first load.
- Phone (<768 px): one column, 20 px gutter (shell's `px-gutter-mobile`), no horizontal scroll, Epic 1 top bar via `PageHeader` registration.

**Never:**
- No upload UI, drop zone or `/swing/new` change (3.6); no Evidence panel/drawer/tray or chip (3.7); no rejection rows, verdict summary, collapsed pill or Try again for a failed analysis (3.8/3.9); no composer (3.8 adds the disabled line); no thumbnail image (no endpoint yet; the echo has no thumbnail in this story).
- No client clock logic for slow or step inference; no new env variable (`SLOW_ANALYSIS_SECONDS` exists); no change to `.env`.
- No edits to PRD/UX docs; no `sprint-status.yaml` edits.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Queued thread | own analysis, `queued`, 5 pending | request line, clip echo, step log "0 of 5" all pending circles, typing indicator; polls every ~1 s | — |
| Running, Pose done | `running`, pose done ("Read 300 frames…"), events running, `fps: 119.6` | fps line with "120 fps" once; pose green check + detail; events clay partial ring; "1 of 5"; announcer "Pose done. 1 of 5." | — |
| Stopped / skipped | pose `stopped`, rest `skipped` | pose ink-2 ring + ×; skipped drawn as pending | — |
| Slow | `running`, `now − started_at ≥ 180 s` | backend `slow: true`; thread adds the slow line once below the step log; typing indicator stays; no button | — |
| Not slow | `queued`, or `running` < 180 s, or terminal | `slow: false` | — |
| Terminal | `result`/`rejection`/`failed` | polling stops; step log shows final states; no typing indicator (outcome UI is 3.8/3.9) | — |
| Not found | unknown ID, another player's ID | "This analysis doesn't exist or isn't yours." + "Go to your swings" (root not-found view via `notFoundOnApi404`) | non-UUID `analysisId` → `notFound()` in the route before any fetch |
| First load fails | 5xx / network, no data | dashed placeholders replaced by `LoadFailed` ("Couldn't load this. Try again."); Try again refetches | — |
| Poll fails twice | data shown, network drops | last state stays; inline network line + "Try again" under the step log area; polling continues; line clears on the next success | provider retries once, so the query errors only after two failed requests |

</intent-contract>

## Code Map

- `backend/app/modules/swings/analysis/schemas.py` -- `AnalysisView`: add `slow: bool` (documented: server clock, running only).
- `backend/app/modules/swings/analysis/service.py:get_analysis_view` -- compute `slow = status == "running" and started_at is not None and now - started_at >= timedelta(seconds=get_settings().SLOW_ANALYSIS_SECONDS)`; `now = datetime.now(UTC)`; handle a naive `started_at` from SQLite (treat as UTC). Also used by `retry_analysis` (returns the view).
- `backend/app/core/settings.py:46` -- `SLOW_ANALYSIS_SECONDS: int = 180` already exists (and in `.env.example`).
- `backend/tests/test_analysis_read.py` -- `_upload`, `_set` helpers; contract test at ~:189 has the exact `AnalysisView` property set (add `slow`).
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate (`cd backend; uv run python -m app.export_openapi`, then `cd frontend; npm run gen:api`); `schema-fresh.test.ts` guards it.
- `frontend/src/shared/api/queryKeys.ts` -- add `analysis: (id: string) => ["analysis", id] as const`; `index.ts` -- export `AnalysisView`, `StepProgress` types from `components["schemas"]`.
- `frontend/src/shared/api/client.ts` -- `apiGet("/api/analyses/{analysis_id}", { params, signal })`; `ApiError` (status/code); network failure throws non-`ApiError` (`TypeError`).
- `frontend/src/app/providers.tsx:shouldRetry` -- one retry for network/5xx, none for 4xx (gives "next poll also fails").
- `frontend/src/shared/layout/notFound.ts` -- `notFoundOnApi404(error)`; root `src/app/not-found.tsx` renders `NotFoundView` (copy + `/library` link).
- `frontend/src/shared/layout/CoachMark.tsx` (size 28), `PageHeader.tsx` (registers phone top-bar title/meta), `AppShell.tsx` (owns `<main>`; content column is `max-w-thread-width`, so pages must not render their own `<main>`).
- `frontend/src/shared/ui/` -- `Placeholder`, `LoadFailed`/`LOAD_FAILED_COPY`, `InlineMessage` (role=alert), `Button` (variant `secondary`).
- `frontend/src/app/globals.css` -- tokens: `type-coach-body`, `type-coach-name`, `type-step-name`, `type-meta`, `type-mono-meta`, colours `clay`, `confidence-high`, `hairline`, `ink`, `ink-2`, `card`, `paper-2`, `on-confidence`.
- `frontend/src/app/(app)/account/page.tsx` -- route pattern (`metadata`, `export const instant = false`).
- `frontend/src/app/guide/[slug]/page.tsx` -- dynamic `params: Promise<{…}>` pattern.
- `frontend/src/modules/account/AccountPage.test.tsx` -- test pattern: stub `fetch`, own `QueryClient`, mock `next/navigation`.
- `frontend/src/eslint-boundaries.test.ts`, `src/style-rules.test.ts` -- must stay green.
- Mockup `docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/mockups/02-upload.svg` (analysing frame) -- visual reference for the step log and messages.

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/swings/analysis/schemas.py`, `service.py` -- add and compute `slow` -- AR-20/UX-DR33 server clock.
- `backend/tests/test_analysis_read.py` -- tests: queued → false; running with `started_at` 179 s ago → false, 180 s+ → true; terminal with old `started_at` → false; contract set includes `slow` -- I/O rows Slow/Not slow.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `queryKeys.ts`, `index.ts` -- regenerate and expose types/key.
- `frontend/src/shared/conversation/{CoachMessage,PlayerMessage,TypingIndicator,PoliteAnnouncer,index}.tsx` -- CoachMessage (mark + italic "Coach" + time, Newsreader body, no bubble, `children` body); PlayerMessage (right-aligned ink bubble `max-w-[384px]`, meta "You · time" above; `echo={{fileName, durationMs}}` variant renders name + "n.n s" in mono); TypingIndicator (mark + three ink-2 dots `aria-hidden` + italic text, static, not in a live region); PoliteAnnouncer (visually hidden `role="status"` that renders the latest message) -- UX-DR8/9/49, shared across 3.6/3.8/3.9.
- `frontend/src/shared/conversation/conversation.test.tsx` -- renders each piece; echo shows name + "3.8 s" and no "fps".
- `frontend/src/modules/upload/copy.ts`, `format.ts` (HH:MM, seconds), `stepLog.ts` -- pure: `STEP_NAMES` by `StepId`; `circleFor(state)` → `done|running|pending|stopped` (skipped → pending); `doneCount(steps)`; `stepAnnouncements(prev, next)` → e.g. `["Pose done. 1 of 5."]` for running→done, `"Swing events started."` for →running, `"Pose stopped."` for →stopped, none for skipped/unchanged/first load; `fpsLine(fps|null)` → string|null.
- `frontend/src/modules/upload/stepLog.test.ts` -- each of the five states, "n of 5", announcements once, fps-line rule (null → no line; 119.6 → "120 fps").
- `frontend/src/modules/upload/useAnalysis.ts` -- `useQuery` with key `queryKeys.analysis(id)`, `apiGet`, `refetchInterval` per Boundaries.
- `frontend/src/modules/upload/StepLog.tsx` -- card: five rows, 10 px circles joined by a vertical hairline, step name `type-step-name`, mono detail right-aligned (`truncate`/wrap safely on phone), 4 px clay progress bar (width n/5) + "n of 5" mono; `role="list"`; each circle has an sr-only state word.
- `frontend/src/modules/upload/SwingThread.tsx` + `index.ts` -- `SwingThread({ analysisId })`: PageHeader (title = `created_at` as "Fri 4 Dec 2026", meta "Analysing…" while queued/running), thread order: request coach line → clip echo → fps line (when fps) → StepLog → slow line (when `slow` and running) → TypingIndicator (queued/running) → error line; placeholders while pending; `notFoundOnApi404` on error; `LoadFailed` without data; network `InlineMessage` + secondary "Try again" (`refetch`) with data; PoliteAnnouncer fed from step diffs, fps line and slow line (each once, via effects comparing previous view).
- `frontend/src/modules/upload/SwingThread.test.tsx` -- fetch-stubbed: queued render; Pose-done poll shows fps line once and announcement; slow line; terminal stops polling (fake timers or call count); 404 calls `notFound` (mock `next/navigation`); first-load failure shows "Couldn't load this. Try again."; two failed polls keep last state + network line, success clears it.
- `frontend/src/app/(app)/swing/[analysisId]/page.tsx` -- route: `instant = false`, metadata title "Swing · AIcoach", UUID regex check → `notFound()`, renders `<SwingThread analysisId={…} />`.

**Acceptance Criteria:**
- Given `shared/conversation/`, when ESLint runs, then it imports no slice and `npm test` (eslint + vitest) passes.
- Given a signed-in player at `/swing/{id}` for their queued/running analysis in a browser, when the page loads, then the request line, clip echo (name + length), step log and "Coach is watching your swing…" are visible and network requests to `/api/analyses/{id}` repeat about once a second until a terminal status.
- Given the analysis reaches a terminal status, when the next poll returns it, then no further `/api/analyses/{id}` requests are made.
- Given the player navigates away and reopens the URL, when it loads, then the thread shows the server's current state with no announcement replay.
- Given a 390×844 viewport, when the thread renders, then the top bar shows and `document.documentElement.scrollWidth <= 390`.

## Design Notes

- **Page header.** The mockup's analysing header is a date title plus a status meta; the AC does not fix it, so the conservative reading is `PageHeader` with the `created_at` date as title and "Analysing…" meta while queued/running (none otherwise; 3.8 owns outcome headers). It also feeds the phone top bar.
- **"Next poll also fails".** The app's `shouldRetry` already retries network/5xx once, so a query error surfaces only after two consecutive failed requests; no extra counter is needed. Network = a non-`ApiError` failure or an `ApiError` with status 502/503/504 (Caddy with the backend down); any other error while data is shown displays `LoadFailed` under the step log instead (the last state stays).
- **Not found.** `notFoundOnApi404` (Epic 1, built for later slices) renders the root not-found view with HTTP 404. A malformed ID would be a backend 422, so the route rejects non-UUIDs itself.
- **Announcements.** A single hidden polite region avoids re-announcing static thread text on load; coach lines that arrive later (fps, slow) are announced through it once.
- **No thumbnail.** No frame endpoint exists before Epic 5; the echo shows name + length only (3.6 adds a local first-frame thumbnail during upload).

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval skipped).
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `cd frontend; npm run gen:api; npm test; npx tsc --noEmit; npm run build` -- expected: clean, schema fresh.

**Browser check (D12, story key `3-5-watch-coach-analyse-swing-in-thread`):**
- Start: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR` in a scratch folder; `npm run dev` in `frontend`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=3-5`, 1344×900: sign up a `d12-35-…@example.com` account; upload a tuning clip (read only, `EVAL_DATA_DIR/tuning/...`) via a page file input + `fetch('/api/clips')` → 201; open `/swing/{analysis_id}`; snapshot shows the request line, clip echo with file name and "n.n s", step log rows filling with "n of 5", the fps line after Pose, typing indicator; screenshot mid-run. Wait for terminal; confirm polling stopped (network list) and typing indicator gone. Reload: state rebuilt. Open `/swing/00000000-0000-0000-0000-000000000000` → not-found copy + link. Console: no app errors.
- 390×844: thread one column, no horizontal scroll; screenshot.
- Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/3-5-watch-coach-analyse-swing-in-thread/`.
- Clean up: `playwright-cli -s=3-5 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).

**Manual checks (D2):**
- Remove the test account from the dev database; the slow line after 180 s with a real slow run (only unit-tested with a backdated `started_at`); screen-reader listening to the step announcements; phone on the Wi-Fi.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 29 findings — high 0, medium 2, low 16, false 11, maybe-false 0
- findings:
  - `[false]` `[reject]` (blind) `SLOW_ANALYSIS_SECONDS` used but not added — it exists at `backend/app/core/settings.py:46` and in `.env.example`.
  - `[low]` `[patch]` (blind) 179 s boundary test has a 1 s margin and hard-codes the threshold — test now reads `get_settings().SLOW_ANALYSIS_SECONDS` and checks threshold−5 / threshold / threshold+720.
  - `[false]` `[reject]` (blind) production retry policy unset (TanStack default 3 retries) — `providers.tsx` sets `retry: shouldRetry` (one retry for network/5xx) on the app's only QueryClient.
  - `[low]` `[reject]` (blind) fps and slow coach lines are stamped with `started_at`, not the moment they appeared — as specified; the view has no per-event timestamp, and a correct time needs new client state or a backend field; cosmetic.
  - `[low]` `[reject]` (blind) slow line disappears at a terminal status — spec'd (`slow` and running); Story 3.8 folds the analysing exchange into the collapsed line on the outcome anyway.
  - `[low]` `[patch]` (blind) skipped steps read as "not started" to screen readers — sr-only word is now "skipped" (circle still drawn as pending); test added.
  - `[false]` `[reject]` (blind) any non-`ApiError` (parse errors, schema mismatches) shown as network failure — `apiRequest` wraps non-JSON and non-envelope bodies as `ApiError(unknown_error)`; only fetch rejections reach the thread as non-`ApiError`.
  - `[low]` `[patch]` (blind) untested branches (502/503/504, non-network failure with data, pollInterval, 401) — tests added for 502 after data (network line, no LoadFailed) and 500 after data (LoadFailed, state kept); 401 deferred (see VG2); pollInterval is exercised through the polling tests.
  - `[low]` `[patch]` (blind) `page.test.tsx` unstubs `fetch` only on pass — moved to `afterEach`.
  - `[false]` `[reject]` (blind) two fps fields can disagree — `get_analysis_view` derives `view.fps` from `progress.fps` (or the stored result); the 119.6/120 split is test fixture data only (pre-existing 3.3 contract).
  - `[false]` `[reject]` (blind) polling has no upper bound — the worker's `ANALYSIS_TIMEOUT_SECONDS` (600) ends every run as `failed`, which stops polling; UX-DR33 says no action is offered while slow.
  - `[low]` `[reject]` (blind) naming: `StepLogCard.tsx` exports `StepLog`, `format.ts` re-exports `clipLength` as `seconds` — the file name avoids a case-insensitive clash with `stepLog.ts` on Windows; the alias is test-only; no named harm.
  - `[low]` `[reject]` (blind) screenshot set lacks slow, network and rejection states — D12 asks for 1–3 key states; those states are covered by Vitest and cannot be produced by the mock run on demand.
  - `[false]` `[reject]` (intent) circles are 20 px, story says "10px" — the mockup `02-upload.svg` draws the step circles with `r="10"`; the implementation matches the mockup geometry DESIGN.md points to.
  - `[low]` `[reject]` (intent) detail right-aligned only from `md`; on phones it stacks under the name — deliberate so long mono details never cause horizontal scroll (the phone AC); right-aligned at desktop as specified.
  - `[low]` `[patch]` (intent) step-log comments cite UX-DR33 instead of UX-DR32 — labels corrected.
  - `[false]` `[reject]` (intent) "next poll also fails" realised as one poll plus its retry — the app's `shouldRetry` makes two consecutive failed requests before the error surfaces, which is the observable behaviour the AC describes (recorded in Design Notes).
  - `[false]` `[reject]` (intent) polling/reopen/phone only tested in jsdom — the D12 browser check ran against the real stack (polling cadence, stop at terminal, reload, phone width, not-found copy).
  - `[false]` `[reject]` (intent) not-found copy not tested on the rendered page — verified in the browser check for `/swing/00000000-…` and `/swing/abc`; `NotFoundView` copy is pinned by Epic 1 tests.
  - `[medium]` `[patch]` (edge) remount within the cache window announces progress made while away — `useAnnouncement` now treats the first view fetched after mount as the baseline (`isFetchedAfterMount`); test seeds the cache with an older view and asserts no announcement.
  - `[low]` `[reject]` (edge) slow line stamped with `started_at` — same as the blind finding above; cosmetic.
  - `[false]` `[reject]` (edge) 200 with empty body leaves placeholders forever — `GET /api/analyses/{id}` always returns a JSON `AnalysisView` on 200.
  - `[false]` `[reject]` (edge) progress bar overflows with more than 5 done steps — the backend always writes exactly five steps (`initial_progress`, contract test).
  - `[low]` `[patch]` (edge) `page.test.tsx` stub leak — same fix as above (`afterEach`).
  - `[low]` `[patch]` (edge) slow-threshold test flaky / hard-coded — same fix as above.
  - `[low]` `[reject]` (edge) claim: file is `StepLogCard.tsx` and circles 20 px, not as spec — circle size matches the mockup (see intent row); the file rename avoids the Windows case clash; no behaviour impact.
  - `[medium]` `[patch]` (edge) claim: reopen replays announcements — same root cause and fix as the remount row above.
  - `[low]` `[patch]` (verification-gap) 502/503/504 network branch untested — 502-after-data test added.
  - `[low]` `[defer]` (verification-gap) signed-out 401 during polling untested — filed disposition defer; the redirect happens anyway; recorded in `deferred`.

## Verification Result

- Backend `uv run pytest -q`: 976 passed, 34 skipped before review; rerun after patches (see Auto Run Result). `uv run lint-imports`: 4 kept, 0 broken.
- Frontend after patches: `npm run gen:api` (schema fresh), `npm test` (ESLint + 569 Vitest tests, 37 files) passed; `npx tsc --noEmit` clean; `npm run build` compiled.
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams; uvicorn with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR` in a scratch folder; `npm run dev`), `playwright-cli -s=3-5`:
  - 1344×900: signed up a `d12-35-…@example.com` account, uploaded tuning clips (read only) → 201, opened `/swing/{id}`: request line, clip echo (file name + "1.9 s"), fps line "Got it — a clean down-the-line clip at 120 fps. Watching now." after Pose, step log filling with "n of 5", typing indicator, header "Analysing…". Polling about once a second during the run, none after the terminal status; typing indicator gone. Reload rebuilt the thread with nothing announced. `/swing/00000000-0000-0000-0000-000000000000` and `/swing/abc` → "This analysis doesn't exist or isn't yours." + link to `/library`. Console: no app errors.
  - 390×844: top bar shown, one column, no horizontal scroll.
  - The check caught a 64 px typing pill (`h-8` is 64 px in this spacing scale); fixed to 32 px.
  - Screenshots: [desktop analysing](screenshots/3-5-watch-coach-analyse-swing-in-thread/desktop-analysing.png), [desktop finished](screenshots/3-5-watch-coach-analyse-swing-in-thread/desktop-finished.png), [phone analysing](screenshots/3-5-watch-coach-analyse-swing-in-thread/phone-analysing.png).
  - Cleaned up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop` (no `down -v`).
- The review patches change tests, an a11y word and announcement timing only; the browser check was not rerun after them.

**Manual checks pending (D2):** remove the test account `d12-35-…@example.com` (and its analyses) from the dev database; see the slow line after 180 s in a real slow run (only tested with a backdated `started_at`); listen to the step announcements with a screen reader; open a thread on a real phone on the same Wi-Fi. Recorded in `manual-checks.md`.

## Auto Run Result

Status: done
Blocking condition: none

**Summary:** `/swing/{analysisId}` is now the swing thread: the coach's request line, the clip echo (file name + length, never fps), the fps coach line once Pose reports it, a five-row step log with status circles and "n of 5", the slow line when the server says `slow`, and "Coach is watching your swing…" while queued/running. It polls `GET /api/analyses/{id}` about once a second via TanStack Query and stops at a terminal status; dashed placeholders before the first response; "Couldn't load this. Try again." on a first-load failure; the network line + "Try again" when polls keep failing (last state kept); the not-found view for unknown/other players' or malformed IDs. Step changes, the fps line and the slow line are announced once through one hidden polite region, never on first load or reopen. The backend view gains `slow` (server clock, running ≥ `SLOW_ANALYSIS_SECONDS`).

**Files changed:**
- `backend/app/modules/swings/analysis/schemas.py`, `service.py` -- `slow` on `AnalysisView`, computed by the server clock.
- `backend/tests/test_analysis_read.py` -- slow threshold tests; contract includes `slow`.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `queryKeys.ts`, `index.ts` -- regenerated contract, `analysis` query key, `AnalysisView`/`StepProgress` types.
- `frontend/src/shared/conversation/*` -- new shared coach message, player message (clip echo), typing indicator, polite announcer, copy, tests.
- `frontend/src/modules/upload/*` -- new slice: copy, formats, pure step-log rules, polling hook, `StepLogCard.tsx` (`StepLog`), `SwingThread.tsx`, tests.
- `frontend/src/app/(app)/swing/[analysisId]/page.tsx` + test -- route with UUID check.
- `docs/_bmad-output/implementation-artifacts/screenshots/3-5-watch-coach-analyse-swing-in-thread/*` -- D12 evidence.

**Deviations recorded:** step-log component file is `StepLogCard.tsx` (a `StepLog.tsx` collides with `stepLog.ts` on case-insensitive Windows); circles are 20 px across, matching the mockup's `r="10"`; the loading title is "Swing" until the date arrives; when several steps finish in one poll the count rises per step in the announcement.

**Review findings:** 29 findings (high 0, medium 2, low 16, false 11). Patched: 1 medium entry (reopen replayed announcements) and low entries (slow-threshold test robustness, skipped sr word, 502/500-after-data tests, `afterEach` unstub, UX-DR32 labels). Deferred: 1 (401-while-polling test). Rejected: 11 false (see triage log refutations) and 8 low (coach-line timestamps ×2, slow line hidden at terminal, naming ×2, screenshot set, phone detail alignment) with reasons in the triage log.

**Follow-up review recommended:** false -- patched counts by verdict: high 0, medium 1, low 6 entries; no high patched and fewer than two medium entries.

**Verification:** backend `uv run pytest -q` 976 passed, 34 skipped (after patches); `lint-imports` 4 kept; frontend `npm run gen:api`, `npm test` (ESLint + 569 tests), `tsc --noEmit`, `npm run build` clean after patches; D12 browser check passed at 1344×900 and 390×844 (see Verification Result).

**Residual risks:** the slow line and network line are only exercised in unit tests (not producible on demand in the mock browser run); coach-line times use `started_at`; the browser check was not rerun after the review patches (test/a11y/announcement-timing changes only).
