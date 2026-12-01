---
title: 'Story 1.2: Give the API one contract, a runtime config, CSRF protection and enforced slice boundaries'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: '2b29c6564e11742d655fe60e56ba2e25b0edaf32'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-1-context.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** The API from Story 1.1 has no shared error shape, no typed contract the frontend can generate types from, no `/api/config`, no CSRF guard and no enforced slice boundaries, so every later slice would invent its own way of talking to the backend.

**Approach:** Add the core building blocks (`errors.py` envelope + one code list, `csrf.py` middleware, `logging.py` request line, a shared serializer base), the system slice's typed `/api/config` and `/api/health`, an OpenAPI export with a freshness test, the generated `schema.d.ts` + typed fetch client + TanStack Query provider on the frontend, and import-linter / ESLint boundary rules that the test suites run. The placeholder home page reads `/api/config` and shows "Mock mode" as the end-to-end proof.

## Boundaries & Constraints

**Always:**
- Every `/api` failure body is exactly `{"error": {"code": "<code>", "message": "<text>"}}`; codes come from one list in `backend/app/core/errors.py`: at least `not_found`, `method_not_allowed`, `validation_error`, `internal_error`, `database_unavailable`, `csrf_header_missing`. `ApiError(status, code, message)` only accepts a member of that list.
- CSRF runs before routing: any `/api` request whose method is not GET/HEAD and that lacks `X-Requested-With: aicoach` (exact value) → `403 csrf_header_missing`. Non-`/api` paths are never touched.
- `ConfigOut` holds only `mock_mode: bool` now. `mock_mode = LLM_MODE == "mock" or OPENROUTER_API_KEY.strip() == ""`. The app never fails at startup or on `/api/config` because a key is missing.
- Every 2xx response model is a named Pydantic model (`ConfigOut`, `HealthOut {status: "ok"}`); `ErrorResponse` is one OpenAPI component referenced by the error responses.
- `frontend/openapi.json` is written deterministically (sorted keys, 2-space indent, trailing newline, UTF-8, LF); `openapi.json` and `src/shared/api/schema.d.ts` are committed.
- Request log: one `key=value` line per request (method, path without query string, status, duration_ms) to stdout; never bodies, cookies, headers or query strings.
- Frontend calls go only through `src/shared/api/client.ts` (same-origin `/api`, `credentials: "same-origin"`, `X-Requested-With: aicoach` on non-GET/HEAD, types from `schema.d.ts`, envelope → typed `ApiError {status, code, message}`, non-JSON error body → `unknown_error`).
- Run all tests in mock mode; never read, print or commit `.env` contents.

**Never:**
- No config fields for features that do not exist yet (consent, limits, `chat_enabled`, `guide_steps`, flags).
- No hand-written TS types that duplicate `components.schemas` names outside `src/shared/api/`; no `NEXT_PUBLIC_*` reads; no `route.ts`/`route.js` under `src/app/`; no `"use server"`.
- No new frontend runtime dependency for the client (no `openapi-fetch`, no axios); no styling work (tokens/fonts are Story 1.3).
- Do not touch `docs/prd/`, UX, brief, research, `EVAL_DATA_DIR`, `sprint-status.yaml`, or engine behaviour.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Config, mock | `GET /api/config`, `LLM_MODE=mock` (any key) | 200 `{"mock_mode": true}` | — |
| Config, no key | `LLM_MODE=auto`, key empty or whitespace | 200 `{"mock_mode": true}` | never 500 |
| Config, real | `LLM_MODE=auto`, key set | 200 `{"mock_mode": false}` | — |
| Health ok | DB reachable | 200 `{"status": "ok"}` | — |
| Health down | DB unreachable | 503 envelope `database_unavailable` | no URL/password/traceback in body or logs |
| CSRF missing | `POST /api/health`, no header | 403 `csrf_header_missing` | before routing |
| CSRF wrong value | `POST /api/health`, `X-Requested-With: XMLHttpRequest` | 403 `csrf_header_missing` | — |
| CSRF ok | `POST /api/health` with header | 405 `method_not_allowed` | — |
| Safe methods | `GET`/`HEAD /api/config`, no header | 200 | — |
| Non-api path | `POST /not-api`, no header | not 403 | untouched by CSRF |
| Unknown path | `GET /api/nope` | 404 `not_found` | envelope |
| Validation | a route with a bad query/body | 422 `validation_error` | envelope, message without echoing input |
| Crash | handler raises `RuntimeError` | 500 `internal_error` | logged with type, never the body |
| Demo docs | `APP_ENV=demo` | `/api/docs` 404, `/api/openapi.json` 200 | — |
| Client error | fetch returns 403 JSON envelope | throws `ApiError(403, "csrf_header_missing", msg)` | — |
| Client non-JSON | fetch returns 502 text/html | throws `ApiError(502, "unknown_error", …)` | — |

