---
title: 'Story 7.2: Compare two analyses side by side'
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_revision: '1e794e0a4b5850ed1feec8913a30e55edd906ea3'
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

**Problem:** `/history` (Story 7.1) lists every analysis, but a player cannot put two of them next to each other to see whether a drill is moving a measurement (FR-17, SM-12).

**Approach:** Add `GET /api/analyses/compare?a=&b=` in a new backend slice `app/modules/swings/history/` (behind `FEATURE_HISTORY`, owner-scoped, older analysis first, one entry per measurement key both stored results share, each side the stored engine `MeasurementItem` copied as is); add "Compare" ticks and a "Compare these two" button on `/history`, and a signed-in page `/history/compare?a=…&b=…` that shows both sides' headers and each common measurement's `display` + confidence band side by side.

## Boundaries & Constraints

**Always:**
- Check order in `swings/history/service.py`: flag (`404 feature_disabled`) → `a == b` (`422 compare_same_analysis`) → ownership of both via `repo.get_analysis_with_clip(user_id=…)` (either missing/foreign → `404 not_found`, body is the plain envelope, no data of either side) → status of both `result` (else `409 compare_not_available`) → `schema_version` of both (else `409 result_outdated`). Missing `a`/`b` or a non-UUID → FastAPI validation → `422 validation_error` envelope.
- New codes `COMPARE_SAME_ANALYSIS = "compare_same_analysis"` and `COMPARE_NOT_AVAILABLE = "compare_not_available"` in `ErrorCode` + `MESSAGES` ("Choose two different analyses to compare." / "You can compare two analyses once both have a result."), and added to the 409/422 descriptions in `ERROR_RESPONSES`.
- History router is included in `app/main.py` **before** `analysis_router`, so `/api/analyses/compare` never reaches `GET /api/analyses/{analysis_id}`; a test proves it (flag on → 200 / flag off → `feature_disabled`, never the UUID-parse 422).
- Response values are copied from the stored `AnalysisResult.measurements` (the engine `MeasurementItem` model, no `dict`/`Any`), never recomputed or reformatted; measurement order = the older result's `measurements` order, filtered to keys present in both. Sides ordered by `(created_at, id)` ascending.
- Side `main_finding_label` comes from the existing `_finding()` in `swings/library/rows.py` (same label as the history row); `clip_deleted = clip is None`.
- `swings/history/` never imports `repo_system.py`; `uv run lint-imports` and `tests/test_architecture.py` pass.
- Frontend: data only through TanStack Query (`apiGet("/api/analyses/compare", { query })`); the page formats no number and computes no delta/percentage/arrow/score/chart and no "better" claim. Band via `MeasurementValue`/`ConfidenceBand` from `@/shared/evidence` (word + bars). Flag via `useConfig().history_enabled` (anything but `true` → `notFound()`).
- After the schema change: `uv run python -m app.export_openapi`, then `npm run gen:api`; stale-contract tests pass.
- Mock mode for all tests and the browser check; `.env` is never printed or changed (D3); `EVAL_DATA_DIR` read-only (D5).

**Never:** no `bands_differ` field and no different-band warning (Story 7.3); no change to `GET /api/analyses`, `/api/me` or `GET /api/analyses/{id}`; no new `NEXT_PUBLIC_*` flag; no interactive element inside the row `Link`; no edits to PRD/UX/brief/research docs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Happy path | flag on, A's two `result` analyses, newer passed as `a` | 200; `older` = earlier `created_at`; `measurements` = shared keys, each `{key, older: MeasurementItem, newer: MeasurementItem}` equal to the stored items | none |
| Flag off | `FEATURE_HISTORY=false` | 404 `feature_disabled` | envelope |
| Route order | `/api/analyses/compare?a=…&b=…` | compare route answers, not `{analysis_id}` | — |
| Foreign / unknown | A's id + B's id (either slot), or random UUID | 404 `not_found`, body only the envelope | no ids, labels or measurements in body |
| Same id | `a == b` | 422 `compare_same_analysis` | envelope |
| Bad params | `a` missing, or `b=abc` | 422 `validation_error` | envelope |
| Not a result | one side `queued`/`running`/`rejection`/`failed` | 409 `compare_not_available`, no measurements | envelope |
| Outdated | one stored `schema_version` ≠ `SCHEMA_VERSION` | 409 `result_outdated` | envelope |
| No common key | disjoint measurement keys | 200, `measurements: []`; page shows "These two analyses have no measurement in common." and no columns | — |
| Page 404 | `/history/compare` with foreign id or flag off | "This analysis doesn't exist or isn't yours." + "Go to your swings" | `notFoundOnApi404` + `feature_disabled` → `notFound()` |
| Page 409/422 | not available / same / bad id | inline `InlineMessage` with the envelope `message` (validation_error → page copy "Choose two analyses to compare.") and a link "Back to your analyses" → `/history` | — |
| Page load fails | 500 / network | shared `LoadFailed` with retry | refetch |

