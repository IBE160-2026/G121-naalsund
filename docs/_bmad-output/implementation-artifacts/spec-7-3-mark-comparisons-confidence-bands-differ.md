---
title: 'Story 7.3: Mark comparisons whose confidence bands differ'
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_revision: '026af63eaf7b61b2bedf36ab7d216a9a0d9cc041'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-7-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** The compare page (Story 7.2) shows both values with their own confidence band, but nothing tells the player that a change between a `high` and a `low` value may be noise (FR-17, UX-DR46).

**Approach:** Add `bands_differ: bool` to each `CompareMeasurement`, computed in `swings/history/service.py` (`older.band != newer.band`); regenerate the contract; on `/history/compare` every row with `bands_differ: true` shows one inline warning (medium `!`, ink text) "Different confidence ({older band} vs {newer band}) — this difference may be noise, not a change.", linked to the row's values with `aria-describedby`.

## Boundaries & Constraints

**Always:**
- `bands_differ` is computed only in `swings/history/service.py`; the frontend reads it as given and never compares `older.band` with `newer.band` itself. The two band words in the copy are the response's `older.band` and `newer.band` strings, older first (left column order), inserted as is.
- Warning = the shared `InlineMessage` from `@/shared/ui` with `variant="warning"` and `role={null}` (static text, not an alert), with a stable `id` per row (e.g. `compare-warning-{key}`); the row's values container (the 2-column grid) is a `role="group"` named by the row label (`aria-labelledby`) and `aria-describedby` the warning id — only when the warning exists.
- Bands still render as word + bars on both sides of every row (`MeasurementValue`, unchanged).
- Contract: `uv run python -m app.export_openapi`, then `npm run gen:api`; `test_openapi.py` and `schema-fresh.test.ts` pass.
- Mock mode for all tests and the browser check; `.env` is never printed or changed (D3); `EVAL_DATA_DIR` read-only (D5).

**Never:** no new hue, no red fill, no modal, no banner, no new colour token; no delta/arrow/score/"better" claim; no change to the error checks, side ordering or measurement filtering of Story 7.2; no change to `GET /api/analyses`, `/api/me`, `GET /api/analyses/{id}`; no edits to PRD/UX/brief/research docs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Equal bands | both sides `high` (or both `medium`, both `low`) | `bands_differ: false`; page: no warning, both bands word + bars | — |
| high/low | older `high`, newer `low` (and reversed) | `bands_differ: true`; page warning "Different confidence (high vs low) — …" (reversed: "(low vs high)") | — |
| high/medium, medium/low | each pair, both orders | `bands_differ: true` | — |
| Under-120-fps clip | one side never `high` (e.g. `medium`), other `high` | same warning as any difference; no "better" text on the page | — |
| No common key | `measurements: []` | unchanged 7.2 behaviour, no warning | — |

</intent-contract>

## Code Map

