---
title: 'Story 5.5: Delete a clip, keeping or deleting its analysis'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_revision: '5fe064ec662d5bb2db8884a627ccd4a50e0addbe'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-5-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred:
  - summary: >-
      The 409 and 422 descriptions of DELETE /api/clips/{clip_id} list error codes the route cannot return.
    evidence: |-
      error_responses(409/422) in app/core/errors uses one shared description per status for every route; pre-existing (also deferred in Story 5.4), not caused by this story.
    location: >-
      backend/app/core/errors.py (ERROR_RESPONSES)
    severity: low
---

<intent-contract>

## Intent

**Problem:** A player cannot delete a swing clip: there is no delete endpoint, no trash icon on library rows and no "Delete clip" on the clip detail, so bad clips fill the 50-clip library for good.

**Approach:** Add `DELETE /api/clips/{clip_id}?keep_analysis=true|false` in the library slice (owner-scoped row locks, 409 while the analysis is `queued`/`running`, rows deleted in one transaction, files removed after commit, failed file deletes left to the existing startup sweep), and in `src/modules/library/` a delete-clip bottom sheet opened from a trash icon on each clip row of `/library` and from a secondary "Delete clip" on `/library/{clipId}`.

## Boundaries & Constraints

**Always:**
- Route: `@router.delete("/clips/{clip_id}", status_code=204, response_class=Response, operation_id="delete_clip", responses=error_responses(401, 403, 404, 409, 422, 500))`, `keep_analysis: bool` a **required** query parameter (missing / not a boolean → 422 envelope, nothing deleted). `CurrentUser`; CSRF header enforced by the existing middleware.
- New `ErrorCode.ANALYSIS_IN_PROGRESS = "analysis_in_progress"` with message "You can delete this once the analysis has finished." (one list in `app/core/errors.py`).
- Service (one transaction): lock the player's clip row `SELECT … FOR UPDATE` (by `clip_id` AND `user_id`; none → `404 not_found`), then lock its analysis row in a **separate** `SELECT … FOR UPDATE` (Postgres refuses FOR UPDATE on the nullable side of an outer join). Analysis `queued`/`running` → rollback, `409 analysis_in_progress`, nothing changes. `keep_analysis=true` → delete the `clips` row only (the FK `ON DELETE SET NULL` nulls `analyses.clip_id`). `keep_analysis=false` → delete the analysis row then the clip row. No analysis → delete the clip row for either value. Commit, then remove `users/{u}/clips/{clip_id}/` and (analysis deleted) `users/{u}/analyses/{analysis_id}/` through `FileStore.delete_tree` in a worker thread (`asyncio.to_thread`). A file delete `OSError` never fails the request: still `204`, exactly one warning line `event=delete_clip outcome=file_delete_failed clip_id=<id> exc=<ExcType>`; success logs `event=delete_clip outcome=deleted clip_id=<id> analysis=kept|deleted|none`. Never a file name or `original_filename`.
- New `repo.py` functions take keyword `user_id`; no `repo_system` use from request code. No migration.
- Regenerate `frontend/openapi.json` (`uv run python -m app.export_openapi`) and `src/shared/api/schema.d.ts` (`npm run gen:api`).
- Frontend client: add an optional `query` record to `RequestOptions` in `src/shared/api/client.ts`, appended with `URLSearchParams` after `fillPath`, so `apiSend("delete", "/api/clips/{clip_id}", { params, query: { keep_analysis: true } })` works.
- Sheet (`DeleteClipSheet`, uses shared `Sheet`): title "Delete this clip?"; with an analysis two full-width stacked dark actions "Delete clip, keep analysis" (`keep_analysis=true`) then "Delete clip and analysis" (`false`); without an analysis (`analysis_id === null`) one dark "Delete clip" (`true`). `initialFocus="title"`, `busy` while the request runs (actions disabled, Esc/scrim/swipe ignored); failure (network, 5xx, 409, other non-401) keeps it open with `InlineMessage` "Couldn't delete. Nothing was removed. Try again." and the actions retryable; reopening clears the old failure. A signed-out 401 uses the app's sign-in redirect.
- On success: close the sheet, invalidate `queryKeys.clips`, `queryKeys.me` and (when known) `queryKeys.analysis(analysis_id)`. From the clip detail, `router.replace("/library")`; the clip detail's `["clip", id]` query must not refetch afterwards (no not-found flash).
- Library row: clip rows (`clip_id !== null`) get a 44×44 ink-2 trash icon button (lucide `Trash2`, `aria-label="Delete clip"`) **beside** the row link inside the same card (never nested in the `<a>`); `clip_deleted` rows get no trash in this story (Story 5.6).
- Analysing (`state === "analysing"`): the trash icon and "Delete clip" use `aria-disabled="true"` (still focusable, no `disabled` attribute), activating them does nothing, and the meta "You can delete this once the analysis has finished." is rendered with an id referenced by their `aria-describedby`.
- Clip detail: "Delete clip" is a `Button variant="secondary"` after "Open analysis" (also shown when the analysis is deleted).
- Copy exactly: "Delete this clip?", "Delete clip, keep analysis", "Delete clip and analysis", "Delete clip", "Couldn't delete. Nothing was removed. Try again.", "You can delete this once the analysis has finished.".