</intent-contract>

## Code Map

- `backend/app/modules/swings/analysis/routes.py` / `service.py:40` (`_result`: schema-version check pattern) -- route + service style to mirror; `get_analysis_view` uses `repo.get_analysis_with_clip`.
- `backend/app/modules/swings/repo.py:67` `get_analysis_with_clip(session, *, user_id, analysis_id)` -- the owner-scoped lookup to reuse (no new repo function needed).
- `backend/app/modules/swings/library/rows.py` `_finding(analysis)` -- main finding label (+ band) by status/snapshot; reuse for `main_finding_label` (same slice, allowed).
- `backend/app/modules/coach/chat/api.py:120` `_chat_result` -- flag → ownership → status check pattern with `FEATURE_DISABLED`.
- `backend/app/core/errors.py` -- `ErrorCode`, `MESSAGES`, `not_found()`, `ERROR_RESPONSES`/`error_responses()`; `tests/test_errors.py` checks every used code is a member.
- `backend/app/main.py:115-120` -- router includes; add `history_router` before `analysis_router`.
- `backend/engine/src/aicoach_engine/result.py:146` `MeasurementItem` (key, label, value, unit, display, band, thresholds.{potential,fault}.display, ruler) -- referenced directly in the response model; import from `aicoach_engine.result` (see `swings/analysis/schemas.py`).
- `backend/app/core/schemas.py` `ApiModel` -- base for response models.
- `backend/tests/history/test_history.py` (`_set_flag`) and `backend/tests/test_library_list.py` (`T0`, `_add`, `_fault`, `_no_fault`, `_user_id`) -- seed helpers; `player_client` fixture; `tests/test_openapi.py` contract checks.
- `frontend/src/modules/history/HistoryPage.tsx`, `copy.ts`, `index.ts`, `history.test.tsx` -- `/history` page to extend with selection.
- `frontend/src/shared/ui/analysis-row.tsx` -- `AnalysisRow` (`href` whole-row link; `action` only without `href`); needs a sibling control slot next to the link; `analysisDate`.
- `frontend/src/shared/ui/checkbox.tsx` (44 px label target), `button.tsx`, `inline-message.tsx`, `load-failed.tsx` -- UI primitives.
- `frontend/src/shared/evidence/MeasurementValue.tsx` (teal mono `display` + required band), `ConfidenceBand.tsx`.
- `frontend/src/shared/api/client.ts` (`apiGet` with `query`, `ApiError.code/message`), `queryKeys.ts`, `index.ts` (type aliases), `useConfig.ts`.
- `frontend/src/shared/layout/notFound.ts` `notFoundOnApi404`; `frontend/src/modules/library/ClipDetail.tsx:113` usage pattern.
- `frontend/src/app/(app)/history/page.tsx` -- route-file pattern (`metadata`, `instant = false`); `frontend/src/modules/identity/SigninPage.tsx:31` -- `useSearchParams` needs a `Suspense` boundary.
- `frontend/src/app/protected.test.tsx` -- signed-out redirect tests per route.

## Tasks & Acceptance

