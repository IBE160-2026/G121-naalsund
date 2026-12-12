---
title: 'Change request 2026-12-12: examiner path on ott-01, and a fresh New swing page after every navigation'
type: 'bugfix'
created: '2026-12-12'
status: 'done'
baseline_revision: 'd42a2bcc4059c0b4696a88ad03918e72de5d5f7c'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['multiple-goals', 'oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** (A) The examiner path sends `samples/ee-01.mp4`, which since the Story 8.4 FR-9 demotion only shows "No verified fault found" (early extension possible), so the examiner never sees the verified result (chain, drill, mobility). The author decided on 2026-12-12 that the examiner starts with `samples/ott-01.mp4`. (B) Pressing **New swing** in the menu after a finished result shows `/swing/new` with "choose a file" disabled and the previous upload echo still in the thread; only a reload fixes it. Cause: `cacheComponents: true` (`frontend/next.config.ts`) makes Next 16 hide visited pages in React `<Activity>` instead of unmounting them, so `NewSwing` keeps its `phase: "sent"` state (and the abort on hide can leave `sending`/`checking` forever).

**Approach:** (A) Point README step 7, "what you will see", the UJ-5 smoke test and the records at `ott-01.mp4`, keeping `ee-01.mp4` as an optional second example of a possible fault. (B) Reset the New swing page's transient upload state when Activity hides it (a `useLayoutEffect` cleanup, the pattern in Next's "Preserving UI state" guide), so every visit starts like a fresh load; add a Vitest regression test that hides and shows the page in `<Activity>`.

## Boundaries & Constraints

**Always:** mock mode for every check; D3 (never print/copy/commit `OPENROUTER_API_KEY`); `EVAL_DATA_DIR` read-only; scratch files on `D:\tmp-aicoach` and deleted afterwards; `docker compose stop` only; the leaving-mid-upload abort and the "clip still being read never uploads" behaviour stay; desktop still sends on drop, phone still shows ready-to-send.

**Never:** edit `docs/prd/`, the UX folder, the brief or the research; turn off `cacheComponents` or Activity for the whole app; reset state with a `bfcacheId`/remount key on the page (it would also drop the browser back/forward restore elsewhere); change engine rules or sample clips; push.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Back to New swing after a result | upload done (`sent`), page hidden, then shown via menu link | idle drop area, "choose a file" enabled, no echo, no message | No error expected |
| Hidden mid-upload | `sending`, page hidden | upload aborted, no navigation; shown again: idle and enabled | aborted request ignored |
| Hidden while reading the clip | `checking`, page hidden | no upload starts; shown again: idle and enabled | late `readClipInfo` result ignored |
| Hidden after a refusal | inline refusal message shown | shown again: message gone | No error expected |
| Phone ready-to-send then leave | `ready` preview, page hidden | shown again: drop area, no preview | No error expected |
| Library full | `/api/me` clips_count = max | still disabled with the full message after the reset | unchanged |

</intent-contract>

## Code Map

