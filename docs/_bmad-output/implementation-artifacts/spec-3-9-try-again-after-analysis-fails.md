---
title: 'Story 3.9: Try again after an analysis fails on our side'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: 'b14f453533080a308aad2241f168975d90958a81'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** A `failed` analysis on `/swing/{analysisId}` stops polling and shows only the step log: no message that the failure was ours, no way to re-run the stored clip (Story 3.4 built `POST /api/analyses/{id}/retry`), and nothing announced.

**Approach:** Add a failed outcome to `SwingThread` (upload slice): a coach message with the approved copy, "Try again" (only while `clip` is not null) and a dark "New swing" link. "Try again" calls the retry endpoint through a TanStack mutation; on `200` the returned `AnalysisView` replaces the cached view, so the step log resets, the typing indicator returns and polling resumes from the existing `refetchInterval`. Retry errors show one inline line under the actions.

## Boundaries & Constraints

**Always:**
- Copy verbatim (D1): coach message "Something went wrong on my side, not with your clip. Nothing was analysed."; buttons "Try again" (clay primary — the one primary on the page) and "New swing" (`buttonVariants({variant:"dark"})` on a `next/link` to `/swing/new`); 409 line "I can't run this clip again. Send it as a new swing."; network line = existing `UPLOAD_COPY.network` ("Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop.").
- Failed view: step log as the server sent it (running row already `stopped` by the worker/startup hook), no typing indicator, no polling (existing `pollInterval`), no reason rows, guide links, filming tips, verdict, band, "Film again" or composer.
- The failure is announced once in the existing polite region, only on a live transition (queued/running → failed), with the coach message text; never on reopen.
- Retry: `apiSend("post", "/api/analyses/{analysis_id}/retry", …)`; button disabled while pending (no double POST). Success → `queryClient.setQueryData(queryKeys.analysis(id), view)` and clear any retry error.
- Retry errors (shown only while the view is still `failed`, as `InlineMessage` under the action row):
  - network (`!(error instanceof ApiError)` or 502/503/504, i.e. existing `isNetworkError`) → network line; the view and the "Try again" button stay unchanged.
  - `409 retry_not_allowed` → the 409 line, "Try again" hidden, then the analysis query is invalidated so the thread shows the server's current state.
  - `404` → `notFoundOnApi404` (not-found page); `401` → the global signed-out handler.
  - any other error → `LOAD_FAILED_COPY.message` ("Couldn't load this. Try again."), "Try again" stays.
- The request + clip echo stay unfolded for `failed` (no collapsed system line: "analysed in n s" would contradict "Nothing was analysed").

**Never:**
- No backend change, no new error code, no schema regeneration needed, no edit of PRD/UX docs.
- No retry offered when `clip` is null; no automatic retry; no hard-coded guide/limit values.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Live failure | poll: running (Pose done, events running) → `failed`, events `stopped` | polling stops, typing gone, events row stopped, coach failure message, Try again + New swing, announcer = failure text | — |
| Reopen failed | first GET returns `failed` | same view, one GET, announcer empty | — |
| No clip | `failed`, `clip: null` | only "New swing", no "Try again" | — |
| Retry ok | POST → 200 `queued` view (5 pending) | 0 of 5, typing indicator, header "Analysing…", polling resumes; next poll `running` shows | — |
| Retry network | POST throws `TypeError` | network line under the actions; failed view + Try again unchanged; second press re-POSTs | — |
| Retry 409 | POST → `409 retry_not_allowed` | 409 line, Try again hidden, query refetched | — |
| Retry 500 | POST → `500 internal_error` | "Couldn't load this. Try again." line, Try again stays | — |

</intent-contract>

## Code Map

