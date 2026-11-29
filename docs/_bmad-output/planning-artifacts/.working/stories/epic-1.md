## Epic 1: Sign up and sign in, on the laptop and the phone

A visitor can open AIcoach from a phone or laptop on the same Wi-Fi, read the landing page, create an account with the library consent, sign in, sign out and delete the (still empty) account. The epic also lays the shared base every later slice uses: the scaffold, a one-command `docker compose up`, design tokens and self-hosted fonts, the app shell, `/api/config`, cookie auth with CSRF, protected routes and the not-found page.

### Story 1.1: Scaffold AIcoach and serve it on the laptop and the phone with one command

As the developer (and later the examiner),
I want a greenfield repo that `docker compose up` serves through one origin on port 8080,
So that every later story builds on the same stack and a phone on the same Wi-Fi can reach the app.

**Slice:** repo root (`docker-compose.yml`, `Caddyfile`, `.gitignore`, `.env.example`, `README.md`, `config/`, `samples/`, `eval/`); `backend/` (uv workspace, `Dockerfile`, `app/main.py`, `app/core/settings.py`, `app/core/db.py`, `app/modules/system/`, `migrations/`, `models/MANIFEST.yaml`, `tests/`); `backend/engine/` (package stub); `frontend/` (create-next-app, shadcn init, `Dockerfile`, `next.config.ts`, `src/app/`, `src/shared/`, `src/modules/`)
**Requirements:** AR-1, AR-3, AR-4, AR-5, AR-25 (health), AR-30 (startup upgrade), AR-32, NFR-2, NFR-8, AD-3, AD-25

**Acceptance Criteria:**

**Given** an empty `G121-naalsund/` working tree with uv 0.13+, Node 26 LTS and Docker Engine 29.x
**When** the backend is scaffolded per setup-guide §4
**Then** `backend/` is a uv workspace app on Python 3.14 whose member `backend/engine/` is the package `aicoach-engine` (importable `aicoach_engine`, an empty stub that imports nothing from `app`, FastAPI, SQLAlchemy, HTTP clients or LLM libraries) (AR-1, AD-1)
**And** the app depends on fastapi, `uvicorn[standard]`, `sqlalchemy[asyncio]`, asyncpg, alembic, pydantic-settings, pyjwt, bcrypt, python-multipart, pyyaml and `pydantic-ai-slim[openrouter]`, and the dev group has pytest, pytest-asyncio, httpx, aiosqlite and import-linter (AR-1)
**And** the engine depends on numpy, scipy, `opencv-contrib-python-headless`, pydantic and pyyaml, and `[tool.uv] exclude-dependencies = ["opencv-python", "opencv-contrib-python", "opencv-python-headless"]` is set. `[ASSUMPTION]` the pose-backend dependency (mediapipe and/or rtmlib + onnxruntime) is added by the week-1 spike (AR-2), not here (AR-1)
**And** `uv.lock` is committed

**Given** the backend scaffold
**When** the frontend is scaffolded with `npx create-next-app@16 frontend --ts --tailwind --eslint --app --src-dir --use-npm --import-alias "@/*"` and `npx shadcn@4.23.0 init`
**Then** TypeScript stays on 5.x, the shadcn component base (Base UI or Radix) is chosen explicitly and recorded in `components.json`, `@tanstack/react-query` and `zod` are dependencies, and `openapi-typescript`, `vitest` and `@playwright/test` are dev dependencies. `[ASSUMPTION]` `jsdom`, `@testing-library/react` and `@testing-library/user-event` are added as dev dependencies for component tests (AR-1, AR-32)
**And** `next.config.ts` sets `output: "standalone"` and `allowedDevOrigins: process.env.DEV_LAN_ORIGIN ? [process.env.DEV_LAN_ORIGIN] : []` (AR-1, AD-25)
**And** `package-lock.json` is committed

**Given** both scaffolds
**When** the source tree is inspected
**Then** it matches the spine's Structural Seed: `backend/app/{core,modules/system}`, `backend/app/migrations/` (Alembic env, async engine, no revisions yet), `backend/models/MANIFEST.yaml` (`[ASSUMPTION]` `models: []` until the spike fills it, AR-2), `backend/tests/`, `frontend/src/{app,modules,shared/{ui,layout,api}}`, and `config/`, `samples/` and `eval/` at the root (`[ASSUMPTION]` kept with `.gitkeep` until Epics 2 and 8 fill them), plus `Caddyfile`, `docker-compose.yml`, `.env.example` and `README.md` (AR-1)

**Given** the root `.gitignore`
**When** `git check-ignore` runs on `.env`, `data/x.bin`, `clip.mp4`, `clip.mov`, `backend/models/pose.task`, `frontend/node_modules/x` and `backend/.venv/x`
**Then** all of them are ignored, while `samples/ee-01.mp4` and `backend/models/MANIFEST.yaml` are not (AR-1, NFR-8)
**And** `git ls-files "*.mp4" "*.mov"` lists nothing outside `samples/` (NFR-8)

