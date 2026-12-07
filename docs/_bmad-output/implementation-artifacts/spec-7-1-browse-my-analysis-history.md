---
title: 'Story 7.1: Browse my analysis history'
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_revision: '112696f77fc949cfd1c24a3b04a4d8e35bf112f7'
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

**Problem:** A player can only see their analyses inline on Account (Story 5.6); there is no history page to browse every past result, and `GET /api/config` does not tell the frontend whether the stretch history feature (`FEATURE_HISTORY`, default `false`) is on.

**Approach:** Expose `history_enabled` (= `FEATURE_HISTORY`) on `GET /api/config`; move the Account analysis row into `src/shared/ui/` so both Account and a new `src/modules/history/` slice use it; add a signed-in `/history` page listing `GET /api/analyses` rows (whole row links to `/swing/[analysisId]`), and a "See all n analyses" link on Account when the flag is on and `analyses_count > 0`.

## Boundaries & Constraints

**Always:**
- `GET /api/analyses` stays ungated and unchanged (same rows, same order, same response model).
- Rows render in the order the API returns them; the frontend never re-sorts, filters or derives finding/band.
- The "n" in "See all n analyses" comes from `GET /api/me` `analyses_count`, never from counting rows.
- Band drawn only with `ConfidenceBand` from `@/shared/evidence` (word + bars).
- `src/modules/account/` and `src/modules/history/` never import each other; shared code goes to `src/shared/`. ESLint (`npm run lint` / the ESLint step in `npm test`) passes.
- Flag off: `/history` renders the existing not-found view ("This analysis doesn't exist or isn't yours." + "Go to your swings") via Next `notFound()`; Account shows no link.
- Signed-out `/history` → `/signin?next=%2Fhistory` via the existing `(app)` `RequireSignIn` guard; after sign-in back on `/history`.
- Loading: dashed `Placeholder` rows (no spinner); failure: shared `LoadFailed` ("Couldn't load this. Try again."); empty: "No analyses yet.".
- After any API schema change: `uv run python -m app.export_openapi` then `npm run gen:api`; stale-contract tests pass.
- Mock mode for every test and the browser check; `.env` is never printed or changed (D3).

**Never:** no compare/selection UI (Story 7.2), no new backend endpoint, no `NEXT_PUBLIC_*` flag, no delete control on `/history` rows, no change to `GET /api/analyses` or `/api/me`, no edits to PRD/UX/brief docs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Flag off config | `FEATURE_HISTORY=false` | `/api/config` has `history_enabled: false`; Account no link; `/history` not-found view | none |
| Flag on, count 3 | `analyses_count: 3` | Account shows link "See all 3 analyses" → `/history` | none |
| Flag on, count 1 | `analyses_count: 1` | "See all 1 analysis" (existing `analysesLabel` singular) | none |
| Flag on, count 0 | `analyses_count: 0` | link hidden; "No analyses yet." as before | none |
| History list | 2 results, API order | 2 rows, API order kept; "date · label", band word+bars, meta; row → `/swing/{id}` | none |
| Clip deleted | `clip_id: null` | row meta "clip deleted"; else "clip in swing library" | none |
| Non-result rows | queued/running/rejection/failed | title finding "Analysing…" / "Cannot analyse" / "Not analysed", no band, still a link | none |
| Load fails | `/api/analyses` 500 | inline "Couldn't load this. Try again." with retry | retry refetches |
| Other player | A and B | A's `/api/analyses` has none of B's ids | none |

</intent-contract>

## Code Map

