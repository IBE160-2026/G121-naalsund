---
title: 'Story 1.8: Delete my account'
type: 'feature'
created: '2026-12-02'
status: 'done'
baseline_revision: '50562a5c8f2293bc37b1e23420ca863dc1064c10'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/epics.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/spec-1-6-signed-in-app-shell-account-page-sign-out.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** A player cannot delete their account (FR-3). Epic 3's upload also needs the one per-user lock (`lock_user`) and a `delete_account` built as "commit, then post-commit steps" to hook file purging into.

**Approach:** Build Story 1.8 of `epics.md` (lines 793–837; every AC is binding, `[ASSUMPTION]` singular forms and copy accepted as written, D1). Backend: `DELETE /api/me`, `identity.service.delete_account` and `identity.service.lock_user`. Frontend: a secondary "Delete account" on `/account` that opens the Story 1.6 `Sheet` with the confirmation, then signs the player out to `/`.

## Boundaries & Constraints

**Always:**
- `DELETE /api/me` (operation_id `delete_me`, `status_code=204`, `response_class=Response`, `responses=error_responses(401, 403, 500)`) depends on `CurrentUser` and `get_session`, calls `service.delete_account(session, user.id)`, returns an empty 204 whose `Set-Cookie` expires `aicoach_session` via `security.clear_session_cookie` (pattern: `signout` route). CSRF via the existing middleware (403 `csrf_header_missing` before routing, nothing deleted). No session → 401 `not_authenticated`. No in-progress guard: deletion is always allowed (AD-8).
- `delete_account(session, user_id)`: `repo.delete_user` (`DELETE FROM users WHERE id = :user_id`), `await session.commit()`, then a clearly marked post-commit section with no steps yet (comment: Epic 3 adds `swings.service.purge_user_files(user_id)` here; child tables join via `ON DELETE CASCADE` in their own migrations). Logs `event=delete_account outcome=deleted user_id=…` — never the email, cookie or token.
- `lock_user(session, user_id)`: executes `SELECT users.id FROM users WHERE id = :user_id FOR UPDATE` (`with_for_update()`, a no-op on SQLite) inside the caller's transaction and returns whether the row exists (`bool`); does not commit. Exported from `identity/service.py` (module-level function, docstring says it is the only per-user lock, for Epic 3's upload). A `pytest -m pg` test: session A locks, session B's `lock_user` (in a task) is still pending after ~0.3 s, A commits, B completes.
- After deletion: the old cookie gets 401 `session_invalid` with a clearing cookie (existing `current_user`); sign-in with the old email/password gets 401 `invalid_credentials`; the same email signs up again (201, fresh `consent_accepted_at`). No schema change, so no Alembic revision. Regenerate `frontend/openapi.json` (`uv run python -m app.export_openapi`) and `schema.d.ts` (`npm run gen:api`).
- `/account` (loaded state): below "Sign out", a secondary `Button` "Delete account" with the meta line "Removes every analysis, result, key frame and swing clip." (`type-meta text-ink-2`, linked via `aria-describedby`), full width on the phone like "Sign out". No clay primary on the page.
- The sheet (shared `Sheet` from `@/shared/ui`): title "Delete your account?"; description "This removes {a} with their results and key frames, and {c}. It cannot be undone, and you will not be able to sign in again." with `{a}` = "1 analysis" / "n analyses" and `{c}` = "1 swing clip" / "n swing clips" from `useMe().data.analyses_count` / `clips_count`; actions in this DOM order: dark "Delete everything" (`variant="dark"`), secondary "Keep my account". Actions full width, ≥44px. On open, focus lands on the sheet title (programmatically focusable, `tabIndex={-1}`) — never on "Delete everything" — so Tab goes "Delete everything" → "Keep my account"; add an optional `initialFocus` pass-through prop to `Sheet` (Base UI `Dialog.Popup initialFocus`) if needed, default behaviour unchanged. "Keep my account", Esc, swipe and scrim close it and focus returns to "Delete account".
- "Delete everything": `apiSend("delete", "/api/me")` (default `authRedirect`, so a 401 runs the app's usual signed-out redirect). While pending: both actions `disabled`, `Sheet busy` (no dismiss). On 204: leave for `/` with `router.replace`, then clear the query cache on unmount (same order as `useSignOut`, so it never bounces to `/signin`). Any other failure (network, 5xx, other 4xx): sheet stays open, `InlineMessage` "Couldn't delete. Nothing was removed. Try again." inside the sheet under the actions, actions enabled again; the message clears on retry and when the sheet is closed and reopened.
- All copy in `src/modules/account/copy.ts`. Styling only with Story 1.3 tokens; any new arbitrary class pinned in `tailwind-compile.test.ts`. Slice rules: account imports only `@/shared/*`.

**Never:**
- No "Your analyses" list, analysis/clip delete, file purging, counts other than 0 from `/api/me` (Epic 3/5). No server-side session deny-list.
- No new runtime dependency, modals other than the `Sheet`, banners, spinners, red fills, raw hex, "Save"/"Saved", route handlers, server actions, `NEXT_PUBLIC_*`.
- Do not touch `docs/prd/`, the UX folder, `EVAL_DATA_DIR`, `.env` or `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Delete OK | signed in, `DELETE /api/me` + CSRF | 204, empty body, `Set-Cookie: aicoach_session=""; Max-Age=0; Path=/; HttpOnly; SameSite=lax`; row gone; log has user id only | — |
| No CSRF | signed in, no header | 403 `csrf_header_missing`; row and cookie kept, `/api/me` still 200 | — |
| Signed out | no cookie | 401 `not_authenticated` | — |
| Old cookie reused | token of a deleted user | `/api/me` 401 `session_invalid` + clearing cookie | — |
| Old credentials | sign-in after delete | 401 `invalid_credentials` | — |
| Re-signup | same email after delete | 201, new user id | — |
| Other player | two players, A deletes | B's `/api/me` still 200 | — |
| Lock (pg) | two sessions lock same user | second waits until first commits | — |
| Sheet copy | counts 0/0; 1/1; 2/3 | "0 analyses … 0 swing clips"; "1 analysis … 1 swing clip"; "2 analyses … 3 swing clips" | — |
| Frontend 204 | click "Delete everything" | busy while pending; then `router.replace("/")`, cache cleared on unmount | — |
| Frontend failure | network error / 500 | inline "Couldn't delete. Nothing was removed. Try again.", sheet open, actions enabled | — |

</intent-contract>

## Code Map

- `backend/app/modules/identity/routes.py` -- add `delete_me` next to `signout` (same 204 + `security.clear_session_cookie(response, request)` pattern; inject `session: Annotated[AsyncSession, Depends(get_session)]`).
- `backend/app/modules/identity/service.py` -- add `delete_account`, `lock_user` (log pattern `log.info("event=… outcome=… user_id=%s")`). Docstring says other slices use only this module.
- `backend/app/modules/identity/repo.py` -- add `delete_user(session, *, user_id)` and `lock_user_row(session, *, user_id) -> bool` (`select(User.id).where(User.id == user_id).with_for_update()`).
- `backend/app/core/auth.py:75` -- `current_user` already answers `session_invalid` + clearing cookie for a missing row (reuse, no change).
- `backend/tests/test_signout.py` -- patterns to copy (`_cookie_attrs`, `_user_id`, `player_client`, `caplog`). New `tests/test_delete_account.py`. `tests/test_access.py` walks routes (new route must be protected, the walk sends CSRF). `tests/test_openapi.py` -- add `test_delete_me_is_in_the_contract` like the signout one. `tests/test_pg.py` -- add the lock test (two `db.get_sessionmaker()()` sessions on `pg_client`'s app; create the user via signup).
- `frontend/src/modules/account/{AccountPage.tsx,copy.ts,useSignOut.ts,AccountPage.test.tsx}` -- extend the page; new `DeleteAccountSheet.tsx` (or inside page) + `useDeleteAccount.ts` mirroring `useSignOut` (leave-then-clear); tests in `AccountPage.test.tsx` or a new `DeleteAccount.test.tsx`.
- `frontend/src/shared/ui/sheet.tsx` -- `Sheet` props `open/onOpenChange/title/description/actions/busy`; Base UI dialog returns focus to the opener. Possibly add `initialFocus` pass-through (+ a test in `sheet.test.tsx`). `button.tsx` variants `dark` (h-11) and `secondary`. `inline-message.tsx`.
- `frontend/src/shared/api/{client,index}.ts` -- `apiSend`, `ApiError`, `useMe`, `queryKeys`; `SuccessBody` maps 204 → `undefined`.
- Mockup: `docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/mockups/05-other-pages.svg` (phone account: "Sign out" then "Delete account"; sheet "Delete your account?", dark "Delete everything", "Keep my account").
- Guards to keep green: `src/style-rules.test.ts`, `design-tokens.test.ts`, `tailwind-compile.test.ts`, `eslint-boundaries.test.ts`, `schema-fresh.test.ts`; backend `test_openapi_is_fresh`, `lint-imports`.

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/identity/{repo,service,routes}.py` -- `delete_user`, `lock_user_row`, `delete_account`, `lock_user`, `DELETE /api/me` -- FR-3, AD-2, AD-8.
- `backend/tests/test_delete_account.py` -- every backend matrix row except the lock; `tests/test_openapi.py` contract test; `tests/test_pg.py` lock wait test and a pg delete smoke test -- AR-32.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate.
- `frontend/src/shared/ui/sheet.tsx` (+ test) -- optional `initialFocus` pass-through if needed.
- `frontend/src/modules/account/*` -- button + meta line, sheet, delete hook, copy with plural helper; Vitest for copy with counts 0, 1 (and 2/3), busy state (both disabled, Esc does not close), failure message + retry, success → `router.replace("/")` + cache cleared, "Keep my account" closes, focus starts on the title and Tab order.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest -q`, `uv run lint-imports` and (with `TEST_DATABASE_URL`) `uv run pytest -m pg -q` run, then all pass, including `test_openapi_is_fresh`, the deny-by-default walk and the lock test.
- Given the frontend, when `npm test`, `npx tsc --noEmit` and `npm run build` run, then all are clean.
- Given the running stack with `LLM_MODE=mock`, when the D12 browser check below runs, then every step shows what it names and the console has no app errors.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 28 findings — high 0, medium 0, low 17, false 11, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) `delete_account` logs `outcome=deleted` and answers 204 when a concurrent second delete removes 0 rows — needs two simultaneous deletes both passing `current_user`; the outcome for the player is the same (account gone); a rowcount branch adds code for a misleading log line only.
  - `[false]` `[reject]` (blind) no failure policy for post-commit steps — there are no post-commit steps in this diff; Epic 3 adds `purge_user_files` and owns its failure handling.
  - `[low]` `[reject]` (blind) no metadata test that future FKs to `users.id` cascade — no FK exists yet; the hand-off is recorded (AR-14), and the child-table stories add their own cascade tests.
  - `[false]` `[reject]` (blind) no re-authentication before delete — the AC defines the request: session + CSRF header (FR-3, AD-8); a password step would contradict "always allowed" with the given flow.
  - `[low]` `[reject]` (blind) shared 401 description lists `invalid_credentials` for `DELETE /api/me` — cosmetic contract text from the shared `error_responses`, same decision as 1.5/1.6.
  - `[low]` `[reject]` (blind) `useRedirectIfSignedIn` relies on `staleTime` 0 — that is the app default (`providers.tsx`), and the sign-in/sign-up/landing redirect tests would fail if it changed for `/api/me`.
  - `[low]` `[patch]` (blind) re-signup consent test used `>=` — now strictly `>` (bcrypt runs between the two sign-ups).
  - `[low]` `[patch]` (blind) pg lock test leaks the task/session on an assertion failure — wrapped in try/finally that cancels and awaits the task; extra lock cases rejected (Epic 3 tests the upload race).
  - `[false]` `[reject]` (blind) failure line might sit beside the buttons at desktop width — `sheet-actions` is `flex flex-col` at every width, so it is always under them.
  - `[low]` `[patch]` (blind) "Delete account" disabled during sign-out is untested — test added (signout reply held pending → disabled, no dialog).
  - `[false]` `[reject]` (blind) "Sign out" is not disabled during a delete — the delete sheet is modal while busy (scrim + focus trap), so "Sign out" cannot be reached.
  - `[low]` `[reject]` (blind) no test for a commit that raises — the transaction is not committed, so the row stays by construction; a fault-injection test adds harness code for a framework guarantee.
  - `[false]` `[reject]` (blind) browser check at 1344 instead of 1440 — D12 names 1344 × 900 as the desktop width.
  - `[low]` `[reject]` (edge) concurrent double delete logs `deleted` — same as the first blind row.
  - `[low]` `[reject]` (edge) `delete_user` ignores rowcount, post-commit steps would run for nothing — no post-commit steps exist; Epic 3 can return the rowcount when it adds one.
  - `[low]` `[reject]` (edge) browser back while the delete is in flight leaves the cache uncleared — the sheet is modal while busy; the landing now ignores stale `/api/me` data (`isFetchedAfterMount`), so the visitor stays signed out on `/`; the fix adds a mounted-ref branch for a rare path.
  - `[false]` `[reject]` (edge) network error after a committed delete says "Nothing was removed" — the copy is the AC's (UX-DR41, D1.7); a lost response after commit is not distinguishable on the client.
  - `[low]` `[patch]` (edge) signed-out 401 leaves the sheet actions enabled during the sign-in redirect — `busy` now includes the signed-out error; the 401 test asserts both actions disabled.
  - `[low]` `[patch]` (edge) pg lock test task never cancelled on failure — same fix as the blind row.
  - `[false]` `[reject]` (intent) landing on `/` is only proven per half in Vitest — the D12 browser check ran the full sequence (delete → `/`, cookie gone, `/account` → sign-in), as the spec requires.
  - `[low]` `[reject]` (intent) Shift+Tab from "Delete everything" does not return to the title — the title is a programmatic focus target only (`tabIndex=-1`), the standard dialog pattern; Tab order of the interactive items matches the AC.
  - `[false]` `[reject]` (intent) phone widths/focus ring rest on the browser check and manual checks — measured in D12 (342 px wide, 44/52 px high); focus ring, 200 % text and real phone are D2 manual checks.
  - `[false]` `[reject]` (intent) swipe/scrim not tested inside the delete sheet — they are `Sheet` behaviour, covered by `sheet.test.tsx`; the delete sheet passes `busy`, tested with Esc.
  - `[false]` `[reject]` (intent) a 5xx after a future post-commit step would contradict "Nothing was removed" — no such step exists; Epic 3's concern.
  - `[low]` `[patch]` (intent) fresh-consent test `>=` — same fix as the blind row.
  - `[false]` `[reject]` (intent) "1 analysis with their results" — copy and `[ASSUMPTION]` singulars accepted as written (D1.7).
  - `[low]` `[reject]` (intent) no test for "no in-progress guard" — there is nothing to guard yet (no analyses exist); Epic 3 adds analyses and the test that delete still works while one runs.
  - `[low]` `[patch]` (verification-gap) "Delete account" disabled during sign-out untested — same test as the blind row.

## Design Notes

- **401 on delete** uses the app's standard signed-out redirect (`/signin?next=/account`) rather than landing on `/`: a 401 does not prove the account is gone, so sending the player to sign in (where they can retry) is the honest reading. Not given by the AC; conservative.
- **Initial focus on the title**, not the first action: the AC's tab order starts at the title and consequences, and focusing a destructive button on open invites an accidental Enter.
- **No migration:** the story adds no column or table; "one Alembic revision per story" applies to stories that change the schema.
- **Lock return value:** `lock_user` returns `False` when the row is gone so Epic 3's upload can refuse cleanly instead of inserting for a deleted user.
- **`initialFocus="title"` on `Sheet`:** the pass-through prop accepts Base UI's `initialFocus` values plus `"title"`, which focuses the sheet's own title (given `tabIndex={-1}` only then). Default behaviour (first focusable) is unchanged.
- **Failure line placement:** the `InlineMessage` is rendered inside the `actions` slot after the two buttons, so it sits under the actions in the sheet without a new `Sheet` prop.
- **Fix outside the code map: `useRedirectIfSignedIn` (identity slice).** The browser check found that after a 204 the player bounced to `/signin?next=%2Fswing%2Fnew` instead of `/`. Cause (from Story 1.7, also hit sign-out): the landing's `RedirectIfSignedIn` renders before the account page unmounts and clears the cache, sees the stale signed-in `/api/me` copy and sends the visitor to `/swing/new`, whose guard then answers 401. The hook now acts only on a successful answer fetched after the page mounted (`isSuccess && isFetchedAfterMount`). This keeps the spec's leave-then-clear order and fixes sign-out too; two tests added in `src/app/page.test.tsx`.
- **Loading placeholders:** `/account` gains a third dashed placeholder for the "Delete account" button (final layout while `/api/me` loads).

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval skipped).
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `docker compose up -d db`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q` -- expected: pass (create the scratch database if missing, as in 1.6).
- `cd frontend; npm test; npx tsc --noEmit; npm run build` -- expected: clean.

**Browser check (D12, story key `1-8-delete-my-account`):**
- Start as in Story 1.6: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000` and `FRONTEND_UPSTREAM=host.docker.internal:3000`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=1-8`, 1344×900: sign up a fresh account → `/account`: "Sign out", then secondary "Delete account" with "Removes every analysis, result, key frame and swing clip.". Click it → dialog "Delete your account?" with "This removes 0 analyses with their results and key frames, and 0 swing clips. It cannot be undone, and you will not be able to sign in again.", dark "Delete everything", secondary "Keep my account". Press Tab: focus on "Delete everything", Tab again on "Keep my account". Esc → closed, focus on "Delete account". Reopen, click "Keep my account" → closed, still on `/account`. Resize 390×844, reopen: actions full width, each ≥44px high, `scrollWidth` = `clientWidth`; screenshot. Click "Delete everything" → lands on `/` (landing page), `aicoach_session` cookie gone; open `/account` → `/signin?next=%2Faccount`; sign in with the old email/password → "invalid credentials" message; sign up again with the same email → succeeds. Console: no app errors (browser lines for expected 401s allowed).
- Screenshots (1–3) to `docs/_bmad-output/implementation-artifacts/screenshots/1-8-delete-my-account/`: sheet at 1344, sheet at 390, landing after deletion.
- Clean up: `playwright-cli -s=1-8 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).

**Manual checks (D2):**
- On a real phone over the laptop's Wi-Fi: open the delete sheet, swipe down closes it, delete works and lands on the landing page.
- Sheet at 200 % browser text: no lost content; focus ring visible on title target, both actions.

## Verification Result

- `cd backend; uv run pytest -q` -- 855 passed, 28 skipped (pg/models/eval need env).
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q` -- 6 passed (incl. the `lock_user` wait test and the pg delete smoke test).
- `uv run lint-imports` -- 4 kept, 0 broken.
- `cd frontend; npm test` -- ESLint clean, Vitest 494 passed (25 files); `npx tsc --noEmit` clean; `npm run build` clean.
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams, uvicorn with `LLM_MODE=mock`, `npm run dev`), `playwright-cli -s=1-8`:
  - 1344×900 after sign-up, `/account`: "Sign out", then secondary "Delete account" `aria-describedby` → "Removes every analysis, result, key frame and swing clip.".
  - "Delete account" → dialog "Delete your account?" with "This removes 0 analyses with their results and key frames, and 0 swing clips. It cannot be undone, and you will not be able to sign in again.", dark "Delete everything", secondary "Keep my account"; focus on the title (`h2 tabindex=-1`). Tab → "Delete everything" (dark), Tab → "Keep my account". Esc → closed, focus on "Delete account". "Keep my account" → closed, still on `/account`, focus on "Delete account".
  - 390×844: sheet 390 wide, actions 342 px wide (full width inside the 24px padding), 44 px and 52 px high; `scrollWidth` = `clientWidth` = 390.
  - "Delete everything" → first run bounced to `/signin` (see Design Notes: stale cache on the landing, also hit sign-out); after the `useRedirectIfSignedIn` fix: sign-out lands on `/`, and delete lands on `/` (landing hero), no `aicoach_session` cookie; `/account` → `/signin?next=%2Faccount`; sign-in with the old email/password → "That email and password don't match." (`invalid_credentials`); sign-up again with the same email → `/swing/new`.
  - Backend log: `event=delete_account outcome=deleted user_id=…`, no email anywhere in the log.
  - Console: only the browser's own lines for the expected `/api/me` 401s.
  - Screenshots: [sheet 1344](screenshots/1-8-delete-my-account/01-sheet-1344.png), [sheet 390](screenshots/1-8-delete-my-account/02-sheet-390.png), [landing after deletion](screenshots/1-8-delete-my-account/03-landing-after-delete.png).
  - Cleaned up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop` (no `down -v`).

**Manual checks pending (D2):** phone over Wi-Fi (swipe, delete → landing), 200 % text and focus rings on the sheet, visual sign-off against `mockups/05-other-pages.svg`; recorded in `manual-checks.md`.
- After the review patches (2026-12-04): `uv run pytest -q` 855 passed, 28 skipped; `pytest -m pg` 6 passed; `lint-imports` 4 kept; `npm test` ESLint clean, Vitest 495 passed; `tsc` and `npm run build` clean. The patches (busy on a signed-out 401, tests) do not change the browser-checked paths, so the browser check was not rerun.

## Auto Run Result

Status: done

**Summary:** A player can delete their account. Backend: `DELETE /api/me` (auth + CSRF) calls `identity.service.delete_account`, which deletes the `users` row, commits, then has a marked empty post-commit section for Epic 3's `purge_user_files`; it answers 204 and expires `aicoach_session`, logging only the user id. `identity.service.lock_user` takes `SELECT … FOR UPDATE` on the user row (returns whether it exists) for Epic 3's upload; a pg test shows the second caller waits. Frontend: `/account` gets a secondary "Delete account" with its meta line; it opens the shared `Sheet` ("Delete your account?", counts from `/api/me` with singular forms, dark "Delete everything", secondary "Keep my account", focus on the title first). While in flight the sheet is busy; on 204 the player leaves for `/` and the cache is cleared; on failure the sheet shows "Couldn't delete. Nothing was removed. Try again.". `Sheet` gained an optional `initialFocus`. `useRedirectIfSignedIn` now acts only on an `/api/me` answer fetched after mount, which fixes a bounce to `/signin` after sign-out (from 1.7) and after delete.

**Files changed:**
- `backend/app/modules/identity/{repo,service,routes}.py` — delete, lock, route.
- `backend/tests/test_delete_account.py` (new), `tests/test_openapi.py`, `tests/test_pg.py` — API, contract, lock-wait and pg delete tests.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` — regenerated.
- `frontend/src/shared/ui/sheet.tsx` (+ test) — optional `initialFocus` (`"title"`).
- `frontend/src/modules/account/{AccountPage.tsx,copy.ts,DeleteAccountSheet.tsx,useDeleteAccount.ts}` + `AccountPage.test.tsx`, `DeleteAccount.test.tsx` — button, sheet, hook, copy, tests.
- `frontend/src/modules/identity/useRedirectIfSignedIn.ts`, `frontend/src/app/page.test.tsx` — stale-cache redirect fix + tests.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`, `screenshots/1-8-delete-my-account/*.png` — manual checks and evidence.

**Review findings:** 28 (high 0, medium 0, low 17, false 11). Patched (all low): sheet busy on a signed-out 401; test that "Delete account" is disabled during sign-out; strict fresh-consent assertion; try/finally cleanup in the pg lock test. Deferred: none. Rejected: every `false` row and the low rows in the Review Triage Log with their reasons (concurrent double-delete log line, future post-commit/cascade concerns owned by Epic 3, shared 401 description text, `staleTime` reliance, Shift+Tab to the title, back-navigation during an in-flight delete, no-guard test with nothing to guard).

**Follow-up review recommendation:** `false` — patched entries at entry verdict: high 0, medium 0, low 4 (grouped).

**Browser check (D12):** passed at 1344×900 and 390×844 (see Verification Result); screenshots in `screenshots/1-8-delete-my-account/`.

**Manual checks pending (D2):**
- Delete account on a real phone over plain HTTP (swipe down closes the sheet; delete lands on `/`).
- 200 % text and focus rings on the delete sheet at 1344 and 390.
- Visual sign-off of "Delete account" and the sheet against `mockups/05-other-pages.svg`.

**Residual risks:**
- A copied session cookie is invalid after delete (row gone), but a network loss after the commit shows "Nothing was removed" (AC copy).
- `useRedirectIfSignedIn` now waits for one `/api/me` round trip before redirecting a signed-in visitor from `/`, `/signin`, `/signup`.
- Test accounts `d12-18…@example.com` left in the dev database (listed in `manual-checks.md`).
- The CLAUDE.md `sesjonslogg` session log was not written in this unattended run.
