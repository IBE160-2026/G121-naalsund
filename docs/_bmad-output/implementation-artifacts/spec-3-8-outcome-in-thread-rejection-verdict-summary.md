---
title: 'Story 3.8: See the outcome in the thread — rejection with guide links or a plain verdict summary'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: '4f80defdc2d380292fdb87dc895d75e9fa71b158'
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

**Problem:** `/swing/{analysisId}` stops polling at a terminal status but shows nothing after the step log: no "Cannot analyse" with guide-linked reasons, no verdict, no folded upload exchange, no fps warning and no handling of `409 result_outdated`. The player cannot tell what happened to the swing or what to do next.

**Approach:** Extend `SwingThread` (upload slice) with outcome views for `rejection` and `result`, a rejection reason row, a verdict summary and the fps warning, and add a generic collapsed system line to `shared/conversation/`. All coaching copy comes from `AnalysisResult` (reasons, fault labels), `fps_warning` text from the server and step numbers from `/api/config` `guide_steps`; only the fixed AC copy lives in `copy.ts`.

## Boundaries & Constraints

**Always:**
- Approved copy verbatim (D1): "Cannot analyse"; "I won't guess from this clip. {N} things got in the way:" with N as a capitalised word (Two…Twelve), "One thing got in the way:" for one reason; link text "Filming guide · step {n} ›"; "Film again" → `/swing/new`; footer "No result was made. The clip is in your swing library; delete it there if you don't need it."; "No verified fault found"; pill "Clip received · {file name} · {3.8 s} · analysed in {n} s" with "Show"/"Hide"; outdated line "This result was made by an older version of AIcoach and can't be shown."
- Reason row: ink-2 × mark, `reason.label` (`type-label-strong`), `reason.detail` one line in ink-2, clay link to `/guide/{reason.guide_step}`; n = 1-based index of the slug in `useConfig().data.guide_steps`. The frontend never maps reason codes.
- Verdict: the `result.faults` entry whose `key === result.main_finding`, its `label` (`type-fault-name`) and the shared `ConfidenceBand` for its `band`. `main_finding === "no_fault"` → "No verified fault found", no fault named.
- Collapsed line only for `result`/`rejection` (not `failed`, which is 3.9): it replaces the coach request + player echo; Show expands them in place under the pill (button with `aria-expanded`), Hide folds them. n = `round((finished_at − started_at)/1000)` whole seconds; parts whose data is missing (`clip` null, timestamps null) are left out.
- fps warning: `view.fps_warning` text (server-made from `rules.yaml`) in `InlineMessage variant="warning"` directly under the fps coach line, during analysis and after the outcome. It must not be `role="alert"` (polite only); its first live appearance goes through the page's `PoliteAnnouncer`.
- Completion is announced once in the existing polite region, only on a live transition (queued/running → result/rejection), never on reopen: rejection "Cannot analyse. {N} things got in the way." (same number rule), result = the verdict line ("{label}, confidence: {band}" or "No verified fault found").
- A finished thread renders its stored outcome on first load without polling (existing `pollInterval`).

**Never:**
- No chain, practice, key frames, explanation text, composer or numbers without pins (Epic 4/6). No faults, verdict or composer on a rejection.
- No hard-coded guide step numbers, reason labels or limits; no fps computed on the client.
- No backend change, no new error code, no edits to PRD/UX docs, no `failed`-status UI (3.9).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Three-reason rejection | `rejection`, reasons not_dtl/view, body_out_of_frame/framing, fps_below_30/frame-rate | "Three things got in the way:", rows link `/guide/view` step 1, `/guide/framing` step 5, `/guide/frame-rate` step 4; Pose row stopped, rest pending | — |
| One reason | one reason | "One thing got in the way:" | — |
| Fault verdict | `result`, main_finding `early_extension`, band medium | label + band "confidence: medium" | key not in `faults` → no verdict message rendered |
| No fault | main_finding `no_fault` | "No verified fault found" | — |
| fps 30–119 | `fps_warning` set (progress or result) | warning under fps line, kept after outcome | — |
| Rejection fps line | `rejection` with Pose `stopped` | no "clean down-the-line clip at {fps}" line (fps line requires Pose `done`) | — |
| Config not loaded | `useConfig` pending/failed | link still `/guide/{slug}`, text "Filming guide ›" (no number) | no throw |
| Clip deleted | `clip: null` | pill without file name/length; Show reveals only the request | — |
| Outdated | GET → `409 result_outdated` | inline line with the outdated copy, no LoadFailed, no retry loop | 4xx not retried (providers) |