- `frontend/src/modules/upload/SwingThread.tsx` -- thread composition. `isActive`, `announcementsFor` (add active → failed announcement), outcome rendering after the step log (`RejectionOutcome`/`VerdictSummary` pattern), `CollapsedSystemLine` only when `outcomeOf(view) !== null` (stays result/rejection), `isNetworkError` (reuse for retry errors). Doc comment says failed is 3.9 — update.
- `frontend/src/modules/upload/useAnalysis.ts` -- `pollInterval` reads `query.state.data.status`, so `setQueryData` with a `queued` view restarts polling; add `useRetryAnalysis(analysisId)` here (mutation, `useQueryClient`, `queryKeys.analysis`).
- `frontend/src/modules/upload/outcome.ts` -- `outcomeOf` (keep `Outcome` = result|rejection), `completionAnnouncement` (returns null for failed today; `outcome.test.ts:141` asserts that — add a separate failure rule rather than change it).
- `frontend/src/modules/upload/copy.ts` -- add `FAILED_COPY` (message, tryAgain, newSwing, newSwingHref, retryNotAllowed).
- New `frontend/src/modules/upload/FailedOutcome.tsx` -- coach message + action row + inline retry error; pattern: `RejectionOutcome.tsx` (`Link` + `buttonVariants`), `shared/ui` `Button`, `InlineMessage`, `LOAD_FAILED_COPY`.
- `frontend/src/shared/api/{client.ts,index.ts,queryKeys.ts}` -- `apiSend`, `ApiError`, `queryKeys.analysis`; `AnalysisView` is the retry response type (`schema.d.ts` `retry_analysis` 200).
- `frontend/src/shared/layout/notFound.ts` -- `notFoundOnApi404(error)`.
- `frontend/src/app/providers.tsx` -- mutations have no retry by default; `shouldRetry` only for queries.
- `frontend/src/modules/upload/SwingThread.test.tsx` -- fetch-stub harness: `fetchMock` routes by URL and rejects other URLs (`unexpected …`), so add a branch for `${URL_}/retry` (POST) with its own reply queue; existing failed tests at L214, L372, L659 (L659 asserts no fold for failed — keep).
- Backend read-only: `backend/app/modules/swings/analysis/service.py:78` `retry_analysis` (200 view / 409 / 404), `repo.reset_for_retry` (failed + clip not null), worker and `repo_system.fail_running_on_startup` set the running step to `stopped`.

## Tasks & Acceptance

**Execution:**
- `frontend/src/modules/upload/copy.ts` -- add `FAILED_COPY` -- one home for fixed copy.
- `frontend/src/modules/upload/useAnalysis.ts` -- add `useRetryAnalysis(analysisId)` returning the mutation; `onSuccess` sets the query data; on `409 retry_not_allowed` invalidate the analysis query -- polling resumes through the existing `refetchInterval`.
- `frontend/src/modules/upload/FailedOutcome.tsx` -- failed coach message, actions (Try again only with a clip, disabled while pending), retry error line by error kind, `notFoundOnApi404` on a 404.
- `frontend/src/modules/upload/SwingThread.tsx` -- render `FailedOutcome` after the step log for `failed`; announce the failure on a live transition; update the doc comment.
- `frontend/src/modules/upload/SwingThread.test.tsx` -- tests for every matrix row: live failure (stopped row, no typing, announcement once, no reason rows / guide links / band / "Film again"), reopen (one GET, no announcement), no clip (no Try again), retry ok (POST with CSRF header, 5 pending rows, typing, polling resumes and follows the next poll), network (line, view unchanged, re-POST), 409 (line, Try again hidden), 500 (load-failed line).

