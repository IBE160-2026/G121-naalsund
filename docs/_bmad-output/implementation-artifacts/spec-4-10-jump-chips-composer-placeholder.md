---
title: 'Story 4.10: Jump through a long result and see where the coach chat will go'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: 'b1386120f5fb083fbb4495c49d3eabc3b93182bd'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-4-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The new-swing page still shows the disabled composer when chat_enabled is false.
    evidence: |-
      frontend/src/modules/upload/NewSwing.tsx:295 renders DisabledComposer without a chat_enabled check (pre-existing, Epic 3); this story gates only the result. Epic 6 should apply the same gate or decide to keep it.
    location: >-
      frontend/src/modules/upload/NewSwing.tsx:295
    severity: low
---

<intent-contract>

## Intent

**Problem:** A finished result is a long thread (verdict, explanation, why, practise, also checked; doubled with two faults) with no index, and the thread does not show where the coach chat will be. `/api/config` has no `chat_enabled` field yet, so the frontend cannot tell whether chat is cut.

**Approach:** Add a "Jump to" chip bar under the result page header that lists one chip per existing result section (per fault when several), scrolls to it and focuses its heading, and follows the scroll. Add `chat_enabled` (= `FEATURE_CHAT`) to `GET /api/config` and show the disabled composer at the end of a result only when it is `true`.

## Boundaries & Constraints

**Always:**
- **Backend:** `ConfigOut.chat_enabled: bool` set from `settings.FEATURE_CHAT` in `system/service.get_config`; nothing else in config changes. Regenerate `frontend/openapi.json` (`uv run python -m app.export_openapi`) and `schema.d.ts` (`npm run gen:api`).
- **Chip bar** (`modules/result/JumpChips.tsx`, `data-slot="jump-chips"`, `<nav aria-label="Jump to">`): rendered by `SwingThread` directly under `PageHeader` only when the outcome is `result` with a `view.result`; "Jump to" in `type-meta text-ink-2`, then the chips in one row that never widens the page (`overflow-x-auto` on the row, chips `shrink-0`), hairline under the bar, sticky at `top-0` with paper fill so it stays visible while the window scrolls.
- **Targets** come from one pure `jumpTargetsOf(result)` in `select.ts` returning `{id, label}` in reading order, using the same conditions as the sections render: with verified faults (band order of `verifiedFaults`) → every fault's Verdict, then per fault Why (only if `chainLinksOf(fault)` non-empty) and Practise (only if `exercisesOf` has a drill or mobility), then "Also checked" (only if `otherFaults` non-empty). Labels: one verified fault → "Verdict", "Why", "Practise", "Also checked"; two or more → "Verdict · {fault.label}", "Why · {fault.label}", "Practise · {fault.label}", "Also checked". No verified fault → one chip "Verdict" pointing at the no-fault message; never Why or Practise. No "Ask the coach" chip in any state.
- **Ids** from one helper (e.g. `jumpId(kind, faultKey?)` → `jump-verdict-early_extension`, `jump-also-checked`, `jump-no-fault`) used by both the chips and the sections, so they never drift.
- **Headings:** each target section holds an `<h2 id={id} tabIndex={-1}>` focus target (`outline-none`, `scroll-mt` ≥ the sticky bar height): Verdict/Why/Practise get an `sr-only` h2 whose text is the full label "Verdict · {fault}", "Why · {fault}", "Practise · {fault}"; the visible "Also checked" title and the visible "No verified fault found" title become the h2 (same classes). Existing section `aria-label`s and `data-slot`s stay.
- **Activate:** a chip is a `<button>` (or `a href="#id"` with handler); click scrolls the heading's section into view (`block: "start"`, `behavior: "smooth"` — `"auto"` when `useMedia(REDUCED_MOTION_QUERY)` is true) and moves focus to the h2 with `preventScroll`; it becomes active at once.
- **Active chip follows scroll:** the active chip is the last target whose heading top is at or above the bar's bottom edge (+ small slack); before the first one, the first chip; at the end of the page, the last chip. Computed on window `scroll`/`resize` (rAF-throttled, listener removed on unmount). Active chip = `jump-chip-active` (`bg-ink text-ink-on-dark`, no border) with `aria-current="true"`; others = `jump-chip` (`bg-card border border-hairline text-ink`). Both `h-[34px] rounded-full px-3.5 type-chip`.
- **Hit area:** each chip keeps the 34px look and has a 44px hit area (a `max-md:after:-inset-y-[5px]` style pseudo-element like `PHONE_HIT_AREA`, or `min-h-11` wrapper with the 34px pill inside) and the global focus-visible ring; DOM order = visual order = reading order.
- **Composer:** `modules/result/ResultComposer.tsx` renders `DisabledComposer` (`shared/conversation`, text "You can ask the coach once the result is ready.") as the last element of `ResultView` in both branches, only when `useConfig().data?.chat_enabled === true`; `false` or not yet loaded → nothing. No grounding note, suggested prompt, send button or input.
- All new copy in `modules/result/copy.ts` (`jumpTo`, `jump.verdict/why/practise/alsoChecked`, label-with-fault helper).

