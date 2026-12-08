---
title: 'Story 8.3: Automate the examiner path as the one Playwright smoke test'
type: 'feature'
created: '2026-12-08'
status: 'done'
baseline_revision: '0f3cfdb0a9628dad61f5d3bca2fa771cac367afa'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-8-context.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** `frontend/e2e/` holds only `.gitkeep` and `npm run test:e2e` passes with no tests, so nothing checks after a change that the examiner path (UJ-5: sign up → New swing → drop `samples/ee-01.mp4` → full mock result) still works.

**Approach:** Add exactly one Playwright spec, `frontend/e2e/uj5-smoke.spec.ts`, that drives UJ-5 through Caddy on :8080 against a stack started from an unchanged `.env.example`, asserts the result surface, exercises chat only when `GET /api/config` says `chat_enabled`, fails fast on rejection/failure, and deletes its account in cleanup; point the config at `PLAYWRIGHT_BASE_URL` and document the commands in the README.

## Boundaries & Constraints

**Always:**
- One spec file only in `frontend/e2e/` (remove `.gitkeep`); one `test(...)`; runs once (one Playwright project, desktop 1344×900 Chromium).
- Base URL `process.env.PLAYWRIGHT_BASE_URL ?? "http://localhost:8080"` (replaces `E2E_BASE_URL`). Clip path resolved from the spec file: `path.resolve(__dirname, "../../samples/ee-01.mp4")`; an optional `UJ5_CLIP` env var (absolute path) overrides it so the fail-fast path can be exercised during verification (the README does not need it).
- Unique email per run (`uj5-smoke-<timestamp>-<random>@example.com`), password ≥ 8 chars, consent box ticked by its label (the consent text from `/api/config`), submit "Create account", expect URL `/swing/new`.
- `setInputFiles` on the file input labelled "Swing clip"; desktop sends at once (D1.1).
- Wait for the step log "5 of 5" with a 180 s timeout; while waiting, race against the rejection ("Cannot analyse") and the failure message ("Something went wrong on my side, not with your clip. Nothing was analysed.") and throw at once with `Analysis ended as "Cannot analyse"` / `Analysis ended as "Not analysed"`.
- Assertions after the result: "Verified fault" and "Early extension"; text matching `/confidence: (high|medium|low)/`; an `img` whose alt text contains a time (`/\d+(\.\d+)? s/`) – at least one; "Likely cause"; a drill and a mobility exercise (their card labels as rendered, e.g. "Drill", "Mobility"); the exact notice "Generic guidance, not medical advice — see a physiotherapist if you feel pain."; "Read my full explanation"; "In your swing library"; "Mock mode".
- Chat branch from `GET /api/config` (`page.request`): `chat_enabled: true` → click the first button in the "Suggested questions" group and expect a new coach message with "Based on:"; `false` → expect no composer (placeholder "Ask about this result…") and no "Ask the coach" chip.
- Cleanup in `finally`/`afterEach` (pass or fail, only if sign-up succeeded): `DELETE /api/me` through the page's request context with header `X-Requested-With: aicoach`, expect 204.
- README Tests section: `cd frontend; npx playwright install chromium; npm run test:e2e`, that it needs the stack running (`docker compose up --build`, mock mode), `PLAYWRIGHT_BASE_URL` for another URL, and that it is the single UJ-5 smoke test.
- `test:e2e` script without `--pass-with-no-tests`.
- `.env` never printed, copied or changed (D3); scratch on `D:/tmp-aicoach` (deleted afterwards).

**Never:** no second spec or test; no history UI (no `/history` route, no history nav item); no change to app code, backend, `docker-compose.yml` or `.env.example` unless the run proves the path broken (then the minimal fix, logged); no `docker compose down -v` or deleting containers/images/volumes (D8); no test that depends on a specific band level or measurement number.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Chat on | `.env.example` copy (`FEATURE_CHAT=true`) | result asserts + first prompt answered with "Based on:" | none |
| Chat off | `FEATURE_CHAT=false`, stack restarted | result asserts; no composer, no "Ask the coach" | none |
| Rejection | analysis rejected | test fails at once naming "Cannot analyse" | account still deleted |
| Failure | analysis `failed` | test fails at once naming "Not analysed" | account still deleted |
| Stack down | nothing on base URL | test fails on `goto` | no cleanup call (no account) |

</intent-contract>

## Code Map