**Execution:**
- `backend/app/core/errors.py` -- add the two codes, messages, and 409/422 descriptions -- AR-23 one list.
- `backend/app/modules/swings/history/__init__.py`, `schemas.py` (new) -- `CompareSide{analysis_id, created_at, main_finding_label: str|None, clip_deleted: bool}`, `CompareMeasurement{key: MeasurementKey, older: MeasurementItem, newer: MeasurementItem}`, `CompareOut{older, newer, measurements: list[CompareMeasurement]}` -- typed contract.
- `backend/app/modules/swings/history/service.py` (new) -- `compare(session, *, user_id, a, b) -> CompareOut` with the check order above -- FR-17, FR-2, AR-11, AR-29.
- `backend/app/modules/swings/history/routes.py` (new) -- `GET /api/analyses/compare`, `a: UUID`, `b: UUID` query, `operation_id="compare_analyses"`, `responses=error_responses(401, 404, 409, 422, 500)`; `backend/app/main.py` -- include before `analysis_router` -- route order.
- `backend/tests/history/test_compare.py` (new) -- every backend matrix row incl. SM-12 (≥1 entry with both `band`s present, values equal the stored items), ordering when newer passed as `a`, foreign id in both slots with body check (only `error` key), route-order test, `lint-imports` clean via existing architecture tests -- AC.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate; `frontend/src/shared/api/index.ts` -- export `CompareOut`, `CompareSide`, `CompareMeasurement` types; `queryKeys.ts` -- `compare: (a, b) => ["compare", a, b]` -- contract.
- `frontend/src/shared/ui/analysis-row.tsx` -- optional `control?: ReactNode` rendered as a sibling after the `Link` inside the card (never inside it); keep existing callers unchanged -- no nested interactive.
- `frontend/src/modules/history/HistoryPage.tsx`, `copy.ts` -- selection state (ids, max 2, in tick order); on rows with `status === "result"` a native checkbox, visible text "Compare", `aria-label` "Compare analysis of {analysisDate}", ≥ 44×44 px label target; other rows get none; with two ticked the others are `disabled`; primary `Button` "Compare these two" (disabled unless exactly 2) above the list → `router.push(/history/compare?a=<first>&b=<second>)` -- FR-17, UX-DR49.
- `frontend/src/modules/history/useCompare.ts`, `ComparePage.tsx` (new), `index.ts` -- read `a`/`b` from `useSearchParams`; flag gate as `HistoryPage`; query `GET /api/analyses/compare`; header "Compare analyses"; two side headers in a 2-column grid (each a `Link` to `/swing/{id}` reading "{date} · {main_finding_label}" plus "clip deleted" meta when so); per measurement the `older.label` once, then a 2-column grid of `MeasurementValue size="row"` (`display`, `band`) for older | newer; columns `min-w-0` with wrapping, no horizontal scroll at 375 px; empty list → "These two analyses have no measurement in common."; errors per matrix -- FR-17, SM-12, UX-DR45/49/50.
- `frontend/src/app/(app)/history/compare/page.tsx` (new) -- route file, metadata "Compare analyses · AIcoach", `instant = false`, `Suspense` around the page.
- `frontend/src/modules/history/history.test.tsx`, `compare.test.tsx` (new), `frontend/src/shared/ui/analysis-row.test.tsx`, `frontend/src/app/protected.test.tsx` -- ticks only on result rows, names, disable at two, button state + target URL; compare page: both bands render as words (SM-12), `display` strings shown verbatim, side header links, empty copy, 404 → not-found, flag off → not-found, 409/422 inline, load failure; signed-out `/history/compare?a=x&b=y` → `/signin?next=…` -- AC.

**Acceptance Criteria:**
- Given flag on and two own result analyses, when the client calls compare, then 200 with older side first and every common measurement's stored `label`, `display`, `band` and threshold `display` per side, unchanged.
- Given the merged code, when `uv run lint-imports` and the architecture tests run, then all contracts are kept and `swings/history/` does not import `repo_system`.
- Given flag on and the player on `/history` with two result rows ticked, when they press "Compare these two", then `/history/compare?a=…&b=…` shows both side headers linking to `/swing/[id]` and each common measurement's label once with both values in teal mono, each with word + bars band.
- Given a 375 px viewport on the compare page, then both columns stay side by side, text wraps, no horizontal scroll.
- Given a signed-out visitor on `/history/compare?a=…&b=…`, then they land on `/signin?next=…` and return there after sign-in.

## Spec Change Log

## Review Triage Log

