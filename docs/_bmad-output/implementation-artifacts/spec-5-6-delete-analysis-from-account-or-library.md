---
title: 'Story 5.6: Delete an analysis from my account or library'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_revision: 'e5cd54d75cde89965855132294d8e2c0db7e6df6'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-5-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** A player cannot see or delete their analyses: there is no `GET /api/analyses`, no `DELETE /api/analyses/{id}`, the account page has no "Your analyses" list, and a "clip deleted" library row cannot be removed, so an unwanted result (and its key frames) stays forever.

**Approach:** In the library slice add `GET /api/analyses` (the player's analyses, newest first, finding worked out on the server like `LibraryRow`, not gated by `FEATURE_HISTORY`) and `DELETE /api/analyses/{analysis_id}` (owner-scoped row lock, `409 analysis_in_progress` while `queued`/`running`, row deleted, key frames removed after commit, failed file delete left to the startup sweep), reusing Story 5.5's patterns. In the frontend add a shared delete-analysis sheet + mutation in `src/shared/`, a "Your analyses" section on `/account`, and a trash button on library `clip_deleted` rows.

## Boundaries & Constraints

**Always:**
- `GET /api/analyses`: `@router.get("/analyses", response_model=AnalysisListOut, operation_id="list_analyses", responses=error_responses(401, 422, 500))`, `CurrentUser`. Response `{rows: [{analysis_id, clip_id|null, created_at, status, main_finding_label|null, band|null}]}`, `status` a `Literal["queued","running","result","rejection","failed"]`; label/band from `rows._finding` (same as `LibraryRow`: rejection → "Cannot analyse", result → main finding label + band, no_fault → "No verified fault found", failed/queued/running/outdated snapshot → null). Only the player's rows, sorted `(created_at, str(analysis_id))` descending. Answers with `FEATURE_HISTORY=false` (no flag check at all).
- `DELETE /api/analyses/{analysis_id}`: `status_code=204, response_class=Response, operation_id="delete_analysis", responses=error_responses(401, 403, 404, 409, 422, 500)`, `CurrentUser`, CSRF header via the existing middleware.
- Service `delete_analysis(session, *, user_id, analysis_id)` in `library/deletion.py`, one transaction: `repo.lock_analysis` (`SELECT … FOR UPDATE` by `id` AND `user_id`; none → rollback, `404 not_found`), `queued`/`running` → rollback, `409 analysis_in_progress` (existing `ErrorCode`), else `repo.delete_analysis_row` (clip row untouched; chat would cascade through Epic 6's FK), commit, then in `asyncio.to_thread` delete `store.analysis_dir(user_id, analysis_id)` and `store.scratch_dir(analysis_id)` via `FileStore.delete_tree` (going on past a failure, reuse `_delete_folders`). `OSError` → still 204, one warning `event=delete_analysis outcome=file_delete_failed analysis_id=<id> exc=<ExcType>`; success → `event=delete_analysis outcome=deleted analysis_id=<id>`. Never a file name.
- New `repo.py` functions take keyword `user_id`; no `repo_system` from request code; no migration; no change to `worker.py`.
- Regenerate `frontend/openapi.json` (`uv run python -m app.export_openapi`) and `src/shared/api/schema.d.ts` (`npm run gen:api`); export types `AnalysisListOut`, `AnalysisListRow` from `@/shared/api`.
- `queryKeys.analyses = ["analyses"]`. Shared mutation `useDeleteAnalysis` in `src/shared/api/` (pattern `useDeleteClip`: busy/failed/reset, signed-out 401 → app sign-in redirect, `onSuccess` after invalidating `analyses`, `clips`, `me` and `analysis(id)` with `Promise.allSettled`). `useDeleteClip` also invalidates `queryKeys.analyses` (account meta changes).
- Shared sheet `DeleteAnalysisSheet` in `src/shared/ui/delete-analysis-sheet.tsx` (imports only `@/shared/*`), on the shared `Sheet`: title "Delete this analysis?", description "Its result and key frames are removed. The swing clip stays in your swing library.", stacked full-width dark "Delete analysis" then secondary "Cancel" (closes), `initialFocus="title"`, `busy` (actions disabled, not dismissible), failure keeps it open with `InlineMessage` "Couldn't delete. Nothing was removed. Try again." (network, 5xx, 409, other non-401), retryable; reopening clears the failure; optional `finalFocus` prop.
- Account: under the email a "Your analyses" section (`h2`), from `GET /api/analyses` (`useAnalyses` in `src/modules/account/`, polls ~2 s while any row is `queued`/`running`). Rows (not links, no chevron) in a card list: title "date · finding" — finding = label for `result` (date alone if null), "Cannot analyse" for `rejection`, "Not analysed" for `failed`, "Analysing…" for `queued`/`running`; date "9 Nov" (en-GB, local time; year appended when not the current year); meta "clip in swing library" (`clip_id` set) or "clip deleted"; a 44×44 ink-2 `Trash2` button `aria-label="Delete analysis"`. Queued/running → trash `aria-disabled="true"` (focusable, no `disabled`, click does nothing) with meta "You can delete this once the analysis has finished." referenced by `aria-describedby`. Loading: dashed `Placeholder` rows (no spinner); load failure: `LoadFailed`; empty: "No analyses yet.". "See all n analyses" not rendered. Sign out + "Delete account" stay below.
- Library: `clip_deleted` rows get the same trash button (`aria-label="Delete analysis"`) beside the link, opening the shared sheet; `LibraryPage` holds it next to the delete-clip sheet (one open at a time). On success the row leaves the list.
- Focus after a successful delete: back to the opener if still connected, else the section/page heading (`tabindex=-1`), as in `LibraryPage.finalFocus`.
- Copy exactly as above (the AC/UX lines are approved; "Delete analysis", "Cancel" and the account date format are this spec's conservative choices, see Design Notes).

**Never:** no `FEATURE_HISTORY` check on these routes; no "See all n analyses" link; no history page; no stacked sheets; no deleting the clip or its files; no edits to `docs/prd/`, the UX folder or `sprint-status.yaml`; never log a file name; no new sweep code unless a test shows the sweep misses an `analyses/<id>` folder without a row.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| List | player with result, rejection, failed, queued, clip-deleted analyses + another player's | 200, only own rows newest first, labels/bands as `LibraryRow`, `clip_id` null for clip-deleted | no cookie → 401 |
| List flag off | `FEATURE_HISTORY=false` | 200 | — |
| Empty | no analyses | 200 `{rows: []}` | — |
| Delete with clip | own `result`/`rejection`/`failed` analysis | 204; row gone, clip row stays; `analyses/{id}/` gone; `GET /api/analyses/{id}` and its key frame → 404; `GET /api/clips` row is `analysis_deleted`; list `count` unchanged | — |
| Delete clip-deleted | own analysis with `clip_id` NULL | 204; it leaves `GET /api/clips` completely | — |
| In progress | `queued`/`running` | 409 `analysis_in_progress`; row and files unchanged | — |
| Not theirs | other player's / unknown / a clip ID | 404 `not_found`; other player's row + key frames intact | no CSRF → 403 |
| File locked | `delete_tree` raises `OSError` | 204, one warning with `analysis_id`, no file name; startup `sweep` then removes the folder | never 5xx |
| UI success | confirm in sheet (account or library) | sheet closes, account row gone, library row → "Analysis deleted" or gone, rail updates | — |
| UI failure | 5xx / network / 409 | sheet stays open with failure line, retryable | 401 → sign-in redirect |
| UI in progress | account row `queued`/`running` | trash `aria-disabled`, focusable, described by meta, no sheet | — |

</intent-contract>

## Code Map

- `backend/app/modules/swings/library/routes.py` -- add `list_analyses` and `delete_analysis` routes (pattern: `delete_clip` route); update docstring. Router prefix `/api`; `GET /api/analyses/{id}` lives in `swings/analysis/routes.py` (no clash).
- `backend/app/modules/swings/library/deletion.py` -- `delete_clip` + `_delete_folders` to copy/reuse; add `delete_analysis`. Logger `app.swings.library`; `_IN_PROGRESS`.
- `backend/app/modules/swings/library/rows.py` -- `_finding(analysis)` for label/band; add `list_analyses(session, *, user_id) -> AnalysisListOut`.
- `backend/app/modules/swings/library/schemas.py` -- add `AnalysisListRow`, `AnalysisListOut` (`ApiModel`, `BandValue`).
- `backend/app/modules/swings/repo.py` -- add `list_analyses(*, user_id)` and `lock_analysis(*, user_id, analysis_id)` (`with_for_update()`, no-op on SQLite); `delete_analysis_row` exists.
- `backend/app/core/files.py:66,80,107` -- `analysis_dir`, `scratch_dir`, `delete_tree` (missing folder fine; raises `OSError`).
- `backend/app/modules/swings/startup.py:61` -- `sweep()` removes `users/<u>/analyses/<id>` and `tmp/<id>` without a row; use in the file-locked test.
- `backend/app/core/errors.py` -- `ErrorCode.ANALYSIS_IN_PROGRESS` exists (Story 5.5).
- `backend/tests/test_delete_clip.py` -- helpers `_files`, `_rows`, `_own_clip`, `_error`, log-capture and sweep test to mirror; `tests/test_library_list.py` `_add`, `_user_id`, `_fault`, `_rejection`, `_list`.
- `backend/tests/test_pg.py:343-440` -- the 5.5 delete-race tests to mirror for `delete_analysis`.
- `backend/tests/test_openapi.py:266` -- `test_delete_clip_is_in_the_contract` pattern.
- `backend/tests/conftest.py:28-37` -- settings via `monkeypatch.setenv` + `get_settings.cache_clear()`; `player_client`, `client`, `CSRF`.
- `backend/tests/test_access.py` -- auto-parametrised 401 check picks up the new routes.
- `frontend/src/shared/api/{queryKeys.ts,index.ts,useMe.ts}` -- add `analyses` key, export the hook and types.
- `frontend/src/modules/library/useDeleteClip.ts` -- mutation pattern; add `analyses` invalidation.
- `frontend/src/shared/ui/{sheet.tsx,inline-message.tsx,button.tsx,index.ts}` -- shared `Sheet` (`busy`, `initialFocus`, `finalFocus`, `description`).
- `frontend/src/modules/account/{AccountPage.tsx,DeleteAccountSheet.tsx,copy.ts,AccountPage.test.tsx,DeleteAccount.test.tsx}` -- page, sheet with secondary cancel, copy, Vitest patterns.
- `frontend/src/modules/library/{LibraryRow.tsx,LibraryPage.tsx,copy.ts,deleteClip.test.tsx,library.test.tsx}` -- `LibraryRowCard` trash + hint, `finalFocus`, Vitest patterns.
- `frontend/src/modules/library/RecentSwings.tsx` -- rail reads `queryKeys.clips` (updates through that invalidation).

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/swings/repo.py` -- `list_analyses`, `lock_analysis`.
- `backend/app/modules/swings/library/schemas.py`, `rows.py` -- list model and builder.
- `backend/app/modules/swings/library/deletion.py` -- `delete_analysis`.
- `backend/app/modules/swings/library/routes.py` -- two routes.
- `backend/tests/test_delete_analysis.py` (new) -- every backend matrix row (list contents/order/labels/isolation/empty/flag off/401; delete each terminal status with clip and clip-deleted, follow-up 404s on analysis + key frame, library `analysis_deleted`/gone, `count` unchanged, clip files intact; queued/running 409 unchanged; other/unknown/clip ID 404 with owner intact; 401; 403 without CSRF; `OSError` → 204 + one log record with id and no file name, then `sweep` removes the folder).
- `backend/tests/test_pg.py` -- `-m pg`: retry in an open transaction first → delete waits, then 409; delete first in an open transaction → retry matches nothing; a held claim on a queued job → delete waits, then 409.
- `backend/tests/test_openapi.py` -- `list_analyses` and `delete_analysis` contracts (typed rows, 204, 404/409 envelopes).
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- `frontend/src/shared/api/{queryKeys.ts,useDeleteAnalysis.ts (new),index.ts}` -- key, mutation, exports.
- `frontend/src/shared/ui/{delete-analysis-sheet.tsx (new),index.ts}` -- shared sheet + copy.
- `frontend/src/modules/library/useDeleteClip.ts` -- invalidate `analyses` too.
- `frontend/src/modules/account/{useAnalyses.ts (new),YourAnalyses.tsx (new),AccountPage.tsx,copy.ts}` -- section, rows, states, sheet wiring.
- `frontend/src/modules/library/{LibraryRow.tsx,LibraryPage.tsx,copy.ts}` -- trash on `clip_deleted` rows, second sheet.
- `frontend/src/modules/account/yourAnalyses.test.tsx` (new), `frontend/src/shared/ui/delete-analysis-sheet.test.tsx` (new), `frontend/src/modules/library/library.test.tsx` -- Vitest: list rows/meta/copy per status, placeholders while loading, empty "No analyses yet." with sign out + Delete account, no "See all", disabled trash (aria-disabled, focusable, described, no sheet); sheet copy, focus on title, Cancel/Esc closes, Esc while busy does not; DELETE with CSRF header, success closes and invalidates analyses/clips/me (row gone); failure line on 500/network/409 and retry succeeds; library `clip_deleted` row trash opens the analysis sheet and success removes the row.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest -q`, `uv run lint-imports` and `uv run pytest -m pg -q` (TEST_DATABASE_URL set) run, then all pass, including `test_access.py`, `test_openapi_is_fresh` and the new tests, with no migration added.
- Given the frontend, when `npx tsc --noEmit` and `npm test` run, then they are clean and the new Vitest files pass.
- Given a signed-in player in a browser, when they delete an analysis from `/account` and a clip-deleted analysis from `/library`, then the account row disappears, the library row turns "Analysis deleted" or disappears, and the rail follows.

## Spec Change Log

## Review Triage Log

### 2026-12-06 — Review pass
- verdicts: 20 findings — high 0, medium 0, low 13, false 7, maybe-false 0 (the intent-alignment audit was descriptive: the diff implements the expected reading, no divergence filed)
- findings:
  - `[low]` `[patch]` (verification-gap) `useDeleteClip`'s new `queryKeys.analyses` invalidation is not asserted — added `expect(invalidate).toHaveBeenCalledWith({ queryKey: queryKeys.analyses })` to the list "keep analysis" and clip-detail tests in `deleteClip.test.tsx`.
  - `[low]` `[reject]` (edge) A 404 on an already-deleted analysis keeps the failure line and the row — rare (needs a stale cached list; clip deletes now invalidate `analyses`); same reasoning as the 5.5 rejection; an error-branch invalidation adds complexity.
  - `[low]` `[reject]` (edge) A row retried elsewhere stays deletable until a 409 — rare stale view; the AC lists 409 among the failures that show the failure line.
  - `[low]` `[reject]` (edge) `GET /api/analyses` has no LIMIT/ORDER BY — analyses per player are small in practice (one per upload, 50-clip limit); a cap would change the AC's list; ordering is done in Python with the same key as the library.
  - `[false]` `[reject]` (edge) Unparseable `created_at` crashes the date format — the server always sends a typed `datetime` (Pydantic, ISO 8601 `Z`).
  - `[false]` `[reject]` (edge) A `clip_deleted` row with `analysis_id` null makes confirm a no-op — a `clip_deleted` row is built from an analysis (`_clipless_row`), so `analysis_id` is never null.
  - `[low]` `[reject]` (blind) The sheet's "The swing clip stays in your swing library." is untrue for clip-deleted analyses — the AC and UX-DR41 give this exact copy for both surfaces, approved as written (D1.7); changing it needs the author.
  - `[low]` `[reject]` (blind) A 409 leaves a stale list — same as the edge 409 finding.
  - `[low]` `[reject]` (blind) The sheet does not name the analysis — the approved copy has no row reference; adding one is new copy.
  - `[false]` `[reject]` (blind) `LibraryPage` passes `setAnalysisSheetOpen` without a busy guard — the shared `Sheet` ignores Esc/scrim/swipe while `busy` (covered by `sheet.test.tsx` and `delete-analysis-sheet.test.tsx`), and Cancel is disabled while busy; same pattern as the 5.5 clip sheet.
  - `[low]` `[reject]` (blind) No pg race test delete_analysis vs delete_clip — a `delete_clip` waiting on the analysis lock gets no row once it is deleted and deletes the clip only (outcome `none`); no lock-order cycle; a further pg test adds runtime for a path already reasoned and unit-tested.
  - `[false]` `[reject]` (blind) The full backend suite was not re-run after the fix — re-run in step 3: 1458 passed, 46 skipped.
  - `[low]` `[reject]` (blind) No limit on the analyses list — same as the edge finding.
  - `[false]` `[reject]` (blind) An unknown status fails the list with 500 — `AnalysisStatus` has exactly the five values of the `Literal` (DB check), so no other value reaches the list.
  - `[low]` `[reject]` (blind) The library delete-analysis flow has fewer tests than the account flow — the shared hook and sheet carry the busy/409/network/401 cases (`yourAnalyses.test.tsx`, `delete-analysis-sheet.test.tsx`); the library test covers open, success and failure.
  - `[low]` `[reject]` (blind) `rowOf` in `yourAnalyses.test.tsx` relies on fixture order — test-only; the server order is the fixture order and the client never sorts.
  - `[low]` `[reject]` (blind) The 409 test does not check the key-frame file and scratch — it checks the analysis folder is still there; deeper file checks add little.
  - `[false]` `[reject]` (blind) Loading placeholders differ from the library's row layout — the library's placeholder rows use the same frameless `li` layout.
  - `[low]` `[patch]` (blind) A doc comment line in `useDeleteClip.ts` overran the line width — reflowed, wording unchanged.
  - `[false]` `[reject]` (blind) The record is still open (in-review, uncommitted) — finalization sets `done` and commits.

## Design Notes

- **Unspecified copy (D1 conservative):** the AC names "a dark confirm action and a way to cancel" without labels; "Delete analysis" (dark) + "Cancel" (secondary) mirrors the account sheet's dark + secondary pair without echoing the clip sheet's "keep analysis" wording. Trash `aria-label` "Delete analysis". Account dates follow mockup 05 ("11 Nov · Early extension"), with the year added for other years so old rows are not ambiguous.
- **Locks:** the analysis row lock makes the 409 check atomic against the worker claim (`SKIP LOCKED`) and `reset_for_retry`; delete_clip locks clip → analysis, delete_analysis locks only the analysis, so no lock-order cycle.
- **Scratch:** `tmp/{analysis_id}/` may survive a restart-failed analysis (`fail_running_analyses` says it goes "when the analysis is deleted"), so it is removed with the key frames.
- **Shared mutation in `shared/api`:** both slices need it and `shared/ui` must not import slices; `shared/ui` may import `shared/api`, but the sheet stays presentational (props) and each page wires the hook.

## Verification

**Commands:**
- `cd backend; uv run pytest -q --basetemp=D:/tmp-aicoach/pytest` -- expected: all pass.
- `cd backend; uv run lint-imports` -- expected: contracts kept.
- `docker compose up -d db`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q --basetemp=D:/tmp-aicoach/pytest-pg` -- expected: pass.
- `cd frontend; npx tsc --noEmit` -- clean; `npm test` -- ESLint clean, Vitest pass.
- Heavy jobs one at a time (16 GB RAM); scratch on D:.

**Browser check (D12, story key `5-6-delete-analysis-from-account-or-library`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR=D:/tmp-aicoach/data`; frontend `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=5-6` at 1344×900: sign up a fresh account; `/account` shows "No analyses yet." (screenshot). Send three scratch copies of a tuning clip (read only from `EVAL_DATA_DIR`). While one analyses, `/account` shows "Analysing…" and its trash `aria-disabled` with the meta line. When done: `/account` lists three rows "date · finding" / "clip in swing library" (screenshot); trash → sheet with the exact copy (screenshot); Cancel closes; reopen, "Delete analysis" → row gone; `/library` shows that clip as "Analysis deleted". On `/library` delete another clip with "Delete clip, keep analysis" → `clip_deleted` row with a trash → analysis sheet → confirm → row gone, rail updates; `/account` now lists one row. `resize 390 844` → sheet full width, no horizontal scroll. Console: no app errors.
- Clean up: `playwright-cli -s=5-6 close`; stop uvicorn, `next dev`, orphaned python workers; `docker compose stop` (never `down -v`); reset dev clips the startup catch-up marked `failed` back to `pending`; delete `D:/tmp-aicoach`.

**Manual checks (D2):** swipe-down/scrim close and focus return on a real phone; 200 % text with the account list and sheet; remove the D12 test account from the dev database.

**Verification result (2026-12-06):**
- `uv run pytest -q` (basetemp on D:): 1457 passed, 46 skipped, 1 failed: `test_analysis_read.py::test_get_analysis_is_in_the_contract` asserted that `/api/analyses/{analysis_id}` has only `get`. That test was wrong once this story's DELETE existed, so it now expects `{"get", "delete"}` and the file passes (13 passed). `uv run lint-imports`: 5 contracts kept. No migration.
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q`: 18 passed, including the three new delete-analysis race tests (held claim → delete waits then 409; retry first → delete waits then 409; delete first → retry matches nothing).
- `npx tsc --noEmit`: clean. `npm test`: ESLint clean, 66 files / 1226 Vitest tests pass.
- Existing tests updated for the new behaviour: the account tests' fetch mocks answer `GET /api/analyses`; the library tests now expect a "Delete analysis" trash on clip-deleted rows (Story 5.5 had asserted there was none).
- Browser (D12, mock mode, scratch `DATA_DIR` on D:): signed up `d12-5-6-…@example.com`. `/account` showed "No analyses yet." with Sign out and Delete account. Three scratch copies of `tuning/ren/IMG_3373.MOV` were sent through `POST /api/clips` with the session cookie. While they were analysing, each row read "6 Dec · Analysing…" / "clip in swing library", and its trash had `aria-disabled="true"` (no `disabled`) and was described by the meta line. A click opened no sheet. When they were done there were three rows "6 Dec · No verified fault found". Trash → "Delete this analysis?" with the exact copy and focus on the title. Cancel closed it and focus went back to the trash. Reopening and choosing "Delete analysis" removed the row, focus moved to the "Your analyses" h2, and the log had `event=delete_analysis outcome=deleted analysis_id=…` (no file names). `/library` then showed that clip as "Analysis deleted". On `/library`, "Delete clip, keep analysis" on another clip gave a "clip deleted" row with a "Delete analysis" trash. Its sheet → confirm → the row was gone, focus moved to the h1, and the rail had one fewer swing. `/account` then listed one row. On disk only the remaining analysis folder is left, and the clip folders are intact. At 390×844 the sheet is 390 px wide and the page is 390 px wide (no horizontal scroll). Console: 0 errors.
- Screenshots: [empty](screenshots/5-6-delete-analysis-from-account-or-library/account-empty.png), [analysing disabled](screenshots/5-6-delete-analysis-from-account-or-library/account-analysing-disabled.png), [three rows](screenshots/5-6-delete-analysis-from-account-or-library/account-three-rows.png), [account sheet](screenshots/5-6-delete-analysis-from-account-or-library/account-delete-sheet.png), [clip-deleted row](screenshots/5-6-delete-analysis-from-account-or-library/library-clip-deleted-row.png), [library sheet](screenshots/5-6-delete-analysis-from-account-or-library/library-delete-analysis-sheet.png), [after delete](screenshots/5-6-delete-analysis-from-account-or-library/library-after-delete-analysis.png), [phone sheet](screenshots/5-6-delete-analysis-from-account-or-library/phone-delete-analysis-sheet.png).
- Cleanup: the 28 older dev clips that the startup catch-up marked `failed` were set back to `pending`. uvicorn and `next dev` were stopped, `docker compose stop` was run, and `D:/tmp-aicoach` was deleted.

**Manual checks pending (D2), recorded in `manual-checks.md`:** phone swipe/scrim and focus return; 200 % text; remove the D12 account `d12-5-6-*@example.com`.

## Auto Run Result

Status: done

**Summary:** `GET /api/analyses` lists the player's analyses newest first (`{rows: [{analysis_id, clip_id, created_at, status, main_finding_label, band}]}`, label and band from the same `_finding` as `LibraryRow`, not gated by `FEATURE_HISTORY`). `DELETE /api/analyses/{analysis_id}` locks the player's analysis row, answers `409 analysis_in_progress` while `queued`/`running` and `404` for another player's / unknown / clip IDs, deletes the row (the clip stays), and after commit removes `users/{u}/analyses/{id}/` and `tmp/{id}/` in a worker thread; a failed file delete still answers `204`, logs one line with the ID only, and the startup sweep removes the folder. In the UI, `/account` has a "Your analyses" section ("date · finding" / "clip in swing library" or "clip deleted", a 44×44 trash, `aria-disabled` with the hint while analysing, placeholders, load failure, "No analyses yet."), and library `clip_deleted` rows get a "Delete analysis" trash. Both open the shared "Delete this analysis?" sheet (`src/shared/ui`), wired to the shared `useDeleteAnalysis` (`src/shared/api`), which invalidates the analyses, library, `/api/me` and analysis queries. Deleting a clip now also refreshes the account list.

**Files changed:**
- `backend/app/modules/swings/repo.py` -- `list_analyses`, `lock_analysis`.
- `backend/app/modules/swings/library/{schemas.py,rows.py,deletion.py,routes.py}` -- list model and builder, `delete_analysis`, two routes.
- `backend/tests/test_delete_analysis.py` (new), `test_pg.py`, `test_openapi.py`, `test_analysis_read.py` -- endpoint, race and contract tests (the GET-only path assertion now expects DELETE too).
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- `frontend/src/shared/api/{queryKeys.ts,useDeleteAnalysis.ts,index.ts}` -- key, shared mutation, types.
- `frontend/src/shared/ui/{delete-analysis-sheet.tsx,index.ts}` (+ test) -- shared sheet.
- `frontend/src/modules/account/{YourAnalyses.tsx,useAnalyses.ts,AccountPage.tsx,copy.ts}` (+ `yourAnalyses.test.tsx`, updated account tests) -- "Your analyses".
- `frontend/src/modules/library/{LibraryRow.tsx,LibraryPage.tsx,copy.ts,useDeleteClip.ts}` (+ `library.test.tsx`, `deleteClip.test.tsx`) -- trash on clip-deleted rows, second sheet, `analyses` invalidation.
- `screenshots/5-6-delete-analysis-from-account-or-library/` -- D12 evidence; `manual-checks.md` -- three D2 lines.

**Review:** 20 findings (0 high, 0 medium, 13 low, 7 false). Patched: 2 low (the `analyses` invalidation is now asserted in `deleteClip.test.tsx`; a doc comment reflowed). Deferred: none. Rejected: 18, each with its reason in the Review Triage Log (stale-view 404/409 handling, no list cap, approved copy not changed, and seven false claims).

**Follow-up review recommended:** false (patched: 2 low, 0 medium, 0 high).

**Verification:** after the implementation, `uv run pytest -q` (basetemp on D:) 1458 passed, 46 skipped; `uv run lint-imports` 5 contracts kept; `uv run pytest -m pg -q` 18 passed (Compose Postgres); after the review patches `npx tsc --noEmit` clean and `npm test` ESLint clean, 66 files / 1226 tests pass. D12 browser check: passed (see Verification result above, 8 screenshots); the review patches changed only a test and a comment, so it was not repeated.

**Residual risks:**
- A delete that answers `404`/`409` because the page shows an old state keeps the sheet's failure line until the list refetches (as in Story 5.5).
- The approved sheet copy says "The swing clip stays in your swing library." also for an analysis whose clip was already deleted (needs the author if it should change).
- `GET /api/analyses` has no cap; fine at the 50-clip scale.