- `frontend/src/modules/upload/NewSwing.tsx:93-116` -- state (`coachTime`, `phase`, `problem`, `serverFull`) and the mount effect that sets `mountedRef` and aborts on cleanup; the fix point. `setPhase` keeps `phaseRef` in sync -- reuse it in the reset.
- `frontend/src/modules/upload/NewSwing.test.tsx` -- existing harness (`renderPage`, `choose`, `fileOf`, fake XHR, `replace` mock, `stubMatchMedia`); tests at 188 (desktop upload), 357/366 (leaving mid-upload / while reading) must keep passing.
- `frontend/next.config.ts` -- `cacheComponents: true` (read-only evidence of the cause).
- `frontend/node_modules/next/dist/docs/01-app/02-guides/preserving-ui-state.md` -- Next 16 guide: pages kept in `<Activity>`, reset transient state in a `useLayoutEffect` cleanup.
- `frontend/src/shared/layout/RailContent.tsx:21` (`NEW_SWING_HREF`), `frontend/src/modules/upload/FailedOutcome.tsx` ("New swing" link) -- the entry points; no change needed.
- `frontend/e2e/uj5-smoke.spec.ts` -- the single UJ-5 smoke test; `CLIP` default and assertions to switch to ott-01.
- `README.md:40-55` (step 7, "what you will see", the ott paragraph) and `README.md:170-172` (smoke-test description).
- `samples/README.md:3-6` -- intro that names the clip to drop first.
- `backend/tests/test_readme.py:26-62` -- `REQUIRED` strings (pins `samples/ee-01.mp4`; the bench line keeps it).
- `docs/evaluation/clean-run-2026-12-08.md:68-77,130-131` -- New swing observation, SM-10 caveat, pending examiner decision.
- `docs/_bmad-output/implementation-artifacts/user-journey-check.md:186-218` -- UJ-5 section.
- `docs/_bmad-output/implementation-artifacts/autonomous-run-summary.md:44,51` -- needs-author items 2 and 8.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md:148,161` -- 8.4 examiner-path line and 8.6 New swing line.
- `docs/_bmad-output/implementation-artifacts/spec-8-6-hand-in-clean-machine-run-checklist.md:13-20` -- deferred finding to close.

## Tasks & Acceptance

**Execution:**
- `frontend/src/modules/upload/NewSwing.tsx` -- replace the mount `useEffect` with a `useLayoutEffect` whose cleanup also aborts, sets `mountedRef` false and resets `phase` to idle (via `setPhase`), `problem` to null and `serverFull` to false; comment why (Activity keeps the page) -- every visit to `/swing/new` starts fresh.
- `frontend/src/modules/upload/NewSwing.test.tsx` -- add regression tests that render `NewSwing` inside React `<Activity mode>`: (1) desktop upload to `201` → hide → show: drop zone not disabled, "choose a file" not `aria-disabled`, input enabled, no echo (`swing.MOV` gone), and a second clip uploads; (2) hidden mid-upload → shown: aborted, idle, enabled; (3) refusal message gone after hide/show; (4) phone ready preview gone after hide/show -- covers the I/O matrix.
- `README.md` -- step 7 drops `samples/ott-01.mp4`; "You then see" lists the verified over-the-top result (Verified fault, measurement and band, fault chain with "Likely cause", key frames, template explanation with feel cue, one drill and one mobility exercise with the medical notice, "Mock mode"); the ee-01 paragraph becomes the optional second example (New swing again, no reload) showing "No verified fault found" with early extension possible; the test section says the smoke test sends ott-01 and checks the verified result.
- `frontend/e2e/uj5-smoke.spec.ts` -- default clip `samples/ott-01.mp4`, test name and header comment updated; assert "Verified fault", "Verdict · Over the top", a confidence band, "Likely cause", key frame alt text, "Read my full explanation", "Feel cue", "Drill · for Over the top", "Mobility · for the likely cause", the medical notice, "In your swing library", "Mock mode", and no "No verified fault found"; keep the chat and cleanup parts.
- `samples/README.md` -- intro: drop `ott-01.mp4` first for the full verified result; `ee-01.mp4` as the optional possible-fault example.
- `backend/tests/test_readme.py` -- add `samples/ott-01.mp4` to `REQUIRED` and a test that README step 7 names `samples/ott-01.mp4`.
- Records -- `clean-run-2026-12-08.md`, `user-journey-check.md` (UJ-5), `autonomous-run-summary.md` (item 2 → "decided by the author 2026-12-12: examiner starts with ott-01"; item 8 → fixed), `manual-checks.md` (8.4 examiner-path and 8.6 New swing lines moved to a closed list with the fix commit), `spec-8-6` deferred item gets a resolution note with the fix commit. Dated notes are added; earlier results are not rewritten.

**Acceptance Criteria:**
- Given a signed-in player on a finished result (verified, rejected or failed), when they press **New swing** in the rail/menu (desktop 1344 × 900 and phone 390 × 844), then `/swing/new` shows an enabled drop area with no previous echo, and a dropped clip uploads and analyses without a reload.
- Given the compose stack on :8080 in mock mode, when `npm run test:e2e` runs, then the UJ-5 test uploads `ott-01.mp4` and passes on the full verified result.
- Given the README examiner section, when an examiner follows step 7, then it names `samples/ott-01.mp4` and "what you will see" matches the ott-01 result; `uv run pytest tests/test_readme.py` passes.

## Spec Change Log

- 2026-12-12 (implementation): the e2e assertion is `Drill · for over the top` (lower-case), the app's real copy (`COPY.drillFor(lowerFirst(fault.label))`); the spec's capitalised string was a paraphrase.
- 2026-12-12 (implementation): the e2e "no `No verified fault found`" assertion counts **visible** matches only: the landing page, kept hidden in `<Activity>` after the test's first `goto("/")`, contains its own "No verified fault found" heading (HonestySection). Same root cause as (B).
- 2026-12-12 (implementation): besides the reset, `NewSwing` gets a `visitRef` counter bumped on every hide, so a `readClipInfo` that resolves after the page was hidden **and shown again** is still ignored (`mountedRef` alone is true again by then; I/O matrix row "Hidden while reading the clip"), and `send` returns when its controller was aborted before setting `sent` / navigating.

## Review Triage Log

## Design Notes

`useLayoutEffect` (not `useEffect`) so the reset runs synchronously as Activity hides the page; no stale frame shows on return. `coachTime` is left as is (cosmetic). State-on-hide reset rather than a remount key keeps React Query caches and the shell untouched. The reset runs on true unmount too, where setting state is a harmless no-op.

## Verification

**Commands:**
- `cd frontend; npx vitest run src/modules/upload` -- expected: all pass incl. the new Activity tests.
- `cd frontend; npm test` -- expected: ESLint clean, all Vitest pass.
- `cd backend; uv run pytest tests/test_readme.py` -- expected: pass (README docs change; full backend suite not needed, no backend code changes).
- `cd frontend; npm run test:e2e` (stack on :8080) -- expected: 1 passed with ott-01.

**Browser check (D12, `playwright-cli -s=cr-2026-12-12`):** stop the dev stack if running, `docker compose up --build -d` (mock mode: `LLM_MODE=mock` in the environment), wait for `/api/health`. Desktop 1344 × 900: sign up (consent) → drop `samples/ott-01.mp4` → 5 of 5, Verified fault · Over the top, Likely cause, drill, mobility, Mock mode → press **New swing** in the rail (no reload) → drop area enabled, no echo → drop `samples/ee-01.mp4` → 5 of 5, No verified fault found. From a rejection: a generated no-person clip (ffmpeg colour clip in `D:\tmp-aicoach`) → "Cannot analyse" → New swing → enabled. From a failed analysis: route the analysis GET to a `failed` status in the browser (or the failed outcome's "New swing" link) → New swing → enabled. Phone 390 × 844: menu ≡ → New swing → enabled, upload goes to ready-to-send. Console checked. Screenshots to `screenshots/cr-2026-12-12/`. Delete the account (`DELETE /api/me`), close the session, `docker compose stop`, reset `clips.playback_state` of the 28 older dev clips if the startup catch-up changed them.

## Verification Result (2026-12-12)

- `npx vitest run src/modules/upload`: 9 files, 240 tests pass. The 5 new Activity tests that cover hide/show fail on the baseline `NewSwing.tsx` (checked by swapping it in) and pass with the fix; the library-full test passes on both (unchanged behaviour).
- `npm test`: ESLint clean, 71 files / 1377 tests pass.
- `uv run pytest tests/test_readme.py`: 42 passed.
- `npm run test:e2e` against the dev compose stack on :8080 in mock mode: **1 passed** (17.3 s) with `ott-01.mp4`. The first run failed on two wrong assertions in the new test (see Spec Change Log), not on the app.
- Stack notes: the author's `.env` points Caddy at host dev servers and sets `LLM_MODE=auto`, so the check ran `docker compose up --build -d` with `BACKEND_UPSTREAM=backend:8000`, `FRONTEND_UPSTREAM=frontend:3000` in the process environment and a throw-away compose override (in `D:\tmp-aicoach`) setting `LLM_MODE: mock` on the backend; `/api/config` showed `mock_mode: true`. `.env` was not read beyond variable names and not changed.
- Browser check (`playwright-cli -s=cr-2026-12-12`), desktop 1344 × 900: sign up → `ott-01.mp4` → 5 of 5, Verified fault, Verdict · Over the top, confidence: medium, Likely cause, Drill · for over the top (Pump drill), Mobility · for the likely cause, medical notice, Mock mode → rail **New swing** (client navigation) → drop zone enabled, "choose a file" not `aria-disabled`, input enabled, no echo → `ee-01.mp4` → 5 of 5, No verified fault found. Generated grey no-person clip → "Cannot analyse" → New swing → enabled, no echo, no message. Analysis GET routed to `status: failed` (`clean-01.mp4`) → "Something went wrong on my side…" → New swing → enabled. Phone 390 × 844: back to a result → Menu → New swing → enabled, no echo; `ott-01.mp4` → ready-to-send ("Send to the coach"). Console: one error only, the signed-out `401` on `GET /api/me` on the sign-up page (known session probe).
- Screenshots: [`screenshots/cr-2026-12-12/`](screenshots/cr-2026-12-12/) — `01-ott-01-verified-result-desktop.png`, `02-new-swing-after-result-desktop.png`, `03-ee-01-second-example-no-reload-desktop.png`, `04-rejected-no-person-desktop.png`, `05-failed-routed-desktop.png`, `06-new-swing-after-result-phone.png`, `07-ready-to-send-phone.png`.
- Cleanup: account deleted (`DELETE /api/me` → 204; no `cr-2026-12-12-*` or `uj5-smoke-*` users left), session closed, `docker compose stop` (nothing was running before), the 28 older dev clips set back from `failed` to `pending` (by the ids saved before start), `D:\tmp-aicoach` deleted.
- Not done: the coach's greeting time (`coachTime`) still shows the first visit's time after a return (cosmetic, left as designed).