### 2026-12-08 — Review pass
- verdicts: 30 findings — high 0, medium 1, low 17, false 12, maybe-false 0
- findings:
  - `[low]` `[reject]` Blind: service imports private `_finding` from `library/rows` — same slice (allowed by import contracts); a rename breaks `tests/history/test_compare.py` loudly, so no silent drift; renaming touches the library slice for no user effect.
  - `[false]` `[reject]` Blind: regenerated `openapi.json` / `schema.d.ts` missing — they were left out of the review diff only; both are modified in the tree and `test_openapi.py` + `schema-fresh.test.ts` check them.
  - `[medium]` `[patch]` Blind: a screen reader cannot tell which analysis each value belongs to — patched: each value cell in `ComparePage.tsx` starts with an `sr-only` span holding its side's header text ("9 Nov · Early extension").
  - `[low]` `[reject]` Blind: ticks lost on Back — persisting selection (URL/session) adds state for a two-click action; not required by the AC.
  - `[low]` `[reject]` Blind: "Compare these two" disabled with < 2 result rows / far above long lists — the AC asks for the button disabled with fewer than two; placement is a layout choice, checked in the browser.
  - `[low]` `[reject]` Blind: `control` dropped when `href` is missing — no caller passes `control` without `href`; documented in the prop JSDoc.
  - `[false]` `[reject]` Blind: separate `feature_disabled` 404 check is dead code — `notFoundOnApi404` handles only `not_found` (`shared/layout/notFound.ts`), so the second check is the only path for `feature_disabled`.
  - `[low]` `[patch]` Blind: `useCompare` `enabled` option unused — patched: option removed.
  - `[low]` `[reject]` Blind: missing `b` and `b=` share one cache key — both answer the same `422 validation_error`; same visible outcome.
  - `[low]` `[reject]` Blind: `# type: ignore[union-attr]` in `service.py` — cosmetic; the `None` case is excluded by the line above.
  - `[low]` `[reject]` Blind: untested backend edges (result `None`, both outdated, older clip deleted, differing labels) — simple branches next to tested ones; label difference is a recorded design choice (Design Notes "Label once").
  - `[low]` `[reject]` Blind: tick accessible name is date only, two same-day analyses share it — the name "Compare analysis of {date}" is approved AC copy (UX-DR49, decisions D1.7).
  - `[false]` `[reject]` Blind: route-order test does not test route order — with the flag on it gets 200 and with it off `feature_disabled`; the `{analysis_id}` route would answer `422` for "compare", so the test fails if the order flips.
  - `[low]` `[reject]` Edge: a current-version result that fails validation → 500 — same behaviour as `GET /api/analyses/{id}` (`analysis/service.py:_result`); results are written by the engine's own model.
  - `[false]` `[reject]` Edge: non-dict `analysis.result` → AttributeError — the column is only written from `AnalysisResult.model_dump` by the worker; no path stores a list or scalar.
  - `[false]` `[reject]` Edge: duplicate measurement keys — the engine emits one `MeasurementItem` per rule-table key; no stored result can repeat a key.
  - `[low]` `[reject]` Edge: flag off + signed out / bad params answers 401/422, not 404 — same order as the chat endpoints (auth and validation before the flag check in the service); the frontend never calls compare with the flag off.
  - `[false]` `[reject]` Edge: a 404 with another code shows load-failed — 404 only carries `not_found` or `feature_disabled` (`ERROR_RESPONSES[404]`), both handled.
  - `[low]` `[patch]` VG: pruning of ticks that leave the list on refetch is untested — patched: new test in `history.test.tsx` ticks two, refetches without one, asserts the button disables, the third tick enables and the pushed URL holds only listed IDs.
  - `[low]` `[patch]` VG: `useCompare` `enabled` unused — same root cause and patch as the Blind row.
  - `[false]` `[reject]` VG: generated contract files not in the diff — same as the Blind row; present in the tree.
  - `[low]` `[reject]` Intent: not-found text checked via mocked `notFound()` — `notFound()` renders `NotFoundView` (`notFound.test.tsx`); the D12 browser check reads the text on the page.
  - `[low]` `[reject]` Intent: 375 px layout checked by class names — the D12 browser check measures `scrollWidth == clientWidth` at 375/390 px.
  - `[low]` `[reject]` Intent: teal mono only checked by class — `MeasurementValue` is the shared component already tested for its font (`measurement.test.tsx`); the browser screenshot shows mono teal.
  - `[low]` `[reject]` Intent: 44×44 px tick checked by class — `Checkbox` is the shared primitive with `min-h-11 min-w-11`; measured in the browser check.
  - `[false]` `[reject]` Intent: route order proven indirectly — see the Blind route-order row.
  - `[false]` `[reject]` Intent: generated files outside the diff — see the Blind row.
  - `[false]` `[reject]` Intent: full `MeasurementItem` per side instead of four fields — the AC asks the response to reference the engine's measurement model; the four fields are copied within it unchanged.
  - `[false]` `[reject]` Intent: `/history` test loosened (no longer asserts no checkbox) — Story 7.2 adds the ticks by design; the new test asserts ticks only on result rows.
  - `[false]` `[reject]` Intent: no drift toward deltas or single-measurement reading — descriptive confirmation, no defect.

