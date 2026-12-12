---
title: 'Story 5.7: Delete my account and every file with it'
type: 'feature'
created: '2026-12-06'
status: 'done'
baseline_revision: '250a27b6391ec8f5fbf252d12a8d0213a02c9b05'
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

**Problem:** Most of account deletion already exists (Story 1.8 route + sheet, Story 3.2 `purge_user_files` + startup sweep, Story 3.3 discard on a 0-row terminal write), but three promises of Story 5.7 (epics.md lines 2843–2879) are not yet kept or proven: (1) the `/api/me` counts live in `swings/service.py` instead of the library slice the story names; (2) when the account is deleted while the worker runs an analysis, the worker's discard removes only `users/{u}/analyses/{a}/`, so the empty `users/{u}/analyses/` folder (and on Windows a clip folder the engine still held open during the purge) stays until the next start — the AC says `users/{user_id}/` must not exist once the worker has finished; (3) there is no `-m pg` test for that race, no test that `clips_count` ignores `clip_deleted` analyses, and no Vitest that "Delete account" stays enabled while an analysis is waiting/running.

**Approach:** Move the count into `swings/library/service.py` (`library_counts`), exposed by `swings/service.py` and used by `identity.service.me`. In the worker's discard path, remove the whole `users/{user_id}/` folder when the `users` row is gone (checked through `repo_system`), else only the analysis folder as now. Add the missing backend, pg and Vitest tests, and refetch `/api/me` when the delete sheet opens so its counts are current.

## Boundaries & Constraints

**Always:**
- `swings/library/service.py`: `async def library_counts(session, *, user_id) -> LibraryCounts` where `LibraryCounts` is a `NamedTuple(analyses: int, clips: int)` built from `repo.count_analyses` and `repo.count_clips` (the same `count_clips` the 50-clip upload check uses). `swings/service.py` re-exports it as the public `library_counts` (in `__all__`) and drops `count_clips`/`count_analyses` (identity is their only caller). `identity.service.me` calls `swings_service.library_counts(session, user.id…)`. `identity` never imports swings repo/models (import-linter already enforces).
- `repo_system.user_exists(session, user_id) -> bool` using the existing `_users` table reference (no identity import). Worker `_finish` when `matched` is false: if `user_exists` is false → `delete_tree(store.user_dir(user_id))`, else `delete_tree(store.analysis_dir(...))` as now; `OSError` stays a warning with the analysis ID only (`event=analysis_cleanup outcome=failed`), never a file name; `event=analysis_discarded` unchanged. No other worker behaviour changes.
- `DELETE /api/me`, `delete_account`, `purge_user_files`, the startup sweep and the sheet copy stay as they are (already match the AC); no migration; regenerate OpenAPI only if the contract changes (it should not).
- Frontend: opening the delete sheet calls `me.refetch()` (counts shown from `useMe` data, updating in place); "Delete account" is disabled only while signing out (as now), never because of analyses. Copy unchanged.

**Never:** no in-progress guard on account delete; no change to `docs/prd/`, the UX folder, `.env`, `EVAL_DATA_DIR` or `sprint-status.yaml`; no file names or emails in logs; no `repo_system` import from request code; no Docker volume/image deletion.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Counts | 3 uploads, one clip deleted with "keep analysis", one analysis deleted | `/api/me` `analyses_count`=2, `clips_count`=2 (`clip_deleted` analysis counts as analysis, not clip) | no cookie → 401 |
| Delete while running (pg + SQLite) | worker mid-run on the player's analysis, `DELETE /api/me` | 204 at once; after the worker finishes: no `users` row, no `users/{u}/`, no `tmp/{a}/`, no hook call, `analysis_discarded` logged | — |
| Discard, user still there | analysis row deleted mid-run, user kept | only `users/{u}/analyses/{a}/` removed; the player's clip folders stay | `OSError` → warning, sweep later |
| Purge fails | `delete_tree` raises on purge | 204, account gone, next `run_startup_sweep` removes `users/{u}/` (existing test) | log has user ID only |
| Sheet counts | `/api/me` changes between page load and opening the sheet | sheet shows the refetched counts | — |
| Analysis running | account list has a `queued`/`running` row | "Delete account" enabled; sheet opens and deletes | — |

</intent-contract>

## Code Map