- `backend/app/modules/system/schemas.py` (`ConfigOut`) and `service.py` (`get_config`) -- add `history_enabled: bool` = `settings.FEATURE_HISTORY` (setting already exists in `backend/app/core/settings.py:58`, `.env.example:53` already `false`).
- `backend/tests/test_config.py` -- exact-dict asserts on `/api/config`; must include `history_enabled`. `_config()` helper sets env + `get_settings.cache_clear()` (pattern for flag tests).
- `backend/tests/test_delete_analysis.py:27,54,124` and `backend/tests/test_library_list.py` (`_add`, `_fault`, `_user_id`, `T0`) -- helpers to seed analyses for a player; `player_client` fixture in `backend/tests/conftest.py:155`. `tests/coach/` shows subpackage layout (`__init__.py`).
- `backend/tests/test_openapi.py` -- contract test; update if it pins `ConfigOut`.
- `frontend/src/modules/account/YourAnalyses.tsx` -- current private `AnalysisRow`, `analysisDate`, `finding()`; `useAnalyses.ts` (query on `queryKeys.analyses`, 2 s poll while busy); `copy.ts` (`ACCOUNT_COPY`, `analysesLabel`); `AccountPage.tsx` (uses `useMe`). Tests: `AccountPage.test.tsx`, `yourAnalyses.test.tsx`.
- `frontend/src/modules/library/LibraryRow.tsx` -- reference for a whole-row `Link` with chevron and `ConfidenceBand` in the meta line.
- `frontend/src/shared/evidence/ConfidenceBand.tsx` -- band component (renders a `<p>`).
- `frontend/src/shared/api/useConfig.ts`, `useMe.ts`, `queryKeys.ts`, `index.ts`, `schema.d.ts` (generated) -- config/me hooks; `AnalysisListRow` type.
- `frontend/src/shared/layout/notFound.ts`, `NotFoundView.tsx`, `frontend/src/app/not-found.tsx` -- not-found view; `ClipDetail.tsx:113` calls `notFound()` from a client component (pattern).
- `frontend/src/app/(app)/layout.tsx` -- `RequireSignIn` guard (signed-out → `/signin?next=…`); `frontend/src/app/(app)/library/page.tsx` -- route-file pattern (`metadata`, `export const instant = false`).
- `frontend/eslint.config.mjs` -- shared must not import slices; `local/no-slice-escape`.

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/system/schemas.py`, `service.py` -- add `history_enabled` -- AR-24 config flag.
- `backend/tests/test_config.py` -- add `history_enabled` to expected dicts -- keep exact asserts green.
- `backend/tests/history/__init__.py`, `backend/tests/history/test_history.py` (new) -- `history_enabled` false by default and true with `FEATURE_HISTORY=true`; `GET /api/analyses` identical rows under both flag values; two players A/B: A's list contains no B `analysis_id` -- AC flag + FR-2.
- `backend/openapi` export + `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate (`uv run python -m app.export_openapi`, `npm run gen:api`) -- contract.
- `frontend/src/shared/api/useAnalyses.ts` (moved from account, exported from `shared/api/index.ts`) -- second user (history) -- Rule 3.
- `frontend/src/shared/ui/analysis-row.tsx` (new, exported from `shared/ui/index.ts`) -- `AnalysisRow` with `row`, optional `href` (whole row is a `next/link`, min-height 56 px, chevron, no nested interactive) or optional trailing `action` slot (Account trash + busy hint); title "date · finding", `ConfidenceBand` when `status === "result"` and `band` non-null, meta "clip in swing library"/"clip deleted"; plus `analysisDate`, `ANALYSIS_ROW_COPY`, and `AnalysisRowPlaceholders` (dashed rows) -- shared row.
- `frontend/src/modules/account/YourAnalyses.tsx`, `copy.ts`, `AccountPage.tsx`, `useAnalyses.ts` (remove) -- use the shared row/hook; render "See all n analyses" `Link` to `/history` under the "Your analyses" list only when `config.history_enabled === true` and `me.analyses_count > 0` -- UX-DR40.
- `frontend/src/modules/history/` (new: `HistoryPage.tsx`, `copy.ts`, `index.ts`) -- page header "Your analyses"; flag check from `useConfig` (placeholders while config loads; `history_enabled !== true` → `notFound()`); list via shared `useAnalyses`, rows with `href={`/swing/${row.analysis_id}`}`; placeholders / `LoadFailed` / "No analyses yet." -- FR-16.
- `frontend/src/app/(app)/history/page.tsx` (new) -- route file, metadata "Your analyses · AIcoach", `instant = false`.
- `frontend/src/modules/history/history.test.tsx`, `frontend/src/shared/ui/analysis-row.test.tsx`, and updated `frontend/src/modules/account/*.test.tsx` -- cover the matrix: flag off not-found, API order kept, band word+bars, clip meta, row hrefs, placeholders/failure/empty, link shown/hidden by flag and count (count from `/api/me` differing from row count), 375 px row hit area ≥ 44 px (class/structure assertion).

