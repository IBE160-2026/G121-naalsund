---
title: 'Story 1.1: Scaffold AIcoach and serve it on the laptop and the phone with one command'
type: 'feature'
created: '2026-11-30'
status: 'done'
baseline_revision: '296e0094009f85a4824690b08b111c78d3e82ebe'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** `G121-naalsund/` holds only docs, `eval/labels.yaml` and a short README; there is no code, so no later story has a stack to build on and nothing can be served to a laptop or phone.

**Approach:** Greenfield scaffold per setup-guide §4–§6 and the spine's Structural Seed: a uv workspace backend (FastAPI app + `aicoach-engine` stub member) with settings, async DB, Alembic run at startup and `GET /api/health`; a create-next-app 16 frontend with shadcn, Vitest and Playwright config and a plain "AIcoach" placeholder page; Docker Compose (`db`, `backend`, `frontend`, `proxy`) + Caddyfile serving one origin on `0.0.0.0:8080`; `.env.example`, `.gitignore` and README run/dev/phone sections.

## Boundaries & Constraints

**Always:**
- Python 3.14, uv workspace: `backend/pyproject.toml` (app) with member `backend/engine` (package `aicoach-engine`, module `aicoach_engine`); `[tool.uv] exclude-dependencies = ["opencv-python", "opencv-contrib-python", "opencv-python-headless"]`; `uv.lock` and `package-lock.json` committed.
- Exact dependency lists from the Story 1.1 ACs (app, dev group, engine; frontend deps + dev deps incl. `jsdom`, `@testing-library/react`, `@testing-library/user-event`). TypeScript stays 5.x.
- The backend container runs exactly `uvicorn app.main:app --host 0.0.0.0 --port 8000` (never `--workers`); `alembic upgrade head` runs inside the app's startup (lifespan) before requests are served.
- `/api/health` lives in `app/modules/system/routes.py`, runs `SELECT 1`, returns `200 {"status": "ok"}`. FastAPI uses `openapi_url="/api/openapi.json"`, `docs_url="/api/docs"`, docs off when `APP_ENV=demo`.
- `.env.example` lists every variable of setup-guide §3 with the safe defaults in the AC, no secret, no `NEXT_PUBLIC_*`. Compose sets `APP_ENV=demo` for the backend.
- Logging: never log env values; never print or commit `.env`.

**Never:**
- No pose backend dependency (mediapipe/rtmlib/onnxruntime) — the week-1 spike adds it. No Alembic revisions. No auth, `/api/config`, CSRF, error envelope, design tokens (Stories 1.2+).
- Do not read, print, overwrite or commit `.env` (D3); do not edit `sprint-status.yaml`, `docs/prd/`, UX, brief or research; do not touch `eval/labels.yaml` or `EVAL_DATA_DIR` (D5).
- No `docker compose down -v`, no deleting volumes/images (D8, D12).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Health OK | `GET /api/health`, DB reachable | `200 {"status":"ok"}` | — |
| Health DB down | `GET /api/health`, DB unreachable | `503 {"status":"unavailable"}` (no stack trace, no URL in body/log) | exception caught in route |
| Settings defaults | no optional env set | settings load; optional vars (`JWT_SECRET`, `OPENROUTER_API_KEY`, `POSE_BACKEND`, `EVAL_DATA_DIR`, `DEV_LAN_ORIGIN`) empty strings | unknown env vars ignored (`extra="ignore"`) |
| pg tests without URL | `TEST_DATABASE_URL` unset, `pytest -m pg` | pg tests skipped with reason "TEST_DATABASE_URL not set" | — |

</intent-contract>

## Code Map