**Never:**
- No "Ask the coach" chip, link or composer focus logic; no chat endpoints, grounding note, suggested prompts (Epic 6).
- No change to section order, contents or the phone order (Story 4.11); no `rules.yaml`, engine, schema or migration change.
- No CSS scroll-behavior on `html` (only the JS call decides smooth vs instant).
- Never print `.env`; never touch `sprint-status.yaml`, `docs/prd/`, the UX folder or `EVAL_DATA_DIR`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| One fault | `earlyExtension` | chips Verdict · Why · Practise · Also checked; first active | — |
| Two faults | `twoVerifiedFaults` | Verdict · A, Verdict · B, Why · A, Practise · A, Why · B, Practise · B, (Also checked if any other fault), A = higher band | — |
| No fault | `noFaultNoObservation`, `noFaultWithObservation`, `possibleFault` | only "Verdict" → no-fault h2 | — |
| Missing section | fault without chain / exercises; all faults verified | that Why / Practise / Also checked chip absent | — |
| Activate | click "Practise" | `scrollIntoView` on its section with smooth; `document.activeElement` = Practise h2; chip active | — |
| Reduced motion | matchMedia reduce true | `scrollIntoView` with `behavior: "auto"` | — |
| Scroll | heading tops mocked past the bar | active chip = that section's chip | — |
| Chat on | config `chat_enabled: true` | disabled composer last in the result; no grounding note / prompt / send | — |
| Chat off / unknown | `false`, missing, or config not loaded | no composer and no chat UI; rest unchanged | — |
| Not a result | rejection, failed, active, cold load | no chip bar, no composer | — |

</intent-contract>

## Code Map