**Acceptance Criteria:**
- Given flag off, when `/api/config` is fetched, then `history_enabled: false`, Account shows no "See all" link, `/history` shows the not-found view, and `GET /api/analyses` is unchanged.
- Given flag on and `analyses_count: 3`, when the player opens Account, then "See all 3 analyses" navigates to `/history`.
- Given flag on and two completed analyses, when the player opens `/history`, then both rows show in API order with date, label, band (word + bars) and clip meta, and activating a row opens `/swing/[analysisId]`; a clip-deleted row opens a result whose header reads "Clip deleted" (existing `LibraryStatus`).
- Given the merged code, when ESLint runs, then the row lives in `src/shared/ui/`, used by account and history, and neither slice imports the other.
- Given a signed-out visitor on `/history`, then they land on `/signin?next=%2Fhistory` and return to `/history` after sign-in.
- Given a 375 px viewport, when `/history` renders, then no horizontal scroll and each row link is at least 44×44 px.

## Spec Change Log

## Review Triage Log

### 2026-12-08 — Review pass
- verdicts: 26 findings — high 0, medium 0, low 15, false 11, maybe-false 0
- findings:
  - `[false]` `[reject]` Blind: settings cache leaks `FEATURE_HISTORY=true` into later tests — the `client`/`player_client` fixtures call `_reset_caches()` (incl. `get_settings.cache_clear()`) on teardown (`backend/tests/conftest.py:107-109,122`), after monkeypatch restores the env.
  - `[low]` `[patch]` Blind: `test_history_is_off_by_default` reads a shell-exported `FEATURE_HISTORY` — patched: `monkeypatch.delenv("FEATURE_HISTORY", raising=False)` first.
  - `[low]` `[reject]` Blind: private helpers imported from `tests.test_library_list` — the established pattern (`test_delete_analysis.py:20-21` does the same); moving helpers is a refactor beyond a direct fix.
  - `[false]` `[reject]` Blind: same-list test misses order / may not reach the app — `bodies[0] == bodies[1]` compares the full row lists including order; the flag provably reaches the app (`test_config_history_enabled_equals_feature_history` flips `/api/config` with the same `_set_flag`); newest-first is covered by `test_library_list.py:267` and `test_delete_analysis.py:54`.
  - `[low]` `[reject]` Blind: `href` + `action` together silently drops `action` — no caller passes both; a discriminated union adds type surface for a case nobody meets.
  - `[false]` `[reject]` Blind: no visible keyboard focus on the row link / "See all" link — `globals.css:475` defines a global `:focus-visible` outline for every element.
  - `[false]` `[reject]` Blind: "Clip deleted" result header has no automated test — covered by `SwingThread.test.tsx:697-704,1382` and `libraryStatus.test.tsx:22`; history only links to that page.
  - `[low]` `[reject]` Blind: Account rows with band not phone-checked — the band wraps on the meta line (same pattern as library rows, already phone-checked); no defect shown.
  - `[low]` `[patch]` Blind: "See all n analyses" shows under the load-failure line / placeholders — patched: `YourAnalyses.tsx` renders `SeeAllLink` only once rows are loaded; new test "flag on but the list failed to load" in `yourAnalyses.test.tsx`.
  - `[low]` `[patch]` Blind: fixtures `NEWER` (9 Nov) / `OLDER` (12 Nov) named against their dates — patched: renamed `FIRST_FROM_API` / `SECOND_FROM_API` in `history.test.tsx`.
  - `[low]` `[patch]` Blind: `epic-7-context.md` names `src/app/history/…` routes outside the `(app)` guard — patched: now `src/app/(app)/history/page.tsx` and `src/app/(app)/history/compare/page.tsx`, so 7.2 builds compare inside the sign-in guard.
  - `[false]` `[reject]` Blind: cleanup notes contradict (tmp folder not deleted) — the implementer deleted `D:/tmp-aicoach` (gone at review time); the manual-checks line about the 28 dev clips states what was done, consistent with earlier stories.
  - `[low]` `[reject]` Blind: "No analyses yet." / "Your analyses" duplicated in account and history copy — each slice owns its page copy (Rule 1); sharing two strings adds a cross-slice constant for no user-visible effect.
  - `[low]` `[reject]` Blind: placeholders lack card border/chevron — unchanged Story 5.6 placeholder design moved as is; small layout shift only.
  - `[false]` `[reject]` Blind: spec frontmatter out of date — `in-review` is the correct status during review; logs are filled in this pass.
  - `[low]` `[patch]` Edge: default-off test vs exported env — same root cause and patch as the Blind row above.
  - `[false]` `[reject]` Edge: unparseable `created_at` throws — the field is a server `datetime` in the typed response model (`AnalysisListRow.created_at`), always ISO.
  - `[false]` `[reject]` Edge: unknown status makes `finding()` return undefined — `status` is the typed `AnalysisStatusValue` enum; TypeScript checks the switch is exhaustive.
  - `[low]` `[reject]` Edge: `href` + `action` exclusive — same as the Blind row; no caller.
  - `[low]` `[reject]` Edge: `/api/config` failing on Account hides the link silently — conservative: the link is optional navigation; the page and list still work, and config is retried on next load.
  - `[low]` `[reject]` Edge: failed background poll keeps stale rows without an error — same TanStack behaviour as Account (Story 5.6); polling runs only while a row is queued/running.
  - `[false]` `[reject]` Intent: flag-off `/history` text only checked through a mocked `notFound()` — `notFound()` renders `app/not-found.tsx` → `NotFoundView` (covered by `notFound.test.tsx`); D12 browser check saw the text.
  - `[false]` `[reject]` Intent: "Clip deleted" result header not tested from history — existing `SwingThread`/`LibraryStatus` tests cover it; the browser check opened it from `/history`.
  - `[false]` `[reject]` Intent: no new newest-first test — ordering is server-side and already tested (`test_library_list.py:267`, `test_delete_analysis.py:54`); 7.1 forbids re-sorting, which `history.test.tsx` checks.
  - `[low]` `[reject]` Intent: Account rows now show a band (Story 5.6 surface changed) — deliberate reading recorded in Design Notes ("Band on Account too"), the only one that keeps one shared row "exactly as" on both lists.
  - `[low]` `[reject]` Intent: link composed in the account slice, not the route — recorded in Design Notes; plain href keeps the slices independent and ESLint passes.