**Given** `.env.example`
**When** it is compared with setup-guide §3
**Then** it lists every variable with its safe default: `APP_ENV=local`, `DATABASE_URL`, `POSTGRES_USER/PASSWORD/DB`, empty `JWT_SECRET`, `ACCESS_TOKEN_EXPIRE_MINUTES=43200`, `DATA_DIR`, `HTTP_PORT=8080`, `POSE_BACKEND` (empty, with a comment that the week-1 spike sets it), `MODELS_DIR`, `EVENT_DETECTOR=wrist`, `RULES_PATH=config/rules.yaml`, `MAX_UPLOAD_MB=300`, `MAX_CLIP_SECONDS=15`, `MAX_CLIPS_PER_PLAYER=50`, `ANALYSIS_TIMEOUT_SECONDS=600`, `SLOW_ANALYSIS_SECONDS=180`, empty `EVAL_DATA_DIR`, `LLM_MODE=auto`, empty `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `LLM_TIMEOUT_SECONDS=20`, `AI_USD_NOK=10.5`, `FEATURE_CHAT=true`, `FEATURE_HISTORY=false`, `BACKEND_UPSTREAM=backend:8000`, `FRONTEND_UPSTREAM=frontend:3000` and empty `DEV_LAN_ORIGIN` (AR-4)
**And** it holds no secret value and no `NEXT_PUBLIC_*` variable (AR-4, NFR-8)
**And** `app/core/settings.py` (pydantic-settings) loads the core variables, ignores variables that later slices read, and starts with every optional variable empty (AR-4)

**Given** `docker-compose.yml` and `Caddyfile`
**When** they are reviewed against setup-guide §5
**Then** `db` is `postgres:18` with its port bound to `127.0.0.1:5432` only, a `pg_isready` healthcheck and the `pgdata` volume mounted on `/var/lib/postgresql` (AR-3)
**And** `backend` builds from `python:3.14-slim` with `ffmpeg libegl1 libgles2`, mounts the `data` volume on `/data` and `config/`, `samples/` and `eval/` read-only, waits for a healthy `db`, and runs exactly one process, `uvicorn app.main:app --host 0.0.0.0 --port 8000`, never with `--workers` (AR-3, AD-5)
**And** `frontend` builds a Next standalone image on `node:26-alpine` (AR-3)
**And** `proxy` is `caddy:2.11` published on `0.0.0.0:${HTTP_PORT:-8080}`, and the `Caddyfile` routes `/api/*` to `{$BACKEND_UPSTREAM:backend:8000}` with `request_body max_size 300MB`, and everything else to `{$FRONTEND_UPSTREAM:frontend:3000}` (AR-3, AD-3)
**And** images build for linux/amd64 (AR-3)

**Given** a fresh clone with `.env` copied from `.env.example` and no edits
**When** `docker compose up --build` runs
**Then** all four services start, the backend runs `alembic upgrade head` before it serves requests (a no-op with no revisions yet), and `http://localhost:8080/` serves a frontend page. `[ASSUMPTION]` this is a plain "AIcoach" placeholder that Story 1.7 replaces with the landing page (AR-3, AR-30)
**And** `GET http://localhost:8080/api/health` returns `200 {"status": "ok"}` from `app/modules/system/routes.py` after a `SELECT 1` on the database (AR-25)

**Given** the laptop on a Private Wi-Fi network with the firewall rule from the README
**When** a phone on the same Wi-Fi opens `http://<laptop-ip>:8080` and `http://<laptop-ip>:8080/api/health`
**Then** both load. This is a manual check, recorded in the story's completion notes (NFR-2, AR-5)

**Given** the README
**When** a reader follows it
**Then** it has a "Run" section (setup-guide §6.1), a "Dev" section (§6.2: `docker compose up db proxy`, `uv run alembic upgrade head`, `uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000`, `npm run dev`, `BACKEND_UPSTREAM`/`FRONTEND_UPSTREAM` set to `host.docker.internal`, always browsing through `http://localhost:8080`, and `DATA_DIR` outside the repo such as `D:/aicoach-data`), and a "Phone on the same Wi-Fi" section (§6.3: `ipconfig`, the exact `New-NetFirewallRule -DisplayName "AIcoach 8080" -Direction Inbound -LocalPort 8080 -Protocol TCP -Action Allow -Profile Private` command, the Private network profile, the phone-hotspot workaround for client isolation, and `DEV_LAN_ORIGIN` for dev) (AR-5, AD-25, NFR-8)
**And** in dev mode the same URLs work through Caddy on :8080, and with `DEV_LAN_ORIGIN` set the phone loads the `npm run dev` assets (AD-25)

**Given** the test stack
**When** `uv run pytest` runs in `backend/`
**Then** a health test passes using httpx `AsyncClient` (ASGI transport) on SQLite/aiosqlite, `asyncio_mode` is set, the `pg` marker is registered, and `pg` tests skip with a clear reason when no Postgres URL is configured. `[ASSUMPTION]` the URL comes from a `TEST_DATABASE_URL` variable, and `uv run pytest -m pg` runs those tests against the Compose `db` (AR-32, AR-30)
**And** `npm test` in `frontend/` runs Vitest (jsdom) with one passing smoke test, and Playwright is configured with no tests yet, since the UJ-5 smoke test belongs to Epic 8 (AR-32)

### Story 1.2: Give the API one contract, a runtime config, CSRF protection and enforced slice boundaries

As the developer,
I want typed API responses generated into the frontend, one error shape, a public `/api/config`, a CSRF guard and import rules that fail the tests,
So that every later slice talks to the backend the same way and cannot reach into another slice's internals.

**Slice:** `backend/app/core/` (`errors.py`, `csrf.py`, `logging.py`, `settings.py`), `backend/app/modules/system/`, `backend/app/export_openapi.py`, `backend/.importlinter`, `backend/tests/`; `frontend/openapi.json`, `frontend/src/shared/api/` (`schema.d.ts`, `client.ts`, `queryKeys.ts`, `index.ts`), `frontend/src/app/` (providers, placeholder page), `frontend/eslint.config.mjs`, frontend Vitest
**Requirements:** AR-14, AR-22 (CSRF), AR-23, AR-24 (`mock_mode`), AR-25 (system), AR-28, AR-29, AR-31, AR-32, AD-1, AD-2, AD-21, AD-23

**Acceptance Criteria:**

**Given** `app/core/errors.py`
**When** any `/api` request fails
**Then** the response body is always `{"error": {"code": "<code>", "message": "<text>"}}`, and every code comes from the one list in `errors.py` (AR-23, AR-29)
**And** handlers cover the app's own `ApiError(status, code, message)`, Starlette `HTTPException` (unknown `/api` path → `404 not_found`, wrong method → `405 method_not_allowed` `[ASSUMPTION code]`), `RequestValidationError` (→ `422 validation_error` `[ASSUMPTION code]`), and unhandled exceptions (→ `500 internal_error` `[ASSUMPTION code]`, logged without the request body) (AR-23)
**And** a pytest test asserts that each handler emits the envelope and that every code a route can raise is a member of the list (AR-23)

**Given** the database is unreachable
**When** `GET /api/health` is called
**Then** it returns `503` with the envelope and code `database_unavailable` `[ASSUMPTION code]` (AR-23)

**Given** the CSRF middleware in `app/core/csrf.py`
**When** an `/api` request with a method other than GET or HEAD arrives without the header `X-Requested-With: aicoach`
**Then** it is refused with `403` and code `csrf_header_missing` `[ASSUMPTION code]` before routing, so even `POST /api/health` gets 403, not 405 (AR-22)
**And** the same request with the header passes on to routing (`POST /api/health` → `405 method_not_allowed`), GET and HEAD need no header, and non-`/api` paths are untouched (AR-22)

**Given** `GET /api/config` in the system slice
**When** a signed-out client calls it
**Then** it returns `200` with a typed Pydantic `ConfigOut` holding `mock_mode: bool` (AR-24, AD-23)
**And** `mock_mode` is `true` when `LLM_MODE=mock` or `OPENROUTER_API_KEY` is empty, `false` when `LLM_MODE=auto` and a key is set, and the app never fails at startup or on this route because a key is missing (pytest per combination) (AR-24, FR-15 not regressed)
**And** later stories and epics add their own fields to `ConfigOut` (consent in Story 1.4; limits, `chat_enabled`, `guide_steps` and feature flags when their slices exist), so no field is returned before its feature exists (AR-24)

**Given** the FastAPI app
**When** it is created
**Then** it uses `openapi_url="/api/openapi.json"` and `docs_url="/api/docs"`, and with `APP_ENV=demo`, `/api/docs` returns 404 while `/api/openapi.json` is still served (pytest) (AR-23, AD-3)
**And** every response model is a named Pydantic model, and a pytest test fails if any 2xx response schema in the OpenAPI document is untyped (`{}`, a bare `object`, or `additionalProperties: true`) (AR-23)
**And** the error envelope appears in the document as one `ErrorResponse` component (AR-23)

**Given** `uv run python -m app.export_openapi`
**When** it runs
**Then** it writes `frontend/openapi.json` deterministically (`[ASSUMPTION]` sorted keys, 2-space indent, trailing newline), and the file is committed (AR-23)
**And** the pytest `test_openapi_is_fresh` compares the live schema with the committed file and fails with the hint "run `uv run python -m app.export_openapi`" when they differ (AR-23)
**And** `npm run gen:api` (= `openapi-typescript openapi.json -o src/shared/api/schema.d.ts`) generates the types without a running backend, and `schema.d.ts` is committed (AR-23)

**Given** the frontend data layer in `src/shared/api/`
**When** a module calls the API
**Then** it goes through `client.ts`: same-origin `/api` paths, `credentials: "same-origin"`, `X-Requested-With: aicoach` on every non-GET/HEAD request, request and response types from `schema.d.ts`, and the error envelope parsed into a typed `ApiError {status, code, message}`. `[ASSUMPTION]` a non-JSON error body maps to code `unknown_error` (AR-22, AR-23, AR-28)
**And** query keys live in `queryKeys.ts`, and one `QueryClientProvider` is set up in `src/app/` (AR-28)
**And** Vitest tests check the header is sent on POST and DELETE but not on GET, and that the envelope is parsed (AR-32)

**Given** the placeholder home page from Story 1.1
**When** it loads with `LLM_MODE=mock`
**Then** it reads `/api/config` through the typed client and TanStack Query and shows "Mock mode". This is the end-to-end proof of the contract pipeline (AR-23, AR-24)

**Given** `backend/.importlinter`, run by a pytest test (`tests/test_architecture.py` calls `lint-imports` and asserts exit 0)
**When** the contracts are checked
**Then** `aicoach_engine` may not import `app`, `fastapi`, `starlette`, `sqlalchemy`, `httpx`, `pydantic_ai` or `openai` (AD-1); `app.core` may not import `app.modules` (Code Organisation rule 2); and a slice may import another slice only through its `service` module, never its `routes`, `repo`, `models` or `schemas` (AD-2, AR-14)
**And** the contracts name only packages that exist, and each later slice story adds its package to them (including the `coach` → `swings`, never-the-reverse layer once both exist) (AR-14)

**Given** the frontend ESLint config, run by `npm test` (`[ASSUMPTION]` `npm test` = `eslint . && vitest run`)
**When** the code is linted
**Then** `src/shared/**` may not import `@/modules/**` or `@/app/**`; `src/modules/<a>/**` may import `@/modules/<b>` only through its `index.ts` (never `@/modules/<b>/...`); no file reads `process.env.NEXT_PUBLIC_*`; no `route.ts`/`route.js` exists under `src/app/` and no file contains `"use server"` (AR-28, AD-2, AD-22, AR-4)
**And** hand-written domain types fail lint: `[ASSUMPTION mechanism]` a local ESLint rule flags any `type` or `interface` declaration outside `src/shared/api/` whose name matches a `components.schemas` key in `openapi.json` (AR-23)
**And** a Vitest test runs ESLint's Node API on small fixture snippets and asserts that each boundary rule fires (AR-32)

**Given** `app/core/logging.py`
**When** any request is served
**Then** one plain structured line (`key=value`) goes to stdout with method, path, status and duration_ms, and never request bodies, cookies or headers. A pytest `caplog` test asserts the line exists and contains no cookie value (AR-31)
**And** JSON field names are snake_case and timestamps are UTC ISO 8601 with `Z` (a shared serializer setting in `core`) (AR-29)

### Story 1.3: Make AIcoach look like itself: design tokens, self-hosted fonts, coach mark and buttons

As a player opening AIcoach on a phone at the range,
I want the app to render in its own paper, clay and teal palette and its three typefaces even without internet,
So that it reads like a calm lesson notebook on every device that reaches the laptop.

**Slice:** `frontend/src/app/globals.css` (`@theme`), `frontend/src/app/layout.tsx` (`next/font`), `frontend/src/shared/ui/` (button), `frontend/src/shared/layout/` (coach mark, wordmark), frontend Vitest
**Requirements:** UX-DR1, UX-DR2, UX-DR3, UX-DR6, UX-DR43, UX-DR49, UX-DR50, NFR-2, NFR-6, AR-28

**Acceptance Criteria:**

**Given** `src/app/globals.css`
**When** the Tailwind v4 `@theme` block is read
**Then** it defines every DESIGN.md frontmatter token with its exact value: colours (paper, paper-2, card, hairline, ink, ink-2, ink-on-dark, ink-on-dark-2, clay, on-clay, evidence-teal, evidence-tint, on-evidence, evidence-idle, ruler-track, confidence-high/medium/low, on-confidence, keyframe-ground, keyframe-floor, keyframe-floor-line, body-line, ghost-body, club, ball, scrim, shadow-hero), the typography scale display-hero … mono-meta (family, size, weight, line height, and italic where marked), radii bar … full, and spacing 1–8, gutter-mobile 20, panel-padding 32, card-padding 24, thread-width 640, rail-width 232, evidence-width 408 and section-gap-landing 120 (UX-DR1)
**And** a Vitest test parses the DESIGN.md frontmatter and fails if any colour, radius or spacing token is missing from `@theme` or has a different value (UX-DR1)
**And** the theme is light only: no dark tokens or `dark:` variants, `color-scheme: light`, and `body` on paper with ink text (UX-DR1)
**And** shadcn primitives are restyled only through these tokens: a Vitest source scan fails on any raw hex or `rgb(` colour in `src/**/*.tsx` and on shadcn's default palette classes (UX-DR1, AR-28)

**Given** `src/app/layout.tsx`
**When** fonts load
**Then** Newsreader (400, 500, 600, italic 400/500), Figtree (400–700) and IBM Plex Mono (400, 500, 600) come from `next/font/google`, self-hosted at build time, exposed as CSS variables used by the `@theme` font families, with fallbacks Georgia, Arial and Consolas (UX-DR2)
**And** a Vitest source scan finds no reference to `fonts.googleapis.com` or `fonts.gstatic.com` (UX-DR2)
**And** a phone on the laptop's Wi-Fi with mobile data off renders all three families (manual check in the completion notes) (UX-DR2, NFR-2)
**And** no typography token is below 12px, and a `measure-in-serif` utility sets IBM Plex Mono at 0.86em for measured values inside serif text (UX-DR2)
**And** `<html lang="en">` is set and all copy is English (NFR-6)

**Given** `src/shared/layout/CoachMark` and `Wordmark`
**When** they render
**Then** the mark is a clay circle with a paper flag on a short pin and a curved ground stroke, 28px by default and 26px inside the wordmark, and it is decorative (`aria-hidden`) next to messages (UX-DR6)
**And** the wordmark is "AI" in clay italic Newsreader followed by "coach" in ink, in a `rail` size (24px, `wordmark`) and a `signin` size (34px, `wordmark-large`), with the accessible name "AIcoach" (UX-DR6)

**Given** `src/shared/ui/button.tsx` (restyled shadcn Button)
**When** each variant renders
**Then** primary is clay on on-clay, `button` type, full radius, 52px high (56px below 768px); disabled primary is paper-2 with ink-2 text and the native `disabled` attribute; secondary is card with a 1.4px ink border at 52px; dark is ink with ink-on-dark text at 44px (UX-DR43)
**And** a Vitest test renders every variant and asserts its token classes and its disabled behaviour (UX-DR43)
**And** the rule "one clay primary per screen" is written as a usage comment on the component, and later page stories assert it per page (UX-DR43, UX-DR3)

**Given** the global styles
**When** any interactive element gets keyboard focus
**Then** a 2px evidence-teal outline at 2px offset shows on `:focus-visible` (UX-DR49)
**And** under `prefers-reduced-motion: reduce`, smooth scrolling and transitions are off (UX-DR49)

**Given** the colour and line rules
**When** a Vitest source scan runs over `src/`
**Then** it fails on any `shadow-*` utility other than `shadow-hero`, on gradient utilities, and on red fill classes, so depth stays tonal (paper / paper-2 / card + 1px hairline) (UX-DR3)
**And** the same scan fails on `autoPlay`/`autoplay`, on the words "Saved" or "Save" in JSX text or string literals, and on carousel packages, enforcing the banned patterns from here on (UX-DR50)

**Given** the placeholder home page
**When** it renders after this story
**Then** it shows the 34px wordmark on paper, and the Story 1.2 "Mock mode" line in `meta` ink-2, with no horizontal scroll at 390px wide (UX-DR1, UX-DR6)

### Story 1.4: Create an account with the library consent

As a visitor,
I want to create an account with my email and a password after ticking the one library consent,
So that I can start sending swings and know that every clip I send is kept in my swing library until I delete it.

**Slice:** `backend/app/modules/identity/` (`routes.py`, `service.py`, `repo.py`, `models.py`, `schemas.py`, `consent.py`), `backend/app/modules/system/` (config gains `consent`), `backend/app/core/` (`security.py`: bcrypt, JWT secret, session cookie; `db.py`), one Alembic migration, `backend/tests/`; `frontend/src/modules/identity/` (sign-up form), `frontend/src/shared/ui/` (input, checkbox, inline message), `frontend/src/app/signup/`, `frontend/src/app/(app)/swing/new/` (placeholder), `openapi.json` + `schema.d.ts`
**Requirements:** FR-1, AR-22, AR-24 (consent), AR-25, AR-29, AR-30, AR-31, UX-DR36, UX-DR46, UX-DR49, NFR-5, NFR-6

**Acceptance Criteria:**

**Given** this story's single Alembic revision
**When** `alembic upgrade head` runs (also at backend startup)
**Then** it creates `users` with `id` (UUID primary key, a UUIDv4 generated by the backend), `email` (text, not null, with a unique index on the stored trimmed and lowercased value), `password_hash` (text, not null), `consent_version` (text, not null), `consent_accepted_at` (timestamptz, not null, UTC) and `created_at` (timestamptz, not null, UTC) (AR-22, AR-29, AR-30)
**And** a pytest test asserts there is exactly one Alembic head, and a `pytest -m pg` test runs upgrade → downgrade → upgrade on Postgres 18 (AR-30)
**And** the SQLite test engine sets `PRAGMA foreign_keys=ON` on every connection (asserted in a test), and `app/core/db.py` exposes `JSON().with_variant(JSONB, "postgresql")` as the JSON column type for later tables (AR-30)

**Given** the consent defined once in `identity/consent.py` (`[ASSUMPTION]` a version string such as `"2026-11-25"` plus the text)
**When** `GET /api/config` is called signed out
**Then** it also returns `consent {version, text}`, read through `identity.service.current_consent()`, with the text exactly "I understand that every swing clip I send is stored in my swing library on the AIcoach server until I delete it." (AR-22, AR-24, UX-DR36)
**And** `openapi.json` and `schema.d.ts` are regenerated and `test_openapi_is_fresh` passes (AR-23)

**Given** a visitor posts `POST /api/auth/signup` with `X-Requested-With: aicoach` and `{email, password, consent: true, consent_version}` matching the current version
**When** the email is new
**Then** the response is `201` with `{email, analyses_count: 0, clips_count: 0}` and a session cookie, and the row stores the trimmed and lowercased email, a bcrypt hash (never the plain password; the hash starts with `$2b$`), the consent version and `consent_accepted_at` = now in UTC (FR-1, AR-22, AR-25)
**And** `" Rory@Example.COM "` is stored as `rory@example.com` (AR-22)

**Given** a sign-up request with a problem
**When** the server validates it
**Then** a password under 8 or over 72 UTF-8 bytes returns `422 password_invalid` before bcrypt runs (tests: a 72-byte multibyte password is accepted, a 73-byte one is refused, and bcrypt is not called) (AR-22)
**And** an email that is empty, lacks exactly one `@` with non-empty parts, or is over 254 characters returns `422 email_invalid` `[ASSUMPTION code and rule; no email-validator dependency]`
**And** `consent` missing or false returns `422 consent_required`, and a `consent_version` other than the current one returns `422 consent_outdated` `[ASSUMPTION codes]` (FR-1, AR-22)
**And** an email already in use, in any case or with any surrounding whitespace, returns `409 email_taken` `[ASSUMPTION code]` and leaves the existing row unchanged (FR-1)
**And** a missing `X-Requested-With` header returns `403 csrf_header_missing` (AR-22)
**And** in every case above no row is created and no cookie is set

**Given** two sign-ups with the same email at the same moment
**When** both reach the database
**Then** the insert is `INSERT … ON CONFLICT DO NOTHING RETURNING id`, so exactly one gets 201 and the other 409, with no `rollback()` on the shared session (`pytest -m pg`) (AR-30)

**Given** a successful sign-up
**When** the session cookie is issued
**Then** it holds an HS256 JWT with `sub` = user ID and `exp` = now + `ACCESS_TOKEN_EXPIRE_MINUTES` (43200), set `httpOnly`, `SameSite=Lax`, `Path=/` and `Max-Age=2592000`. `[ASSUMPTION]` the cookie is named `aicoach_session` (AR-22)
**And** `Secure` is set only when the request arrived over HTTPS (request scheme or `X-Forwarded-Proto: https`), so it is absent over the LAN's plain HTTP (AR-22)

**Given** `JWT_SECRET` is empty
**When** the backend starts for the first time
**Then** it generates a cryptographically random secret (≥32 bytes) and persists it in `DATA_DIR/system/` (`[ASSUMPTION]` file `jwt_secret`), and later restarts reuse it, so a cookie issued before a restart still verifies (pytest) (AR-22, AD-4)
**And** a `JWT_SECRET` set to a known default (`[ASSUMPTION]` deny-list: `changeme`, `change-me`, `secret`, `jwt-secret`) stops startup with a log line naming the variable, never its value (AR-22)
**And** the secret never appears in logs (AR-31)

**Given** sign-up attempts, successful or failed
**When** they are logged
**Then** the lines carry the outcome code and the user ID where one exists, never the email or password (pytest `caplog` asserts neither string appears) (AR-31)

**Given** a visitor opens `/signup` (public)
**When** the page renders from `src/modules/identity/`
**Then** it shows "Create your account", "Email, password and one consent.", an "Email" and a "Password" text input (label above, card fill, hairline border, 50px), and the consent checkbox between the password field and the "Create account" button (UX-DR36)
**And** the checkbox is native, 22px, unticked by default with a hit area of at least 44×44px, and its label is the full consent text from `/api/config`, never hard-coded. Clicking the label or pressing Space toggles it (UX-DR36, UX-DR49)
**And** while the box is unticked, "Create account" is the disabled primary (paper-2) with `aria-describedby` pointing to the meta line "Tick the box to create your account.". Ticking makes it the clay primary, and unticking disables it again (UX-DR36, FR-1)
**And** the page states what is stored and that it can be deleted. `[ASSUMPTION copy]` "AIcoach stores your swing clips, results, key frames and coach chats." is followed by "You can delete your account and every swing from the Account page at any time." (FR-1)
**And** the meta line "AIcoach reads right-handed swings for now." sits under the form, followed by "Have an account? Sign in" linking to `/signin` (UX-DR36)

**Given** the sign-up form
**When** the visitor types
**Then** no error shows. On submit, errors appear under the field concerned as the shared inline message (one line of ink text with a small confidence-low ×, never a modal or banner), and an error clears when that input changes (UX-DR36, UX-DR46)
**And** client checks mirror the server: email shape, and password length of 8–72 UTF-8 bytes measured with `TextEncoder`. `[ASSUMPTION copy]` "Enter a valid email address." / "Use a password of 8 to 72 characters." The server's `email_invalid` and `password_invalid` map to the same lines (UX-DR46)
**And** `409 email_taken` shows "An account with this email already exists. Sign in instead?" under the email field, where "Sign in instead?" links to `/signin`, and the email, password and ticked box keep their values (FR-1, UX-DR36)
**And** `422 consent_outdated` refetches `/api/config`, shows the new text, unticks the box and shows `[ASSUMPTION copy]` "The consent text has changed. Read it and tick the box again." (AR-22)
**And** a network failure shows "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop." `[ASSUMPTION reuse of the UX-DR45 line]`, and the button is disabled while a request is in flight (UX-DR46)

**Given** a successful sign-up
**When** the response arrives
**Then** the browser goes to `/swing/new`, signed in. In this epic that route is a placeholder in `src/app/(app)/swing/new/` with the title "New swing" and one shared dashed placeholder box labelled "Drop zone" `[ASSUMPTION]`, which Epic 3's upload module replaces (UX-DR36)

**Given** the shared primitives `Input`, `Checkbox` and `InlineMessage` in `src/shared/ui/`
**When** their Vitest tests run
**Then** they cover: Space toggles the checkbox; the disabled button and its `aria-describedby`; no error while typing, an error on submit, and the error cleared on change; and the inline message's × mark (or medium-coloured `!` for the warning variant) (UX-DR46, UX-DR49)
**And** at 390px wide the page has no horizontal scroll, the primary button is 56px high, tab order is email → password → checkbox → "Create account" → links, and there is exactly one clay primary on the page (NFR-5, UX-DR49, UX-DR43)

### Story 1.5: Sign in and reach my protected pages

As a player,
I want to sign in with my email and password and be sent back to the page I asked for,
So that my swings stay behind my account and other people's data never shows.

**Slice:** `backend/app/core/auth.py` (`current_user`), `backend/app/modules/identity/` (signin, `GET /api/me`), `backend/tests/` (`conftest.py` player fixtures, deny-by-default test); `frontend/src/modules/identity/` (sign-in form), `frontend/src/app/signin/`, `frontend/src/app/(app)/layout.tsx` (protected group), `frontend/src/app/not-found.tsx`, `frontend/src/shared/layout/` (not-found view), `frontend/src/shared/ui/` (placeholder), `frontend/src/shared/api/` (401 handling)
**Requirements:** FR-1, FR-2 (pattern), AR-18, AR-22, AR-25, AR-28, AR-31, UX-DR36, UX-DR45, UX-DR46, UX-DR49, NFR-5

**Acceptance Criteria:**

**Given** an account created in Story 1.4
**When** `POST /api/auth/signin` is called with `X-Requested-With: aicoach` and `{email, password}`
**Then** the email is trimmed and lowercased before lookup. Correct credentials return `200 {email, analyses_count, clips_count}` with the session cookie as specified in Story 1.4 (FR-1, AR-22)
**And** an unknown email or a wrong password both return `401 invalid_credentials` `[ASSUMPTION code]` with the same message and no cookie (FR-1)
**And** a password over 72 UTF-8 bytes returns `422 password_invalid` before bcrypt runs, and a missing CSRF header returns `403 csrf_header_missing` (AR-22)
**And** failed sign-ins are logged without the email or password (AR-31)

**Given** the `current_user` dependency in `app/core/auth.py`
**When** a protected `/api` route is called
**Then** a missing, malformed or expired token returns `401 not_authenticated` `[ASSUMPTION code]` (AR-18)
**And** a valid token whose `users` row no longer exists returns `401 session_invalid` with a `Set-Cookie` that clears the session cookie (AR-18)
**And** the `users` row is loaded on every request, never cached (AR-18)

**Given** `GET /api/me`
**When** a signed-in player calls it
**Then** it returns `{email, analyses_count, clips_count}` for that player only. Both counts are 0 in this epic, and Epic 3 wires them to `swings.service` counts (AR-25)

**Given** the deny-by-default rule
**When** a pytest test walks `app.routes`
**Then** every `/api` route depends on `current_user` except `POST /api/auth/signup`, `POST /api/auth/signin`, `GET /api/config`, `GET /api/health` and FastAPI's own `/api/openapi.json` and `/api/docs`, and the test fails when a new route forgets it (AR-18, FR-2)
**And** a parametrised test calls every protected route without a cookie and expects `401` (AR-18)

**Given** the FR-2 pattern for later slices
**When** a test needs two players
**Then** `tests/conftest.py` provides a `player_client` fixture factory that signs up through the API (with consent) and returns a signed-in client, so later slices can write isolation tests with two players (FR-2, AR-32)
**And** `app/core/errors.py` provides `not_found()` (`404 not_found`), and identity's repo functions take the owner key as a required argument, the pattern later repos follow with `user_id` (AR-18)
**And** a signed-in request to an unknown `/api` path returns the `404 not_found` envelope (FR-2)

**Given** a visitor opens `/signin` (public)
**When** the page renders from `src/modules/identity/`
**Then** it shows the 34px wordmark, "Welcome back", "Sign in to see your swings.", "Email" and "Password" inputs, the primary "Sign in" and a "Create an account" link to `/signup` (UX-DR36)
**And** errors show on submit, not while typing. Wrong credentials, and `422 password_invalid` on sign-in, show "That email and password don't match." under the form as an inline message, and the email is kept (UX-DR36, UX-DR46)

**Given** a signed-out visitor opens a protected URL such as `/account?x=1` or `/swing/new`
**When** the `(app)` route-group layout queries `/api/me` and gets 401
**Then** the browser goes to `/signin?next=%2Faccount%3Fx%3D1`, and after a successful sign-in it lands back on `/account?x=1` (UX-DR45, AR-28)
**And** `next` is honoured only when it is a same-origin path (starts with `/`, not `//`), and otherwise the target is `/swing/new` (Vitest) `[ASSUMPTION]`
**And** without `next`, sign-in lands on `/swing/new` (UX-DR36)
**And** any API call that returns 401 later in the session (fetch client) clears the query cache and redirects the same way (AR-28)