- `backend/app/modules/swings/service.py:24-52` -- public `count_clips`/`count_analyses` to replace with `library_counts` re-export.
- `backend/app/modules/swings/library/service.py` -- currently clip media (Story 5.1); add `LibraryCounts` + `library_counts` (update module docstring).
- `backend/app/modules/swings/repo.py:16-23` -- `count_clips`, `count_analyses` (reuse).
- `backend/app/modules/identity/service.py:126-132` -- `me` uses the counts; `delete_account` at 143-156 (already commits then `purge_user_files` in a thread).
- `backend/app/modules/swings/repo_system.py:17-37` -- `_users` table reference; add `user_exists`.
- `backend/app/modules/swings/analysis/worker.py:333-362` -- `_finish` discard branch to extend; `_run` deletes `tmp/{a}` before `_finish` on both success and fail paths.
- `backend/app/modules/swings/startup.py:63` -- `sweep` removes `users/<name>` with no user row (fallback).
- `backend/tests/test_analysis_worker.py:399` -- `test_a_row_deleted_mid_run_leaves_no_files_and_calls_no_hook` (deletes the `users` row; tighten to assert `users/{u}/` is gone) plus helpers `make_worker`, `stub_flags`, `_queue`, `_wait_for`, `stub.slow_fault`; add a sibling that deletes only the analysis row and asserts the clip folder stays.
- `backend/tests/test_delete_account.py:184` -- `test_me_counts_come_from_the_swings_library` (extend or add the clip_deleted/analysis_deleted count test via the real delete endpoints).
- `backend/tests/test_swings_files.py:199-245` -- existing purge and failed-purge-then-sweep tests (keep; satisfy the purge AC).
- `backend/tests/test_pg.py:110` -- `test_delete_account_on_postgres`; add the running-analysis race test (worker on `db.get_sessionmaker()`, stub engine with flag files, `DELETE /api/me` via `pg_client`, take other queued rows out of the queue first as `_clip_with_analysis` does at ~300).
- `backend/tests/test_architecture.py` -- asserts who may import `repo_system` (worker is allowed).
- `frontend/src/modules/account/AccountPage.tsx` -- `openDelete` (add `void me.refetch()`); `DeleteAccountSheet.tsx`, `copy.ts` unchanged.
- `frontend/src/modules/account/DeleteAccount.test.tsx` -- fetch mock with `me`, `/api/analyses` reply; add tests.

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/swings/library/service.py` -- `LibraryCounts`, `library_counts`.
- `backend/app/modules/swings/service.py` -- re-export `library_counts`, drop the two count functions, docstring.
- `backend/app/modules/identity/service.py` -- `me` uses `library_counts`.
- `backend/app/modules/swings/repo_system.py` -- `user_exists`.
- `backend/app/modules/swings/analysis/worker.py` -- discard removes `users/{u}/` when the user is gone.
- `backend/tests/test_delete_account.py` -- counts after real clip-keep-analysis and analysis deletes (2/2), `identity` source never names swings `repo`/`models` (if not already covered by lint-imports, skip).
- `backend/tests/test_analysis_worker.py` -- tighten the user-deleted test (no `users/{u}/`, no `tmp/{a}`), call `DELETE /api/me` through the client instead of a raw delete where practical; add the analysis-row-only discard test (clip folder intact).
- `backend/tests/test_pg.py` -- `-m pg` race: running analysis + `DELETE /api/me` → 204 while the stub waits; after the worker returns `users/{u}/` and `tmp/{a}/` do not exist, row gone, no hook ran.
- `frontend/src/modules/account/AccountPage.tsx` -- refetch on open.
- `frontend/src/modules/account/DeleteAccount.test.tsx` -- (a) with a `queued`/`running` row in `/api/analyses`, "Delete account" has no `disabled`/`aria-disabled` and the sheet opens; (b) opening the sheet refetches `/api/me` and shows the new counts.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest -q`, `uv run lint-imports` and `uv run pytest -m pg -q` (TEST_DATABASE_URL set) run, then all pass, with no migration and `test_openapi_is_fresh` green.
- Given the frontend, when `npx tsc --noEmit` and `npm test` run, then they are clean.
- Given a signed-in player with clips in a browser, when they open "Delete account", then the sheet shows their real counts; when they confirm, they land on the landing page, `DATA_DIR/users/{user_id}/` is gone, the old cookie gets 401 and the old credentials fail with "That email and password don't match.".