## Design Notes

- **Band on Account too (gap):** Story 5.6 rows show "date · finding" only, while 7.1 asks for history rows to show label and band "exactly as the Account list". One shared row satisfies both only if it shows the band on both surfaces, so the shared row adds the `ConfidenceBand` for result rows on Account as well (most conservative reading that keeps one component; recorded per decisions file).
- **Link placement:** the "See all n analyses" link is rendered by the account slice (plain `href="/history"`), so no slice imports another; `src/app/(app)/account/page.tsx` stays as is.
- **Singular:** count 1 reads "See all 1 analysis" via existing `analysesLabel`.
- **Page title:** "Your analyses" (no copy given; reuses the approved section title).
- **Flag source:** `/api/config` `history_enabled`; anything but `true` (including older mocks without the field) counts as off.
- **Count for the link (implementation):** `AccountPage` passes `me.data.analyses_count` into `YourAnalyses` as a prop. A second `useMe()` observer inside the section would refetch `/api/me` on mount and broke the existing Story 5.7 "one `/api/me` call before the delete sheet opens" test.
- **Sign-up return (browser check):** sign-up always goes to `/swing/new` (`AFTER_AUTH`, Story 1.x behaviour, unchanged), so the "return to `/history`" part of the signed-out AC was checked through sign-in, which is what the AC names.
- **Band placement:** the band (word + bars) sits on the meta line before the clip meta and wraps under it on narrow screens, the same pattern as the library row.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/history tests/test_config.py tests/test_openapi.py tests/test_delete_analysis.py -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass.
- Full backend suite in the background (`uv run pytest -q --basetemp=D:/tmp-aicoach/pytest`, ~15 min) -- expected: pass.
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `cd frontend; npx tsc --noEmit` and `npm test` -- expected: clean, all pass.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match (never print a match).