**Given** a protected page is loading
**When** data is not there yet
**Then** dashed placeholders (shared `Placeholder`: paper fill, 1.4px dashed hairline border, dash 5 4) stand in for the content in the final layout, and no spinner appears anywhere (UX-DR45)
**And** a load failure other than 401 shows "Couldn't load this. Try again." inline with a secondary "Try again" that refetches (UX-DR45, UX-DR46)

**Given** a signed-in player opens `/signin` or `/signup`
**When** the page checks `/api/me`
**Then** they are redirected to `/swing/new` `[ASSUMPTION]`

**Given** any URL that does not exist, or a later slice whose API returns `404 not_found`
**When** it renders
**Then** `src/app/not-found.tsx` shows the shared not-found view from `src/shared/layout/`: "This analysis doesn't exist or isn't yours." with a link to the player's swings (`[ASSUMPTION]` "Go to your swings" → `/library`, which Epic 5 builds), the HTTP status is 404, and no data from the request is shown (FR-2, UX-DR45)
**And** a helper exported from `src/shared/layout/` lets later slices render this view when the API returns `404 not_found` (FR-2)

**Given** the sign-in and protected pages
**When** they are used on a 390px phone and with the keyboard
**Then** there is no horizontal scroll, touch targets are at least 44×44px, tab order follows reading order and the focus ring shows (NFR-5, UX-DR49)
**And** Vitest covers the `next` sanitiser, the 401 redirect builder and the sign-in error mapping (AR-32)