</intent-contract>

## Code Map

- `frontend/src/modules/upload/SwingThread.tsx` -- thread composition; `isActive`, `announcementsFor`/`useAnnouncement` (extend for completion + fps warning), error branch (`isNetworkError`, `LoadFailed`) where `result_outdated` must branch first (`error instanceof ApiError && error.code === "result_outdated"`); `fpsLine(view.fps)` render at ~L93 to gate on Pose `done`.
- `frontend/src/modules/upload/copy.ts` -- add `OUTCOME_COPY` (all fixed strings above, number words, pill builder, link builder).
- `frontend/src/modules/upload/stepLog.ts` -- `fpsLine`; pure helpers live here or in a new `outcome.ts`.
- `frontend/src/modules/upload/StepLogCard.tsx` -- already draws `stopped` (ink-2 ring + ×) and `skipped` as pending; reuse unchanged.
- `frontend/src/modules/upload/format.ts` -- `clockTime`, `seconds` (= `clipLength`, "3.8 s").
- `frontend/src/shared/conversation/{index.ts,copy.ts,CoachMessage.tsx}` -- add `CollapsedSystemLine.tsx` (40px `bg-paper-2` rounded-full pill, check circle, `type-meta` text, Show/Hide button ≥44px hit area, children expand in place), export it; "Show"/"Hide" in `CONVERSATION_COPY`. Must import no slice.
- `frontend/src/shared/evidence/ConfidenceBand.tsx` -- reuse; `EVIDENCE_PANEL_COPY.confidence(level)` gives "confidence: x".
- `frontend/src/shared/ui/inline-message.tsx` -- add optional `role` prop (default `"alert"`; fps warning passes `role="note"` or none).
- `frontend/src/shared/ui/button-variants.ts`, `modules/upload/NewSwing.tsx:283`, `Checklist.tsx:27` -- pattern for a `next/link` styled as primary button (Film again) and clay text link.
- `frontend/src/shared/api/{index.ts,useConfig.ts,client.ts}` -- `useConfig`, `ApiError.code`; add `export type AnalysisResult/ReasonItem/FaultItem` aliases from `components["schemas"]` (no hand-written domain types).
- `frontend/src/app/providers.tsx:10` -- 4xx `ApiError` is not retried (outdated stays final).
- `frontend/src/app/(app)/swing/[analysisId]/page.tsx` -- route stays as is (renders `SwingThread`).
- `frontend/src/modules/upload/SwingThread.test.tsx` -- fetch-stub harness (`view()`, `steps()`, `replies`); `/api/config` is not stubbed yet — add a branch for it.
- `backend/engine/src/aicoach_engine/ingest.py:181,189` -- read-only: engine fills `{fps}` in the `fps_below_30` label and the `fps_warning` text.
- Mockup `05-other-pages.svg` (Rejection · Cannot analyse: 30px Newsreader heading, 86px card rows, Film again 56px), DESIGN.md "Collapsed system line", "Rejection reason row".

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/api/index.ts` -- export `AnalysisResult`, `ReasonItem`, `FaultItem` types -- generated types only.
- `frontend/src/shared/ui/inline-message.tsx` -- optional `role` prop -- polite fps warning.
- `frontend/src/shared/conversation/CollapsedSystemLine.tsx` (+ `copy.ts`, `index.ts`, `conversation.test.tsx`) -- generic pill with summary text + expandable children; test fold/expand, `aria-expanded`, classes `h-[40px] bg-paper-2`.
- `frontend/src/modules/upload/copy.ts` -- `OUTCOME_COPY` -- one home for fixed copy.
- `frontend/src/modules/upload/outcome.ts` (+ `outcome.test.ts`) -- pure: `countWord(n)`, `guideStepNumber(slug, guideSteps)`, `systemLineText(view)`, `verdictOf(result)` (`{kind:"fault",label,band}|{kind:"no_fault"}|null`), `completionAnnouncement(view)`.
- `frontend/src/modules/upload/RejectionOutcome.tsx` -- coach message ("Cannot analyse" heading + count line), reason rows, "Film again", footer.
- `frontend/src/modules/upload/VerdictSummary.tsx` -- coach message with label + band, or "No verified fault found".
- `frontend/src/modules/upload/SwingThread.tsx` -- fold request+echo into `CollapsedSystemLine` at terminal outcome; fps line only when Pose `done`; fps warning under it; outcome after the step log; completion + fps-warning announcements; `result_outdated` line.
- `frontend/src/modules/upload/SwingThread.test.tsx` -- tests for every matrix row, including the three-reason fixture asserting links to steps 1, 5, 4 and hrefs; live transition announces once; reopen does not poll or announce; no `DisabledComposer`/verdict on rejection.

**Acceptance Criteria:**
- Given a running thread, when the poll returns `result` or `rejection`, then polling stops, the typing indicator is gone, one completion announcement is in the polite region, and the request + echo are replaced by the pill whose Show/Hide expands and folds them in place.
- Given a `rejection`, when rendered, then the step log keeps the stopped row and pending rows, "Cannot analyse" and the count line show, one row per reason with label, detail and "Filming guide · step n ›" to `/guide/{slug}`, a primary "Film again" to `/swing/new` and the footer; no verdict, band or composer.
- Given a `result`, when rendered, then the coach message shows the main finding's label with its confidence band, or "No verified fault found".
- Given `fps_warning`, when rendered during or after analysis, then "Filmed at {fps} fps — nothing can be rated 'high'." shows with a medium `!` under the fps line.
- Given a reopened finished thread, when the page loads, then the stored outcome renders directly with one GET and no announcement; given `409 result_outdated`, then the outdated line shows.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 38 findings — high 0, medium 6, low 19, false 13, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) zero reasons on a rejection shows "0 things got in the way" — the engine always attaches at least one reason to a rejection (AD-9) and the read model always returns `result` for `rejection`; a new branch for an unreachable state.
  - `[false]` `[reject]` (blind) unknown `main_finding` leaves the thread without an outcome — Design Notes decision; `decide.main_finding` returns a verified fault key from `faults` or `no_fault`, so the state is an invariant break.
  - `[medium]` `[patch]` (blind) fps warning not tied to the fps line — the warning and its announcement are now gated on the visible fps line; test added (live rejection with Pose stopped and `fps_warning` set).
  - `[false]` `[reject]` (blind) warning read from two fields — `view.fps_warning` is the one field the read model resolves (progress first, then result); the frontend reads only it.
  - `[low]` `[reject]` (blind) 409 `result_outdated` after a cached active view keeps polling — the 409 only comes from a terminal row with a stale `schema_version`, which the running server never writes; a restart turns running rows into `failed/restart`. Unlikely; the fix adds guards to the poll.
  - `[low]` `[reject]` (blind) the outdated line is not announced — it appears on first load, where the page policy announces nothing already on screen (UX-DR49).
  - `[low]` `[reject]` (blind) 44px button inside the 40px pill — deliberate 44px touch target (WCAG); the pill has no overflow clipping; browser check measured the pill at 40px with the button usable.
  - `[false]` `[reject]` (blind) green check on a rejection — DESIGN.md "Collapsed system line" specifies the check circle; it marks "Clip received", which is true for both outcomes.
  - `[medium]` `[patch]` (blind) truncated reason detail — `truncate`/`title` removed; the detail wraps.
  - `[low]` `[patch]` (blind) result announcement has no closing period — both result announcements now end with ".".
  - `[low]` `[patch]` (blind) `InlineMessage` `role` doc disagrees with its type — comment reworded.
  - `[low]` `[reject]` (blind) duplicated test fixtures — test-only duplication of two small factories; refactor with no user impact.
  - `[low]` `[reject]` (blind) `countWord` placement and "11 reason codes" comment — cosmetic; the function is correct for any count.
  - `[low]` `[reject]` (blind) no thread test for a fault with `band: null` — covered at the pure-function level; verified faults always carry a band.
  - `[false]` `[reject]` (blind) guide links to unknown slugs — `guide_step` comes from `rules.yaml` reasons, which the rule loader validates against `guide_steps` (Story 2.2); the frontend does not map codes (AR-28).
  - `[low]` `[reject]` (edge) outdated 409 with cached active data — same as the blind row.
  - `[medium]` `[patch]` (edge) fps warning without its fps line — same fix as the blind row.
  - `[medium]` `[patch]` (edge) fps warning announced without the fps line — same fix.
  - `[low]` `[reject]` (edge) rejection with null result or empty reasons — same as the blind row.
  - `[false]` `[reject]` (edge) link to a missing guide slug — same refutation as the blind row.
  - `[low]` `[patch]` (edge) detail cut off at phone width — same fix as the blind row.
  - `[false]` `[reject]` (edge) unknown main finding gives no announcement — same refutation as the blind row.
  - `[false]` `[reject]` (edge) `main_finding` naming a possible/absent fault — `decide.main_finding` picks only verified faults, else `no_fault`.
  - `[low]` `[patch]` (edge, claim) detail truncation vs "one row per reason with detail" — same fix.
  - `[low]` `[patch]` (edge, claim) warning without fps line — same fix.
  - `[low]` `[reject]` (edge, claim) outdated not final with cached active data — same as the blind row.
  - `[medium]` `[patch]` (verification-gap) fps warning on a Pose-stopped rejection untested and shown — gated and tested (see above).
  - `[low]` `[patch]` (verification-gap, other) same root cause — same fix.
  - `[false]` `[reject]` (intent) route not touched or tested — the route already renders `SwingThread`; the D12 browser check exercised `/swing/{id}` end to end with real engine output.
  - `[false]` `[reject]` (intent) fixture copy hand-written — the test proves pass-through; the browser check showed the real `rules.yaml` copy ("Filmed at 24 fps", "Impact blurs between frames.").
  - `[low]` `[reject]` (intent) `GUIDE_STEPS` copied in tests — `slugs.test.ts` already checks the slug list against `openapi.json`; the browser check used the live config (step 4 → `/guide/frame-rate`).
  - `[false]` `[reject]` (intent) under-30 fps warning not asserted in the frontend — the server sends null; the browser check with the 24 fps clip showed no warning; the new test covers a stopped Pose with a warning.
  - `[medium]` `[patch]` (intent) warning placement not guaranteed — same fix as the fps-warning rows.
  - `[false]` `[reject]` (intent) label-alone fallback not implemented — `ReasonItem.detail` is required with `minLength: 1`, so a reason without detail cannot reach the client.
  - `[low]` `[reject]` (intent) verdict edge cases (unknown key, null band) — Design Notes; verified faults always have a band.
  - `[false]` `[reject]` (intent) announcement content more specific than "announced once" — the spec's Always section defines it.
  - `[false]` `[reject]` (intent) pill drops missing parts / scope extras — the spec's Always and Code Map define both.
  - `[low]` `[patch]` (intent) `VerdictSummary` cites UX-DR35 — now UX-DR8.

## Design Notes

- **Number words.** "Three things got in the way:" (EXPERIENCE.md Flow 2) starts a sentence, so the word is capitalised. Words cover 1–12 (11 reason codes exist); above that the digit is used.
- **fps line on a rejection.** The read model falls back to `result.clip.fps` when Pose stopped, which would print "a clean down-the-line clip at 24 fps" above "Cannot analyse". The 3.5 AC says the line appears "after Pose reports fps", so it is gated on the Pose step being `done`.
- **Link text without config.** Showing a guessed step number would break AR-28; until `/api/config` loads (or if it fails) the link keeps its href and reads "Filming guide ›".
- **Unknown main finding.** A `result` whose `main_finding` matches no `faults` entry is an engine invariant break; nothing is invented, the verdict message is left out.
- **fps warning role.** `InlineMessage` is `role="alert"` for submit errors; a warning that appears mid-poll would interrupt, so it renders without that role and goes through the polite announcer (UX-DR49).
- **Implementation calls.** One reason uses the AC's own "One thing got in the way:". A verified fault with `band: null` (not produced by the engine) shows its label without a band rather than an invented one. No composer is shown on a result either: the disabled line "You can ask the coach once the result is ready." would contradict a ready result, and the AC does not ask for it (Epic 6 owns the composer). The "Cannot analyse" heading uses the mockup's 30px Newsreader (`text-[30px]`), and the reason mark is an 18px ink-2 × without a ring, as in `05-other-pages.svg`.
- **fps warning placement.** The warning shows (and is announced) only while the fps line above it is visible, so a rejection whose Pose stopped on a 30–59 fps clip shows neither.

## Verification

**Commands:**
- `cd frontend; npm run gen:api; npm test; npx tsc --noEmit; npm run build` -- expected: schema fresh, ESLint + Vitest green, types clean, build compiles.
- `cd backend; uv run pytest -q` -- expected: all pass (no backend change).

**Browser check (D12, story key `3-8-outcome-in-thread-rejection-verdict-summary`):**
- Start: `docker compose up -d db proxy`, backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, a scratch `DATA_DIR`; `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- Clips: a tuning clip (read only) for a result; a 24 fps copy made with ffmpeg in the scratchpad from a tuning clip (rejection `fps_below_30`); a 60 fps copy (fps warning). `EVAL_DATA_DIR` stays untouched.
- `playwright-cli -s=3-8` at 1344×900: sign up `d12-38-…@example.com`; send the result clip → pill, Show/Hide, verdict label + band (or "No verified fault found"); send the 24 fps clip → stopped Pose, "Cannot analyse", "One thing got in the way:", row "Filmed at 24 fps" → "Filming guide · step 4 ›" opens `/guide/frame-rate`; Film again opens `/swing/new`; send the 60 fps clip → warning under the fps line after the outcome. Reload a finished thread → outcome without polling. 390×844: rejection thread, `scrollWidth` 390. Console free of app errors. Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/3-8-outcome-in-thread-rejection-verdict-summary/`.
- Clean-up: `playwright-cli -s=3-8 close`, stop uvicorn and `next dev`, `docker compose stop`.

**Manual checks (D2):**
- Screen-reader: completion announced once, Show/Hide state read; visual sign-off of the rejection against `05-other-pages.svg`; remove the `d12-38-…` test account.

## Verification Result

- Frontend after the review patches: `npm test` (ESLint + 714 Vitest tests in 45 files) passed, `npx tsc --noEmit` clean, `npm run build` compiled; the schema was already fresh (no API change). Backend `uv run pytest -q`: 977 passed, 34 skipped (no backend change).
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams, uvicorn with `LLM_MODE=mock` and a scratch `DATA_DIR`, `npm run dev`), `playwright-cli -s=3-8`, account `d12-38-…@example.com`. Clips: a 24 fps and a 60 fps copy of the tuning clip `ren/IMG_3373.MOV` made with ffmpeg in the scratchpad (the tuning file only read), and the tuning clip `early-extension/IMG_3359.MOV`.
  - 1344×900, 24 fps copy → rejection: pill "Clip received · ren-24fps.mp4 · 1.7 s · analysed in 5 s" (40px); Show expanded the request and the echo in place (`aria-expanded=true`), Hide folded them. Pose stopped ("Filmed at 24 fps"), later rows pending, "0 of 5"; no fps line. "Cannot analyse", "I won't guess from this clip. One thing got in the way:", row "Filmed at 24 fps" / "Impact blurs between frames." / "Filming guide · step 4 ›" → `/guide/frame-rate` ("120 fps recommended"); "Film again" → `/swing/new`; footer present; no verdict or composer. Live announcement: "Pose stopped. Cannot analyse. One thing got in the way."
  - Reopening the finished thread: one GET (plus one aborted by a resize), no polling.
  - 390×844: the rejection thread fits (`scrollWidth` 390).
  - `IMG_3359.MOV` → result: "Early extension" with the band "confidence: low"; pill "… analysed in 32 s".
  - 60 fps copy → fps line "… at 60 fps …", then "! Filmed at 60 fps — nothing can be rated 'high'." under it, kept after the outcome "No verified fault found".
  - Console: 0 errors. The review patches after the check change only wrapping of the detail, the announcement's final period and the warning gate for a stopped Pose (covered by tests).
  - Screenshots: [desktop rejection](screenshots/3-8-outcome-in-thread-rejection-verdict-summary/desktop-rejection.png), [phone rejection](screenshots/3-8-outcome-in-thread-rejection-verdict-summary/phone-rejection.png), [desktop verdict](screenshots/3-8-outcome-in-thread-rejection-verdict-summary/desktop-verdict.png), [fps warning + no fault](screenshots/3-8-outcome-in-thread-rejection-verdict-summary/desktop-fps-warning-no-fault.png).
  - Clean-up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop`.