- `frontend/playwright.config.ts` -- reads `E2E_BASE_URL`; two projects (desktop, phone). Change to `PLAYWRIGHT_BASE_URL`, one desktop project, `timeout` ≥ 240 s, `expect.timeout` sensible, `trace: "retain-on-failure"`.
- `frontend/package.json` -- `test:e2e: playwright test --pass-with-no-tests`; `@playwright/test ^1.65.1` installed; Chromium 1255 already in `%LOCALAPPDATA%/ms-playwright`.
- `frontend/e2e/.gitkeep` -- delete. `test-results/`, `playwright-report/` already git-ignored.
- `frontend/src/modules/identity/copy.ts` + `SignupForm.tsx:131` -- "Create account" button; consent checkbox labelled with `consent.text` from `/api/config`; fields "Email", "Password"; after sign-up `router.push("/swing/new")` (`identity/next.ts`).
- `frontend/src/modules/upload/NewSwing.tsx:244` -- `<input type="file" aria-label="Swing clip">` (sr-only); desktop sends at once.
- `frontend/src/modules/upload/StepLogCard.tsx` -- "n of 5" progress (`COPY.progress`); `EvidenceResult.tsx:145` also has "5 of 5" in an accessible name — match the visible step-log text, not that.
- `frontend/src/modules/upload/copy.ts` -- `OUTCOME_COPY.rejectionTitle` "Cannot analyse"; `FAILED_COPY.message` (failure text in the thread; "Not analysed" is only the library/row label).
- `frontend/src/modules/result/copy.ts` -- "Verified fault", "Read my full explanation", "Mock mode", "Likely cause", "Ask the coach"; `shared/layout/LibraryStatus.tsx` "In your swing library ›".
- `frontend/src/shared/evidence/frameGeometry.ts:76` `keyFrameAlt` -- alt text includes the event time; `shared/evidence/copy.ts` `confidence: <level>`.
- `config/rules.yaml:175` -- the medical notice text (served by the API).
- `frontend/src/modules/chat/copy.ts` -- "Suggested questions" (group label), "Based on:", placeholder "Ask about this result…".
- `backend/app/modules/identity/routes.py:74` -- `DELETE /api/me` → 204, clears cookie; CSRF header `X-Requested-With: aicoach`.
- `README.md:159` -- Tests block with the e2e line; `backend/tests/test_readme.py` guards README strings (re-run it).
- `samples/README.md` -- `ee-01.mp4` = verified early extension (low band).

## Tasks & Acceptance

**Execution:**
- `frontend/e2e/uj5-smoke.spec.ts` -- the single UJ-5 test per Boundaries (fail-fast race, chat branch, cleanup) -- AR-32, SM-4, SM-10, FR-15, AR-24.
- `frontend/e2e/.gitkeep` -- delete.
- `frontend/playwright.config.ts` -- `PLAYWRIGHT_BASE_URL`, one desktop project, timeouts -- AR-32.
- `frontend/package.json` -- drop `--pass-with-no-tests`.
- `frontend/tsconfig.json` / `eslint.config.*` -- only if `npm test` (eslint) or `tsc` trips over `e2e/`; keep Vitest from collecting `e2e/` (check `vitest.config`).
- `README.md` -- Tests section text per Boundaries.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- D2 lines (stopped `aicoach-83` project).

**Acceptance Criteria:**
- Given a stack from an unchanged `.env.example` copy (mock mode, chat on), when `cd frontend; npm run test:e2e` runs, then exactly one test runs and passes, including the "Based on:" chat answer.
- Given the same stack restarted with `FEATURE_CHAT=false`, when the test runs again, then it passes with no composer and no "Ask the coach" chip; both run results are recorded under Verification Result.
- Given either run finished, when the database is queried for the test emails, then no `uj5-smoke-` user remains.
- Given the repository, when `frontend/e2e/` is listed, then only `uj5-smoke.spec.ts` is there, and `npm test` (eslint + vitest) and `tests/test_readme.py` still pass.

## Spec Change Log

## Review Triage Log

## Design Notes

- **One project, desktop.** The old config ran every spec in a desktop and a phone project; the AC wants one spec that runs once, and on the phone the drop zone shows a ready-to-send step. The smoke test is the examiner path on a laptop, so only the desktop project stays.
- **"Not analysed".** The thread shows the failure message, not the words "Not analysed"; the test watches the failure message and names the state "Not analysed" in its error, as the AC asks.
- **Env name.** The AC and epic context say `PLAYWRIGHT_BASE_URL`; the old `E2E_BASE_URL` (no test used it) is replaced.
- **D12 = running this test.** The browser check for this story is the test itself against a fresh-clone stack (`-p aicoach-83`), plus one playwright-cli screenshot of the result.

