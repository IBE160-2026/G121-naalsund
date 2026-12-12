---
title: 'Story 4.5: Check each measurement against its rule in the Evidence panel'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: 'f6efb812a9e17b3f5f66aceb4b274e87de463f00'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-4-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** For a finished result the Evidence panel/drawer/tray still lists every measurement as a plain pin box: the player cannot see the deciding measurement against the rule threshold, its band, the other measurements or the clip checks, and a cold load or load failure shows no Evidence at all.

**Approach:** Let the engine add short ruler display strings to each measurement (AD-9: the frontend formats no number), then build shared `MeasurementCard` + `ThresholdRuler` + band-required `MeasurementValue`, a result section of the Evidence model (lead frames, dashed legend, cited card, "n more measurements", "Clip checks passed · n of n", remaining frames), and render it in panel, drawer (same content) and tray (frames + measurement cards in one row), with placeholders on cold load and the shared load-failure line.

## Boundaries & Constraints

**Always:**
- Engine: `MeasurementItem` gains optional `ruler: MeasurementRuler | None = None` (no `SCHEMA_VERSION` bump: an older stored result still validates and just has no ruler). `MeasurementRuler` = `value_display` (short, e.g. "7%", "12°"), `unit_line: Text | None` ("of body height" for `body_height_ratio`, else null), and four `RulerMark {value: float, display: Text}`: `start`, `end`, `potential`, `fault` (short displays). Built in `measures.py` from the rule's thresholds and direction; short strings come from one new `format_short(value, unit)` in `formatting.py` so `format_display == format_short + " " + unit_line` when there is a unit line. Range: `lo = min(0, value, potential, fault)`, `hi = max(...)`, rounded outwards to a step (ratio 0.05, degrees 5, ms 500, frames 5); `start` is the non-fault end and `end` the fault-side end (direction `above`: start=lo, end=hi; `below`: start=hi, end=lo); if `lo == hi`, widen by one step on the fault side. The frontend never computes a display.
- Frontend positions are proportional only: `pos(v) = clamp((v - start.value) / (end.value - start.value), 0, 1)`; fill runs from `pos(0)` to `pos(value)` (so a `below` fault fills toward the negative end, drawn on the right); ink tick at `pos(fault)` labelled `"rule " + fault.display`; for a measurement whose fault (any `faults[]` item with `deciding_measurement == key`) is `possible`, also a tick at `pos(potential)` labelled with `potential.display`; marker = card-filled circle with 3px teal ring at the value; mono end labels `start.display`/`end.display`. Track `bg-ruler-track` (decorative, `aria-hidden`); the card states value and rule in text for screen readers.
- `MeasurementValue({display, unitLine?, band, size})`: `band` is a **required** `ConfidenceLevel` prop; it always renders the `ConfidenceBand` next to the value. Every measurement shown in the result (card, more-measurements rows, tray cards) goes through it. The band is the item's `band`, displayed as is.
- `MeasurementCard`: `bg-evidence-tint` + teal border, pin + label, `MeasurementValue` (value in `type-measure-hero`, unit line ink-2), `ThresholdRuler`, band. No `ruler` (old result) → full `display`, no ruler, band still shown.
- Cited measurement: the selected entry if it is a measurement, else the default — the main verified fault's `deciding_measurement`; with no verified main fault the observation's `measurement_key`, else the first measurement in evidence order.
- Panel/drawer result order: header (pin icon, "Evidence", "{n} pins"/"1 pin" mono teal, subtitle "Measured from your clip. Cited pins light up."), lead frames (Story 4.4 slots), dashed legend, cited `MeasurementCard`, "{k} more measurements" disclosure (collapsed line = the other labels lower-cased joined " · "; expanded: each with pin, label, `MeasurementValue` with band; activating one selects it), "Clip checks passed · {passed} of {total}" disclosure (each `clip_checks` item with ✓ or medium `!` and its `display`; `warn` counts as passed; with `fps_warning` the shared `InlineMessage variant="warning"` line inside), then any remaining key frames. Disclosure state is component state (not persisted), `aria-expanded`, 44px hit area, chevron.
- Legend: one dashed sample line (`4 3`) + ink-2 meta per dashed role in the lead frames' overlays: `address_line` → "your hips at address", `ghost` → "your address pose", `downswing_path` → "downswing hand path"; none → no legend. Copy in `shared/evidence/copy.ts`.
- Count: chip "Evidence · n" and header count use the number of evidence items with a valid `E<n>` id (`model.count`, falling back to `pinCount`).
- Tray on a result: under "Evidence · pinned live", one horizontal row: lead frames, a `MeasurementCard` per measurement (cited first, then evidence order, `w-[260px]`), remaining frames.
- Cold load (`view` undefined, no error): the thread registers a placeholder model (address, impact, measurement dashed placeholders, "0 pins · Nothing measured yet."). Load failure (not 401/404/outdated): a model with `failed` + retry → panel/drawer/tray show the shared `LoadFailed` ("Couldn't load this. Try again.") inline under the header; no spinner anywhere.
- Fixtures: `frontend/src/test/fixtures/results.ts` with typed `AnalysisView`s: early extension (high, 120 fps), possible fault (medium), two verified faults, no fault with observation, no fault without observation, 60 fps (no band above medium, `fps_warning` set), old result without `ruler`.