## Design Notes

- **Side naming:** the response uses `older` / `newer` rather than echoing `a`/`b`, so "older = left" is in the contract; the page puts `older` left. Ties on `created_at` break by `id` (same rule as the list).
- **Label once:** each entry carries both full `MeasurementItem`s (the engine model, AR-23); the page shows `older.label` as the row label. Labels for one key are rule-table text and normally equal.
- **Check order:** same-id before ownership (cheap, no DB, leaks nothing); ownership before status/version so a foreign id never reveals a status. Version is checked after status because only `result` rows are compared.
- **Selection:** ticks keep tick order; `a` = first ticked, `b` = second; the server orders sides, so the URL order does not matter.
- **Page errors (gap):** 404 (`not_found` or `feature_disabled`) → not-found view; 409/422 → one inline line plus a link back to `/history` (no new copy beyond "Choose two analyses to compare." and "Back to your analyses"); most conservative reading.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/history tests/test_errors.py tests/test_openapi.py tests/test_architecture.py -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass.
- Full backend suite in the background (`uv run pytest -q --basetemp=D:/tmp-aicoach/pytest`, ~15–20 min) -- expected: pass.
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `cd frontend; npx tsc --noEmit` and `npm test` -- expected: clean, all pass.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match (never print a match).

**Browser check (D12, story key `7-2-compare-two-analyses-side-by-side`):**
- Start: `docker compose up -d db proxy` (`BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`); backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `FEATURE_HISTORY=true` in the process env (never `.env`), `MODELS_DIR=../eval/spike/.models`, `DATA_DIR=D:/tmp-aicoach/data`; frontend `npm run dev`; wait for `http://localhost:8080/api/health`.
- `playwright-cli -s=7-2` at 1344×900 on `http://localhost:8080`: sign up `d12-7-2-…@example.com`; send two tuning clips (read-only `EVAL_DATA_DIR`) and wait for results; `/history`: "Compare" ticks only on result rows, button disabled with < 2, after two ticks the others disabled and button enabled (screenshot); press → compare page with two side headers, common measurement rows, two teal values each with band word + bars (screenshot); side header links open `/swing/{id}`; `resize 390 844` (and 375 width) → columns side by side, `scrollWidth == clientWidth` (screenshot); open compare with a random UUID → not-found text; console: no app errors.
- Flag off: restart uvicorn with `FEATURE_HISTORY=false` → `/history/compare?a=…&b=…` shows "This analysis doesn't exist or isn't yours.".
- Clean up: `playwright-cli -s=7-2 close`; stop uvicorn and `next dev`; `docker compose stop`; reset dev clips the startup catch-up marked `failed` to `pending`; delete `D:/tmp-aicoach`.

**Manual checks (D2):** compare page on a real phone over Wi-Fi; remove D12 account `d12-7-2-*@example.com`.

**Verification result (2026-12-08):** full backend suite 1848 passed, 52 skipped (19 min 52 s, mock mode); `lint-imports` 5 kept, 0 broken; contract regenerated (`export_openapi`, `gen:api`; `test_openapi.py` and `schema-fresh.test.ts` pass); after the review patches `npx tsc --noEmit` clean and `npm test` ESLint clean, 71 files / 1368 tests pass; key regex grep: no match. Browser check through Caddy on 8080 (mock mode, `FEATURE_HISTORY=true` in the process env), on the D12 account `d12-7-2-…@example.com` with three result analyses from tuning clips: signed out, `/history/compare?a=…&b=…` → `/signin?next=%2Fhistory%2Fcompare%3Fa%3D…%26b%3D…`; on `/history` "Compare these two" disabled, each result row has a "Compare" tick named "Compare analysis of 8 Dec" beside (not inside) the row link, label target 92×44 px; after two ticks the button is enabled and the third tick disabled ([history-two-ticked-desktop.png](screenshots/7-2-compare-two-analyses-side-by-side/history-two-ticked-desktop.png)); the button opens `/history/compare?a=…&b=…` with two side headers ("8 Dec · No verified fault found" older left, "8 Dec · Early extension") linking to `/swing/{id}`, and four common measurements, each label once with two values in IBM Plex Mono teal and a band word + bars per side ([compare-desktop.png](screenshots/7-2-compare-two-analyses-side-by-side/compare-desktop.png)); each value cell carries its side's header text for screen readers; a side link opened the result page ("Verdict · Early extension"); at 375 px and 390 px `scrollWidth == clientWidth`, columns side by side ([compare-phone-390.png](screenshots/7-2-compare-two-analyses-side-by-side/compare-phone-390.png)); a random UUID → "This analysis doesn't exist or isn't yours."; `a == b` → "Choose two different analyses to compare." with the link back. Flag off (uvicorn restarted with `FEATURE_HISTORY=false`): `/api/config` `history_enabled: false`, the API answers `404 feature_disabled`, and the page shows "This analysis doesn't exist or isn't yours." ([compare-flag-off.png](screenshots/7-2-compare-two-analyses-side-by-side/compare-flag-off.png)). Console: only the expected 401 (signed out), 404 and 422 resource lines, no app errors. Cleanup: session closed, uvicorn, `next dev` and an orphaned worker process stopped, `docker compose stop`, the 28 catch-up `failed` dev clips set back to `pending`, `D:/tmp-aicoach` deleted.