- `backend/app/modules/swings/history/schemas.py` -- `CompareMeasurement{key, older, newer}`: add `bands_differ: bool` (docstring: computed by the service).
- `backend/app/modules/swings/history/service.py` -- `compare()` list comprehension building `CompareMeasurement`; set `bands_differ=item.band != newer_by_key[item.key].band`. `MeasurementItem.band` is `Band = Literal["high","medium","low"]` (`engine/src/aicoach_engine/rules.py:103`).
- `backend/tests/history/test_compare.py` -- `_two_results` helper (sets newer measurement[0] band `low`); two lines assert `"bands_differ" not in …` (happy-path test ~line 87 and `test_compare_is_in_the_contract` ~line 175): invert to the new contract. Seed helpers `_fault`/`_no_fault`/`_add` in `backend/tests/test_library_list.py` (fault measurement bands default `high`).
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate (`CompareMeasurement` type is aliased in `frontend/src/shared/api/index.ts`).
- `frontend/src/modules/history/ComparePage.tsx` -- `Comparison` renders each `<li data-slot="compare-measurement">` with label `<p>` and a `COLUMNS` grid of two `compare-cell`s; add ids, group role, `aria-describedby` and the warning after the grid.
- `frontend/src/modules/history/copy.ts` -- `COMPARE_COPY`: add `bandsDiffer: (older: string, newer: string) => \`Different confidence (${older} vs ${newer}) — this difference may be noise, not a change.\``.
- `frontend/src/shared/ui/inline-message.tsx` -- `InlineMessage({variant, id, role, className})`; `warning` = `text-confidence-medium` `!` (existing token). Usage pattern: `frontend/src/shared/evidence/EvidenceResult.tsx:173`.
- `frontend/src/modules/history/compare.test.tsx` -- fixture `item()` and a two-row `CompareOut` (rows: high/low and medium/high); add `bands_differ` to fixtures.

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/swings/history/schemas.py`, `service.py` -- add and compute `bands_differ` -- FR-17, AD-9.
- `backend/tests/history/test_compare.py` -- parametrized API test: equal bands (each of high/medium/low) → `false`; each different pair (high/medium, high/low, medium/low) in both orders → `true`; happy path now asserts `bands_differ` per entry; contract test asserts `bands_differ` is a required boolean on `CompareMeasurement` -- AC test suite.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate -- AR-23.
- `frontend/src/modules/history/copy.ts`, `ComparePage.tsx` -- warning per `bands_differ: true` row as in Boundaries -- FR-17, UX-DR3/19/46.
- `frontend/src/modules/history/compare.test.tsx` -- warning appears only on `bands_differ: true` rows (text with the response's band words, medium `!` mark, `data-variant="warning"`, no `role="alert"`), the group's `aria-describedby` equals the warning `id`; a `bands_differ: false` row has no warning and no `aria-describedby` and still both bands; a fixture with `bands_differ: false` despite differing bands shows no warning (proves the flag is used as given); no "better" text -- AC.

**Acceptance Criteria:**
- Given two compared analyses with a measurement `high` on one side and `low` on the other, when `GET /api/analyses/compare` returns, then that entry has `bands_differ: true` and equal-band entries have `bands_differ: false`.
- Given a `bands_differ: true` row, when the compare page renders, then the row shows the medium `!` and the one ink line "Different confidence (high vs low) — this difference may be noise, not a change." (band words from the response), referenced by the row's value group via `aria-describedby`, with no new hue, red fill, modal or banner.
- Given a `bands_differ: false` row, when the page renders, then no warning appears and both bands show as word + bars.
- Given the merged code, when the OpenAPI export and `gen:api` run, then the stale-contract tests pass.

## Spec Change Log

## Review Triage Log

### 2026-12-08 — Review pass
- verdicts: 15 findings — high 0, medium 0, low 10, false 5, maybe-false 0
- findings:
  - `[low]` `[patch]` Blind: the session log says the group role is set only when `bands_differ` is true, but the code sets it on every row — patched: the log line now says the group and label are always set and only `aria-describedby` depends on the flag (matches the spec).
  - `[low]` `[reject]` Blind: `bands_differ` has no OpenAPI description — developer-only; the field name and the schema comment are clear, and adding `Field(description=…)` means another contract regeneration for no user effect.
  - `[low]` `[patch]` Blind: no frontend test mixes a `true` and a `false` row — patched: new Vitest case in `compare.test.tsx` with one row of each, asserting the warning and `aria-describedby` only on the `true` row (the backend happy-path test already mixes rows per entry).
  - `[low]` `[patch]` Blind: `COPY.bandsDiffer` accepts any string — patched: typed with `ConfidenceLevel` from `@/shared/evidence`.
  - `[false]` `[reject]` Blind: the warning does not say which band belongs to which analysis — the copy is approved as written (D1.7, AC "(high vs low)"); the order is the visible column order, older left.
  - `[low]` `[reject]` Blind: IDs built from `m.key` only — one `Comparison` per page and keys are unique per result; `useId` guards a situation that does not exist.
  - `[low]` `[reject]` Blind: `newer_by_key[item.key]` looked up twice — cosmetic; same dict, same object, no behavioural effect.
  - `[false]` `[reject]` Blind: the medium-coloured `!` may read as a third band — UX-DR46 and the AC require the medium-coloured `!` and forbid any new hue.
  - `[low]` `[patch]` Blind: the screen-reader manual check points at the account the next line says to delete — patched: `manual-checks.md` now says to run it before removing the account, or on any two analyses whose rows show the warning.
  - `[false]` `[reject]` Edge: a repeated measurement key gives duplicate DOM ids — the engine emits one `MeasurementItem` per rule-table key; no stored result repeats a key (same finding rejected in Story 7.2).
  - `[false]` `[reject]` Edge: duplicate keys give duplicate rows in `service.compare` — same refutation.
  - `[low]` `[reject]` Intent: `aria-describedby` sits on the row's value group, not on the `li` — a description on a non-focusable, roleless `li` is not announced; the group is where a screen reader reads the values (spec Boundaries); real reading is a D2 manual check.
  - `[low]` `[reject]` Intent: no test models the under-120-fps case — by design (Design Notes): the engine caps the band, so the case is the generic medium/high pair, which both API and Vitest tests cover.
  - `[low]` `[reject]` Intent: no automated real-API-to-page test — the D12 browser check covered it on real analyses (two `true`, two `false` rows); an e2e test is Story 8.x scope.
  - `[false]` `[reject]` Intent: spoken screen-reader output untested — needs a person; recorded as a D2 manual check, which never blocks (D2).

## Design Notes

- **Band word order:** "(older vs newer)" — the same left-to-right order as the columns; the AC's "(high vs low)" is the example for an older `high` / newer `low` row.
- **Role:** the warning is part of the page content, not a response to an action, so `role={null}` (as the fps warning in `EvidenceResult`); it is announced through the group's `aria-describedby` when a screen-reader user reaches the values.
- **Under 120 fps:** no special case — the engine already caps the band, so the generic difference rule covers it (most conservative reading).

## Verification

**Commands:**
- `cd backend; uv run pytest tests/history tests/test_openapi.py tests/test_architecture.py -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass.
- Full backend suite in the background (`uv run pytest -q --basetemp=D:/tmp-aicoach/pytest`, ~20 min) -- expected: pass.
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `cd frontend; npx tsc --noEmit` and `npm test` -- expected: clean, all pass.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match (never print a match).