### Story 1.6: Find my way around: the signed-in app shell, my account page and sign out

As a player on a laptop or a phone,
I want a rail (or ≡ menu) with "New swing", my pages and a mock-mode note, plus an Account page where I can see my email and sign out,
So that I can move around AIcoach and leave it safely on any screen size.

**Slice:** `frontend/src/shared/layout/` (app shell, rail, top bar, menu sheet, page header, slots), `frontend/src/shared/ui/` (sheet), `frontend/src/modules/account/`, `frontend/src/app/(app)/layout.tsx` (composition root), `frontend/src/app/(app)/account/`; `backend/app/modules/identity/` (`POST /api/auth/signout`)
**Requirements:** FR-1 (sign out), AR-25, AR-28, UX-DR4, UX-DR5, UX-DR6, UX-DR40 (email, sign out), UX-DR42, UX-DR45 (mock label, cold load), UX-DR49, UX-DR50, NFR-5, NFR-6

**Acceptance Criteria:**

**Given** a signed-in page at 1344px or wider
**When** the shell renders
**Then** it has three columns: the left rail (232px, paper-2), the thread column (640px content starting 64px from the rail) and a third-column slot for the Evidence panel (408px), which renders nothing until a later slice fills it (UX-DR4)
**And** from 1024px to 1343px the rail and thread show with no third column; from 768px to 1023px the rail collapses into the ≡ menu sheet and the thread is full width (max 640px); below 768px the phone layout shows a top bar (≡ or back chevron · `page-title-mobile` title with meta under it · a right slot for the Evidence chip), one column with a 20px gutter, and actions in the bottom third (UX-DR4)

