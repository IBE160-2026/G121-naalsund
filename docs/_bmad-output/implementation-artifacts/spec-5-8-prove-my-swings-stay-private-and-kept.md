---
title: 'Story 5.8: Prove my swings stay private and are kept until I delete them'
type: 'chore'
created: '2026-12-06'
status: 'done'
baseline_revision: '9b0fe38a51d64b1d60b7fd6a9acf07f4ac69507c'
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

**Problem:** Stories 5.1–5.7 each test their own endpoints, but nothing proves the epic's privacy promise as a whole (epics.md lines 2881–2916): no single suite has player A hit every ID-taking `/api/clips` and `/api/analyses` route with player B's IDs of every row kind, derived from the route table so a new route can't skip it; no test follows one clip through upload → stub-engine run → sign-out → sign-in → playback → delete; and no repo-hygiene check guards that clips and `.env` never land in git.

**Approach:** Add three test files under `backend/tests/` — an isolation suite, a retention suite and a repo-hygiene check — reusing the existing fixtures (`player_client`, `clip_files`, stub engines, `AnalysisWorker.run_once`, the `_add`/`_files` row helpers). Production code changes only if a test exposes a real gap in an Epic 5 endpoint.

## Boundaries & Constraints

**Always:**
- Isolation suite (`tests/test_isolation.py`): B owns four row kinds — clip+`result` analysis, clip+`rejection` analysis, `clip_deleted` analysis (`clip_id` NULL), clip whose analysis was deleted (no analysis) — each with real files (clip folder: `original.mp4`, `playback.mp4`, `thumb.jpg`, `playback_state=ready`; analysis folder `keyframes/top.jpg`). A owns the same set. Cases: every clip route × each of B's clip IDs, every analysis route × each of B's analysis IDs, `DELETE /api/clips/{id}` with `keep_analysis=true` and `false`, key frame with event `top`. Every call → `404`, body exactly `{"error": {"code": "not_found", ...}}`, no B ID in the body, no `Content-Range`. Afterwards B's rows (snapshot of every column) and B's file tree (relative path → bytes) are unchanged, and B's `GET /api/clips`/`/api/analyses` are unchanged.
- The case list is a mapping keyed by `(method, path)`; a test walks the real app's routes (reuse `tests.test_access._api_routes` / `all_api_routes`) and fails if any route whose path starts with `/api/clips` or `/api/analyses` and contains `{` is missing from the mapping (and if the mapping names a route that no longer exists).
- Every case returns `401 not_authenticated` with no cookie (using B's real IDs).
- A's `GET /api/clips`, `GET /api/analyses`, `GET /api/me` contain none of B's ID strings, and their counts equal A's own (`count`, `analyses_count`, `clips_count`).
- Retention suite (`tests/test_retention.py`): a player signs up (consent via `signup_body`), uploads `clip_files["mp4_4s"]` twice; a worker with `stub.fault` runs once, then one with `stub.rejection` (lifespan-registered playback hook stays active — do not clear `_after_terminal_hooks`); sign out, sign in with the same credentials; `GET /api/clips` lists both (`result`, `rejection`); `GET /api/clips/{id}/video` → 200 full and `Range: bytes=0-99` → 206 for both. Then, parametrised `keep_analysis=true|false`, delete one clip → 204 and `DATA_DIR/users/{u}/clips/{clip}/` does not exist; the other clip's folder still exists.
- Consent: sign-up without `consent: true` (missing / false) and with an outdated `consent_version` → refused (422), no `users` row for that email, and `DATA_DIR/users/` has no entries (absent or empty).
- Repo hygiene (`tests/test_repo_hygiene.py`), skipped if `git` is not on PATH or the repo root is not a work tree: `git ls-files` filtered case-insensitively on `.mp4`/`.mov` lists only paths under `samples/`; `git check-ignore -q` exits 0 for `data/users/x/clips/y/original.mp4` and `.env`; under `app_env`, `get_settings().DATA_DIR` resolves outside the repository root and under pytest's temp base.
- Tests make clips only with the `ffmpeg testsrc` fixture (`clip_files`), never `samples/` or `EVAL_DATA_DIR`; tests skip cleanly without ffmpeg (fixture already does).

**Never:** no change to existing tests' assertions; no migration; no OpenAPI change unless a production fix needs one; no new production code unless a test exposes a gap (record any such fix in Design Notes); no `.env` read/print; no writes into the working tree from tests.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Cross-player ID | A calls any ID route with a B ID (any row kind) | 404 `not_found`, no data, B unchanged | — |
| No session | any ID route, B's ID, no cookie | 401 `not_authenticated` | — |
| New ID route | route under `/api/clips|analyses` with `{` not in mapping | coverage test fails naming it | — |
| Retention | result + rejection uploads, sign out/in | both listed, videos 200/206 | — |
| Delete clip | keep true / false | clip folder gone, other clip intact | — |
| Bad consent | consent missing/false, old version | 422, no row, nothing under `users/` | — |
| Hygiene | repo | only `samples/` clips tracked; data path + `.env` ignored; test DATA_DIR outside repo | git missing → skip |

</intent-contract>

## Code Map

- `backend/tests/test_access.py:38-75` -- `_api_routes`, `all_api_routes`, `protected_routes` (route-table walk to reuse); `test_every_protected_route_is_401_without_a_cookie` already covers 401 with dummy IDs.
- `backend/tests/conftest.py` -- `player_client`, `client`, `api_app`, `app_env`, `signup_body`/`MISSING`, `CSRF`, `clip_files` (session-scoped ffmpeg testsrc clips).
- `backend/tests/test_library_list.py:31-90` -- `_user_id`, `_fault`, `_rejection`, `_add(user_id, status=None|..., clip=False, result=...)`, `_list`.
- `backend/tests/test_delete_clip.py:41-73` -- `_files(user_id, clip_id, analysis_id)` makes clip + key-frame files; `_rows`.
- `backend/tests/test_playback.py:77-112` -- `make_worker` fixture pattern (keeps the lifespan's playback hook when `_after_terminal_hooks` is not cleared — note its autouse `clean_registrations` clears it; the retention test must not), `_upload`; `run_once()` returns after the hook ran.
- `backend/tests/swings_stub_engine.py` -- `fault`, `rejection` stub engines.
- `backend/app/modules/swings/library/routes.py` -- `/api/clips`, `/api/clips/{clip_id}` GET/DELETE (`keep_analysis`), `/api/analyses`, `/api/analyses/{analysis_id}` DELETE, `/api/clips/{clip_id}/video`, `/thumb`.
- `backend/app/modules/swings/analysis/routes.py` -- `/api/analyses/{analysis_id}` GET, `/keyframes/{event}` GET, `/retry` POST.
- `backend/app/modules/identity/routes.py` -- `/api/auth/signup|signin|signout`, `/api/me`.
- `backend/tests/test_signup.py:95-137` -- `_assert_refused` (row count 0) — the new consent test adds the email + `users/` folder checks.
- `.gitignore:59-80` -- `*.mp4/*.mov` ignored except `samples/`; `/data/`; `.env`.

## Tasks & Acceptance

**Execution:**
- `backend/tests/test_isolation.py` -- two-player fixture (A and B, four row kinds each, files), the `(method, path)` → case mapping, coverage test against the route table, parametrised 404 test with row/file/list snapshots of B before and after, parametrised 401 test, A's lists/`/api/me` contain no B data.
- `backend/tests/test_retention.py` -- upload + stub-run result and rejection, sign out/in, list + video 200/206; parametrised delete-one-clip disk check; consent refusal test (no row for the email, nothing under `DATA_DIR/users/`).
- `backend/tests/test_repo_hygiene.py` -- tracked clips only under `samples/`, `check-ignore` for the data path and `.env`, test `DATA_DIR` outside the repo.
- Production code -- only if a test above fails because an endpoint leaks or misbehaves; fix in the owning slice and note it in Design Notes.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest tests/test_isolation.py tests/test_retention.py tests/test_repo_hygiene.py -q` runs, then all pass (none skipped on this machine, which has git and ffmpeg).
- Given a route under `/api/clips` or `/api/analyses` with an `{id}` that is not in the isolation mapping, when the suite runs, then the coverage test fails naming it (demonstrated by a test on a throwaway app or a check on the walk helper).
- Given the whole backend, when `uv run pytest -q`, `uv run lint-imports` and `uv run ruff check` run, then all pass.

## Spec Change Log

## Review Triage Log

### 2026-12-07 — Review pass
- verdicts: 34 findings — high 0, medium 0, low 29, false 5, maybe-false 0 (verification-gap layer: no gaps)
- findings:
  - `[low]` `[patch]` (blind) The `data/` probe is an `.mp4`, already ignored by `*.mp4`, so dropping `/data/` would not fail — added `data/users/x/analyses/y/keyframes/top.jpg` to the ignore probes.
  - `[low]` `[patch]` (blind) Nothing checks `.env.example` stays tracked; `.env` variants unchecked — added `.env.example` to the not-ignored (`--no-index`) control; sub-folder `.env` variants rejected (the AC names `.env`, and `.env.*` is one rule).
  - `[low]` `[reject]` (blind) Hygiene looks only at `.mp4`/`.mov`, duplicating the accepted extensions — the AC names exactly these two; upload accepts only mp4/mov today.
  - `[low]` `[patch]` (blind) B has no `failed` or in-progress row, so retry-on-failed, 409-while-analysing and pending-playback branches never meet B's IDs — added `failed` and `analysing` (queued, playback pending) kinds; counts updated (5 clips, 5 analyses, 20 files).
  - `[low]` `[patch]` (blind) The 404 for B's ID is never compared with the 404 for an unknown ID — each case now also calls a random `uuid4()` and asserts identical status and JSON.
  - `[low]` `[patch]` (blind) The leak check looks only for UUIDs — B's email and the stored filename stem `Private Name` are now forbidden in 404 and 401 bodies.
  - `[low]` `[patch]` (blind) "Own IDs work" covered few routes, so a 404 could come from a malformed URL — now covers all of A's rows plus A's own `/video` and `/keyframes/top` (200 with bytes).
  - `[low]` `[reject]` (blind) Coverage only sees path parameters under two prefixes; HEAD excluded — the AC defines the guard as routes under `/api/clips`/`/api/analyses` with an `{id}`; HEAD mirrors GET on the same handler.
  - `[low]` `[reject]` (blind) The 401 test only omits the cookie — the AC says "without a session cookie"; malformed, foreign-secret, expired and deleted-user tokens are covered by `tests/test_auth.py:71-102` on the same `current_user` dependency.
  - `[low]` `[patch]` (blind) `keep_analysis=true|false` got identical assertions — the test now checks `GET /api/analyses`: kept (with `clip_id` null) for true, gone for false, the other clip's analysis listed in both.
  - `[low]` `[reject]` (blind) The refused sign-up test covers only consent — the AC is about consent; other refusals are in `test_signup.py` with a zero row count, and sign-up never writes files.
  - `[low]` `[reject]` (blind) Retention is checked on the same client object, not a fresh client or restarted app; only `.mp4` — the cookie is cleared and sign-in issues a new session, which is what a new device gets; rows and files live in the database and `DATA_DIR`, not in the process.
  - `[low]` `[patch]` (blind) `PASSWORD` duplicated the conftest default — now `signup_body()["password"]`.
  - `[low]` `[reject]` (blind) The file count in the snapshot is hard-coded — a deliberate guard that the fixture made the files the before/after comparison relies on; updated to 5×3+5.
  - `[low]` `[patch]` (edge) No queued/running/failed rows for B — same fix as the blind row (two new kinds).
  - `[low]` `[patch]` (edge) No pending playback state seeded — the new `analysing` kind has `playback_state="pending"`.
  - `[low]` `[reject]` (edge) Key frames only called with `top` — ownership is checked on the analysis (lookup by `user_id`) before the event matters; other events change no ownership path.
  - `[low]` `[reject]` (edge) Query/body IDs escape the coverage test — no such route exists; the AC scopes the guard to `{id}` path routes.
  - `[low]` `[patch]` (edge) The leak check ignores B's email — same fix as the blind row.
  - `[low]` `[patch]` (edge) The 401 test checked only the code — now asserts the `{"error": {"code", "message"}}` envelope.
  - `[low]` `[patch]` (edge) `keep_analysis` variants identical — same fix as the blind row.
  - `[false]` `[reject]` (edge) A refused sign-up could leave storage outside `users/` — sign-up writes no files at all (identity never touches the file store).
  - `[low]` `[patch]` (edge) The data-path probe is an `.mp4` — same fix as the blind row.
  - `[low]` `[patch]` (edge) `check-ignore` without `--no-index` returns 1 for any tracked path, so the control was vacuous for `backend/app/main.py` — the control now uses `--no-index`.
  - `[false]` `[reject]` (edge) An already-committed `.env` would not fail — `check-ignore -q .env` (without `--no-index`) exits 1 for a tracked `.env`, so `test_player_data_and_env_are_ignored` fails.
  - `[low]` `[reject]` (edge) Other video suffixes unchecked — same as the blind row.
  - `[low]` `[patch]` (edge, claim) "every row kind" was not all row states — fixed by the two new kinds.
  - `[false]` `[reject]` (intent) Reading R3 (proof in the UI) not implemented — the Slice line puts the story in `backend/tests/` with no UI; FR-18's library line on the result screen belongs to Epic 4.
  - `[false]` `[reject]` (intent) Reading R4 (account delete, restart) not covered — FR-3 is proven by `test_delete_account.py` and the 5.7 pg race test; retention is database/file state, not process state.
  - `[low]` `[reject]` (intent) Isolation fixtures are inserted rows, not made through upload/worker/deletes — the kinds are exact database states (clip_deleted = NULL `clip_id`); the retention suite covers the real path end to end.
  - `[low]` `[reject]` (intent) Key frames only with `top` — same as the edge row.
  - `[low]` `[reject]` (intent) The deleted clip's outcome type is not chosen deliberately — "either choice" in the AC refers to keep/delete analysis, which is parametrised.
  - `[false]` `[reject]` (intent) The consent test pins 422 where the AC says "refused" — 422 `consent_required`/`consent_outdated` is the documented refusal contract (Story 1.4).
  - `[low]` `[reject]` (intent) Hygiene also skips when the repo root is not the work-tree top — guards a nested or vendored copy where the git paths would be wrong; here it runs (no skips).

## Design Notes

- **No browser check (D12):** the story adds backend tests only and changes nothing a user sees; D12 applies to user-facing stories. If a production fix becomes necessary, it is an API-level fix proven by these pytest suites.
- **Rows by helper, files by hand in the isolation suite:** the four row kinds are exact database states (`clip_deleted` = analysis with `clip_id` NULL; analysis deleted = clip with no analysis), so inserting them is clearer and faster than driving the worker; the retention suite covers the real upload → worker → transcode path end to end.
- **Coverage example:** `assert missing == []` where `missing = sorted(r for r in id_routes(app) if r not in CASES)`; `id_routes` keeps `(m, p)` with `p.startswith(("/api/clips", "/api/analyses")) and "{" in p`, ignoring `HEAD` duplicates if the walk lists them.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/test_isolation.py tests/test_retention.py tests/test_repo_hygiene.py -q --basetemp=D:/tmp-aicoach/pytest` -- all pass.
- `cd backend; uv run pytest -q --basetemp=D:/tmp-aicoach/pytest-full` (in the background; >10 min; one heavy job at a time) -- all pass.
- `cd backend; uv run lint-imports; uv run ruff check; uv run ruff format --check` -- clean.
- Delete `D:/tmp-aicoach` afterwards.

**Manual checks:** none (no person-only AC).

**Verification result (2026-12-07):**
- `uv run pytest tests/test_isolation.py tests/test_retention.py tests/test_repo_hygiene.py -q -rs` (basetemp on D:): 36 passed, 0 skipped (after review patches; 35 before).
- Full backend `uv run pytest -q` (before the review patches, which touched only these three test files): 1496 passed, 47 skipped.
- `uv run lint-imports`: 5 contracts kept. `uvx ruff check --line-length 120` on the new files: clean (ruff is not a backend dependency, so `uv run ruff` is not available; `uvx` was used instead).
- `pytest -m pg`: not run — the story adds no pg-marked tests and changes no production code or SQL.
- Matrix audit: cross-player ID (`test_another_players_ids_are_not_found_and_change_nothing`), no session (`test_every_id_route_is_401_without_a_session`), new ID route (`test_every_id_route_has_an_isolation_case`, `test_the_coverage_check_names_a_new_id_route`, `test_the_coverage_check_names_a_case_whose_route_is_gone`), retention and delete clip (`test_clips_are_kept_across_sign_out_until_the_player_deletes_one[true|false]`), bad consent (`test_a_sign_up_without_current_consent_stores_nothing`, 3 cases), hygiene (`test_repo_hygiene.py`). All ran and passed.
- Browser check (D12): not applicable — backend tests only; nothing a user sees changed.

## Auto Run Result

Status: done

**Summary:** Story 5.8 adds three backend test suites that prove the swing library's privacy and retention promise; no Epic 5 endpoint needed a fix. The isolation suite gives players A and B six row kinds each (result, rejection, clip deleted, analysis deleted, failed, analysing) with files, and has A call every ID route under `/api/clips` and `/api/analyses` with each of B's IDs: always `404 not_found`, identical to the answer for an unknown ID, with no IDs, email or filename in the body, and B's rows, files and lists unchanged. Its case table is checked against the app's route table in both directions, every case is `401` without a session, and A's lists and `/api/me` hold only A's rows. The retention suite uploads two ffmpeg testsrc clips, runs the real worker with stub engines (result, rejection) and the playback transcode, signs out and in, and gets both rows and 200/206 video; deleting one clip (keep or delete analysis) removes only its folder. Refused sign-ups store no row and no files. The repo-hygiene check guards tracked clips, the ignore rules and the test `DATA_DIR`.

**Files changed:**
- `backend/tests/test_isolation.py` -- route-table-driven two-player isolation suite (404/401, snapshots, coverage guard).
- `backend/tests/test_retention.py` -- upload → worker → sign out/in → playback → delete; consent refusal stores nothing.
- `backend/tests/test_repo_hygiene.py` -- tracked clips only in `samples/`, ignore rules, test `DATA_DIR` outside the repo.

**Review:** 34 findings (0 high, 0 medium, 29 low, 5 false). Patched: 17 low rows through 8 fixes (key-frame ignore probe, `--no-index` control plus `.env.example`, keep-analysis assertions, password from conftest, failed/analysing kinds, unknown-ID comparison, email/filename leak check, 401 envelope, own-ID coverage of video and key frames). Deferred: none. Rejected: 17, each with its reason in the Review Triage Log.

**Follow-up review recommended:** false (patched: 0 high, 0 medium, 17 low rows).

**Manual checks:** none (no person-only AC).

**Residual risks:**
- The coverage guard only sees `{…}` path parameters under `/api/clips` and `/api/analyses`; an ID taken in a query or body, or an ID route under another prefix (e.g. Epic 6 chat), needs its own isolation cases.
- The full backend suite ran before the review patches; the patched files were re-run on their own (36 passed).