**Never:** no delete-analysis sheet or trash on `clip_deleted` rows (Story 5.6); no stacked sheets; no new sweep code unless a test shows the existing sweep misses clip/analysis folders without a row; no change to the worker (`worker.py`); no edits to `docs/prd/`, the UX folder or `sprint-status.yaml`; never log a file name.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Keep analysis | own clip, analysis `result`/`rejection`/`failed`, `?keep_analysis=true` | 204; clip row gone, `analyses.clip_id` NULL; clip folder gone; `GET /api/clips` shows a `clip_deleted` row, `count` −1 | — |
| Delete both | same, `?keep_analysis=false` | 204; both rows gone; clip folder and `analyses/{id}/` gone; row leaves the library | — |
| No analysis | `analysis_deleted` clip, either value | 204; clip row and folder gone | — |
| In progress | analysis `queued`/`running` | 409 `analysis_in_progress`; rows and files unchanged | — |
| Bad param | `keep_analysis` missing / `maybe` | 422 envelope; nothing deleted | — |
| Not theirs | other player's / unknown clip ID / an analysis ID | 404 `not_found`; other player's rows and files untouched | no cookie → 401; no CSRF header → 403 |
| File locked | FileStore delete raises `OSError` | 204; one log line with `clip_id`; next startup sweep removes the folder | never 5xx |
| Limit | 50 clips, delete one keeping analysis, upload | upload 201 (`clip_deleted` rows don't count) | — |
| UI success | sheet action succeeds | sheet closes; list row becomes "clip deleted" (keep) or disappears (both); rail updates; from detail → `/library` | — |
| UI failure | 5xx / network / 409 | sheet stays open, inline failure line, actions retryable | 401 → sign-in redirect |
| UI analysing | row/clip `state=analysing` | trash / "Delete clip" `aria-disabled`, focusable, meta line via `aria-describedby`, sheet does not open | — |

</intent-contract>

## Code Map

- `backend/app/modules/swings/library/routes.py` -- add the `DELETE /clips/{clip_id}` route next to `get_clip` (pattern: `identity/routes.py:74` `delete_me`, 204 `Response`); update the module docstring.
- `backend/app/modules/swings/library/deletion.py` (new) -- `async def delete_clip(session, *, user_id, clip_id, keep_analysis) -> None`: locks, 409/404, deletes, commit, post-commit file removal + logging. Logger `logging.getLogger("app.swings.library")`.
- `backend/app/modules/swings/repo.py` -- add `lock_clip` / `lock_clip_analysis` (separate `with_for_update()` selects, no-op on SQLite), `delete_clip_row`, `delete_analysis_row` (core `delete()` with `execution_options(synchronize_session=False)`), all keyword `user_id`. `count_clips:16` is what the upload limit uses (`upload/service.py:211,260`).
- `backend/app/modules/swings/models.py` -- `AnalysisStatus.QUEUED/RUNNING`; FK `fk_analyses_clip_id_clips` is `ON DELETE SET NULL` (SQLite has `PRAGMA foreign_keys=ON`, `core/db.py:58`).
- `backend/app/core/files.py` -- `FileStore.clip_dir`, `analysis_dir`, `delete_tree` (missing folder is fine, raises `OSError`); `get_file_store()`.
- `backend/app/core/errors.py:22,74` -- `ErrorCode` + `MESSAGES`; add `ANALYSIS_IN_PROGRESS`.
- `backend/app/modules/swings/startup.py:61` -- `sweep()` already removes `users/<uid>/clips/<name>` and `analyses/<name>` with no row: reuse in the file-locked test (call `sweep(store, user_ids, clip_ids, analysis_ids)` or `run_startup_sweep()`), no code change expected.
- `backend/app/modules/swings/repo_system.py:41` -- `claim_next_queued` (`FOR UPDATE SKIP LOCKED`); `repo.reset_for_retry` (`repo.py:89`) -- the races for the pg test.
- `backend/app/modules/swings/library/playback.py` -- transcode re-reads the clip and deletes what it moved in when its conditional UPDATE matches no row: a delete during a transcode is already safe.
- `backend/tests/test_library_list.py` -- `_add`, `_user_id`, stub results; `backend/tests/test_clip_detail.py` imports them (same pattern for the new test file).
- `backend/tests/test_pg.py:126,177` -- pg patterns (`_signed_up_user_id`, `_upload`, claims in open transactions, `asyncio.wait_for`).
- `backend/tests/conftest.py` -- `player_client`, `client`, `CSRF`, `clip_files` (ffmpeg testsrc), `pg_client`.
- `backend/tests/test_openapi.py:249` -- contract test pattern (`test_get_clip_is_in_the_contract`), `test_delete_me_is_in_the_contract:167` for a 204.
- `frontend/src/shared/api/client.ts:49,87` -- `RequestOptions`, `fillPath`; `client.test.ts` for the query test.
- `frontend/src/shared/ui/sheet.tsx` -- shared `Sheet` (`busy`, `initialFocus="title"`, `finalFocus`, one-open-at-a-time); `inline-message.tsx`, `button.tsx`, `describedby.ts` (`joinIds`).
- `frontend/src/modules/account/{DeleteAccountSheet.tsx,useDeleteAccount.ts,DeleteAccount.test.tsx}` -- the sheet + mutation + test pattern to copy (busy/failed/reset, signed-out handling).
- `frontend/src/modules/upload/FailedOutcome.tsx:63` -- `aria-disabled` button pattern.
- `frontend/src/modules/library/{LibraryRow.tsx,LibraryPage.tsx,ClipDetail.tsx,useClip.ts,copy.ts,index.ts}` -- row card, list, detail, clip query (add an `enabled`/stop option for after delete), copy.
- `frontend/src/modules/library/{library.test.tsx,clipDetail.test.tsx}` -- Vitest patterns (fetch stub, `next/navigation` mock, QueryClient wrapper).

## Tasks & Acceptance

**Execution:**
- `backend/app/core/errors.py` -- add `ANALYSIS_IN_PROGRESS` + message.
- `backend/app/modules/swings/repo.py` -- lock and delete functions.
- `backend/app/modules/swings/library/deletion.py` (new) -- `delete_clip`.
- `backend/app/modules/swings/library/routes.py` -- `delete_clip` route.
- `backend/tests/test_delete_clip.py` (new) -- every backend matrix row: keep (rows, FK null, folder gone, list shows `clip_deleted`, `count` −1), both (rows, clip + analysis folders gone), no analysis (both values), queued and running → 409 with rows/files unchanged, missing/`maybe` param → 422 envelope, other player's / unknown / analysis ID → 404 and the owner's rows and files intact, no cookie 401, no CSRF 403, FileStore raising `OSError` (monkeypatch `delete_tree`) → 204 + exactly one log record with the `clip_id` and no file name, then the startup `sweep` removes the leftover folder; 50 clips → delete keep → upload 201.
- `backend/tests/test_pg.py` -- `-m pg`: (a) a queued job: a claim holding its lock in an open transaction → the delete waits, then 409, job `running` and intact; a delete with no concurrent claim on `queued` → 409 and the claim afterwards still takes the job; (b) a `failed` analysis: delete (keep) vs `reset_for_retry` in an open transaction → retry first ⇒ delete 409; delete first ⇒ retry returns False and the analysis stays `failed` with `clip_id` NULL.
- `backend/tests/test_openapi.py` -- `delete_clip` contract: 204, required boolean `keep_analysis` query, 404/409/422 envelopes, `analysis_in_progress` in `ErrorCode`.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated.
- `frontend/src/shared/api/client.ts` (+ `client.test.ts`) -- `query` option.
- `frontend/src/modules/library/useDeleteClip.ts` (new) -- mutation, busy/failed/reset, invalidation, optional `onDeleted`.
- `frontend/src/modules/library/DeleteClipSheet.tsx` (new), `copy.ts` -- sheet + copy.
- `frontend/src/modules/library/LibraryRow.tsx`, `LibraryPage.tsx` -- trash button beside the link, disabled state, one sheet for the list.
- `frontend/src/modules/library/ClipDetail.tsx`, `useClip.ts` -- "Delete clip", disabled state, after-delete navigation without refetch.
- `frontend/src/modules/library/deleteClip.test.tsx` (new) -- Vitest: two actions send `keep_analysis=true`/`false` with the CSRF header; single "Delete clip" without analysis; focus on title on open and back to the opener on close; Esc closes, Esc while busy does not; failure line on 500, network error and 409, retry succeeds; success closes and invalidates clips (row becomes clip deleted / disappears in the list); detail success → `router.replace("/library")` and no further clip fetch; analysing → `aria-disabled`, focusable, described by the meta, no sheet; `clip_deleted` rows have no trash.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest -q`, `uv run lint-imports` and `TEST_DATABASE_URL=… uv run pytest -m pg -q` run, then all pass, including `test_access.py`, `test_openapi_is_fresh` and the new tests, with no migration added.
- Given a signed-in player on `/library` or `/library/{clipId}` in a browser, when they delete a clip with each action, then the row turns into a "clip deleted" row (keep) or leaves the list (both), the rail follows, and from the detail they land on `/library`.
- Given the frontend, when `npx tsc --noEmit` and `npm test` run, then they are clean and the new Vitest file passes.

## Spec Change Log

## Review Triage Log

### 2026-12-06 — Review pass
- verdicts: 30 findings — high 0, medium 0, low 17, false 13, maybe-false 0
- findings:
  - `[false]` `[reject]` (blind) Postgres race tests never run — they ran after Docker came back: `pytest -m pg` 15 passed, including the 4 new delete-race tests.
  - `[low]` `[reject]` (blind) A 409 shows the generic failure line and does not refresh the row — the AC lists 409 among the failures that show "Couldn't delete…"; the UI already disables the controls while `analysing`, so a 409 needs a stale view; invalidating on error adds a branch for a rare case.
  - `[low]` `[reject]` (blind) Analysis key invalidated (not removed) after delete-both; the list delete leaves `["clip", id]` cached — an invalidated query with no observer is only marked stale, never refetched; a history-back to a deleted clip shows the not-found view after one fetch, which is correct.
  - `[low]` `[patch]` (blind) The file-delete-failure log line drops `analysis=` — added `analysis=kept|deleted|none` to the warning line; test updated.
  - `[false]` `[reject]` (blind) Missing folders log a false failure — `FileStore.delete_tree` returns when the path does not exist (`core/files.py`), so no `OSError` is raised.
  - `[low]` `[reject]` (blind) No plain test that a clip-less failed analysis cannot be retried — `reset_for_retry` requires `clip_id IS NOT NULL`, covered by Story 3.4 (`test_analysis_recovery.py:302`) and by the new pg race test.
  - `[false]` `[reject]` (blind) Lock order may deadlock with other paths — the claim and retry lock only `analyses`, the transcode only `clips`; no path locks the analysis and then the clip.
  - `[low]` `[reject]` (blind) pg tests leave rows and fail every queued row, fixed 0.3 s sleeps — same pattern as the existing pg tests on the scratch `aicoach_test` database.
  - `[low]` `[reject]` (blind) Every trash button has the same name "Delete clip"; no focus style — the name is the approved copy (a date suffix would be new copy); focus ring is global `:focus-visible` in `globals.css:475`.
  - `[low]` `[reject]` (blind) `finalFocus` sets `tabindex` on the `h1` by DOM query — it works and is local; giving `PageHeader` a focus ref is churn in a shared component.
  - `[low]` `[patch]` (blind) `useDeleteClip` returns an unused `deleted` — removed.
  - `[low]` `[patch]` (blind) The D12 test-account item is missing from `issues.md` — recorded with the manual checks in `manual-checks.md` and the session log at the end of the run.
  - `[low]` `[defer]` (blind) OpenAPI 409/422 descriptions list codes the route never returns — pre-existing shared descriptions (deferred in 5.4 too).
  - `[false]` `[reject]` (intent) Concurrency only covered by unrun pg tests — run now, 15 passed.
  - `[false]` `[reject]` (intent) Chat cascade untested — the chat table does not exist until Epic 6, whose migration declares the FK.
  - `[false]` `[reject]` (intent) UI blocks at the button instead of a 409 in the sheet — the AC's last block requires the disabled trash / "Delete clip" while `analysing`; the 409 path is still tested in the sheet.
  - `[low]` `[reject]` (intent) Swipe-down and scrim tap not tested here — the shared `Sheet` (`sheet.test.tsx`) covers both; real-phone swipe is a D2 manual check.
  - `[low]` `[reject]` (intent) "The rail updates" not rendered in tests — the rail reads the same `queryKeys.clips` query that is invalidated; checked in the D12 browser run.
  - `[false]` `[reject]` (intent) No end-to-end check — the D12 browser check ran against the real API (see Verification result).
  - `[false]` `[reject]` (intent) Clip-deleted rows have no trash — consistent with the story; Story 5.6 owns deleting those analyses.
  - `[false]` `[reject]` (intent) Matching surfaces listed for completeness — no defect claimed.
  - `[false]` `[reject]` (verification-gap) Row-lock ordering only checked by skipped pg tests — run now against Compose Postgres: 15 passed.
  - `[low]` `[reject]` (edge) A 404 on an already-deleted clip (other tab) shows "Try again" forever — rare; closing the sheet and the next list refetch removes the row; a 404 branch adds complexity.
  - `[low]` `[reject]` (edge) A stale 409 keeps the trash enabled — same as the blind 409 finding.
  - `[low]` `[patch]` (edge) An in-flight playback poll can 404 after the delete and flash not-found — `ClipDetail` now skips `notFoundOnApi404` once the clip is deleted.
  - `[false]` `[reject]` (edge) Sheet stays busy forever on a 401 without a handler — the composition root always registers the unauthorized handler (sign-in redirect).
  - `[false]` `[reject]` (edge) Path with `?` plus `query` builds a double `?` — typed paths from the OpenAPI contract never contain `?`.
  - `[low]` `[reject]` (edge) Client disconnect during `to_thread` loses the outcome log — the thread still finishes the delete; only the log line is lost, and the sweep handles leftovers.
  - `[false]` `[reject]` (edge) Claim "pg race tests all pass" unverified — run: 15 passed.
  - `[low]` `[patch]` (edge) Claim "no refetch after delete" not fully true for an in-flight poll — same fix as the poll finding above.

## Design Notes

- **Locks, not status reads:** the row locks make the 409 check and the delete atomic against the worker's claim (`SKIP LOCKED` skips a row the delete holds, and a held claim makes the delete wait and then see `running`) and against `reset_for_retry` (its UPDATE waits, then re-checks `clip_id IS NOT NULL`). A `queued` analysis is always 409, so the "succeeds before the claim" outcome is the retry race in (b).
- **Files after commit, in a thread:** like `delete_account` → `purge_user_files`; a leftover folder has no row and the existing sweep removes it on the next start.
- **Focus after success:** the sheet's `finalFocus` returns to the opener when it still exists; when the row left the list, focus falls to the page heading (`h1`) rather than `<body>`.
- **Row layout:** `<li><div card flex><Link flex-1 …/><button trash/></div></li>`; the card border moves from the link to the wrapper so the row looks the same.

## Verification

**Commands:**
- `cd backend; uv run pytest -q --basetemp=D:/tmp-aicoach/pytest` -- expected: all pass (C: is nearly full).
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `docker compose up -d db`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q --basetemp=D:/tmp-aicoach/pytest-pg` -- expected: pass.
- `cd frontend; npx tsc --noEmit` -- expected: clean.
- `cd frontend; npm test` -- expected: ESLint clean, all Vitest pass.
- Run the heavy jobs one at a time (16 GB RAM).

**Browser check (D12, story key `5-5-delete-clip-keep-or-delete-analysis`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR=D:/tmp-aicoach/data`; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=5-5` at 1344×900: sign up a fresh account; send two scratch copies of a tuning-set clip (read only from `EVAL_DATA_DIR`) on `/swing/new`. While the second is analysing, `/library` shows its trash `aria-disabled` with the meta line (screenshot if caught). When both are done: on `/library` activate a row's trash → sheet "Delete this clip?" with the two actions (screenshot); Esc closes; reopen, "Delete clip, keep analysis" → the row shows "clip deleted" and the rail updates. Open the other clip's `/library/{clipId}` → "Delete clip" → "Delete clip and analysis" → lands on `/library`, row gone (screenshot). `resize 390 844` → sheet full width, no horizontal scroll. Console: no app errors.
- Clean up: `playwright-cli -s=5-5 close`; stop uvicorn, `next dev` and any orphaned python worker processes; `docker compose stop` (never `down -v`); set the older dev clips that the startup catch-up marked `failed` back to `pending`; delete `D:/tmp-aicoach`.

**Manual checks (D2):** swipe-down closing and focus return on a real phone; 200 % text with the sheet open; remove the D12 test account from the dev database.

**Verification result (2026-12-06):**
- `uv run pytest -q` (basetemp on D:): 1434 passed, 43 skipped (after the review patches). `uv run lint-imports`: 5 contracts kept.
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q`: 15 passed, including the four new delete-race tests (held claim → delete waits then 409; queued → 409 and the claim still takes the job; retry first → delete 409; delete first → retry matches nothing).
- `npx tsc --noEmit`: clean. `npm test`: ESLint clean, 64 files / 1198 Vitest tests pass.
- Browser (D12, mock mode, scratch `DATA_DIR` on D:): signed up `d12-5-5-…@example.com`, sent two scratch copies of `tuning/ren/IMG_3373.MOV`. While analysing, each row's trash had `aria-disabled="true"` (no `disabled` attribute), took focus, was described by "You can delete this once the analysis has finished.", and a click opened no sheet. When both were done: trash → dialog "Delete this clip?" with focus on the title and the two dark actions; Esc closed it and focus went back to the trash. "Delete clip, keep analysis" → the row became "6 Dec 2026 · No verified fault found / clip deleted" with no trash, focus on the "Swing library" heading. On `/library/{clipId}`, "Delete clip" → "Delete clip and analysis" → `/library`, row gone, rail down to one thread. Disk: both clip folders and the deleted analysis's folder gone, the kept analysis's key frames still there; log lines `event=delete_clip outcome=deleted clip_id=… analysis=kept|deleted` (no file names). At 390×844 the sheet is 390 px wide with no horizontal scroll. Console: 0 errors.
- Screenshots: [analysing disabled](screenshots/5-5-delete-clip-keep-or-delete-analysis/library-analysing-disabled.png), [library sheet](screenshots/5-5-delete-clip-keep-or-delete-analysis/library-delete-sheet.png), [after keep](screenshots/5-5-delete-clip-keep-or-delete-analysis/library-after-keep.png), [detail sheet](screenshots/5-5-delete-clip-keep-or-delete-analysis/clip-detail-delete-sheet.png), [after delete both](screenshots/5-5-delete-clip-keep-or-delete-analysis/library-after-delete-both.png), [phone sheet](screenshots/5-5-delete-clip-keep-or-delete-analysis/phone-delete-sheet.png).
- The startup catch-up marked the 28 older dev clips `failed` (their files are not in the scratch `DATA_DIR`); they were set back to `pending`. Everything started was stopped (`docker compose stop`), and the scratch folder `D:/tmp-aicoach` was deleted.

**Manual checks pending (D2), recorded in `manual-checks.md`:** swipe-down / scrim closing and focus return on a real phone; the sheet at 200 % text with a visible focus ring; remove the D12 account `d12-5-5-*@example.com` from the dev database.

## Auto Run Result

Status: done

**Summary:** `DELETE /api/clips/{clip_id}?keep_analysis=true|false` deletes one of the player's clips. It locks the clip row, then its analysis row (separate `FOR UPDATE` selects), returns `409 analysis_in_progress` while the analysis is `queued`/`running`, deletes the clip only (the FK sets `analyses.clip_id` to NULL) or both rows in one transaction, then removes the clip folder (and the analysis folder) after commit in a worker thread. A failed file delete still answers `204`, writes one warning line with the `clip_id`, and leaves the folder for the existing startup sweep. `keep_analysis` is required (422 envelope); other players' and unknown IDs give `404`. In the UI, each clip row on `/library` has a 44×44 trash button beside the row link, and `/library/{clipId}` has a secondary "Delete clip". Both open the "Delete this clip?" sheet: two dark actions, or one "Delete clip" when the analysis is gone. While analysing they are `aria-disabled` with the meta hint. Failures keep the sheet open with "Couldn't delete. Nothing was removed. Try again.". Success invalidates the list, `/api/me` and the analysis; from the detail the player lands on `/library`.

**Files changed:**
- `backend/app/core/errors.py` -- `analysis_in_progress` code and message.
- `backend/app/modules/swings/repo.py` -- `lock_clip`, `lock_clip_analysis`, `delete_clip_row`, `delete_analysis_row`.
- `backend/app/modules/swings/library/deletion.py` (new) -- `delete_clip` service.
- `backend/app/modules/swings/library/routes.py` -- `DELETE /api/clips/{clip_id}` (`delete_clip`).
- `backend/tests/test_delete_clip.py` (new), `backend/tests/test_pg.py`, `backend/tests/test_openapi.py` -- endpoint, race and contract tests.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated; `frontend/src/shared/api/client.ts` (+ test) -- `query` option.
- `frontend/src/modules/library/{useDeleteClip.ts,DeleteClipSheet.tsx}` (new), `LibraryRow.tsx`, `LibraryPage.tsx`, `ClipDetail.tsx`, `useClip.ts`, `copy.ts`, `index.ts` -- sheet, trash, "Delete clip", disabled state.
- `frontend/src/modules/library/deleteClip.test.tsx` (new), `library.test.tsx`, `clipDetail.test.tsx` -- Vitest.
- `screenshots/5-5-delete-clip-keep-or-delete-analysis/` -- D12 evidence; `manual-checks.md` -- three D2 lines.

**Review:** 30 findings (0 high, 0 medium, 17 low, 13 false). Patched: 5 low entries (failure log line now carries `analysis=`; unused `deleted` removed from `useDeleteClip`; no not-found flash from a poll in flight after a delete, covering 2 findings; the D12 leftover recorded in `manual-checks.md`). Deferred: 1 low (pre-existing shared 409/422 descriptions). Rejected: the rest, each with its reason in the Review Triage Log.

**Follow-up review recommended:** false (only low entries were patched: 5 low, 0 medium, 0 high).

**Verification:** see the Verification result above. The D12 check ran after the review patches.

**Residual risks:**
- A delete that answers `409` or `404` because the page shows an old state keeps the sheet's failure line until the list refetches.
- Every trash button has the same accessible name, "Delete clip" (the approved copy).
- A client that disconnects after commit can lose the outcome log line. The thread still removes the files.