**Given** the rail (`<nav aria-label="Main">`)
**When** it renders
**Then** it shows the 24px wordmark, the dark "New swing" button (44px) linking to `/swing/new`, a recent-swings slot, then "Swing library" (`/library`), "Filming guide" (`/guide`) and "Account" (`/account`), with the current page marked `aria-current="page"` (UX-DR5, UX-DR6)
**And** the wordmark links to `/swing/new` until Epic 5 supplies the latest thread `[ASSUMPTION]` (UX-DR5)
**And** with no recent swings (always true in this epic) there is no "Swings" heading, and "New swing" is the only action (UX-DR5)
**And** when `/api/config` has `mock_mode: true`, the rail footer shows "Mock mode" in `meta` ink-2, not interactive and with no badge or colour, on every signed-in page; with `mock_mode: false` it is absent (UX-DR45)
**And** links to routes that later epics build (`/library`, `/guide`) render now and show the Story 1.5 not-found view until those slices exist `[ASSUMPTION]`

**Given** a phone or a 768–1023px window
**When** the player taps ≡ in the top bar
**Then** the menu opens as a sheet with the same content as the rail (wordmark, "New swing", the recent-swings slot, the three links and the mock-mode footer), and `aria-expanded` is set on the ≡ button (UX-DR5)
**And** a page that declares a back target shows a back chevron instead of ≡ (Vitest for both modes) (UX-DR5)