**Never:**
- No percentage, no computed or raised band, no number formatting in the frontend (only positions).
- No change to `AnalysisResult` beyond the optional `ruler`, no migration, no `SCHEMA_VERSION` bump, no change to `rules.yaml` or thresholds.
- No `src/modules/result/` slice yet (mapping stays in `modules/upload/evidence.ts`, Story 4.4 Design Notes); `shared/` imports no slice.
- Never print `.env`; never touch `sprint-status.yaml`, `docs/prd/`, the UX folder or `EVAL_DATA_DIR`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Early extension | value 0.07, potential 0.047, fault 0.094, above | ruler "0%" → "10%", "rule 9%", value "7%", unit line "of body height" | — |
| Below direction | value -6, potential 0, fault -3 | start "0°", end "-10°"; fill from 0 toward end | — |
| Value on the good side, below | value 4, fault -3 | start "5°", end "-5°"; fill from pos(0) to pos(4) (toward start) | — |
| All zero | value 0, potential 0, fault 0 | widened by one step on the fault side | — |
| Possible fault | measurement's fault `possible` | potential tick with its display | — |
| No fault + observation | `main_finding: no_fault`, observation on `posture_angle_change` | card cites that measurement | — |
| No fault, no observation | — | card cites first measurement in evidence order | — |
| 60 fps | bands ≤ medium, `fps_warning` set | no "confidence: high"; warning line in clip checks | — |
| Old result | no `ruler` | full display, no ruler, band shown | — |
| Cold load | query pending | dashed placeholders, no spinner | — |
| Load failure | query error (500/network) | "Couldn't load this. Try again." in panel | retry refetches |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/formatting.py` -- `format_display`; add `format_short`, `unit_line` (single formatter, AD-9).
- `backend/engine/src/aicoach_engine/result.py:116-133` -- `ThresholdValue`, `MeasurementThresholds`, `MeasurementItem`; add `RulerMark`, `MeasurementRuler`, `ruler` field; export in `__all__` and `aicoach_engine/__init__.py` if items are re-exported there.
- `backend/engine/src/aicoach_engine/measures.py:322-352` -- `measure_detailed` builds `MeasurementItem`; rule `direction` from `rules.faults[...]` (`config/rules.yaml` `direction: above|below`).
- `backend/tests/engine/test_formatting.py`, `test_result.py` (schema tests `:237-341`), `test_measures*.py` -- add tests for `format_short`, ruler build (matrix rows).
- `backend/app/modules/coach/facts.py:170-178` -- explicit projection; unaffected (confirm the CoachFacts allow-list test still passes).
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate (`cd backend; uv run python -m app.export_openapi`, `cd frontend; npm run gen:api`); add `MeasurementItem` alias in `shared/api/index.ts`.
- `frontend/src/shared/evidence/model.ts` -- add `count?`, `failed?: {onRetry}`, `result?: {frames, legend, measurements, cited, clipChecks, otherFrames}`.
- `frontend/src/shared/evidence/EvidenceContent.tsx`, `EvidenceTray.tsx`, `EvidenceChip.tsx`, `EvidenceEntryBox.tsx`, `ConfidenceBand.tsx`, `copy.ts`, `index.ts` -- render the result section; count copy; load-failed line.
- `frontend/src/shared/ui/load-failed.tsx`, `inline-message.tsx`, `placeholder.tsx` -- reuse.
- `frontend/src/app/globals.css:46,207,414` -- `ruler-track`, `type-measure-hero`, `type-measure-card`; `type-row-title`.
- `frontend/src/modules/upload/evidence.ts` -- `resultEvidence`: build result section; add `loadingEvidence()` and `failedEvidence(onRetry)`.
- `frontend/src/modules/upload/SwingThread.tsx:129-130` -- register loading / failed models when `view` is undefined.
- `frontend/src/modules/upload/copy.ts:89-101` -- `EVIDENCE_COPY` (subtitle for result).
- DESIGN.md lines 641-645, 679 and `mockups/04-result.svg` Evidence panel (x≥1064) -- visual reference (read only).

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/formatting.py`, `result.py`, `measures.py` -- ruler model and build per Boundaries.
- `backend/tests/engine/` -- tests for `format_short`/`unit_line` and every ruler matrix row; schema test sees `ruler`.
- `frontend/openapi.json`, `schema.d.ts`, `shared/api/index.ts` -- regenerate + alias.
- `frontend/src/shared/evidence/ruler.ts` (new, pure positions), `ThresholdRuler.tsx`, `MeasurementValue.tsx`, `MeasurementCard.tsx`, `Disclosure.tsx` (new) -- components.
- `frontend/src/shared/evidence/` model/content/tray/chip/copy/index -- result section, count, failed state.
- `frontend/src/modules/upload/evidence.ts`, `SwingThread.tsx`, `copy.ts` -- model building, cold load, failure.
- `frontend/src/test/fixtures/results.ts` (new) -- typed fixtures per Boundaries.
- `frontend/src/shared/evidence/measurement.test.tsx` (new), `modules/upload/evidence.test.ts`, `SwingThread.test.tsx` -- Vitest: ruler positions (above, below, good side, clamp), labels "0%"/"rule …"/end, potential tick only for possible, band required (`// @ts-expect-error` without band), every fixture renders each `[data-slot=measurement-value]` with a `confidence:` band, 60 fps fixture has no "high", panel order, count copy, chip count = evidence items, disclosure expand/collapse and collapsed line, clip checks n of n with warning line, cited default for verified/no-fault/observation, selection switches the card, tray row content, cold-load placeholders, failure line + retry, old result without ruler.