</intent-contract>

## Code Map

- `backend/app/main.py` -- `create_app()` already sets `openapi_url="/api/openapi.json"`, docs off in demo, lifespan runs Alembic. Add: middleware (logging outermost, then CSRF), exception handlers, routers; move `configure_logging` to `core/logging.py`.
- `backend/app/core/settings.py` -- `LLM_MODE: Literal["auto","mock"]`, `OPENROUTER_API_KEY`, `APP_ENV`. Read only; mock-mode logic belongs to the system slice service.
- `backend/app/core/db.py` -- `get_session` dependency; health overrides it in tests.
- `backend/app/modules/system/routes.py` -- current health returns raw `JSONResponse` and `{"status":"unavailable"}` on 503; becomes typed + envelope. Add `/api/config`, `schemas.py`, `service.py` (`is_mock_mode(settings)`).
- `backend/pyproject.toml` -- holds `[tool.importlinter]` today (2 contracts: AD-1 purity, pose libs in adapters). Move to `backend/.importlinter` as the AC names it; `openai` is installed, add it to the AD-1 list.
- `backend/tests/test_engine_isolation.py` -- parses pyproject for the contracts and copies the engine to tmp to prove the pose contract fires (pattern to reuse); `test_import_linter_contract_is_kept` asserts "2 kept". Must be updated to the new file/contract count.
- `backend/tests/conftest.py` -- `client` fixture (SQLite + lifespan), `_reset_caches()`, `app_env`. Reuse for all API tests.
- `backend/tests/test_health.py` -- asserts old 503 body; update to envelope.
- `frontend/package.json` -- `test` is `vitest run`; `openapi-typescript`, `@tanstack/react-query`, vitest, jsdom present.
- `frontend/eslint.config.mjs` -- flat config with next presets; add boundary rules + local plugin.
- `frontend/src/app/{layout.tsx,page.tsx,page.test.tsx}` -- placeholder "AIcoach" h1 (server component); `src/shared/api/.gitkeep` exists.
- `frontend/vitest.config.ts` -- jsdom, `@` alias, `src/**/*.test.{ts,tsx}`.
- `Caddyfile` / `docker-compose.yml` -- same origin on :8080; dev: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`.

## Tasks & Acceptance

**Execution:**
- `backend/app/core/errors.py` -- `ErrorCode` (StrEnum, the one list), `ErrorBody`/`ErrorResponse` Pydantic models, `ApiError(status, code, message)`, `install_error_handlers(app)` for ApiError, Starlette `HTTPException` (404→`not_found`, 405→`method_not_allowed`, other statuses mapped to a list member), `RequestValidationError`→422, `Exception`→500 (log `event=unhandled_error exc=<type>` + traceback, never body); `ERROR_RESPONSES` dict for routers to declare envelope responses -- AR-23, AR-29.
- `backend/app/core/csrf.py` -- pure ASGI middleware per the matrix; returns the envelope itself -- AR-22.
- `backend/app/core/logging.py` -- `configure_logging()` (moved) + request-line middleware (`event=request method= path= status= duration_ms=`), no query/body/headers/cookies -- AR-31.
- `backend/app/core/schemas.py` -- `ApiModel` base: snake_case fields, datetimes serialised as UTC ISO 8601 with `Z` (naive treated as UTC) -- AR-29.
- `backend/app/modules/system/{schemas.py,service.py,routes.py}` -- `ConfigOut`, `HealthOut`; `GET /api/config` (public), health 503 via `ApiError(503, database_unavailable, …)`; routes declare `response_model` + error responses -- AR-24, AR-25.
- `backend/app/main.py` -- wire handlers, middleware, routers; `ErrorResponse` present as one component in the schema.
- `backend/app/export_openapi.py` -- `python -m app.export_openapi` writes `../frontend/openapi.json` deterministically; a `render()` function shared with the test.
- `backend/.importlinter` + `backend/pyproject.toml` -- move the 2 existing contracts (add `openai`); add `app.core` must not import `app.modules`; add a slice-boundary contract: a module in `app.modules.<a>` must not import `app.modules.<b>.{routes,repo,models,schemas}` (`<a>≠<b>`). Use import-linter 2.17 wildcards so it covers `system` now and new slices are added by their stories; name only existing packages.
- `backend/tests/test_architecture.py` (+ trim `test_engine_isolation.py`) -- run `lint-imports` → exit 0, all contracts kept; prove the core→modules and the cross-slice contracts fire on a tmp copy of `app` with a fake second slice importing `app.modules.system.routes`, and a service import passes.
- `backend/tests/test_errors.py`, `test_csrf.py`, `test_config.py`, `test_openapi.py`, `test_logging.py`, `test_health.py` -- cover every matrix row; every code raised/emitted is an `ErrorCode` member (walk `ErrorCode` usages and handler outputs); no 2xx schema is `{}`/bare object/`additionalProperties: true`; `ErrorResponse` exactly one component; `test_openapi_is_fresh` with the hint "run `uv run python -m app.export_openapi`"; caplog line has method/path/status/duration_ms and no cookie value; `ApiModel` datetime ends in `Z`.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- generated, committed; `package.json` scripts `gen:api` = `openapi-typescript openapi.json -o src/shared/api/schema.d.ts`, `test` = `eslint . && vitest run`.
- `frontend/src/shared/api/{client.ts,queryKeys.ts,index.ts}` -- typed `apiGet`/`apiSend` (or one `api` fn) over `paths`, `ApiError` class, `queryKeys.config`; `useConfig` hook may live here; index re-exports the public surface.
- `frontend/src/app/providers.tsx` (client, one `QueryClientProvider`) + `layout.tsx` wraps children; `src/app/page.tsx` keeps the h1 and renders a small client component (in `src/app/`) that shows "Mock mode" when `mock_mode` is true.
- `frontend/eslint.config.mjs` -- `no-restricted-imports` for `src/shared/**` (no `@/modules/**`, `@/app/**`) and `src/modules/**` (no `@/modules/*/*` deep paths, incl. relative escapes); `no-restricted-syntax` for `process.env.NEXT_PUBLIC_*` and `"use server"`; a files-scoped rule that reports any `src/app/**/route.{ts,js}`; local plugin rule `no-handwritten-api-types` reading `openapi.json` `components.schemas` keys, ignoring `src/shared/api/**`.
- `frontend/src/shared/api/client.test.ts`, `frontend/eslint-boundaries.test.ts` (under `src/`), updated `page.test.tsx` -- header on POST/DELETE not GET, envelope + non-JSON parsing, credentials/same-origin path; ESLint Node API `lintText` with virtual file paths asserts each boundary rule fires (and a clean snippet passes); page shows "Mock mode" with a mocked fetch.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest` runs, then all tests pass, including `tests/test_architecture.py` (lint-imports exit 0) and `test_openapi_is_fresh`.
- Given the frontend, when `npm test` runs, then `eslint .` reports no errors and Vitest passes; `npm run gen:api` reproduces the committed `schema.d.ts` without a running backend.
- Given the running stack on :8080 with `LLM_MODE=mock`, when the home page loads, then it shows "AIcoach" and "Mock mode" from `/api/config`, with no console errors.

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 50 findings — high 0, medium 10, low 29, false 11, maybe-false 0
- findings:
  - `[false]` `[reject]` (blind) `schema.d.ts` missing from the diff — the staged review diff excluded the generated file on purpose; it exists, `tsc --noEmit` passes and it is committed with the story.
  - `[medium]` `[patch]` (blind) nothing in `npm test` checks `schema.d.ts` against `openapi.json` — added `src/shared/api/schema-fresh.test.ts` (openapi-typescript programmatic API, hint "run `npm run gen:api`").
  - `[false]` `[reject]` (blind) the no-`HTTPValidationError` test breaks on the first route with params/body — no such route exists; the test fails loudly when Story 1.4 adds one, which is correct behaviour, and the 422 envelope at runtime is already tested.
  - `[medium]` `[patch]` (blind) unhandled-error log carries `str(exc)` (e.g. SQLAlchemy parameters) and uvicorn logs the re-raised traceback again — new innermost `UnhandledErrorMiddleware` returns the 500 envelope without re-raising; log is type + `format_tb` frames only; test asserts the runtime message is not logged.
  - `[low]` `[reject]` (blind) other 4xx (401/403/413/429) map to `validation_error` — no route raises them yet; later stories add their own codes to the list (spec says "at least"); adding codes now is speculative.
  - `[low]` `[reject]` (blind) `ApiError` has no headers argument / required message / `str` typing — developer-only, no current caller needs it; adding parameters is new surface.
  - `[low]` `[patch]` (blind) slice contract name promises "only through service.py" but forbids four names — renamed to "A slice never directly imports another slice's routes, repo, models or schemas" (matches the AC's explicit list).
  - `[medium]` `[patch]` (blind) alias regex `^@/modules/[^/]+/.+` flags same-slice alias imports — `local/no-slice-escape` now resolves `@/` specifiers, allows same-slice, blanket regex dropped; tests added.
  - `[low]` `[reject]` (blind) `src/app` may deep-import slice internals — the AC constrains slices and shared only; `src/app` is the composition root.
  - `[low]` `[reject]` (blind) route-handler ban misses `src/pages/api` and `middleware.ts` — the project uses the App Router only; unlikely in practice and adds rules.
  - `[low]` `[patch]` (blind) `no-handwritten-api-types` silently off when `openapi.json` is missing — `schemaNames()` now throws with the export hint.
  - `[low]` `[patch]` (blind) network failures and non-JSON 2xx escape `ApiError` — non-JSON 2xx now throws `ApiError(status, "unknown_error")`; a `network_error` code is left to the story that adds the network-failure copy.
  - `[low]` `[patch]` (blind) dot segments bypass the `/api/` prefix check — `.`/`..` params and dot segments (incl. `%2e`, backslash) are refused after filling; tests added.
  - `[low]` `[patch]` (blind) QueryClient retries 4xx — `shouldRetry` skips `ApiError` with status < 500; tested.
  - `[medium]` `[patch]` (blind) `MockModeLabel` negative test is timing-based (load/error-state part rejected: the label is a global flag, not a content region) — test now waits for the query to succeed with `{mock_mode:false}`.
  - `[low]` `[reject]` (blind) `epic-1-context.md` regeneration dropped some guardrails — the dropped rules all live in `autonomous-build-decisions.md`, which every run loads as persistent facts.
  - `[low]` `[patch]` (edge) CR/LF/spaces in the decoded path forge log lines — path is percent-encoded with `quote(...)` before logging; test added.
  - `[low]` `[reject]` (edge) cancelled requests logged as status 500 — cosmetic; adds a branch.
  - `[medium]` `[patch]` (edge) `exc_info` prints `str(exc)` — same root cause and fix as the unhandled-error row above.
  - `[low]` `[reject]` (edge) `ApiError` with a 2xx status — developer misuse no caller makes; adds a guard.
  - `[low]` `[reject]` (edge) `HTTPException` with status < 400 gets a body — nothing raises one; adds a branch.
  - `[low]` `[reject]` (edge) nested `list[datetime]` not converted to `Z` — no such field exists; recursion is added complexity.
  - `[low]` `[reject]` (edge) `export_openapi` / freshness test fail when `frontend/` is absent (backend-only container) — pytest runs on the host checkout; the failure is loud with a hint.
  - `[low]` `[patch]` (edge) slice contract allows other submodules — same root cause as the contract-name row; renamed to what it enforces.
  - `[low]` `[patch]` (edge) `/api/../other` passes the prefix check — same fix as the dot-segment row.
  - `[low]` `[patch]` (edge) `..` path parameter — same fix as the dot-segment row.
  - `[low]` `[reject]` (edge) raw `TypeError` on network failure — left to the story that adds the network-failure UX copy (new client code = new surface).
  - `[low]` `[patch]` (edge) non-JSON 2xx body → raw `SyntaxError` — same fix as the non-JSON row.
  - `[low]` `[reject]` (edge) envelope code outside the list is typed as `ErrorCode` — the backend can only emit list members (`ApiError` validates).
  - `[medium]` `[patch]` (edge) same-slice alias imports falsely flagged — same fix as the alias row.
  - `[medium]` `[patch]` (edge) dynamic `import("@/modules/x/internal")` bypasses no-restricted-imports — `no-slice-escape` covers `ImportExpression` with `@/`; tested.
  - `[low]` `[reject]` (edge) `NEXT_PUBLIC_*` via aliased `env` or template keys — exotic forms; adds selectors.
  - `[low]` `[patch]` (edge) `schemaNames()` empty set on missing `openapi.json` — same fix as above.
  - `[low]` `[patch]` (edge, claim) contract name over-claims — renamed.
  - `[medium]` `[patch]` (edge, claim) alias regex stricter than spec — same fix as the alias row.
  - `[low]` `[patch]` (edge, claim) prefix check before normalisation — same fix as the dot-segment row.
  - `[medium]` `[patch]` (verification-gap) no check that `schema.d.ts` matches `openapi.json` — same fix: `schema-fresh.test.ts`.
  - `[medium]` `[patch]` (verification-gap) "no Mock mode label" test can pass before the response renders — same fix: wait for query success.
  - `[false]` `[reject]` (intent) end-to-end proof only via a manual browser check — D12 makes the playwright-cli browser check the end-to-end verification; done twice (before and after review patches), screenshots committed.
  - `[false]` `[reject]` (intent) `schema.d.ts` not in the patch — excluded from the review diff only; committed with the story.
  - `[false]` `[reject]` (intent) `openapi.json` not committed yet — committed at finalisation.
  - `[low]` `[reject]` (intent) stdout not asserted for the request line — `configure_logging` uses `stream=sys.stdout`; the AC prescribes the caplog test.
  - `[low]` `[reject]` (intent) code membership checked by source scan — plus `ApiError` validation; meets the AC.
  - `[false]` `[reject]` (intent) `ErrorResponse` asserted only over today's routes — same as the 422 row: loud failure for future routes is correct.
  - `[false]` `[reject]` (intent) deny-list vs allow-list reading — the AC lists the four forbidden modules explicitly; name fixed under the contract row.
  - `[false]` `[reject]` (intent) wildcards mean later stories add nothing — the AC's aim (contracts name only existing packages, new slices covered) holds; `coach` → `swings` layer stays for Epic 4/6.
  - `[false]` `[reject]` (intent) alias rule stricter / adds `@/app` rule — strictness fixed under the alias row; `@/app` from a slice is the composition-root rule (Code Organisation rule 2).
  - `[low]` `[reject]` (intent) `"use server"` / `route.ts` only checked by lint — `eslint .` lints every source file, as the AC specifies.
  - `[false]` `[reject]` (intent) strict CSRF reading — matches the spec's exact-value rule.
  - `[false]` `[reject]` (intent) changes outside the slice list (`.gitattributes`, contract move, context regeneration) — each is required by the story or the workflow.

## Design Notes

- **`.importlinter` over pyproject:** the AC names `backend/.importlinter`; keeping both would let import-linter pick one silently, so the section moves and pyproject keeps none.
- **Slice contract with one slice:** only `system` exists, so the cross-slice rule is proven with a fake second slice in a tmp copy (the same pattern as the pose contract test), not by naming a non-existent package.
- **HTTP 4xx/5xx without a specific code** (e.g. 413 from Starlette): map to the closest list member; never emit a code outside `ErrorCode`.
- **Browser check (D12):** the stack is the README dev path, so `/api` is same-origin through Caddy on :8080.

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval skipped unless env set).
- `cd backend; uv run lint-imports` -- expected: all contracts kept, 0 broken.
- `cd backend; uv run python -m app.export_openapi; git diff --exit-code ../frontend/openapi.json` -- expected: no diff.
- `cd frontend; npm run gen:api; git diff --exit-code src/shared/api/schema.d.ts; npm test; npx tsc --noEmit` -- expected: no diff, lint clean, tests pass, types check.

**Browser check (D12, story key `1-2-give-the-api-one-contract-a-runtime-config-csrf-protection-a`):**
- Start: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000` and `FRONTEND_UPSTREAM=host.docker.internal:3000` in the process env; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200 and the page.
- `playwright-cli -s=1-2 …` at 1344×900: open `http://localhost:8080/` → "AIcoach" and "Mock mode" visible, console clean; screenshot. Resize 390×844 → same text; screenshot.
- In the page, `fetch('/api/health',{method:'POST'})` → 403 `csrf_header_missing`; with `X-Requested-With: aicoach` → 405 `method_not_allowed`; `GET /api/nope` → 404 envelope; `/api/docs` loads (local). Screenshot of the results or the `/api/config` JSON.
- Clean up: `playwright-cli -s=1-2 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).
- Screenshots: `docs/_bmad-output/implementation-artifacts/screenshots/1-2-give-the-api-one-contract-a-runtime-config-csrf-protection-a/`.

## Verification Result

- `cd backend; uv run pytest -q` -- 716 passed, 23 skipped (pg/models/eval).
- `cd backend; uv run lint-imports` -- 4 kept, 0 broken (engine purity incl. `openai`, pose libraries, core -> slices, slice boundaries).
- `uv run python -m app.export_openapi` and `npm run gen:api` reproduce the committed `openapi.json` and `schema.d.ts` byte for byte.
- `cd frontend; npm test` -- `eslint .` clean, Vitest 22 passed; `npx tsc --noEmit` clean.
- Browser check (D12) on :8080 with `LLM_MODE=mock`: "AIcoach" and "Mock mode" visible at 1344×900 and 390×844, console 0 errors; in-page `POST /api/health` → 403 `csrf_header_missing`, with `X-Requested-With: aicoach` → 405 `method_not_allowed`, `GET /api/nope` → 404 `not_found`, `/api/docs` 200, `/api/config` → `{"mock_mode":true}`.
  - [desktop](screenshots/1-2-give-the-api-one-contract-a-runtime-config-csrf-protection-a/desktop-1344-mock-mode.png), [phone](screenshots/1-2-give-the-api-one-contract-a-runtime-config-csrf-protection-a/phone-390-mock-mode.png), [/api/config](screenshots/1-2-give-the-api-one-contract-a-runtime-config-csrf-protection-a/api-config-json.png)

Implementation notes:
- HEAD is answered on `/api/config` and `/api/health` by a second route kept out of the schema (FastAPI does not add HEAD to GET routes; one route with both methods would duplicate the operation ID).
- Uvicorn's access log is disabled in `configure_logging()` because it prints query strings; the `event=request` line replaces it.
- Statuses without a specific code map: 404 → `not_found`, 405 → `method_not_allowed`, other 4xx → `validation_error`, 5xx → `internal_error`. Handler messages are fixed per code; `HTTPException.detail` is never echoed.
- Cross-slice deep imports (relative and `@/` alias, static and dynamic) are caught by the local ESLint rule `local/no-slice-escape`, which resolves the specifier and allows same-slice imports; `no-restricted-imports` keeps the `@/app` and shared-to-slice bans.
- `.gitattributes` pins LF for `openapi.json` and `schema.d.ts` so the freshness test holds with `core.autocrlf=true`.

## Auto Run Result

Status: done

**Summary:** The API now has one error envelope with one code list (`ErrorCode`), a pre-routing CSRF guard, a `key=value` request log, a UTC-`Z` serializer base, a typed public `GET /api/config` (`mock_mode`) and typed health (503 `database_unavailable`), a deterministic OpenAPI export with freshness tests on both the JSON and the generated `schema.d.ts`, a typed same-origin fetch client with `ApiError`, one `QueryClientProvider`, and import-linter + ESLint boundary rules run by `pytest` and `npm test`. The placeholder home page shows "Mock mode" from `/api/config`.

**Files changed:**
- `backend/app/core/errors.py` — `ErrorCode`, envelope models, `ApiError`, handlers, `UnhandledErrorMiddleware`, `error_responses()`.
- `backend/app/core/csrf.py` — pure-ASGI CSRF guard.
- `backend/app/core/logging.py` — `configure_logging` (moved; uvicorn access log off) + request-line middleware with an escaped path.
- `backend/app/core/schemas.py` — `ApiModel` base (datetimes as UTC `Z`).
- `backend/app/modules/system/{routes,schemas,service}.py` — `/api/config`, `/api/health`, `ConfigOut`, `HealthOut`, `is_mock_mode`.
- `backend/app/main.py` — wires handlers and middleware.
- `backend/app/export_openapi.py` — writes `frontend/openapi.json`.
- `backend/.importlinter`, `backend/pyproject.toml` — 4 contracts moved/added (engine purity incl. `openai`, pose libs, core never imports slices, slice boundaries).
- `backend/tests/` — new `test_architecture/config/csrf/errors/logging/openapi.py`; updated `test_health.py`, `test_engine_isolation.py`, `conftest.py` (mock mode forced).
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` — generated, committed; `.gitattributes` pins LF.
- `frontend/src/shared/api/{client,queryKeys,useConfig,index}.ts` — typed client and query layer.
- `frontend/src/app/{providers,mock-mode-label,page,layout}.tsx` — provider and the "Mock mode" proof.
- `frontend/eslint.config.mjs`, `frontend/eslint/local-plugin.mjs` — boundary rules; `frontend/package.json` — `gen:api`, `test` = `eslint . && vitest run`.
- `frontend/src/**/*.test.ts(x)` — client, schema freshness, ESLint boundaries, page tests.
- `docs/_bmad-output/implementation-artifacts/epic-1-context.md` — recompiled (planning artifacts were newer).

**Review findings:** 50 findings (high 0, medium 10, low 29, false 11). Patched 9 root-cause entries (4 medium entries: unhandled-error logging, alias/dynamic import boundary, schema.d.ts freshness, flaky mock_mode=false test; 5 low entries: contract name, `schemaNames` error, client non-JSON 2xx + dot segments, 4xx retry, log path escaping). Deferred: none. Rejected: every `false` and the low findings listed in the Review Triage Log with their reasons (unreachable today or adds unrequested surface).

**Follow-up review recommendation:** `true` — first pass with two or more medium entries patched (medium 4, low 5, high 0). The unverified risk is the new `UnhandledErrorMiddleware`: it swallows exceptions inside the app, so check it does not mask errors raised after the response started and that it keeps working once routes stream responses (Epic 3 media endpoints).

**Verification (after patches):**
- `cd backend; uv run pytest -q` — 718 passed, 23 skipped (pg/models/eval need env).
- `uv run lint-imports` — 4 kept, 0 broken.
- `uv run python -m app.export_openapi` and `npm run gen:api` reproduce the committed files byte for byte.
- `cd frontend; npm test` — eslint clean, Vitest 36 passed (4 files); `npx tsc --noEmit` clean.
- Browser check (D12) re-run after the patches: `docker compose up -d db proxy` + uvicorn (`LLM_MODE=mock`) + `npm run dev`, `playwright-cli -s=1-2` on `http://localhost:8080/`: heading "AIcoach" and "Mock mode" shown, console 0 errors/0 warnings; in-page `POST /api/health` → 403 `csrf_header_missing`, with header → 405 `method_not_allowed`, `GET /api/nope` → 404 `not_found`. Phone screenshot (390×844) replaced with the post-patch one. Everything started was stopped (`docker compose stop`, dev servers killed).

**Manual checks pending (D2):**
- A real phone on the same Wi-Fi shows "Mock mode" on `http://<laptop-ip>:8080/` (only a 390×844 browser resize was checked).

**Residual risks:**
- `apiSend` has no real non-GET route yet; its CSRF header is tested through `apiRequest`.
- FastAPI's default 422 `HTTPValidationError` schema will appear for the first route with params/body (Story 1.4); `test_error_responses_reference_the_one_envelope_component` will fail then, and that story must map 422 to `ErrorResponse` in the OpenAPI document.
- Traceback frames in the crash log show source lines, so a literal string written in raising code still appears; runtime values do not.
- The CLAUDE.md `sesjonslogg` session log was not written (skill not available in this run).
