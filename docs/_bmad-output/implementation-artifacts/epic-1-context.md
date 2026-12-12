# Epic 1 Context: Sign up and sign in, on the laptop and the phone

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A visitor can open AIcoach from a phone or laptop on the same Wi-Fi, read an honest landing page, create an account with the one library consent, sign in, sign out and delete the (still empty) account. The epic also lays the shared base every later slice builds on: the scaffold and one-command `docker compose up` behind one origin on port 8080, the typed API contract and error envelope, `/api/config`, cookie auth with CSRF, deny-by-default protected routes, design tokens and self-hosted fonts, the app shell and the not-found page. Getting these patterns right here keeps every later epic consistent.

## Stories

- Story 1.1: Scaffold AIcoach and serve it on the laptop and the phone with one command (done)
- Story 1.2: One API contract, runtime config, CSRF protection and enforced slice boundaries
- Story 1.3: Design tokens, self-hosted fonts, coach mark and buttons
- Story 1.4: Create an account with the library consent
- Story 1.5: Sign in and reach my protected pages
- Story 1.6: Signed-in app shell, account page and sign out
- Story 1.7: Landing page that explains AIcoach honestly
- Story 1.8: Delete my account

## Requirements & Constraints

- Account: email + password, sign-up only after ticking the library consent (unticked by default). Sign-up states what is stored (clips, results, key frames, chats) and that everything can be deleted. Duplicate email refused clearly. Passwords never stored in plain text.
- Upload, results, library, history and chat require sign-in; a player only ever sees their own data. Another player's item returns "not found", never the data.
- Account deletion removes everything and stops sign-in; always allowed.
- Runs on the laptop; a phone on the same Wi-Fi must reach it over plain HTTP. Fonts must render on a phone with no internet.
- Works on a phone browser: no horizontal scroll at 390px, touch targets at least 44×44px, WCAG 2.2 AA floor (visible focus ring, tab order = reading order, 200% text without loss, reduced motion respected).
- English-only UI. Light theme only.
- Secrets only in git-ignored `.env`; `.env.example` complete with safe defaults and no secrets; no `NEXT_PUBLIC_*` variables; clips never committed.
- Never log emails, passwords, cookies, request bodies or secrets; log user IDs and outcome codes.
- Examiner path must work with no keys (mock mode); the app never fails because `OPENROUTER_API_KEY` is missing.
- Run-wide rules: tests run in mock mode; manual checks (phone on Wi-Fi, 200% text, visual sign-off) are recorded as pending in the spec and `manual-checks.md` and never block; every user-facing story from 1.2 on is also checked in a real browser with `playwright-cli` (desktop 1344×900 and phone 390×844), with 1-3 screenshots under `implementation-artifacts/screenshots/<story-key>/`. All `[ASSUMPTION]` tags and story copy are accepted as written. Branch for 1.2-1.8 is `epic-1` (stacked on `epic-2`); never push to `main`, never merge.

## Technical Decisions

- **Stack:** FastAPI on Python 3.14 (uv workspace, engine as separate pure package), SQLAlchemy async + asyncpg, Alembic, Postgres 18; Next 16 App Router, TS 5.x, Tailwind v4, shadcn (Base UI), TanStack Query, zod. Caddy routes `/api/*` to backend, everything else to frontend on one origin. Backend runs exactly one Uvicorn process and `alembic upgrade head` at startup.
- **Vertical slices:** backend `app/modules/identity/` (owns `users`) and `app/modules/system/`; shared `app/core/` (settings, db, security, auth, csrf, errors, logging). Frontend `src/modules/{identity,landing,account}`, shared `src/shared/{ui,layout,api}`. A slice imports another only via its `service.py` / `index.ts`; `core` and `shared` never import slices; `src/app/` is the only composition root. Enforced by import-linter (run from pytest) and ESLint boundary rules (run by `npm test` = `eslint . && vitest run`); each new slice adds itself to the contracts.
- **Error envelope:** every `/api` failure is `{"error": {"code", "message"}}`, codes from one list in `app/core/errors.py`. Not yours → 404 `not_found`; auth failures 401; validation 422.
- **API contract:** named Pydantic response models only; `uv run python -m app.export_openapi` writes committed `frontend/openapi.json`; `npm run gen:api` generates committed `src/shared/api/schema.d.ts`; a test fails on a stale schema; hand-written domain types fail lint. All frontend calls go through `src/shared/api/client.ts` (same-origin, `credentials: "same-origin"`, typed `ApiError`), query keys in `queryKeys.ts`. No server actions, no route handlers.
- **CSRF:** one middleware requires `X-Requested-With: aicoach` on every non-GET/HEAD `/api` request (auth included), refusing with 403 before routing.
- **Sessions:** HS256 JWT (`sub` = user ID, 30 days) in an `httpOnly`, `SameSite=Lax`, `Path=/` cookie; `Secure` only over HTTPS. Empty `JWT_SECRET` → generated once and persisted under `DATA_DIR/system/`; known default values refused at startup.
- **Users table:** UUIDv4 IDs from the backend; email trimmed + lowercased with unique index; bcrypt hash; consent version + accepted-at stored on the row. Passwords 8-72 UTF-8 bytes, checked before bcrypt. Concurrent sign-up uses `INSERT … ON CONFLICT DO NOTHING RETURNING`; never `rollback()` the shared session.
- **Access:** deny-by-default: every `/api` route depends on `current_user` except signup, signin, config, health and the OpenAPI/docs routes (a test walks the routes). `current_user` reloads the user row on every request; missing row → 401 `session_invalid` and the cookie is cleared. Repo functions take the owner key as a required argument.
- **Runtime config:** public `GET /api/config` returns only fields whose feature exists (`mock_mode` now, `consent {version, text}` from Story 1.4). Mock mode = `LLM_MODE=mock` or empty key.
- **Account deletion:** `identity.service.delete_account` commits the `users` delete then runs post-commit steps (Epic 3 adds `swings.service.purge_user_files`); child rows go by `ON DELETE CASCADE`. `identity.service.lock_user` (`SELECT … FOR UPDATE`) is the only per-user lock and is exported for Epic 3's upload.
- **Database & tests:** one Alembic revision per story, exactly one head, upgrade/downgrade/upgrade tested on Postgres (`pytest -m pg` via `TEST_DATABASE_URL`); API tests on SQLite/aiosqlite with `PRAGMA foreign_keys=ON`; `JSON().with_variant(JSONB, "postgresql")` for JSON columns. `tests/conftest.py` provides a `player_client` factory for two-player isolation tests.
- **Conventions:** snake_case JSON, UTC ISO 8601 with `Z`; logs are plain `key=value` lines to stdout (method, path, status, duration_ms). FastAPI serves `/api/openapi.json` and `/api/docs` (docs off when `APP_ENV=demo`).