**Given** the shared `Sheet` primitive in `src/shared/ui/`, used here by the menu and in Story 1.8 by the delete confirmation
**When** it opens
**Then** the bottom variant is a card with 18px top corners over the `scrim` token, a 40×5px hairline handle, a `panel-title` title, ink-2 consequences and full-width stacked actions (UX-DR42)
**And** focus moves into the sheet, is trapped there, and returns to the control that opened it on close. Esc, a swipe down or a scrim tap closes it, except while its `busy` flag is set (UX-DR42, UX-DR49)
**And** only one sheet can be open at a time: opening one closes any other, so sheets never stack (UX-DR42, UX-DR50)
**And** Vitest covers focus in, focus return, Esc, scrim tap, `busy` blocking close, and no stacking (AR-32)

**Given** the composition rules
**When** the `(app)` layout composes the shell
**Then** `src/app/(app)/layout.tsx` is the only place that passes slice content into the shell's slots (rail recent swings, top-bar right, third column, page header action), and `src/shared/layout/` imports no module (the Story 1.2 lint passes) (AR-28, Code Organisation rule 2)
**And** `src/shared/layout/PageHeader` provides a title, a meta line and one action or status slot above a hairline (UX-DR4)
**And** the Story 1.4 `/swing/new` placeholder now renders inside the shell (UX-DR5)