**Acceptance Criteria:**
- Given a finished early-extension result at ≥1344px, when the thread is open, then the Evidence panel reads top to bottom: title with pin icon, "n pins", subtitle, two key frames, the dashed legend, the measurement card (label, 52px value, unit line, ruler with "0%", "rule …", max, band), "n more measurements", "Clip checks passed · n of n", and the chip reads "Evidence · n" with n = evidence items.
- Given the more-measurements and clip-checks rows, when activated, then each expands in place (other measurements with label, value, band, pin; every clip check with its display and, at 30–119 fps, the warning line) and collapses again; reopening the page shows them collapsed.
- Given a narrow laptop or a phone, when the drawer or tray opens on a result, then the drawer shows the same content and the tray shows frames and measurement cards in one horizontal row under "Evidence · pinned live".
- Given a cold load or a failed load, then dashed placeholders or "Couldn't load this. Try again." show in the Evidence area, never a spinner.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 28 findings — high 0, medium 1, low 15, false 12, maybe-false 0
- findings:
  - `[low]` `[patch]` (verification-gap) no test proves an outdated (409) or signed-out (401) cold read leaves the Evidence panel without a failure line or placeholders — added panel-rendering tests for both in `SwingThread.test.tsx`.
  - `[low]` `[patch]` (verification-gap) the tray's load-failure line is never rendered by a test — added a phone-width tray case with a `failed` model (line shown, Try again calls the retry) in `evidence.test.tsx`.
  - `[low]` `[reject]` (edge) a result with frames but no measurement items drops the measurement slot — the engine always writes every rule's measurement (`measure_detailed`, all four in rule order) before a result exists; a fallback adds a branch for a case users do not meet.
  - `[low]` `[reject]` (edge) a measurement evidence item whose key is missing from `measurements` is counted but not drawn — engine invariant (`evidence.py` builds one item per measurement); guarding it adds a fallback card type.
  - `[false]` `[reject]` (edge) a failed clip check would show "Clip checks passed · 4 of 5" — every `fail` check carries a rejection reason (`ingest.py:180-363`), so a `result` never holds one.
  - `[false]` `[reject]` (edge) duplicate `E<n>` IDs inflate the count — the engine's IDs are stable and unique (E1…En, Story 2.10).
  - `[low]` `[reject]` (edge) potential and rule labels can overlap when close — `rules.yaml` sets potential = half the fault (or 0 vs -3 on a ±5° ruler), so the labels sit ≥ ~30% of the ruler apart; collision logic adds branches. Recorded for the visual sign-off.
  - `[low]` `[reject]` (edge) the failure line stays up while Try again refetches — the browser check showed the result back within a second; a fetching guard adds state for a brief moment.
  - `[low]` `[reject]` (blind) the potential tick shows only on the cited card — the AC asks for it on the measurement card of a possible fault; activating that row (or the tray card) shows it.
  - `[false]` `[reject]` (blind) the clip-checks row looks passed with a failed check — same as the edge finding: a result has no `fail` check.
  - `[low]` `[reject]` (blind) a clip check's ✓/! mark is hidden from screen readers — the displays name the outcome ("View not checked", "Light not checked") and the fps warning is its own line; new sr copy not needed.
  - `[low]` `[reject]` (blind) the screen-reader text omits the potential threshold and range — the card states value and rule; the possible fault is named in Also checked (Story 4.9); new copy deferred to the screen-reader manual check.
  - `[medium]` `[patch]` (blind) picking a row under "n more measurements" unmounts the clicked button and drops keyboard focus — the list now stays relative to the default cited measurement; the selected row is lit with `aria-current` and keeps focus; test added.
  - `[low]` `[reject]` (blind) ruler labels can overlap — same as the edge label finding.
  - `[low]` `[reject]` (blind) the failure state's subtitle reads "0 pins · Nothing measured yet." — it matches the 0 count beside it and the line under it says what happened; changing copy is not needed.
  - `[false]` `[reject]` (blind) the phone tray drops the legend and clip checks — the AC defines the tray as frames and measurement cards in one row; the fps warning stays in the thread.
  - `[false]` `[reject]` (blind) `ruler_for` does not check non-finite input — `measure_detailed` raises on a non-finite value before `ruler_for`, and thresholds come from the validated rule table.
  - `[low]` `[patch]` (blind) `unit_line` repeats the unit list — now derived from `get_args(DisplayUnit)`.
  - `[low]` `[reject]` (blind) old stored results never get a ruler — deliberate, Design Notes [review]; new analyses carry it.
  - `[low]` `[reject]` (blind) a unit test's hand-made displays ("4 cm") are not engine-shaped — test-only data for slot ordering; no behaviour depends on it.
  - `[false]` `[reject]` (blind) a result with no pins still shows a count — the count counts the same valid `E<n>` items, so it is 0 too; tray selection and ms/frames rulers are covered by the pure ruler tests and the tray test.
  - `[false]` `[reject]` (intent) the engine and contract change sits outside the frontend slice — the AC's `[ASSUMPTION]` requires end labels from result display strings (AD-9); Design Notes [review].
  - `[false]` `[reject]` (intent) no `src/modules/result/` slice — Story 4.4 Design Notes keep the mapping in `modules/upload/` until the result sections move.
  - `[false]` `[reject]` (intent) drawer/tray tests use a harness, not the real page — the browser check drove the real page at 1344, 1100 and 390 px.
  - `[false]` `[reject]` (intent) the band walk covers only Evidence surfaces — no other surface renders a measured value yet; `MeasurementValue` is the shared component later sections must use.
  - `[false]` `[reject]` (intent) the ruler is optional for old results — Design Notes [review].
  - `[false]` `[reject]` (intent) extra frames after the clip-checks row and cold-load placeholders in the Story 3.7 layout — Design Notes [review]; the placeholders are the panel's final slots (frames + measurement).
  - `[low]` `[reject]` (intent) the fps warning is shared at component level, not one shared warning component — the AC asks for the same warning line; both use shared `InlineMessage variant="warning"` with the engine's `fps_warning` text.