## UX & Interaction Patterns

- **Look:** "calm lesson notebook". Every DESIGN.md token lives in the Tailwind v4 `@theme` (a test compares them). Paper/paper-2/card + 1px hairline for depth; no shadows except the landing hero card, no gradients, no red fills, no raw hex. Teal only for measured values; clay only for the coach and the one primary CTA per screen. Newsreader / Figtree / IBM Plex Mono via `next/font` (self-hosted), minimum 12px.
- **Buttons:** primary clay (52px, 56px on phone), disabled primary paper-2, secondary card with 1.4px ink border, dark ink 44px ("New swing", destructive confirmations).
- **Forms:** label above input; errors only on submit, shown as the shared inline message under the field (one line, small ×), cleared on change. Never modals or banners. Consent checkbox is native, 22px with a 44px hit area, label text served by `/api/config`; "Create account" is disabled until it is ticked.
- **Loading/errors:** dashed placeholders in the final layout, never spinners; load failure "Couldn't load this. Try again."; network failure "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop."
- **Shell:** ≥1344px rail (232) + thread (640) + empty Evidence slot (408); 1024-1343 no third column; 768-1023 rail becomes the ≡ menu sheet; <768 phone top bar (≡ or back chevron, title + meta, right slot), 20px gutter, actions in the bottom third. Rail: wordmark, dark "New swing", recent-swings slot, Swing library · Filming guide · Account, "Mock mode" footer when mock mode is on.
- **Bottom sheet:** shared, one level only (never stacked); focus trapped and returned; Esc / swipe / scrim closes unless busy.
- **Routing:** protected URL while signed out → `/signin?next=…` (same-origin paths only) → back to it; default landing after auth is `/swing/new`; signed-in visits to `/`, `/signin`, `/signup` redirect to `/swing/new`; unknown or not-yours → "This analysis doesn't exist or isn't yours." with HTTP 404.
- **Banned:** autoplay, carousels, score dials, badges, swipe-only or hover-only actions, the words "Save"/"Saved" (source scans enforce some of this).

## Cross-Story Dependencies

- Story 1.1 (done) is the base; Epic 2 was built before 1.2-1.8 on the stacked branch.
- 1.2 (contract, CSRF, config, lint boundaries) precedes all others; 1.3 tokens/buttons precede every page story.
- 1.4 creates `users`, the session cookie, input/checkbox/inline-message primitives and the `/swing/new` placeholder; 1.5 needs it for sign-in, `current_user`, `/api/me`, the protected layout and not-found view.
- 1.6 builds the shell and the shared Sheet that 1.8 reuses for the delete confirmation; 1.7 builds the landing header that Epic 3's public filming guide reuses.
- Hand-offs to later epics: Epic 3 wires `purge_user_files` into `delete_account`, uses `lock_user`, wires `/api/me` counts, and adds config fields (limits, `guide_steps`, `chat_enabled`); Epic 5 fills the rail's recent swings, the wordmark target, `/library` and the Account "Your analyses" list. Links to `/library` and `/guide` show the not-found view until those slices exist.