**Given** a signed-in player opens `/account`
**When** the page renders from `src/modules/account/`
**Then** it shows the title "Account", the player's email from `/api/me`, and a secondary "Sign out" button `[ASSUMPTION variant]`. Epic 5 adds the "Your analyses" list later (UX-DR40)
**And** while `/api/me` loads, dashed placeholders hold the final layout, and a failure shows "Couldn't load this. Try again." (UX-DR45)

**Given** a signed-in player activates "Sign out"
**When** `POST /api/auth/signout` (auth required, CSRF header) returns `204` with a `Set-Cookie` that clears the session cookie
**Then** the frontend clears the query cache and goes to `/` `[ASSUMPTION target]`, and opening `/account` afterwards redirects to `/signin?next=%2Faccount` (FR-1, AR-25)
**And** if the session was already invalid (`401 session_invalid`, cookie cleared by the server), the frontend still ends signed out on `/` (AR-18)

**Given** the shell and the account page
**When** they are checked at 1440px and at 390px, and with browser text at 200%
**Then** there is no horizontal scroll at 390px, every touch target is at least 44×44px, tab order follows reading order (rail before content), the focus ring shows on every control, and no content is lost at 200% text (manual check in the completion notes) (UX-DR49, NFR-5)
**And** the shell has no hover-only affordance and no swipe-only action: every sheet also has a keyboard and tap way to close (UX-DR50)

### Story 1.7: Land on a page that explains AIcoach honestly before I sign up

As a visitor (a golfer between +2 and 15 handicap),
I want a landing page that shows what the coach says, how sure it is and when it refuses to guess,
So that I can decide to create an account knowing it is a practice tool that keeps my clips private.

**Slice:** `frontend/src/modules/landing/` (sections and static illustrations), `frontend/src/shared/layout/` (landing header with slots), `frontend/src/app/page.tsx`
**Requirements:** FR-1, UX-DR3, UX-DR5 (landing header), UX-DR44, UX-DR45, UX-DR49, UX-DR50, NFR-5, NFR-6

**Acceptance Criteria:**