- `.gitignore` -- exists; already ignores `.env`, `node_modules/`, `.venv/`, `*.mp4/*.mov` except `samples/`, `.playwright-cli/`. Add `/data/`, `backend/models/*` + `!backend/models/MANIFEST.yaml`. Keep everything else.
- `README.md` -- exists (Norwegian group intro, 3 short lines + member list). Keep intro; add English "Run", "Dev", "Phone on the same Wi-Fi" sections (setup-guide §6.1–6.3 text, exact firewall command).
- `eval/labels.yaml` -- exists, read-only (D5). `eval/` already present, so no `.gitkeep` needed there.
- `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/setup-guide.md` §3 (env table), §4 (scaffold commands), §5 (compose/Caddy seed, copy literally), §6 (README text) -- the source for nearly every file here.
- `ARCHITECTURE-SPINE.md` "Structural Seed" -- source tree to mirror.
- No other code exists; nothing to reuse.

## Tasks & Acceptance

**Execution:**
- `backend/` -- `uv init backend --app --python 3.14`, `uv init backend/engine --package --name aicoach-engine`, then the `uv add` commands of setup-guide §4 minus the pose backend; app depends on `aicoach-engine` as workspace source; add `[tool.uv.workspace] members=["engine"]`, `exclude-dependencies`, pytest config (`asyncio_mode="auto"`, `markers=["pg: needs Postgres via TEST_DATABASE_URL"]`). Remove uv's generated `main.py`/hello stubs that do not fit the seed. -- AR-1.
- `backend/engine/src/aicoach_engine/__init__.py` (or flat `aicoach_engine/` per uv layout) -- empty stub with `__version__`; imports nothing. -- AD-1.
- `backend/app/main.py`, `backend/app/core/settings.py`, `backend/app/core/db.py`, `backend/app/modules/system/routes.py` (+ `__init__.py` files) -- FastAPI app with lifespan running `alembic upgrade head` (via `asyncio.to_thread(command.upgrade, cfg, "head")` so env.py's `asyncio.run` gets its own loop), pydantic-settings `Settings` (all §3 vars, `extra="ignore"`, optional ones default `""`), async engine/session factory from `DATABASE_URL`, health route. -- AR-25, AR-30.
- `backend/alembic.ini`, `backend/app/migrations/{env.py,script.py.mako,versions/.gitkeep}` -- async Alembic env reading URL from settings; no revisions. -- AR-30.
- `backend/models/MANIFEST.yaml` -- `models: []` with a comment that the spike fills it. -- AR-2.
- `backend/tests/conftest.py`, `backend/tests/test_health.py`, `backend/tests/test_pg.py`, `backend/tests/test_settings.py` -- health via httpx `AsyncClient(ASGITransport)` on a temp-file aiosqlite DB (run lifespan); a `pg`-marked health/`SELECT 1` test skipped without `TEST_DATABASE_URL`; settings-defaults test; DB-down → 503 test. -- AR-32.
- `backend/Dockerfile`, `backend/.dockerignore` -- `python:3.14-slim` (linux/amd64), apt `ffmpeg libegl1 libgles2`, uv copied from `ghcr.io/astral-sh/uv`, `uv sync --frozen --no-dev`, PATH to `.venv/bin`, CMD the uvicorn line. -- AR-3.
- `frontend/` -- `npx create-next-app@16 frontend --ts --tailwind --eslint --app --src-dir --use-npm --import-alias "@/*"` (non-interactive flags as needed, e.g. `--yes`/`--no-turbopack` only if prompted), `npx shadcn@4.23.0 init` choosing **Base UI** explicitly (non-interactive flags; result recorded in `components.json`), `npm i @tanstack/react-query zod`, `npm i -D openapi-typescript vitest @playwright/test jsdom @testing-library/react @testing-library/user-event` (+ `@vitejs/plugin-react` if needed). -- AR-1, AR-32.
- `frontend/next.config.ts` -- `output: "standalone"`, `allowedDevOrigins: process.env.DEV_LAN_ORIGIN ? [process.env.DEV_LAN_ORIGIN] : []`. -- AD-25.
- `frontend/src/app/page.tsx` (+ trim `layout.tsx`/`globals.css` boilerplate) -- plain placeholder: `<main><h1>AIcoach</h1></main>`, title "AIcoach"; no remote fonts/images (drop `next/font/google` Geist import so build works offline). -- AC placeholder.
- `frontend/src/modules/.gitkeep`, `frontend/src/shared/{ui,layout,api}/.gitkeep` (shadcn may put `utils` in `src/lib`; keep what shadcn needs) -- seed tree.
- `frontend/vitest.config.ts`, `frontend/src/app/page.test.tsx`, `frontend/playwright.config.ts`, `package.json` scripts `test` = `vitest run`, `test:e2e` = `playwright test` -- one passing jsdom smoke test rendering the placeholder; Playwright config with `testDir: "e2e"` and no tests (`--pass-with-no-tests` in script). -- AR-32.
- `frontend/Dockerfile`, `frontend/.dockerignore` -- multi-stage `node:26-alpine`, `npm ci`, `next build`, run `node server.js` from `.next/standalone` on port 3000, `HOSTNAME=0.0.0.0`. -- AR-3.
- `docker-compose.yml`, `Caddyfile` -- per setup-guide §5 (db healthcheck, pgdata on `/var/lib/postgresql`, `127.0.0.1:5432:5432`, backend `env_file: .env` + `environment: APP_ENV: demo`, volumes incl. `:ro` mounts, `depends_on` healthy db, `platform: linux/amd64` on built services, proxy `0.0.0.0:${HTTP_PORT:-8080}:8080` with upstream env defaults `backend:8000`/`frontend:3000`). -- AR-3, AD-3.
- `.env.example` -- every §3 variable with AC defaults (`DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@db:5432/aicoach`, `DATA_DIR=/data`, `MODELS_DIR=/app/models`, `OPENROUTER_MODEL=` empty with comment "chosen at P2 start (Story 6.1)"), short comments. -- AR-4.
- `config/.gitkeep`, `samples/.gitkeep` -- seed folders.
- `.gitignore`, `README.md` -- as in Code Map.

**Acceptance Criteria:**
- Given the scaffold, when `uv run pytest` runs in `backend/`, then all tests pass and the `pg` test is skipped with a clear reason.
- Given the scaffold, when `uv run python -c "import aicoach_engine"` runs in `backend/`, then it succeeds and `aicoach_engine` imports no app/web/DB/LLM module.
- Given the frontend, when `npm test` and `npm run build` and `npm run lint` run in `frontend/`, then all succeed and `npx tsc --version` reports 5.x.
- Given the root `.gitignore`, when `git check-ignore` runs on `.env data/x.bin clip.mp4 clip.mov backend/models/pose.task frontend/node_modules/x backend/.venv/x`, then all are ignored and `samples/ee-01.mp4`, `backend/models/MANIFEST.yaml` are not; `git ls-files "*.mp4" "*.mov"` is empty.
- Given a fresh clone with `.env` copied from `.env.example` (no edits), when `docker compose -p aicoach-s11 up --build -d` runs, then all four services start, the backend logs show Alembic ran before Uvicorn served, `http://localhost:8080/` shows "AIcoach" and `http://localhost:8080/api/health` returns `200 {"status":"ok"}`.
- Given the README, when read, then it has "Run", "Dev" and "Phone on the same Wi-Fi" sections with the commands of setup-guide §6.1–6.3 including the exact `New-NetFirewallRule …` line, `DATA_DIR` outside the repo, `host.docker.internal` upstreams and `DEV_LAN_ORIGIN`.

## Spec Change Log

## Review Triage Log

### 2026-11-30 — Review pass
- verdicts: 39 findings — high 0, medium 7, low 24, false 7, maybe-false 1
- findings:
  - `[medium]` `[patch]` (blind) Dev values in the shared `.env` (localhost DATABASE_URL, D:/ DATA_DIR) break a later full-stack run — compose backend now sets `DATABASE_URL` (from POSTGRES_* @db) and `DATA_DIR=/data` under `environment:`.
  - `[medium]` `[patch]` (blind) `DEV_LAN_ORIGIN` in the repo-root `.env` never reaches `next dev` (Next reads only `frontend/.env*`) — `next.config.ts` now reads that one key from `../.env` (env var wins, missing file → empty); checked with Next's config loader.
  - `[low]` `[patch]` (blind) README Dev commands can't run as one line and miss `npm install` — split into three terminals, `npm install` added.
  - `[low]` `[reject]` (blind) Caddy 300MB hardcoded vs configurable `MAX_UPLOAD_MB` — the story AC prescribes the literal `max_size 300MB`; drift only if someone edits the default; fix adds proxy env plumbing.
  - `[medium]` `[patch]` (blind) DB-down test does not check logs for leaked URL/traceback — `caplog` assertions added (no `secretpw`, `127.0.0.1`, `nobody`, `Traceback`).
  - `[low]` `[reject]` (blind) `pg` tests run against the Compose `db` — the story AC explicitly says `pytest -m pg` runs against the Compose `db`; no tables exist yet.
  - `[low]` `[patch]` (blind) `APP_ENV`/`LLM_MODE` plain `str`, a typo keeps docs on — typed as `Literal` with a ValidationError test.
  - `[low]` `[patch]` (blind) engine isolation test lists too few modules; import-linter contract missing — FORBIDDEN extended; import-linter contracts belong to Story 1.2 ("enforced slice boundaries").
  - `[low]` `[reject]` (blind) no `restart:`/backend healthcheck/proxy depends_on — db health gates the backend; Caddy recovers once upstreams are up; a restart policy would auto-start containers on the author's laptop.
  - `[low]` `[reject]` (blind) backend container runs as root — LAN-only MVP; a non-root user needs volume ownership work, not trivial.
  - `[low]` `[reject]` (blind) health has no connect timeout — a blackholed DB is unlikely on a local compose network; refused connections already give 503.
  - `[maybe-false]` `[reject]` (blind) `cacheComponents`/`partialPrefetching`/turbopack CSS rule not in spec — implementer reports they come from the mandated `create-next-app@16` template; settle by diffing against a fresh template; if true it is only low.
  - `[false]` `[reject]` (blind) `uv.lock`/`package-lock.json` missing from the diff — the lockfiles were deliberately excluded from the review diff file; both exist and are committed with the story.
  - `[medium]` `[patch]` (verification-gap) `.env` file precedence (`ENV_FILES`) untested — test added: second file overrides first, env var overrides both, `ENV_FILES[0].parent` holds `docker-compose.yml`.
  - `[medium]` `[patch]` (verification-gap) 503 path log hygiene untested — same fix as the caplog row above.
  - `[false]` `[reject]` (intent) phone reachability not demonstrated — the story AC itself makes the phone check manual; recorded under Manual checks pending (D2).
  - `[false]` `[reject]` (intent) Compose/Caddy/Postgres path has no committed test — verified by the fresh-copy `docker compose up --build` run in Verification (re-run after patches).
  - `[false]` `[reject]` (intent) "one command" needs `copy .env.example .env` — the AC's precondition is a fresh clone with `.env` copied; after the patch compose also starts with no `.env`.
  - `[false]` `[reject]` (intent) placeholder only tested in jsdom — the browser check loads the served page through Caddy on :8080.
  - `[low]` `[reject]` (intent) engine isolation checked at runtime, not statically — static import-linter contracts are Story 1.2's scope.
  - `[false]` `[reject]` (intent) lockfiles not committed — excluded from the review diff only; committed with the story.
  - `[low]` `[patch]` (intent) `OPENROUTER_MODEL` empty default not asserted — assertion added.
  - `[low]` `[patch]` (edge) compose aborts when `.env` is missing — `env_file` now `required: false`.
  - `[medium]` `[patch]` (edge) dev `.env` values break the full-stack backend — same compose fix as the first row.
  - `[low]` `[patch]` (edge) edited POSTGRES_* without DATABASE_URL breaks auth — compose builds DATABASE_URL from POSTGRES_*.
  - `[low]` `[reject]` (edge) no restart policy — see the restart row above.
  - `[medium]` `[patch]` (edge) `DEV_LAN_ORIGIN` only in root `.env` never reaches Next — same next.config fix as above.
  - `[low]` `[reject]` (edge) `DEV_LAN_ORIGIN` with scheme/port/list — README and setup-guide specify a bare IP.
  - `[low]` `[reject]` (edge) empty int/bool in `.env` raises at startup — `.env.example` has no empty numeric values; failing loudly is acceptable.
  - `[low]` `[patch]` (edge) `APP_ENV` typo accepted — same Literal fix as above.
  - `[low]` `[reject]` (edge) relative `RULES_PATH` resolved from cwd in dev — nothing reads it until Story 2.2, which owns the loader.
  - `[low]` `[reject]` (edge) health hangs on a blackholed DB — see the timeout row above.
  - `[low]` `[patch]` (edge) engine not disposed when lifespan raises — `try/finally` around `yield`.
  - `[low]` `[reject]` (edge) `%` in BACKEND_DIR breaks ConfigParser — unlikely path; not seen on the target laptop.
  - `[false]` `[reject]` (edge) bare `/api` routed to the frontend — no endpoint lives at bare `/api`; it 404s either way.
  - `[low]` `[reject]` (edge) Caddy/backend upload limit drift — see the Caddy row above.
  - `[low]` `[patch]` (edge) `pg_client` raises KeyError without the marker — now `pytest.skip("TEST_DATABASE_URL not set")`.
  - `[low]` `[patch]` (edge) defaults test depends on the shell env — `clean_env` deletes every `Settings.model_fields` name.
  - `[low]` `[patch]` (edge) FORBIDDEN misses HTTP/LLM libs — extended (same fix as the engine row above).

## Design Notes

- **Alembic at startup inside the app**, not in the compose command, because the AC fixes the command to the single uvicorn line. `env.py` uses `asyncio.run(...)`; calling `command.upgrade` from the lifespan via `asyncio.to_thread` avoids "event loop already running".
- **shadcn base = Base UI** (the CLI default, picked explicitly so `components.json` records it). D1: no further decision needed.
- **Model fetch at image build** is a no-op until the spike fills `MANIFEST.yaml`; the Dockerfile only copies `models/` so `MODELS_DIR=/app/models` exists.
- **Verification uses a fresh clone** in the scratchpad with `.env` copied from `.env.example`, under compose project `aicoach-s11`, so the author's `.env` is never read and the author's volumes are untouched (D3, D8). Stop it with `docker compose -p aicoach-s11 stop` afterwards; list the leftover containers/volumes in Manual checks.
- **Browser check (D12):** 1.1 is a scaffold story (D12 formally starts at 1.2) but serves a user-visible page, so a light check is done: open `http://localhost:8080/` at 1344×900 and 390×844, confirm "AIcoach" and no console errors, open `/api/health`; 1–2 screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/1-1-scaffold-aicoach-and-serve-it-on-the-laptop-and-the-phone-wi/`.

## Verification

**Commands:**
- `cd backend; uv run pytest` -- expected: passed, pg skipped with reason.
- `cd frontend; npm test; npm run lint; npm run build` -- expected: all exit 0.
- `git check-ignore -v …` (list in AC) -- expected: listed paths ignored, the two exceptions not.
- Fresh clone + `copy .env.example .env` + `docker compose -p aicoach-s11 up --build -d`, then `curl -s http://localhost:8080/api/health` and `curl -s http://localhost:8080/` -- expected: `{"status":"ok"}` and HTML containing "AIcoach".
- `playwright-cli -s=1-1-scaffold open http://localhost:8080/` + `snapshot`, `resize 390 844`, `console`, screenshots -- expected: heading "AIcoach", no console errors.

**Manual checks (D2):**
- Phone on the same Wi-Fi opens `http://<laptop-ip>:8080` and `/api/health` (needs firewall rule + Private profile).
- Dev mode with `DEV_LAN_ORIGIN` set: phone loads `npm run dev` assets through Caddy.

**Verification result (2026-11-30):**
- `uv run pytest -rs`: 9 passed, 1 skipped (`TEST_DATABASE_URL not set`). With `TEST_DATABASE_URL` pointing at the Compose `db`, `uv run pytest -m pg`: 1 passed.
- `uv run python -c "import aicoach_engine"` succeeds; a test asserts no `app`/fastapi/sqlalchemy/httpx/pydantic_ai/asyncpg module is loaded by it.
- Frontend: `npm test` (1 passed), `npm run lint`, `npm run build` (standalone output), `npx tsc --noEmit` all exit 0; `npx tsc --version` = 5.9.3; `npm run test:e2e` passes with no tests.
- `git check-ignore`: all seven paths ignored; `samples/ee-01.mp4` and `backend/models/MANIFEST.yaml` not ignored; no `*.mp4`/`*.mov` tracked.
- Fresh clone (HEAD + working-tree changes) in the scratchpad, `.env` copied from `.env.example`, `docker compose -p aicoach-s11 up --build -d`: all four services up; backend log shows `event=migrations_start` → Alembic `Context impl PostgresqlImpl` → `event=migrations_done` → `Application startup complete` → `Uvicorn running`. `/api/health` → `200 {"status":"ok"}`, `/` → `<title>AIcoach</title>` + `<h1>AIcoach</h1>`, `/api/docs` → 404 (APP_ENV=demo).
- playwright-cli at 1344×900 and 390×844: heading "AIcoach", 0 console errors/warnings, `/api/health` shows `{"status":"ok"}`. Screenshots: `screenshots/1-1-scaffold-aicoach-and-serve-it-on-the-laptop-and-the-phone-wi/desktop-1344.png`, `phone-390.png`.

**Manual checks pending:**
- Phone on the same Wi-Fi (`http://<laptop-ip>:8080` and `/api/health`) — needs a real phone, firewall rule and Private profile.
- Dev mode with `DEV_LAN_ORIGIN` on the phone — needs a real phone.
- Leftovers from verification (stopped, not deleted, per D8): compose project `aicoach-s11` containers, volumes `aicoach-s11_data` and `aicoach-s11_pgdata`, images `aicoach-s11-backend:latest` / `aicoach-s11-frontend:latest`, and the copies `clone-s11` and `clone-s11b` in the session scratchpad (temporary; the author may remove them).

**Implementation notes:**
- `@vitejs/plugin-react` was not added: its current release peers on `@babel/core` 8 and fails to resolve; Vitest 5 compiles JSX itself (`oxc.jsx.runtime: "automatic"`).
- `@types/node` raised from `^20` to `^26` (create-next-app default) because Vitest 5 peers on `@types/node >=22`; Node 26 is the runtime anyway.
- shadcn init: `--base base --preset nova` → `components.json` `"style": "base-nova"` (Base UI). It adds `src/lib/utils.ts` (via the `cn` package) and `@base-ui/react`.
- Engine uses uv's `src/` layout (`backend/engine/src/aicoach_engine/`).
- Settings read the repo-root `.env` and then `backend/.env` (real env vars win), so dev from `backend/` picks up the root `.env`. Docs (`/api/docs`) are off when `APP_ENV=demo`; `/api/openapi.json` stays on.
- The proxy gets `extra_hosts: host.docker.internal:host-gateway` so the dev upstreams also work on Linux Docker.

**Re-verification after review patches (2026-11-30):**
- `uv run pytest -rs`: 11 passed, 1 skipped (`TEST_DATABASE_URL not set`). Frontend `npm test` (1 passed), `npm run lint`, `npm run build` exit 0.
- Fresh copy of the patched tree (`clone-s11b`, `.env` copied from `.env.example`), `docker compose -p aicoach-s11 up --build -d`: four services up; backend log `event=migrations_start` → `event=migrations_done` → `Application startup complete` → `Uvicorn running`; container command is exactly `uvicorn app.main:app --host 0.0.0.0 --port 8000`. `GET :8080/api/health` → `200 {"status":"ok"}`, `/` → `<h1>AIcoach</h1>`, `/api/docs` → 404 (demo). Stack stopped afterwards (`docker compose -p aicoach-s11 stop`).
- Browser check (playwright-cli, session `1-1-scaffold`): page title and heading "AIcoach" at 1344×900 and 390×844, console 0 errors / 0 warnings, `/api/health` shows `{"status":"ok"}`. Screenshots: [desktop-1344.png](screenshots/1-1-scaffold-aicoach-and-serve-it-on-the-laptop-and-the-phone-wi/desktop-1344.png), [phone-390.png](screenshots/1-1-scaffold-aicoach-and-serve-it-on-the-laptop-and-the-phone-wi/phone-390.png).

## Auto Run Result

Status: done
Blocking condition: none

**Summary:** Greenfield scaffold of AIcoach: uv workspace backend (FastAPI app on Python 3.14 + `aicoach-engine` stub), settings for every setup-guide §3 variable, async DB, Alembic upgrade at startup, `GET /api/health`; Next 16 frontend (TS 5.9, Tailwind 4, shadcn on Base UI, TanStack Query, zod, Vitest, Playwright config) with an "AIcoach" placeholder; Docker Compose (`db`, `backend`, `frontend`, `proxy`) + Caddyfile serving one origin on `0.0.0.0:8080`; `.env.example`, `.gitignore` additions and README Run / Dev / Phone sections.

**Files changed:**
- `.env.example` -- every §3 variable with safe defaults, no secrets, no `NEXT_PUBLIC_*`.
- `.gitignore` -- `/data/`, `backend/models/*` except `MANIFEST.yaml`.
- `Caddyfile`, `docker-compose.yml` -- one origin on :8080; backend forces DB URL and `/data` from Compose, `.env` optional.
- `README.md` -- Run, Dev (three terminals) and Phone on the same Wi-Fi sections.
- `backend/` -- `pyproject.toml`/`uv.lock` workspace, `Dockerfile`, `alembic.ini`, `app/main.py`, `app/core/{settings,db}.py`, `app/migrations/`, `app/modules/system/routes.py`, `engine/` stub, `models/MANIFEST.yaml`, `tests/` (health, 503, Alembic ran, docs on/off, settings defaults/precedence/literals, engine isolation, pg).
- `frontend/` -- create-next-app + shadcn scaffold, `next.config.ts` (standalone, `allowedDevOrigins` from `DEV_LAN_ORIGIN` incl. repo-root `.env`), placeholder page + Vitest smoke test, `playwright.config.ts`, `Dockerfile`, seed folders.
- `config/`, `samples/` -- `.gitkeep`.
- `docs/_bmad-output/implementation-artifacts/epic-1-context.md`, this spec, screenshots, `manual-checks.md`.

**Review findings:** 39 findings (high 0, medium 7, low 24, false 7, maybe-false 1). Patches applied: 21 rows in 13 fixes (compose env override + optional `.env`, `DEV_LAN_ORIGIN` from root `.env`, README terminals, HTTP_PORT comment, `Literal` settings, lifespan `try/finally`, caplog log-hygiene test, env-file precedence test, clean-env defaults test, `OPENROUTER_MODEL` assert, wider engine FORBIDDEN list, `pg_client` skip, `env_file required: false`). Deferred: none. Rejected: 18 (reasons in the Review Triage Log: AC-prescribed literals, manual-by-AC phone check, Story 1.2/2.2 scope, unlikely low-value edge cases, false claims).

**Follow-up review recommendation:** true — 4 medium entries were patched (compose env override, `DEV_LAN_ORIGIN` reader, log-hygiene test, env-file precedence test). Named unverified risk: the new `next.config.ts` reader of the repo-root `.env` is verified only with Next's config loader, never with `npm run dev` serving a real phone through Caddy. Patched counts by verdict: high 0, medium 4 entries, low 9 entries.

**Residual risks:** phone reachability and dev-mode phone assets are manual checks (D2); `/api/openapi.json` stays reachable in demo (only `/api/docs` is off, as the AC requires); create-next-app's `cacheComponents`/`partialPrefetching` settings were kept as generated and may matter for Stories 1.2+.