**Browser check (D12, story key `7-1-browse-my-analysis-history`):**
- Start: `docker compose up -d db proxy` (`BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`); backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `FEATURE_HISTORY=true` (process env, not `.env`), `MODELS_DIR=../eval/spike/.models`, `DATA_DIR=D:/tmp-aicoach/data`; frontend `npm run dev`; wait for `http://localhost:8080/api/health`.
- `playwright-cli -s=7-1` at 1344×900 on `http://localhost:8080`: signed out open `/history` → `/signin?next=%2Fhistory`; sign up `d12-7-1-…@example.com` → back on `/history` ("No analyses yet."); send two tuning clips (read-only `EVAL_DATA_DIR`) and wait for results; Account shows "See all 2 analyses" (screenshot); `/history` lists 2 rows newest first with band and "clip in swing library" (screenshot); delete one clip with "Delete clip, keep analysis" → its row reads "clip deleted" and opens a result headed "Clip deleted"; `resize 390 844` → no horizontal scroll, rows ≥ 44 px (screenshot); console: no app errors.
- Flag off: restart uvicorn with `FEATURE_HISTORY=false` → Account has no link, `/history` shows "This analysis doesn't exist or isn't yours.".
- Clean up: `playwright-cli -s=7-1 close`; stop uvicorn and `next dev`; `docker compose stop`; reset dev clips the startup catch-up marked `failed` to `pending`; delete `D:/tmp-aicoach`.

**Manual checks (D2):** history rows on a real phone over Wi-Fi; remove D12 account `d12-7-1-*@example.com`.

**Verification result (2026-12-08):** targeted backend run (`tests/history`, `test_config`, `test_openapi`, `test_delete_analysis`) 56 passed; full backend suite 1823 passed, 52 skipped (20 min); `lint-imports` 5 kept, 0 broken; contract regenerated (`export_openapi`, `gen:api`); `npx tsc --noEmit` clean; `npm test` ESLint clean, 70 files / 1347 tests pass; key regex grep: no match. Browser check through Caddy on 8080 (mock mode, `FEATURE_HISTORY=true` in the process env): signed out `/history` → `/signin?next=%2Fhistory`; signed up `d12-7-1-…@example.com` (lands on `/swing/new`, see Design Notes), `/history` → "No analyses yet."; two tuning clips (`ren/IMG_3373.MOV`, `early-extension/IMG_3359.MOV`) sent through `POST /api/clips`; Account shows both rows (the result row with "confidence: low" bars) and "See all 2 analyses" → `/history` ([account-see-all-desktop.png](screenshots/7-1-browse-my-analysis-history/account-see-all-desktop.png)); `/history` lists 2 whole-row links newest first, "8 Dec · Early extension" + band + "clip in swing library", "8 Dec · No verified fault found" + "clip in swing library", hrefs `/swing/{id}` ([history-desktop.png](screenshots/7-1-browse-my-analysis-history/history-desktop.png)); on `/library` "Delete clip, keep analysis" on the Early extension clip → its `/history` row reads "clip deleted" and opens `/swing/{id}` headed "Clip deleted"; 390×844: `scrollWidth` 390 = `clientWidth`, each row link 348×56 px ([history-phone.png](screenshots/7-1-browse-my-analysis-history/history-phone.png)); signed out, `/history` → sign in → back on `/history`. Flag off (uvicorn restarted with `FEATURE_HISTORY=false`): `/api/config` `history_enabled: false`, Account has no "See all" link, `/history` shows "This analysis doesn't exist or isn't yours." + "Go to your swings" ([history-flag-off.png](screenshots/7-1-browse-my-analysis-history/history-flag-off.png)). Console: only signed-out `401 /api/me`, no app errors. Cleanup: session closed, uvicorn and `next dev` stopped, `docker compose stop`, the 28 catch-up `failed` dev clips reset to `pending`.