**Browser check (D12, story key `7-3-mark-comparisons-confidence-bands-differ`):**
- Start: `docker compose up -d db proxy` (`BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`); backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `FEATURE_HISTORY=true` in the process env (never `.env`), `MODELS_DIR=../eval/spike/.models`, `DATA_DIR=D:/tmp-aicoach/data`; frontend `npm run dev`; wait for `http://localhost:8080/api/health`.
- `playwright-cli -s=7-3` at 1344×900 on `http://localhost:8080`: sign up `d12-7-3-…@example.com`; send two tuning clips (read-only `EVAL_DATA_DIR`) and wait for results; from `/history` tick two and press "Compare these two"; confirm via the compare API response (`/api/analyses/compare`) which rows have `bands_differ: true`, and that exactly those rows show the `!` warning line with the right band words and the others none; check `aria-describedby` points at the warning (snapshot / eval); screenshot desktop; `resize 390 844` → no horizontal scroll, warning text wraps (screenshot). If the clips give no band difference, note it and rely on the Vitest test for the warning state (no data is forged in the DB). Console: no app errors.
- Clean up: `playwright-cli -s=7-3 close`; stop uvicorn, `next dev` and any worker; `docker compose stop`; reset dev clips the startup catch-up marked `failed` to `pending`; delete `D:/tmp-aicoach`.

**Manual checks (D2):** screen-reader reading of the warning with the values; remove D12 account `d12-7-3-*@example.com`.