**Manual checks pending (D2), recorded in `manual-checks.md`:** compare page on a real phone over Wi-Fi; remove the D12 account `d12-7-2-*@example.com`.

## Auto Run Result

Status: done
Blocking condition: none

**Summary.** New `GET /api/analyses/compare?a=&b=` in `app/modules/swings/history/` behind `FEATURE_HISTORY`: flag → same ID (`422 compare_same_analysis`) → owner-scoped lookup of both (`404 not_found`, no data) → both `result` (`409 compare_not_available`) → schema version (`409 result_outdated`); answers `older`/`newer` sides (ID, date, main finding label, clip deleted) and one entry per shared measurement key with both stored engine `MeasurementItem`s copied as is. The router is included before the analysis router (tested). `/history` gets "Compare" ticks on result rows (max two, others disabled) and "Compare these two"; the new signed-in page `/history/compare` shows both side headers linking to the analyses and each common measurement's label once with both values (teal mono) and bands side by side, with the no-common-measurement line, the not-found view (foreign ID / flag off) and an inline line for 409/422.

**Files changed**
- `backend/app/core/errors.py` -- `compare_same_analysis`, `compare_not_available` codes, messages, OpenAPI descriptions.
- `backend/app/modules/swings/history/` (new: `routes.py`, `service.py`, `schemas.py`) and `backend/app/main.py` -- compare endpoint and router order.
- `backend/tests/history/test_compare.py` (new) -- matrix, SM-12, ownership, route order, contract.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `index.ts`, `queryKeys.ts` -- regenerated contract, compare types and key.
- `frontend/src/shared/ui/analysis-row.tsx` (+ test) -- `control` slot beside the row link.
- `frontend/src/modules/history/` (`HistoryPage.tsx`, `copy.ts`, `index.ts`, new `ComparePage.tsx`, `useCompare.ts`, tests) and `frontend/src/app/(app)/history/compare/page.tsx` (new) -- selection and compare page.
- `frontend/src/app/protected.test.tsx` -- signed-out redirect for `/history/compare`.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`, `screenshots/7-2-compare-two-analyses-side-by-side/` -- D2 lines, D12 evidence.

**Review findings.** 30 findings (medium 1, low 17, false 12). Patched: screen-reader side label per value cell (medium); unused `useCompare` `enabled` option removed (low); new test for ticks pruned when a ticked analysis leaves the list (low). Deferred: none. Rejected: 27, each with its reason in the Review Triage Log (private `_finding` import within the slice, Back-navigation selection, button placement, `control` without `href`, cache-key `null`/`""`, `type: ignore`, extra backend edge tests, approved date-only tick name, invalid-result 500 consistent with the analysis view, flag-off check order matching chat, class-based layout checks covered by D12, and the false claims).

**Follow-up review recommended:** false (patched: 0 high, 1 medium, 2 low entries).

**Verification.** Full backend suite 1848 passed / 52 skipped; `lint-imports` 5 kept; `tsc` clean; `npm test` 1368 pass; key grep no match. D12 browser check: passed (mock mode, Caddy on 8080, flag on and off, 4 screenshots, console no app errors).

**Manual checks pending** (in `manual-checks.md`): compare page on a real phone over Wi-Fi; remove `d12-7-2-*@example.com`.

**Residual risks:** two analyses on the same day get the same tick name ("Compare analysis of 8 Dec", approved copy); with the flag off a request with bad parameters answers 422 before `feature_disabled`; the row label shows the older side's `label` if a rule-table change ever renamed a measurement.