**Acceptance Criteria:**
- Given an analysis that becomes `failed` during polling, when the poll returns, then polling stops, the typing indicator is gone, the running row shows stopped, the coach message, "Try again" and the dark "New swing" link to `/swing/new` show, nothing of a rejection or result is shown, and the failure is announced once.
- Given a failed analysis with a clip, when the player presses "Try again" and the server answers 200, then the step log shows five pending rows, the typing indicator returns and polling resumes.
- Given a failed analysis with `clip: null`, when it renders, then only "New swing" is offered; given a 409 after pressing "Try again", then "I can't run this clip again. Send it as a new swing." shows.
- Given the network drops on "Try again", when the request fails, then the network line shows with "Try again" and nothing else changes.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 25 findings — high 0, medium 3, low 13, false 9, maybe-false 0
- findings:
  - `[medium]` `[patch]` (blind) focus drops to `<body>` when "Try again" succeeds or is hidden after a 409 — focus now moves to the step log (`tabIndex=-1` wrapper, `onRetried` from the hook's `onSuccess`) after a 200 and to the "New swing" link after a 409; two tests assert `document.activeElement`.
  - `[low]` `[reject]` (blind) a dropped response after the backend already reset the row leaves a stale failed view — needs the POST to reach the server and the answer to be lost; a 502 from Caddy means the backend never ran it. Refetching on network errors would put the GET network block next to the retry line (see the two-controls row).
  - `[low]` `[reject]` (blind) "Couldn't load this. Try again." reused for a failed POST — the spec's Design Notes choose the approved load-failure copy over inventing new text (D1); only for errors outside network/409/404/401.
  - `[low]` `[patch]` (blind) pending state is only `disabled` (blurs the focused button, leaves the tab order) — "Try again" now uses `aria-disabled` while pending and keeps focus; no extra label (no copy for it exists).
  - `[low]` `[patch]` (blind) 503 retry and the 409 → `clip: null` refetch untested — tests added (503 shows the network line; 409 refetch with `clip: null` leaves only "New swing" with the 409 line).
  - `[low]` `[reject]` (blind) two "Try again" controls when the refetch after a 409 also fails — needs a 409 followed by a failing GET; unlikely, and the guard adds a branch to the query-error rendering.
  - `[low]` `[reject]` (blind) spec Code Map out of date about `isNetworkError` — fix is a spec edit; the move to `useAnalysis.ts` avoids a circular import and is recorded in the Auto Run Result.
  - `[low]` `[reject]` (blind) two `if (isActive(prev))` blocks in `announcementsFor` — no named harm; reads correctly.
  - `[false]` `[reject]` (blind) header has no failed status — the header meta is only "Analysing…" while active (Story 3.5); no source asks for a failed label.
  - `[low]` `[patch]` (blind) two fast clicks before the re-render can send two POSTs — an in-flight ref guards the click; the test clicks twice in one `act` and asserts one POST (fails with the guard removed).
  - `[low]` `[patch]` (edge) a GET in flight before the POST can overwrite the retried view — `onSuccess` awaits `cancelQueries` before `setQueryData`.
  - `[low]` `[reject]` (edge) after a 409 the refetch returns `failed` with a clip again (another tab's retry failed too) and Try again stays hidden — needs two tabs and two failures; a reload restores the button.
  - `[low]` `[reject]` (edge) network error after the backend reset the row — same as the blind row.
  - `[low]` `[reject]` (edge) 409 line plus the GET error block after a failed refetch — same as the blind row.
  - `[medium]` `[patch]` (edge) a second failure of the retried run is not announced (same polite text) — the message is cleared on failed → queued/running; test: fail, retry (announcer ""), fail again (announced).
  - `[low]` `[patch]` (edge, claim) "polling resumes" breaks if an in-flight GET overwrites the view — same fix as the `cancelQueries` row.
  - `[low]` `[reject]` (edge, claim) after a 409 the thread may still show the old state if the refetch fails — same as the two-controls row.
  - `[medium]` `[patch]` (verification-gap) retry 401 untested — test added: the registered unauthorized handler runs and no line shows under the actions.
  - `[false]` `[reject]` (intent) "stopped" row only from the backend — the worker (`worker.py:302`) and `fail_running_on_startup` (`repo_system.py:128`) write `stopped`; the browser check showed Pose stopped after a real restart.
  - `[false]` `[reject]` (intent) five pending rows only from the server response — `reset_for_retry` writes `initial_progress()`; the browser check showed five "not started" rows after Try again.
  - `[false]` `[reject]` (intent) reopened failed thread not announced (R3 vs R4) — UX-DR49 and the page policy (Story 3.5/3.8) announce nothing already on screen at first load; "announced once" holds for the live transition.
  - `[false]` `[reject]` (intent) extra error cases beyond the AC — additions, not divergences; each is tested.
  - `[false]` `[reject]` (intent) 409 line unreachable with no clip — correct by design: the AC's "if the server still answers 409" needs a press; tested via the 409 → `clip: null` refetch.
  - `[false]` `[reject]` (intent) route `src/app/swing/[analysisId]/` untouched — it already renders `SwingThread`; the browser check exercised `/swing/{id}`.
  - `[false]` `[reject]` (intent) no browser or screen-reader evidence in the diff — screenshots were excluded from the reviewed text diff only; the D12 check ran (see Verification Result); the screen reader is a D2 manual check.

## Design Notes

- **No fold for failed.** EXPERIENCE.md folds the exchange "after the outcome" with "analysed in n s"; for a failure that contradicts "Nothing was analysed", and Story 3.8 already tests that `failed` does not fold. After a retry the thread continues in place, so the visible request and echo stay correct.
- **409 handling.** "Try again" is hidden after a 409 (it cannot succeed) and the query is refetched: if the clip was deleted the view comes back with `clip: null`; if another tab already retried, the thread follows the new run and the failed view (and its line) disappears.
- **Other errors.** The AC names network and 409 only; a 500 reuses the approved load-failure copy rather than inventing new text.
- **Announcement.** The failure text is the announcement (no separate copy). A retry is not announced: the step log and typing indicator return in place and the step announcements follow the new run.

## Verification

**Commands:**
- `cd frontend; npm test; npx tsc --noEmit; npm run build` -- expected: ESLint + Vitest green, types clean, build compiles.
- `cd backend; uv run pytest -q` -- expected: all pass (no backend change).

**Browser check (D12, story key `3-9-try-again-after-analysis-fails`):**
- Start: `docker compose up -d db proxy`, backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, a scratch `DATA_DIR`; `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- Make a failure: sign up `d12-39-…@example.com`, send a tuning clip (read only), stop uvicorn while the analysis is `running`, start it again (startup turns it into `failed`/`restart`, running row `stopped`).
- `playwright-cli -s=3-9` at 1344×900: the thread shows the failure message, stopped row, Try again + New swing, no reasons/verdict; press Try again → five pending rows, typing indicator, then the run finishes with its outcome. Make a second failure and set its `clip_id` to NULL in the db (psql in the `db` container) → only New swing. 390×844: failed thread fits (`scrollWidth` 390). Console free of app errors. Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/3-9-try-again-after-analysis-fails/`.
- Clean-up: `playwright-cli -s=3-9 close`, stop uvicorn and `next dev`, `docker compose stop`.

**Manual checks (D2):**
- Screen-reader reading of the failure announcement (once); visual sign-off of the failed thread; remove the `d12-39-…` test account.

## Verification Result

- Frontend after the review patches: `npm test` (ESLint + 732 Vitest tests in 45 files) passed, `npx tsc --noEmit` clean, `npm run build` compiled. Backend `uv run pytest -q`: 977 passed, 34 skipped (no backend change).
- Browser check (D12) on :8080 (`docker compose up -d db proxy`, uvicorn with `LLM_MODE=mock` and a scratch `DATA_DIR`, `npm run dev`), `playwright-cli -s=3-9`, account `d12-39-a@example.com`, tuning clips only read:
  - Live failure: uvicorn stopped while a clip was running and started again (failed/restart). The open thread showed Pose stopped, no typing indicator, the failure message, "Try again" and "New swing", no reasons or verdict; the polite region read "Pose stopped. Something went wrong on my side, not with your clip. Nothing was analysed."
  - Try again: five rows back to "not started", the typing indicator returned, polling resumed and the run ended with "Early extension · confidence: low".
  - No clip: a second failure with `clip_id` set to NULL in the db offered only "New swing".
  - 390×844: the thread fits (`scrollWidth` 390). Console: no app errors (only the expected 502 polls while the backend was down).
  - The review patches (focus moves, `aria-disabled`, click guard, announcer clear, `cancelQueries`) came after the check and are covered by Vitest only.
  - Screenshots: [desktop failed](screenshots/3-9-try-again-after-analysis-fails/desktop-failed.png), [desktop after retry](screenshots/3-9-try-again-after-analysis-fails/desktop-after-retry.png), [phone failed, no clip](screenshots/3-9-try-again-after-analysis-fails/phone-failed-no-clip.png).
  - Clean-up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop`.

**Manual checks pending (D2):** screen-reader reading of the failure announcement and focus after Try again; visual sign-off of the failed thread (button heights 52/44px) and the 409 line in a browser; remove the `d12-39-a@example.com` test account. All are recorded in `manual-checks.md`.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** a `failed` analysis on `/swing/{id}` now ends with the coach message "Something went wrong on my side, not with your clip. Nothing was analysed.", a clay "Try again" (only while the clip exists) and a dark "New swing" link. Try again calls `POST /api/analyses/{id}/retry`; the returned queued view replaces the cache, so the step log resets, the typing indicator returns and polling resumes. Retry errors show one inline line (network, 409 with Try again hidden and a refetch, other errors the load-failure copy; 404 not-found; 401 the signed-out redirect). The failure is announced once on a live transition.
- **Files:**
  - `frontend/src/modules/upload/FailedOutcome.tsx` -- new failed outcome view with actions, retry error line and focus handling.
  - `frontend/src/modules/upload/useAnalysis.ts` -- `useRetryAnalysis`, `isRetryNotAllowed`; `isNetworkError` moved here from `SwingThread.tsx` (avoids a circular import).
  - `frontend/src/modules/upload/SwingThread.tsx` (+ test) -- renders the failed outcome, failure announcement, announcer clear on retry, focusable step log.
  - `frontend/src/modules/upload/outcome.ts` (+ test) -- `failureAnnouncement`.
  - `frontend/src/modules/upload/copy.ts` -- `FAILED_COPY`.
- **Review:** 25 findings; 9 patch rows in 7 entries (focus, `aria-disabled`, click guard, announcer clear, `cancelQueries`, missing 401/503/409-no-clip tests), patched by verdict: medium 3 entries, low 4 entries; nothing deferred; the rest rejected with reasons in the triage log.
- **Follow-up review recommended:** true -- three medium entries were patched (patched by verdict: medium 3, low 4). Unverified risk: the focus moves and the announcer clear after a retry were checked only in Vitest (jsdom), not in a real browser or screen reader.
- **Residual risks:** a retry whose response is lost after the server reset the row leaves a stale failed view until reload; a refetch failing after a 409 can show two error lines.