## Design Notes

- **Ruler strings from the engine:** the AC requires end labels from result display strings (AD-9), and the result had none; the engine is the only formatter, so it gains `ruler`. Optional, so stored v1 results stay readable (no 409 for the author's existing analyses). [review]
- **Short displays:** "rule 9% of body height" plus two end labels do not fit a 344px ruler; DESIGN.md/the mockup use "0%", "rule 4%", "10%", and the card splits "7%" (52px) from "of body height" (unit line). The mockup's second unit line ("address → impact") is not in the result and is left out.
- **Clip checks:** the result carries five checks (view, framing, fps, light, swing; Story 2.7), not three; all are listed and counted, `warn` counts as passed (AC assumption). [review]
- **Remaining key frames** (e.g. top for early extension) render after the clip-checks row, keeping the AC's order for everything it names and every pin reachable for Story 4.6. [review]
- **Legend copy** beyond the mockup's "your hips at address" ("your address pose", "downswing hand path") is new wording for overlays the mockup does not show. [review]

## Verification

**Commands:**
- `cd backend; uv run pytest -q` and `uv run lint-imports` -- expected: all pass.
- `cd frontend; npm run test` and `npx tsc --noEmit` -- expected: eslint clean, Vitest pass (incl. `schema-fresh`), types clean.

**Browser check (D12, story key `4-5-check-each-measurement-against-its-rule-in-the-evidence-panel`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR`; `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=4-5` at 1344×900: sign up `d12-45-a@example.com`; send an early-extension tuning clip (read only) on `/swing/new`; at the outcome the panel shows frames, legend, measurement card with ruler labels and band, "n more measurements", "Clip checks passed · n of n"; expand both rows; chip/count match. Resize 1100×900: drawer has the same content. 390×844: tray row with frames and measurement cards. Reload with the network offline for `/api/analyses/*` (route abort) → "Couldn't load this. Try again." in the Evidence area. Console clean. Screenshots (panel, panel expanded, tray) to `docs/_bmad-output/implementation-artifacts/screenshots/4-5-check-each-measurement-against-its-rule-in-the-evidence-panel/`.
- Clean-up: `playwright-cli -s=4-5 close`, stop uvicorn and `next dev`, `docker compose stop`.

**Verification result (2026-12-05):**
- Before review: `uv run pytest -q` 1303 passed, 39 skipped; `uv run lint-imports` 5 kept; `npm run test` eslint clean, 48 files / 825 tests; `npx tsc --noEmit` clean.
- After the review patches: `npm run test` 48 files / 828 tests, `npx tsc --noEmit` clean; `uv run pytest -q` 1303 passed, 39 skipped; `uv run lint-imports` 5 kept.
- Browser check (D12) on :8080, `playwright-cli -s=4-5`, account `d12-45-a@example.com`, tuning clip `early-extension/IMG_3359.MOV` (read only), `LLM_MODE=mock`, scratch `DATA_DIR`:
  - 1344×900: panel reads Evidence · "7 pins" · "Measured from your clip. Cited pins light up." · Address/Impact frames · legend ("your hips at address", "your address pose") · card "Hip movement toward the ball" with "10%" + "of body height", ruler "0%" / "rule 9%" / "10%", "confidence: low" · "3 more measurements" (collapsed line "posture change in the downswing · hand path above the backswing path · trail-hip line change in the backswing") · "Clip checks passed · 5 of 5" · Top frame. Both rows expanded in place (three measurements with pin, display, band; five clip checks with displays). Chip "Evidence · 7".
  - 1100×900: drawer 408px with the same content (count, card, ruler, both rows).
  - 390×844: tray row E1, E2 frames, measurement cards E3–E6, E7 frame; no horizontal page scroll (scrollWidth 390).
  - `/api/analyses/*` routed to 500 and reloaded: the panel shows "Couldn't load this. Try again." with no spinner; after unrouting, Try again brought the result back.
  - Console: only the two forced 500s.
  - Screenshots: [panel](screenshots/4-5-check-each-measurement-against-its-rule-in-the-evidence-panel/desktop-panel-result.png), [expanded](screenshots/4-5-check-each-measurement-against-its-rule-in-the-evidence-panel/desktop-panel-expanded.png), [phone tray](screenshots/4-5-check-each-measurement-against-its-rule-in-the-evidence-panel/phone-tray-result.png), [load failed](screenshots/4-5-check-each-measurement-against-its-rule-in-the-evidence-panel/desktop-load-failed.png).
  - The browser check ran before the review patches (row list kept stable on selection; tests; formatter unit check); those are covered by Vitest/pytest.
  - Clean-up: browser closed, uvicorn and `next dev` stopped, `docker compose stop`.

**Manual checks pending (D2):** visual sign-off against `mockups/04-result.svg` and the [review] Design Notes; screen reader pass; 200 % text; remove the `d12-45-a` test account.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** The engine now adds a `ruler` to each measurement (short displays "7%", "rule 9%", the rounded ends "0%"/"10%", the unit line "of body height"; start = non-fault end, end = fault-side end; optional, no schema bump). The Evidence panel/drawer shows a finished result as: "n pins", "Measured from your clip. Cited pins light up.", the lead key frames, the dashed legend, the cited measurement card (52px value, unit line, threshold ruler with teal fill, rule tick, potential tick for a possible fault, ringed marker, band), "n more measurements" and "Clip checks passed · n of n" disclosures (with the fps warning line), then the remaining frames. The tray shows frames and measurement cards in one row. `MeasurementValue` requires `band`. The chip counts evidence items. A cold load shows dashed placeholders and a failed load shows "Couldn't load this. Try again." in panel, drawer and tray.
- **Files:**
  - `backend/engine/src/aicoach_engine/formatting.py`, `result.py`, `measures.py` -- `format_short`, `unit_line`, `MeasurementRuler`/`RulerMark`, `ruler_for`.
  - `backend/tests/engine/test_formatting.py`, `test_measures.py`, `test_result.py` -- ruler and formatter tests.
  - `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `index.ts` -- regenerated contract, aliases.
  - `frontend/src/shared/evidence/ruler.ts`, `ThresholdRuler.tsx`, `MeasurementValue.tsx`, `MeasurementCard.tsx`, `Disclosure.tsx`, `EvidenceResult.tsx` (new) -- result section components.
  - `frontend/src/shared/evidence/model.ts`, `copy.ts`, `EvidenceContent.tsx`, `EvidenceTray.tsx`, `EvidenceChip.tsx`, `index.ts` -- model, count, failure line, tray row.
  - `frontend/src/modules/upload/evidence.ts`, `SwingThread.tsx`, `copy.ts` -- result section model, cold load and failure models.
  - `frontend/src/test/fixtures/results.ts` (new), `frontend/src/shared/evidence/measurement.test.tsx`, `frontend/src/modules/upload/resultEvidence.test.tsx` (new), `evidence.test.ts`, `evidence.test.tsx`, `SwingThread.test.tsx` -- fixtures and Vitest.
  - `docs/_bmad-output/implementation-artifacts/screenshots/4-5-check-each-measurement-against-its-rule-in-the-evidence-panel/` -- browser check; `manual-checks.md` -- 4.5 lines.
- **Review:** 28 findings (high 0, medium 1, low 15, false 12). Patched 4 entries: medium 1 (row selection kept focus: stable list, lit selected row), low 3 (outdated/signed-out panel tests, tray failure-line test, `unit_line` from `get_args`). Nothing deferred; every rejected finding has its reason in the triage log.
- **Follow-up review recommended:** false -- first pass patched no high and only one medium (patched by verdict: medium 1, low 3).
- **Browser check (D12):** passed at 1344×900, 1100×900 (drawer) and 390×844 (tray), plus the load-failure state; 4 screenshots committed.
- **Manual checks (D2, in `manual-checks.md`):** visual sign-off incl. the [review] Design Notes; screen reader pass; 200 % text; remove the `d12-45-a@example.com` test account.
- **Residual risks:** ruler labels could crowd if a future rule sets potential close to fault; results stored before this story show no ruler; tray cards keep a fixed order (selection lights, never reorders).