- `backend/app/modules/system/schemas.py:31` `ConfigOut` -- add `chat_enabled: bool`; `service.py:19` `get_config` -- fill from `settings.FEATURE_CHAT` (`core/settings.py:57`).
- `backend/tests/test_config.py` -- expected dicts gain `chat_enabled`; add a parametrized `FEATURE_CHAT` true/false test (pattern `_config` with `monkeypatch.setenv` + `get_settings.cache_clear()`).
- `backend/app/export_openapi.py` + `tests/test_openapi.py` -- freshness of `frontend/openapi.json`; `frontend/src/shared/api/schema-fresh.test.ts` -- freshness of `schema.d.ts`.
- `frontend/src/modules/upload/SwingThread.tsx:217-235` -- `PageHeader` then `body`; insert `<JumpChips result=… />` between them for a `result` outcome (import via `@/modules/result` index).
- `frontend/src/modules/result/ResultView.tsx` -- add `<ResultComposer />` last in both branches.
- `frontend/src/modules/result/select.ts` -- `verifiedFaults`, `chainLinksOf`, `exercisesOf` (may live in `ExerciseCard`/`select`), `otherFaults`; add `jumpId`, `jumpTargetsOf`.
- `VerdictSection.tsx`, `ChainCard.tsx` `WhySection`, `ExerciseCard.tsx` `PractiseSection`, `AlsoChecked.tsx` (title `<p>` → `<h2>`), `NoFaultMessage.tsx` (title `<p>` → `<h2>`) -- add id'd focusable headings.
- `frontend/src/modules/result/index.ts` -- export `JumpChips`.
- `frontend/src/shared/evidence/useMedia.ts` -- `useMedia`, `REDUCED_MOTION_QUERY` (exported from `@/shared/evidence`? check index; import path accordingly).
- `frontend/src/shared/evidence/Cite.tsx:12` -- `PHONE_HIT_AREA` pseudo-element pattern for the 44px hit area.
- `frontend/src/shared/conversation/DisabledComposer.tsx` -- reuse as is.
- `frontend/src/app/globals.css:393` -- `type-chip`; tokens `bg-ink`, `text-ink-on-dark`, `bg-card`, `border-hairline`.
- `frontend/src/test/fixtures/results.ts` -- `RESULT_FIXTURES`; `modules/result/practise.test.tsx` -- render harness with `/api/config` stub; `modules/upload/SwingThread.test.tsx:87` -- `configReply` stub.
- Tests that build typed `ConfigOut` objects may need `chat_enabled` for `tsc`.

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/system/schemas.py`, `service.py`, `tests/test_config.py` -- `chat_enabled` + tests; regenerate `frontend/openapi.json`.
- `frontend/src/shared/api/schema.d.ts` -- `npm run gen:api`; update `useConfig.ts` doc comment.
- `frontend/src/modules/result/copy.ts`, `select.ts` (+ `select.test.ts`) -- copy, `jumpId`, `jumpTargetsOf` over every matrix row.
- `frontend/src/modules/result/JumpChips.tsx` (new) -- bar, chips, activate, scroll tracking.
- Section files listed in Code Map -- headings with ids.
- `frontend/src/modules/result/ResultComposer.tsx` (new), `ResultView.tsx`, `index.ts`.
- `frontend/src/modules/upload/SwingThread.tsx` -- mount the bar for results only.
- `frontend/src/modules/result/jump-chips.test.tsx` (new) -- matrix rows: chip labels/order per fixture, classes (active ink, 34px, rounded-full), `aria-current`, click → `scrollIntoView` args (smooth vs reduced) and focus on the h2, scroll tracking with mocked `getBoundingClientRect`, every chip id resolves to an element in the rendered `ResultView` for every `RESULT_FIXTURES` entry, no "Ask the coach" text; composer shown only for `chat_enabled: true`, no grounding note/prompt/send; `SwingThread.test.tsx` -- bar under the header for a result, absent for rejection/failed/active.

**Acceptance Criteria:**
- Given a result at 1344px, when the page renders, then "Jump to" with the chips sits directly under the header hairline, and activating one scrolls to its section and focuses its heading; scrolling moves the ink chip.
- Given a 390px and 320px viewport, then the chip row does not widen the page (no horizontal page scroll) and each chip has a ≥44px hit area.
- Given `FEATURE_CHAT` true/false, then `GET /api/config` returns `chat_enabled` equal to it and the result shows the disabled composer or no chat UI at all.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 27 findings — high 0, medium 2, low 14, false 11, maybe-false 0
- findings:
  - `[low]` `[patch]` (edge) chip row not positioned, so `chip.offsetLeft` is measured from the sticky nav and the keep-active-chip-visible scroll is off on phones — row div got `relative`.
  - `[low]` `[patch]` (edge) active chip never computed on mount (restored scroll keeps "Verdict") — the effect calls `schedule()` once after adding listeners; mount-time test added.
  - `[low]` `[patch]` (edge) `scrollend` release only clears the lock, no catch-up recompute — `release` now clears the lock and schedules; covered by the new jump test.
  - `[low]` `[reject]` (edge) browsers without `scrollend` fall back to the 1000 ms lock, so a smooth scroll longer than 1 s may flick through chips — rare (jumps within one result take well under 1 s) and a scroll-idle fallback adds a new branch; after the lock the geometry is correct again.
  - `[false]` `[reject]` (edge) two verified faults with the same key give duplicate ids — fault keys are unique per result (one item per rule-table fault, `decide.py`), and React keys in `ResultView` already rely on it.
  - `[false]` `[reject]` (intent) backend change outside the frontend slice — needed: `/api/config` had no `chat_enabled`, and the ACs observe that field; recorded in Design Notes.
  - `[false]` `[reject]` (intent) sticky bar not asked for — a design choice so the "active chip follows scroll" AC is visible; marked [review] in Design Notes and in `manual-checks.md`.
  - `[false]` `[reject]` (intent) scroll/focus/phone geometry tested only at call/class level — the D12 browser check measured landing, focus, 34px/44px and no page scroll at 390/320 px (Verification result).
  - `[false]` `[reject]` (intent) two-fault order (verdicts first) and the single no-fault "Verdict" chip differ from other readings — both follow reading order and the AC assumptions; recorded in Design Notes [review].
  - `[false]` `[reject]` (intent) composer only on results, at the end of `ResultView` — the AC is "When the result renders"; the browser check saw it last in the real thread.
  - `[medium]` `[patch]` (blind) after a jump the section lands at its 64 px scroll margin, below the edge (bar ≈53 + SLACK 8), so the next recompute lit the previous chip — SLACK raised to 32 (covers 64 px and the Also checked title at ≈81 px); jump test pins it (fails with SLACK 8).
  - `[low]` `[patch]` (blind) `offsetLeft` from the wrong parent — same root cause as the edge finding; same fix.
  - `[low]` `[patch]` (blind) no initial compute on mount — same as the edge finding; same fix.
  - `[low]` `[patch]` (blind) lock can leave a stale chip / no-`scrollend` fallback — release now recomputes; the fallback part rejected as above.
  - `[low]` `[patch]` (blind) unmount test does not check `scrollend` — added.
  - `[low]` `[reject]` (blind) region `aria-label` and the new h2 announce the same words; nav label repeats the visible "Jump to" — the spec keeps existing labels to avoid churn; a repeated name is verbose, not wrong.
  - `[low]` `[reject]` (blind) focused headings have `outline-none` — they are script-only focus targets (`tabIndex=-1`, not in tab order); the chips keep the focus ring; the scroll shows where focus went.
  - `[false]` `[reject]` (blind) placeholder text contradicts a finished result — the exact text is required by the AC and the cross-epic hand-off (epics.md line 308), approved as written (D1).
  - `[false]` `[reject]` (blind) config test tautological — the parametrized test pins both `true` and `false`, and the default is pinned in `test_settings.py:25`.
  - `[low]` `[patch]` (blind) `VerdictSection` builds its class with a template literal — now `cn(...)`.
  - `[low]` `[reject]` (blind) no keyboard-activation / missing-target / changing-ids tests — the chips are native buttons (Enter/Space = click); a missing target cannot happen (ids come from the same helper as the sections, checked over every fixture).
  - `[false]` `[reject]` (blind) `ConfigOut` docstring "only fields whose feature exists" now wrong — the feature (chat cut state and composer placeholder) exists in this story.
  - `[low]` `[reject]` (blind) composer appears after config loads and shifts the end-of-page rule — config is fetched once by the shell (`staleTime: Infinity`) before the result loads; the next scroll recomputes anyway.
  - `[medium]` `[patch]` (verification-gap) click lock and release untested — jump test added (click Practise, heading at 64, scroll + scrollend keep Practise).
  - `[low]` `[defer]` (verification-gap) `NewSwing` still shows the disabled composer with `chat_enabled: false` — pre-existing (Story 3.x); the AC scopes this story to the result; deferred to Epic 6.
  - `[false]` `[reject]` (verification-gap) next scroll after a click lights the previous chip — same root cause as the blind medium; fixed there (counted once there; this row records the duplicate).
  - `[false]` `[reject]` (verification-gap) no compute on mount — duplicate of the edge finding, fixed there.

## Design Notes

- **`chat_enabled` now, not in Epic 6:** AR-24 says each config field arrives with its feature; this story is the first consumer (the composer placeholder and the cut state), so it adds the field. Epic 6's AC ("`chat_enabled` equals `FEATURE_CHAT`") is then already met.
- **Headings:** the result sections have no visible headings in mockup 04, so Verdict/Why/Practise get visually hidden `h2`s as focus targets (also useful for screen-reader heading navigation); the scroll brings the section's visible top into view. "Also checked" and "No verified fault found" already have visible titles, which become the `h2`.
- **Sticky bar [review]:** "active chip follows scroll" only helps if the chips stay visible, so the bar sticks to the top of the window. The phone top bar is not sticky, so `top-0` is correct on every width.
- **No-fault chips [review]:** the only section is the no-fault answer, shown as a single "Verdict" chip (the AC assumption "only chips for sections that exist").
- **Two-fault labels:** "Verdict · Loss of posture" (AC assumption), in reading order: verdicts first (they sit together at the top), then each fault's Why and Practise.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/test_config.py tests/test_openapi.py -q` then the full `uv run pytest -q` -- expected: all pass.
- `cd backend; uv run ruff check . ; uv run lint-imports` (if configured) -- expected: clean.
- `cd frontend; npx tsc --noEmit` -- expected: no errors.
- `cd frontend; npm run test` -- expected: eslint clean, all Vitest files pass (incl. schema freshness).