## Spec Change Log

## Review Triage Log

### 2026-12-06 — Review pass
- verdicts: 18 findings — high 0, medium 0, low 14, false 4, maybe-false 0 (verification-gap layer: no gaps; intent-alignment audit was descriptive — the diff implements the gap-closing reading with the Slice line's structure and relies on existing tests for sign-out, credentials, sheet copy and the locked-purge sweep, no divergence filed)
- findings:
  - `[low]` `[reject]` (blind) A failed whole-folder delete in the worker logs `analysis_cleanup outcome=failed` without saying it was the user folder — the sweep removes it on the next start; changing the established log line touches existing assertions for a rare Windows-lock case.
  - `[low]` `[reject]` (blind) Worker and `purge_user_files` may `rmtree` the same tree concurrently — the purge runs at the request, the discard only after the engine finishes, so they rarely overlap; an `OSError` is caught and the startup sweep is the fallback.
  - `[false]` `[reject]` (blind) The new SQLite test depends on purge timing, not the worker branch — the key-frame import always runs after the purge (the stub waits before the import), so `users/{u}/` exists again before `_finish`; only the `user_dir` branch removes it (the verification-gap layer reached the same conclusion; the browser check also showed the purge failing on a Windows lock and the worker removing the folder).
  - `[false]` `[reject]` (blind) The pg test changes shared database state (queued → failed, no `error`) — the pg suite runs on a scratch database and the existing `_clip_with_analysis` helper does the same update.
  - `[low]` `[reject]` (blind) The sheet can be confirmed while the open-time refetch is in flight — the refetch takes a few ms on the same origin; blocking confirm adds a busy branch for a rare case.
  - `[low]` `[reject]` (blind) No tests for a failed refetch or confirm during a pending refetch — a failed refetch keeps the page-load counts (behaviour before this story); same reasoning as above.
  - `[low]` `[patch]` (blind) The queued/running Vitest checked the button before the row was on screen — now waits for "Analysing…" first.
  - `[low]` `[reject]` (blind) `library_counts` runs two queries, not one snapshot — same session and request; a mismatch needs an upload between two sub-ms queries and only changes a number in a confirmation sheet.
  - `[low]` `[reject]` (blind) Counts live in the clip-media module — the story's Slice line names `swings/library/service.py`; the docstring covers both.
  - `[low]` `[patch]` (blind) Two docstring lines ran to ~135–165 chars — rewrapped to ≤ 98, wording unchanged.
  - `[false]` `[reject]` (blind) Public API change without shim/test that sign-in counts still match — no other caller exists, and `test_me_counts_come_from_the_swings_library` asserts the sign-in counts.
  - `[low]` `[reject]` (edge) `user_exists` raising after the 0-row commit skips the cleanup — a database error right after a successful commit; `finish_job` itself could fail the same way; the sweep is the fallback.
  - `[low]` `[reject]` (edge) On the timeout path the Windows child may still hold the clip when the worker deletes the user folder — rare (timeout during an account delete); logged, swept on the next start.
  - `[low]` `[reject]` (edge) A failed user-folder delete leaves key frames until restart — same fallback as the AC's own locked-file criterion (sweep).
  - `[low]` `[reject]` (edge) Confirming during the open-time refetch could get a 401 on the GET and redirect to `/signin` — the GET is sent when the sheet opens, before the player can read and click; same reasoning as the blind finding.
  - `[low]` `[reject]` (edge) A failed open-time refetch quietly shows the older counts — same as the blind finding.
  - `[low]` `[reject]` (edge, claim) The sheet first shows cached counts — it updates in place within one round trip; the browser check showed the refetched 3/2 counts.
  - `[false]` `[reject]` (edge, claim) "users/{user_id}/ must not exist" is best effort — the AC's own fallback for a locked file is the startup sweep (AD-8, AR-15); the running-analysis case is proven by the pg, SQLite and browser checks.

## Design Notes

- **Why the worker removes the whole user folder:** after `purge_user_files` the worker's key-frame import can recreate `users/{u}/analyses/{a}/keyframes`, and on Windows the engine child may hold the original open so the purge fails. Checking the `users` row at discard time is race-free (a deleted user cannot upload), unlike pruning empty parent folders, which could race a concurrent upload's `mkdir`. The transcode hook never runs for a discarded job, so it needs no change; an account deleted during a later transcode leaves at most empty folders that the startup sweep removes (residual).
- **Refetch on open:** the AC says the sheet tells "exactly what will be removed"; the cached `/api/me` can be older than an upload made in another tab. Refetching on open is cheap and keeps the copy unchanged.

## Verification

**Commands:**
- `cd backend; uv run pytest -q --basetemp=D:/tmp-aicoach/pytest` -- all pass.
- `cd backend; uv run lint-imports` -- contracts kept.
- `docker compose up -d db`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q --basetemp=D:/tmp-aicoach/pytest-pg` -- pass.
- `cd frontend; npx tsc --noEmit; npm test` -- clean.
- Heavy jobs one at a time (16 GB RAM); scratch on D:.

**Browser check (D12, story key `5-7-delete-my-account-and-every-file`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, `DATA_DIR=D:/tmp-aicoach/data`; frontend `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=5-7` at 1344×900: sign up a fresh account; send two scratch copies of a tuning clip (read only from `EVAL_DATA_DIR`); on `/library` delete one clip with "Delete clip, keep analysis". `/account` → "Delete account" → sheet reads "This removes 2 analyses with their results and key frames, and 1 swing clip. …" (screenshot). Send one more clip and open the sheet while it analyses: "Delete account" enabled, counts 3/2. Confirm "Delete everything" → landing page (screenshot); `D:/tmp-aicoach/data/users/{user_id}/` gone once the worker finishes; `/account` → sign-in; old credentials → "That email and password don't match." (screenshot). Console: no app errors. `resize 390 844` sheet full width.
- Clean up: `playwright-cli -s=5-7 close`; stop uvicorn, `next dev`, orphaned python workers; `docker compose stop` (never `down -v`); reset dev clips the startup catch-up marked `failed` back to `pending`; delete `D:/tmp-aicoach`.

**Manual checks (D2):** delete account on a real phone (swipe/scrim, lands on landing); 200 % text on the sheet with counts.

**Verification result (2026-12-06):**
- `uv run pytest -q` (basetemp on D:): 1461 passed, 47 skipped. `uv run lint-imports`: 5 contracts kept. No migration; `test_openapi_is_fresh` green (the contract did not change).
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q`: 19 passed, including the new `test_delete_account_while_its_analysis_runs_leaves_no_files`.
- `npx tsc --noEmit`: clean. `npm test`: ESLint clean, 66 files / 1229 Vitest tests pass.
- Matrix audit: counts (`test_me_counts_a_clip_deleted_analysis_as_an_analysis_not_a_clip`, `test_me_without_a_cookie_is_401`); delete while running (`test_an_account_deleted_mid_run_leaves_no_user_folder_and_calls_no_hook`, pg race test); discard with the user kept (`test_an_analysis_deleted_mid_run_removes_only_its_folder`); purge fails (`test_a_failed_purge_still_deletes_the_account_and_the_next_start_sweeps_it`, existing); sheet counts and analysis running (`DeleteAccount.test.tsx`, two new tests). All ran and passed.
- Browser (D12, mock mode, scratch `DATA_DIR` on D:, `playwright-cli -s=5-7` at 1344×900): signed up `d12-5-7-…@example.com`, sent two scratch copies of `tuning/ren/IMG_3373.MOV`, and once both had a result deleted one clip with `keep_analysis=true`. `/account` → "Delete account" → "Delete your account? This removes 2 analyses with their results and key frames, and 1 swing clip. It cannot be undone, and you will not be able to sign in again." with "Delete everything" / "Keep my account". "Keep my account" closed it; a third clip was sent from outside the page and, while its analysis was `running`, "Delete account" was enabled (no `disabled`/`aria-disabled`), and reopening the sheet (no reload) showed the refetched "3 analyses … 2 swing clips". "Delete everything" during the run → landing page `/`, no `aicoach_session` cookie; the old cookie got `401 session_invalid`. The log showed `delete_account outcome=deleted`, then `purge_user_files outcome=failed … exc=PermissionError` (the engine child held the clip open: the Windows lock case), then `analysis_discarded`; afterwards `DATA_DIR/users/` was empty and `tmp/` held no analysis scratch, so the worker's new user-gone branch removed the folder. `/account` → `/signin?next=%2Faccount`; the old email/password → "That email and password don't match.". At 390×844 the page is 390 px wide (no horizontal scroll). Console: only the expected `401` resource lines.
- Screenshots: [sheet 2/1](screenshots/5-7-delete-my-account-and-every-file/sheet-counts-2-1.png), [sheet while analysing 3/2](screenshots/5-7-delete-my-account-and-every-file/sheet-while-analysing-3-2.png), [landing after delete](screenshots/5-7-delete-my-account-and-every-file/landing-after-delete.png), [old credentials refused](screenshots/5-7-delete-my-account-and-every-file/old-credentials-refused.png).
- Cleanup: browser closed; uvicorn and `next dev` stopped; `docker compose stop` (no `down -v`); the 28 older dev clips the startup catch-up marked `failed` were set back to `pending`; `D:/tmp-aicoach` deleted. The D12 account deleted itself, so it leaves nothing behind.

**Manual checks pending (D2), recorded in `manual-checks.md`:** delete account on a real phone (counts, swipe/scrim, landing); the sheet at 200 % text.

## Auto Run Result

Status: done

**Summary:** Story 5.7 closes the gaps left after Stories 1.8, 3.2 and 3.3. `GET /api/me` now takes its counts from `swings.library.service.library_counts` (exposed as `swings.service.library_counts`; the clip count is the same one the 50-clip upload limit uses, so a `clip_deleted` analysis counts as an analysis, not a clip). When the worker's terminal write matches no row and the player's `users` row is gone (`repo_system.user_exists`), it removes the whole `users/{user_id}/` folder instead of only the analysis folder, so an account deleted mid-analysis leaves no files once the worker finishes, even when the purge failed on a Windows file lock or the key-frame import recreated folders after it. `/account` refetches `/api/me` when the delete sheet opens, so the counts are current. Existing pieces (the `DELETE /api/me` route, cascade, `purge_user_files`, startup sweep, sheet copy with singulars, failure state) were already in place and are unchanged.

**Files changed:**
- `backend/app/modules/swings/library/service.py` -- `LibraryCounts`, `library_counts`.
- `backend/app/modules/swings/service.py` -- exposes `library_counts`; `count_clips`/`count_analyses` removed (no other caller).
- `backend/app/modules/identity/service.py` -- `me` uses `library_counts`.
- `backend/app/modules/swings/repo_system.py` -- `user_exists`.
- `backend/app/modules/swings/analysis/worker.py` -- discard removes `users/{u}/` when the user is gone.
- `backend/tests/test_analysis_worker.py`, `test_delete_account.py`, `test_pg.py` -- account delete mid-run (SQLite via `DELETE /api/me`, and `-m pg`), analysis-only discard, counts with clip-deleted/analysis-deleted rows, `/api/me` 401.
- `frontend/src/modules/account/AccountPage.tsx` (+ `DeleteAccount.test.tsx`) -- refetch on open; tests for enabled "Delete account" while queued/running and refetched counts.
- `screenshots/5-7-delete-my-account-and-every-file/` -- D12 evidence; `manual-checks.md` -- two D2 lines.

**Review:** 18 findings (0 high, 0 medium, 14 low, 4 false). Patched: 2 low (docstring lines rewrapped; the queued/running Vitest waits for the "Analysing…" row). Deferred: none. Rejected: 16, each with its reason in the Review Triage Log (log line detail and concurrent `rmtree` with the sweep as fallback, refetch-in-flight and refetch-failure handling, two-query counts, module placement per the Slice line, and four false claims).

**Follow-up review recommended:** false (patched: 2 low, 0 medium, 0 high).

**Verification:** see Verification result above — backend 1461 passed / 47 skipped, `lint-imports` kept, `-m pg` 19 passed, `tsc` clean, `npm test` 1229 passed, D12 browser check passed (4 screenshots). The review patches touched only a test and two docstrings and were made before the full runs.

**Residual risks:**
- An account deleted while the playback transcode (not the analysis) runs can leave empty `users/{u}/clips/` folders until the next startup sweep.
- A failed whole-folder delete in the worker (e.g. a lock that outlives the engine child) is logged as `analysis_cleanup outcome=failed` with the analysis ID only and swept on the next start.
- The delete sheet shows the cached counts for one round trip before the refetched ones; a failed refetch keeps the page-load counts.