**Manual checks pending (D2), recorded in `manual-checks.md`:** history rows on a real phone over Wi-Fi; remove the D12 account `d12-7-1-*@example.com`.

**Verification after the review patches (parent, 2026-12-08):** `npx tsc --noEmit` clean; `npm test` ESLint clean, 70 files / 1348 tests pass; backend `tests/history`, `test_config`, `test_openapi` 36 passed; key regex grep: no match. The patches touch no layout on `/history` (the Account link now waits for the list), so the browser check was not repeated.

## Auto Run Result

Status: done
Blocking condition: none

**Summary.** `GET /api/config` now returns `history_enabled` (= `FEATURE_HISTORY`, default `false`); `GET /api/analyses` and `/api/me` are unchanged. The Account analysis row moved to `frontend/src/shared/ui/analysis-row.tsx` (title "date · finding", band word + bars for results, clip meta; whole-row link with chevron when given `href`, trailing action otherwise) and `useAnalyses` to `shared/api`. A new history slice and the signed-in route `/history` list the player's analyses in API order, each row opening `/swing/[analysisId]`, with dashed placeholders, the shared load-failure line and "No analyses yet."; with the flag off it renders the not-found view. Account shows "See all n analyses" (n from `/api/me` `analyses_count`) under the loaded list when the flag is on and n > 0. Account rows now also show the band (Design Notes).

**Files changed**
- `backend/app/modules/system/schemas.py`, `service.py` -- `history_enabled` on `ConfigOut`.
- `backend/tests/test_config.py`, `test_openapi.py`, `backend/tests/history/` (new) -- config/contract asserts; flag default and value, unchanged list under both flags, FR-2 isolation.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated contract.
- `frontend/src/shared/api/useAnalyses.ts` (moved), `index.ts`, `queryKeys.ts`, `useConfig.ts` -- shared analyses hook, docs.
- `frontend/src/shared/ui/analysis-row.tsx`, `analysis-row.test.tsx` (new), `index.ts` -- shared row, placeholders, date and copy.
- `frontend/src/modules/account/AccountPage.tsx`, `YourAnalyses.tsx`, `copy.ts`, `yourAnalyses.test.tsx` -- shared row, "See all n analyses".
- `frontend/src/modules/history/` (new), `frontend/src/app/(app)/history/page.tsx` (new) -- history page and route; `history.test.tsx`.
- `frontend/src/app/protected.test.tsx`, `frontend/src/modules/upload/NewSwing.test.tsx` -- `/history` redirect and route test; config fixture field.
- `docs/_bmad-output/implementation-artifacts/epic-7-context.md` (new), `manual-checks.md`, `screenshots/7-1-browse-my-analysis-history/` -- epic context, D2 lines, D12 evidence.

**Review findings.** 26 findings (low 15, false 11). Patched (all low): default-off test ignores a shell-exported flag; "See all" link only once the list loaded (+ test); test fixtures renamed to their API position; epic context route paths inside `(app)`. Deferred: none. Rejected: 21, each with its reason in the Review Triage Log (helper imports, `href`/`action` union, Account band and link placement as recorded design choices, shared copy strings, placeholder styling, config/poll failure edges, and the false claims).

**Follow-up review recommended:** false (patched: 0 high, 0 medium, 5 low rows / 4 entries).

**Verification.** Full backend suite 1823 passed / 52 skipped; targeted backend 36 passed after patches; `lint-imports` 5 kept; `tsc` clean; `npm test` 1348 pass; key grep no match. D12 browser check: passed (mock mode, Caddy on 8080, flag on and off, 4 screenshots, console no app errors).

**Manual checks pending** (in `manual-checks.md`): history rows on a real phone over Wi-Fi; remove `d12-7-1-*@example.com`.

**Residual risks:** Account rows now show the band (a visible change to the Story 5.6 list); `shared/ui` and `shared/evidence` import each other through their index files (works, but a cycle); with the flag on, a failed `/api/config` on Account hides the link without a message.