**Browser check (D12, story key `4-10-jump-chips-composer-placeholder`):**
- Start as Story 4.9: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` and the worker with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR`; `npm run dev`; wait for `http://localhost:8080/api/health` 200. `FEATURE_CHAT` from settings default (true).
- `playwright-cli -s=4-10` at 1344×900: sign up a fresh account; send tuning clip `early-extension/IMG_3359.MOV` (read only). Check "Jump to" under the header with Verdict · Why · Practise · Also checked, Verdict ink; click "Practise" → section in view, focused element is the Practise h2, Practise chip ink; scroll to top → Verdict ink again; disabled composer last with "You can ask the coach once the result is ready."; no "Ask the coach". Send `ren/IMG_3373.MOV`: one "Verdict" chip. Resize 390×844 and 320×700: `scrollWidth` = viewport width; chip hit area ≥44px (evaluate the `::after` box or the button box). Console clean. Restart the backend with `FEATURE_CHAT=false` and reload: no composer.
- Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/4-10-jump-chips-composer-placeholder/`.
- Clean-up: `playwright-cli -s=4-10 close`, stop uvicorn, worker and `next dev`, `docker compose stop`.

**Manual checks (D2):** a screen reader pass over the chip bar and the headings; reduced motion with the OS setting; visual sign-off of the sticky bar against mockup 04.

**Verification result (2026-12-05):**
- Backend: `uv run pytest -q` 1310 passed, 39 skipped; `uv run lint-imports` 5 contracts kept. Ruff is not installed in the backend environment (`uv run --with ruff` reports the same 68 pre-existing errors with and without this change; none in lines this story added).
- Frontend: `npx tsc --noEmit` clean (after fixing one test-only type error); `npm run test` eslint clean, 58 files / 1066 tests passed (schema freshness included).
- Browser check (D12) on :8080, `playwright-cli -s=4-10`, account `d12-410-a@example.com`, `LLM_MODE=mock`, scratch `DATA_DIR`.
  - `early-extension/IMG_3359.MOV` at 1344×900, `FEATURE_CHAT=true`: `navigation "Jump to"` directly under the page header (24px below its hairline) with Verdict · Why · Practise · Also checked, Verdict ink with `aria-current`; bar `position: sticky`. Click "Practise" → focus on `H2#jump-practise-early_extension` ("Practise · Early extension"), Practise ink, bar stuck at top 0. Scroll to top → Verdict; scroll to the Why section → Why. Disabled composer is the last element of the result ("You can ask the coach once the result is ready."); no "Ask the coach", grounding note or prompt.
  - `ren/IMG_3373.MOV` (clean): one chip "Verdict"; clicking it focuses `jump-no-fault` (the visible "No verified fault found" h2); composer last.
  - 390×844 and 320×700: `scrollWidth` = viewport width; chips 34px tall with a 44px hit area; the chip row scrolls sideways inside itself.
  - Backend restarted with `FEATURE_CHAT=false`: `/api/config` `chat_enabled: false`; the result shows the same four chips, no composer, no "Ask the coach"; the result ends with Also checked.
  - Console: only the expected 401 from `/api/me` on the signed-out sign-up page; none on the result pages.
  - Screenshots: [desktop chips](screenshots/4-10-jump-chips-composer-placeholder/desktop-jump-chips.png), [after Practise](screenshots/4-10-jump-chips-composer-placeholder/desktop-after-practise.png), [phone 320](screenshots/4-10-jump-chips-composer-placeholder/phone-320-jump-chips.png), [no fault](screenshots/4-10-jump-chips-composer-placeholder/desktop-no-fault.png).
  - Clean-up: browser closed, uvicorn and `next dev` stopped, `docker compose stop`.