## Verification

**Commands:**
- `cd frontend; npm test` -- expected: eslint + vitest pass.
- `cd frontend; npx tsc --noEmit` -- expected: no errors.
- `cd backend; uv run pytest tests/test_readme.py tests/test_repo_hygiene.py -q --basetemp=D:/tmp-aicoach/pytest` -- expected: pass.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match (never print one).

**Browser check (D12, story key `8-3-automate-examiner-path-playwright-smoke-test`):** commit the code first; `docker compose stop` (dev stack, if running); `git clone` the repo into `D:/tmp-aicoach/clean-8-3`, check out `epic-8`; `cp .env.example .env`; `docker compose -p aicoach-83 up --build -d`; wait for `http://localhost:8080/api/health`; `/api/config` `mock_mode: true`, `chat_enabled: true`. Run `cd frontend; npm run test:e2e` from the main repo → pass (record duration). Then append `FEATURE_CHAT=false` to the clone's `.env`, `docker compose -p aicoach-83 up -d`, confirm `chat_enabled: false`, run again → pass. Fail-fast rows: (a) rejection — make a 2 s non-swing clip with ffmpeg in `D:/tmp-aicoach` (e.g. `-f lavfi -i color=c=gray:s=720x1280:d=2`) and run with `UJ5_CLIP=<it>` → the test fails within seconds of the outcome with `Cannot analyse` in its error; (b) failure — run normally and, once the step log shows progress, `docker compose -p aicoach-83 restart backend` so the startup catch-up marks the analysis failed → the test fails with `Not analysed` well before 180 s. In both, the account is deleted afterwards. Check no `uj5-smoke-` users remain (psql in the `aicoach-83` db container). Screenshot via `playwright-cli -s=8-3` of a result (or the Playwright trace screenshot) to `docs/_bmad-output/implementation-artifacts/screenshots/8-3-automate-examiner-path-playwright-smoke-test/`. Cleanup: close sessions, `docker compose -p aicoach-83 stop`, delete `D:/tmp-aicoach`.

**Manual checks (D2):** remove the stopped `aicoach-83` compose project (containers + volumes) when no longer needed.

## Verification Result

Run 2026-12-08 on `epic-8` (code commit `6105cf7` plus the locator fixes below), stack from a fresh clone in `D:/tmp-aicoach/clean-8-3` with `cp .env.example .env` and `docker compose -p aicoach-83 up --build -d`; `/api/config` `mock_mode: true`.

- `npm test` (eslint + vitest): pass (1371 tests). `npx tsc --noEmit`: no errors. `uv run pytest tests/test_readme.py tests/test_repo_hygiene.py`: 48 passed. Key regex `git grep`: no match.
- **Chat on** (`chat_enabled: true`): `npm run test:e2e` → 1 test, passed in 16.8 s (17.7 s total), including the "Based on:" answer to the first suggested question.
- **Chat off** (`FEATURE_CHAT=false` appended to the clone's `.env`, `up -d`, `chat_enabled: false`): 1 test, passed in 19.9 s; no composer, no "Ask the coach".
- **Rejection** (`UJ5_CLIP` = 2 s gray 720×1280 clip from ffmpeg): failed after 5.4 s with `Error: Analysis ended as "Cannot analyse"`.
- **Failure** (`docker compose -p aicoach-83 restart backend` once the analysis was `running`, 5 s in): failed after 11.8 s with `Error: Analysis ended as "Not analysed"`.
- After the four runs, `select count(*) from users where email like 'uj5-smoke-%'` in the `aicoach-83` db → 0 (every run deleted its account, pass or fail).
- First runs found two locator problems in the test (no app change): `getByLabel("Swing clip")` also matched the consent checkbox (its text contains "swing clip") → `exact: true`; "In your swing library" exists twice (the phone header copy is hidden on desktop) → every result assertion uses the first *visible* match.
- Browser check (D12): `playwright-cli -s=8-3` signed up `d12-8-3-*`, sent `samples/ee-01.mp4` (chat off) and showed the full result: [result-chat-off-desktop.png](screenshots/8-3-automate-examiner-path-playwright-smoke-test/result-chat-off-desktop.png). Only console error: the expected 401 from `/api/me` before sign-in. The account was deleted afterwards (204).
- Cleanup: sessions closed, `docker compose -p aicoach-83 stop`, `D:/tmp-aicoach` deleted.

## Manual checks pending

- Remove the stopped `aicoach-83` compose project (containers + volumes) when no longer needed (in `manual-checks.md`).