**Given** a signed-out visitor opens `/`
**When** the page renders
**Then** the shared landing header (from `src/shared/layout/`, with slots so Epic 3's public filming guide can reuse it) shows the wordmark and "How it works" · "When it says no" (in-page anchors to the film → send → read row and the honesty cards) · "Sign in" (`/signin`) · "Create account" (`/signup`) (UX-DR5)
**And** the Story 1.1 placeholder is gone (UX-DR44)

**Given** the hero
**When** it renders at 1440px
**Then** it has an 80px outer margin, the `display-hero` (62px Newsreader) headline "Send one swing. Hear what a coach would tell you.", the `body-lg` text "Film one swing down the line. The coach names the fault, says how sure it is, and gives you one drill. Then you can ask it why.", a primary "Create account" (`/signup`), a secondary "Read the filming guide" (`/guide`, built in Epic 3) and the meta line "For golfers between +2 and 15 handicap. A practice tool, not for competitive rounds." (UX-DR44)
**And** to the right sits a non-interactive example-result card (720px) labelled "Example result", the only element on the site with the `shadow-hero` shadow. Its copy follows `mockups/01-landing.svg`: the coach line, "7% of body height" in mono teal at 0.86× with the pin `[3]`, the feel cue, the Evidence column with Address and Impact frames, and "confidence: high" as word + colour + bars. Its pretend composer and pins are not focusable and not announced as controls (UX-DR44, UX-DR3, UX-DR2)

**Given** the sections below the hero
**When** the page scrolls
**Then** in order, 120px apart on alternating paper and card bands, it shows: the legend "The coach talks. The evidence stays pinned." (coach / measured, pinned / "Dashed means inferred, not measured."); the film → send → read row headed "One swing fits inside a range session."; three fault tiles (Early extension, Loss of posture, Over the top with "Capped at medium confidence"), each with a static key-frame skeleton illustration, name, mono measurement and clay drill name; three honesty cards headed "When it can't tell, it says so." (Cannot analyse, No verified fault found with an "Unverified — confirm with a coach" card, a grounded refusal); and the ink closing band "Your coach is waiting for one swing." with a clay "Create account" CTA and the privacy line "Your clips are private. Each one stays in your swing library until you delete it." in ink-on-dark-2, with all copy as in `mockups/01-landing.svg` (UX-DR44)
**And** illustrations are static SVGs in `src/modules/landing/` drawn with the key-frame tokens (skeleton, no photos, no graph paper). Each has a text label, and purely decorative parts are `aria-hidden` (UX-DR44, UX-DR3)
**And** `[ASSUMPTION]` this example copy is static marketing illustration owned by the landing module. It is not coaching output, so the "coaching copy from `rules.yaml`" rule does not apply to it (AR-28)

**Given** the colour and line rules
**When** the landing is reviewed
**Then** teal appears only on measured values, pins and the ruler, clay only on the coach mark, the coach name, drill names and the CTAs, dashed lines only on inferred or unverified items, and there are no gradients, carousels, autoplaying media, score dials or badges (Story 1.3 scans pass) (UX-DR3, UX-DR50)

**Given** a 390px phone
**When** the landing renders
**Then** it follows the phone rules: one column with a 20px gutter, the example card stacked under the hero text, full-width 56px CTAs and no horizontal scroll. `[ASSUMPTION]` section gaps shrink on the phone, since the phone landing is not mocked (UX-DR44, NFR-5)
**And** text at 200% loses no content, tab order follows reading order, and the focus ring shows on header links and CTAs (UX-DR49)

**Given** a signed-in player opens `/`
**When** the page checks `/api/me`
**Then** they are redirected to `/swing/new` `[ASSUMPTION]`, and a signed-out visitor sees the landing without any flash of signed-in content (UX-DR45)

### Story 1.8: Delete my account

As a player who decides to stop,
I want to delete my account after seeing plainly what will be removed,
So that nothing of mine stays on the AIcoach server and my old sign-in stops working.

**Slice:** `backend/app/modules/identity/` (`DELETE /api/me`, `service.delete_account`, `service.lock_user`), `backend/tests/`; `frontend/src/modules/account/` (delete action and confirm sheet), `frontend/src/shared/ui/` (sheet from Story 1.6)
**Requirements:** FR-3 (account delete), AR-14, AR-25, AR-31, UX-DR40, UX-DR41 (account variant), UX-DR42, UX-DR43, UX-DR46, UX-DR49, AD-2, AD-8

**Acceptance Criteria:**

**Given** a signed-in player
**When** they call `DELETE /api/me` with `X-Requested-With: aicoach`
**Then** `identity.service.delete_account(session, user_id)` deletes their `users` row and commits, and the response is `204` with a `Set-Cookie` that clears the session cookie (FR-3, AR-25, AD-8)
**And** the service is built as "commit, then post-commit steps". It has none yet, because no player files exist in this epic, and Epic 3's upload story adds the `swings.service.purge_user_files(user_id)` call there. Child tables join the cascade in their own migrations (AR-14, cross-epic hand-off)
**And** account deletion is always allowed and has no in-progress guard (AD-8)
**And** a missing CSRF header returns `403 csrf_header_missing` and nothing is deleted; with no session it returns `401` (AR-22, AR-18)
**And** the log line carries the user ID, never the email (AR-31)

**Given** a deleted account
**When** its old cookie is used, or the old email and password are tried
**Then** the old cookie gets `401 session_invalid` and is cleared, and sign-in gets `401 invalid_credentials` (FR-3)
**And** the same email can create a new account afterwards, with a fresh consent `[ASSUMPTION]`

**Given** `identity.service.lock_user(session, user_id)`, the only per-user lock (AD-2)
**When** two transactions call it for the same user
**Then** it takes `SELECT … FROM users WHERE id = :user_id FOR UPDATE`, and a `pytest -m pg` test shows the second caller waits until the first commits. It is exported from `identity/service.py` for Epic 3's upload (AR-14)

**Given** a signed-in player on `/account`
**When** they activate the secondary "Delete account" (with the meta line "Removes every analysis, result, key frame and swing clip.")
**Then** the Story 1.6 bottom sheet opens with the title "Delete your account?", the consequences "This removes n analyses with their results and key frames, and n swing clips. It cannot be undone, and you will not be able to sign in again.", with both counts from `GET /api/me` (0 and 0 in this epic), a dark "Delete everything" and a secondary "Keep my account" (UX-DR41, UX-DR40, UX-DR43)
**And** `[ASSUMPTION]` singular forms are used for a count of 1 ("1 analysis", "1 swing clip")
**And** "Keep my account", Esc, a swipe down or a scrim tap closes the sheet, and focus returns to "Delete account" (UX-DR42, UX-DR49)

**Given** the player taps "Delete everything"
**When** the request is in flight
**Then** both actions are disabled and the sheet cannot be dismissed (`busy`) (UX-DR42)
**And** on `204` the query cache is cleared and the player lands signed out on the landing page `/` (UX-DR41)
**And** on a network error or a 5xx the sheet stays open with the inline message "Couldn't delete. Nothing was removed. Try again.", the actions are enabled again, and the account still exists (UX-DR41, UX-DR46)

**Given** the account page with the sheet
**When** it is used on a 390px phone and with the keyboard
**Then** the sheet's actions are full width with targets of at least 44px, tab order is title → consequences → "Delete everything" → "Keep my account", and the focus ring shows on each (UX-DR49, NFR-5)
**And** Vitest covers the sheet copy with counts 0 and 1, the busy state, the failure message and the redirect, and pytest covers the API cases above (AR-32)