**Verification result (2026-12-08):** focused suite (`tests/history`, `test_openapi.py`, `test_architecture.py`) 74 passed; full backend suite 1857 passed, 52 skipped (20 min 57 s, mock mode); `lint-imports` 5 kept, 0 broken; contract regenerated (`export_openapi`, `gen:api`: `bands_differ: boolean` required on `CompareMeasurement`); `npx tsc --noEmit` clean, ESLint clean on `src/modules/history`, `npm test` 71 files / 1370 tests pass; key regex grep: no match. Browser check through Caddy on 8080 (mock mode, `FEATURE_HISTORY=true` in the process env) on the D12 account `d12-7-3-…@example.com` with two tuning clips (`IMG_3359.MOV` early extension, `IMG_3373.MOV` clean), both `result`; on `/history` ticked both and pressed "Compare these two". The compare API returned four rows: `hip_toward_ball` low/low `false`, `posture_angle_change` low/medium `true`, `hand_path_over_top` medium/low `true`, `trail_hip_sway` low/low `false`. Exactly the two `true` rows show the `!` warning ("Different confidence (low vs medium) — …" and "(medium vs low) — …"), `data-variant="warning"`, no role; each row's value group has `role="group"`, `aria-labelledby` = the row label and `aria-describedby` = `compare-warning-{key}` only on those two rows; every row shows two bands (word + bars) ([compare-bands-differ-desktop.png](screenshots/7-3-mark-comparisons-confidence-bands-differ/compare-bands-differ-desktop.png)). At 390×844 `scrollWidth == clientWidth` (390) and the warning wraps to two lines ([compare-bands-differ-phone-390.png](screenshots/7-3-mark-comparisons-confidence-bands-differ/compare-bands-differ-phone-390.png)). Console: 0 errors, 0 warnings. Cleanup: session closed, uvicorn (with its worker) and `next dev` stopped, `docker compose stop`, the 28 catch-up `failed` dev clips set back to `pending`, `D:/tmp-aicoach` deleted.

**Manual checks pending (D2), recorded in `manual-checks.md`:** screen-reader reading of the warning with the values; remove the D12 account `d12-7-3-*@example.com`.

## Auto Run Result

Status: done
Blocking condition: none

**Summary.** `GET /api/analyses/compare` now returns `bands_differ: bool` on every measurement entry, computed in `swings/history/service.py` as `older.band != newer.band`; the contract (`openapi.json`, `schema.d.ts`) is regenerated with the field required. On `/history/compare` a row with `bands_differ: true` shows the shared `InlineMessage` (warning variant: medium-coloured `!`, ink text, no role) "Different confidence ({older band} vs {newer band}) — this difference may be noise, not a change.", with the band words from the response; each row's value grid is a `role="group"` labelled by the row label, and `aria-describedby` points at the warning only on those rows. The frontend never compares bands itself.

**Files changed**
- `backend/app/modules/swings/history/schemas.py`, `service.py` -- `bands_differ` field and computation.
- `backend/tests/history/test_compare.py` -- all 9 older/newer band pairs, happy path per entry, contract asserts the required boolean.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated contract.
- `frontend/src/modules/history/ComparePage.tsx`, `copy.ts` -- warning per `bands_differ: true` row, group + `aria-describedby`, copy typed with `ConfidenceLevel`.
- `frontend/src/modules/history/compare.test.tsx` -- warning only on `true` rows, flag used as given, mixed rows, no alert role, no "better" text.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`, `screenshots/7-3-mark-comparisons-confidence-bands-differ/` -- D2 lines, D12 evidence.

**Review findings.** 15 findings (low 10, false 5). Patched (4, all low): session-log wording, mixed-row Vitest test, `bandsDiffer` typed with the band union, manual-check note on the test account. Deferred: none. Rejected: 11, each with its reason in the Review Triage Log (no OpenAPI description, key-only IDs, double dict lookup, approved copy and medium `!`, duplicate keys impossible, `aria-describedby` on the group, fps case by the generic rule, e2e and screen-reader checks covered by D12/D2).

**Follow-up review recommended:** false (patched: 0 high, 0 medium, 4 low).

**Verification.** Focused suite 74 passed; full backend suite 1857 passed / 52 skipped (mock mode); `lint-imports` 5 kept; contract regenerated; after the review patches `npx tsc --noEmit` clean and `npm test` 71 files / 1371 tests pass; key regex grep: no match. D12 browser check: passed (Caddy on 8080, mock mode, `FEATURE_HISTORY=true`; two real tuning-clip analyses gave two `bands_differ: true` rows with the warning and two `false` rows without; 390 px no horizontal scroll; console clean; 2 screenshots).

**Manual checks pending** (in `manual-checks.md`): screen-reader reading of the warning with the values; remove `d12-7-3-*@example.com`.

**Residual risks:** the warning names the bands in column order (older first) without naming the sides, as in the approved copy; the screen-reader announcement is only checked through attributes until the manual check is done.