- After the review patches (JumpChips SLACK 32, row `relative`, compute on mount, recompute on `scrollend`; `VerdictSection` `cn`; three tests): `tsc --noEmit` clean; `npm run test` eslint clean, 58 files / 1068 tests passed. Backend untouched by the patches (pytest result above stands). The browser check was not repeated after the patches.

**Manual checks pending (D2):** a screen reader pass over the chip bar and the jump headings; a jump with the OS reduced-motion setting on (instant scroll); visual sign-off of the sticky bar, the 24px gap under the header hairline and the chip look against mockup 04 [review]; after the review patch, a quick real-browser check that the clicked chip stays ink after a small scroll; remove the `d12-410-a@example.com` test account.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** A finished result now has a sticky "Jump to" chip bar under the page header (Verdict · Why · Practise · Also checked; one Verdict/Why/Practise per fault with the fault name when several; a single "Verdict" on a no-fault result; never "Ask the coach"). A chip scrolls to its section (instant under reduced motion), focuses its heading and turns ink; the ink chip follows the window scroll. `GET /api/config` now returns `chat_enabled` (= `FEATURE_CHAT`), and the result ends with the disabled composer ("You can ask the coach once the result is ready.") only when it is true; false → no chat UI at all.
- **Files:**
  - `backend/app/modules/system/schemas.py`, `service.py` -- `ConfigOut.chat_enabled` from `FEATURE_CHAT`.
  - `backend/tests/test_config.py`, `test_openapi.py` -- the field, true/false test.
  - `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `useConfig.ts` -- regenerated contract, doc comment.
  - `frontend/src/modules/result/JumpChips.tsx` (new) -- chip bar, jump, scroll tracking.
  - `frontend/src/modules/result/JumpHeading.tsx` (new) -- hidden focus `h2` and scroll margin.
  - `frontend/src/modules/result/ResultComposer.tsx` (new) -- disabled composer gated on `chat_enabled`.
  - `VerdictSection.tsx`, `ChainCard.tsx`, `ExerciseCard.tsx`, `AlsoChecked.tsx`, `NoFaultMessage.tsx` -- id'd focus headings.
  - `select.ts`, `copy.ts`, `ResultView.tsx`, `index.ts` -- `jumpId`, `jumpTargetsOf`, copy, composer, export.
  - `frontend/src/modules/upload/SwingThread.tsx` -- mounts the bar under the header for results only.
  - Tests: `jump-chips.test.tsx` (new), `select.test.ts`, `SwingThread.test.tsx`, `NewSwing.test.tsx` (typed config).
  - `docs/_bmad-output/implementation-artifacts/screenshots/4-10-jump-chips-composer-placeholder/` -- 4 screenshots; `manual-checks.md` -- 4.10 lines.
- **Review:** 27 findings (high 0, medium 2, low 14, false 11). Patched: the post-jump active-chip fallback (medium), the untested click lock (medium), row offset, compute on mount, recompute on `scrollend`, unmount test, `cn` in `VerdictSection` (low). Deferred 1 (low): `NewSwing` still shows the disabled composer when chat is off (pre-existing). Every rejected finding has its reason in the triage log.
- **Follow-up review recommended:** true -- two medium entries were patched (counts: medium 2, low 5). Unverified risk: the patched scroll-tracking logic (SLACK 32, recompute on mount and on `scrollend`) is covered by jsdom tests with mocked geometry only; it was not re-run in a real browser.
- **Verification:** backend pytest 1310 passed / 39 skipped, lint-imports clean; frontend `tsc` clean, `npm run test` 58 files / 1068 tests.
- **Browser check (D12):** passed at 1344×900, 390×844 and 320×700 with `early-extension/IMG_3359.MOV` (four chips, Practise jump focuses its h2, ink chip follows scroll, composer last) and `ren/IMG_3373.MOV` (single Verdict chip → no-fault h2); with `FEATURE_CHAT=false` no composer and no chat UI. Mock mode; console clean apart from the expected signed-out 401. 4 screenshots committed.
- **Manual checks (D2, in `manual-checks.md`):** screen reader pass; reduced motion; visual sign-off of the sticky bar [review]; real-browser re-check of the patched active-chip logic; remove the test account.
- **Residual risks:** the sticky bar, the "verdicts first" two-fault order and the single no-fault "Verdict" chip are interpretations marked [review]; `chat_enabled` was added here rather than in Epic 6; `NewSwing` composer gating deferred.