**Manual checks pending (D2):**
- screen-reader reading of the completion announcement (once) and the Show/Hide state;
- visual sign-off of the rejection against `05-other-pages.svg` and of the verdict summary;
- remove the `d12-38-…` test account.

All are recorded in `manual-checks.md`.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** `/swing/{id}` now ends a `result` or `rejection` with its outcome: the request and clip echo fold into the collapsed system line (Show/Hide), a rejection shows "Cannot analyse" with one guide-linked row per reason, "Film again" and the library footer, a result shows the main finding's label with its confidence band or "No verified fault found", the server's fps warning sits under the fps line, completion is announced once, and `409 result_outdated` shows its line.
- **Files:**
  - `frontend/src/shared/conversation/CollapsedSystemLine.tsx` (+ `copy.ts`, `index.ts`, `conversation.test.tsx`) -- new shared pill with Show/Hide.
  - `frontend/src/modules/upload/outcome.ts` (+ `outcome.test.ts`) -- pure outcome rules (count word, guide step number, pill text, verdict, announcement).
  - `frontend/src/modules/upload/RejectionOutcome.tsx`, `VerdictSummary.tsx` -- outcome views.
  - `frontend/src/modules/upload/SwingThread.tsx` (+ test) -- folding, fps line gate, fps warning, outcomes, announcements, outdated line.
  - `frontend/src/modules/upload/copy.ts` -- `OUTCOME_COPY`.
  - `frontend/src/shared/ui/inline-message.tsx` -- optional `role`.
  - `frontend/src/shared/api/index.ts` -- `AnalysisResult`, `FaultItem`, `ReasonItem` type aliases.
- **Review:** 38 findings; 6 patch rows in 5 entries (fps warning gate + test, wrapping detail, announcement period, `InlineMessage` doc, `VerdictSummary` doc), patched by verdict: medium 2 entries, low 3 entries; nothing deferred; the rest rejected with reasons in the triage log.
- **Follow-up review recommended:** true -- two medium entries were patched (patched by verdict: medium 2, low 3). Unverified risk: the patched fps-warning gate and announcement order were checked only in Vitest, not re-run in the browser after the patch.
- **Residual risks:** the `result_outdated` 409 after a cached active view would keep polling (judged unreachable); real-phone and screen-reader checks are manual.
