# Epic 1 Context: Sign up and sign in, on the laptop and the phone

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

A visitor can open AIcoach from a laptop or a phone on the same Wi-Fi, read an honest landing page, create an account after ticking the one library consent, sign in, sign out and delete the (still empty) account. The epic also lays the shared base every later slice builds on: the greenfield scaffold served by one `docker compose up` on port 8080, the typed API contract and error envelope, `/api/config`, cookie auth with CSRF, deny-by-default protected routes, design tokens and self-hosted fonts, the app shell and the not-found page. If this base is wrong, every later epic inherits the mistake.

## Stories

- Story 1.1: Scaffold AIcoach and serve it on the laptop and the phone with one command
- Story 1.2: Give the API one contract, a runtime config, CSRF protection and enforced slice boundaries
- Story 1.3: Make AIcoach look like itself: design tokens, self-hosted fonts, coach mark and buttons
- Story 1.4: Create an account with the library consent
- Story 1.5: Sign in and reach my protected pages
- Story 1.6: Find my way around: the signed-in app shell, my account page and sign out
- Story 1.7: Land on a page that explains AIcoach honestly before I sign up
- Story 1.8: Delete my account

## Requirements & Constraints

- **Accounts:** email + password. No account can be created without the library consent, which is unticked by default. Sign-up states what is stored (clips, results, key frames, chat) and that all of it can be deleted. An email already in use is refused with a clear message. Passwords are only stored as bcrypt hashes. Upload, results, library and chat require sign-in.
- **Isolation:** a player sees only their own data. Another player's item returns "not found" (404), never the data. Epic 1 sets up the pattern that later slices follow.
- **Account delete:** removes everything, and the old cookie and credentials stop working. It is always allowed.
- **Runs locally:** the stack runs on the laptop, and a phone on the same Wi-Fi uses it over plain HTTP. Fonts must render with no internet. Examiners must be able to run it with no paid keys (mock mode).
- **Phone and accessibility:** works at 390px with no horizontal scroll and touch targets of at least 44×44px. Tab order follows reading order, a visible focus ring is shown, reduced motion is respected and text can scale to 200% without loss (WCAG 2.2 AA). UI is English only.
- **Repo hygiene:** `.env` is git-ignored and `.env.example` holds safe defaults, no secrets and no `NEXT_PUBLIC_*`. No `.mp4`/`.mov` files outside `samples/`.
- **Logging:** plain `key=value` lines to stdout. Never log emails, passwords, cookies, headers, request bodies or the JWT secret.
- **Build-run rules:** every `[ASSUMPTION]` in the story ACs is accepted as decided. Checks that need a person (a real phone, 200% text) are implemented as far as code allows and recorded under "Manual checks pending" and in `implementation-artifacts/manual-checks.md`. They never block a story. Every user-facing story from 1.2 on also needs a real-browser check with `playwright-cli` against the running app (desktop 1344×900 and phone 390×844, `LLM_MODE=mock`), with 1–3 screenshots saved to `implementation-artifacts/screenshots/<story-key>/`. Afterwards, stop the services with `docker compose stop` and never delete volumes. Never read or overwrite `.env`; only append to it.

## Technical Decisions

- **Stack:** a uv workspace on Python 3.14 (FastAPI, async SQLAlchemy + asyncpg, Alembic, pydantic-settings, PyJWT, bcrypt), with the engine as a separate member package `aicoach-engine`. Next 16 App Router with TS 5.x, Tailwind v4, shadcn@4.23.0, TanStack Query and zod. Tests use pytest (httpx ASGI client on SQLite/aiosqlite, plus a `pg` marker for Postgres-only tests), Vitest (jsdom) and a configured Playwright with no tests yet.
- **One origin:** Compose runs `db` (postgres:18, bound to 127.0.0.1), `backend` (one uvicorn process, never `--workers`; it runs `alembic upgrade head` at startup), `frontend` (Next standalone) and `proxy` (Caddy 2.11 on `0.0.0.0:8080`, `/api/*` to the backend with a 300MB body limit, everything else to the frontend). In dev, only `db` and `proxy` run in Docker, and the host processes are reached through `BACKEND_UPSTREAM`/`FRONTEND_UPSTREAM`. `DEV_LAN_ORIGIN` feeds `allowedDevOrigins`.
- **Vertical slices:** the backend slices are `app/modules/identity` (owns `users`) and `app/modules/system`, with shared code in `app/core`. The frontend slices are `src/modules/{identity,landing,account}`, with shared code in `src/shared/{ui,layout,api}`. A slice imports another only through `service.py` or `index.ts`. Shared code never imports a slice, and `src/app/(app)/layout.tsx` is the only place that composes slice content. The engine must not import `app`, web, DB or LLM libraries. These rules are enforced by import-linter (run inside pytest) and by ESLint rules run by `npm test`.
- **API contract:** every response is a named Pydantic model. The errors are always `{"error": {"code", "message"}}`, with codes from one list in `app/core/errors.py`. `app.export_openapi` writes the committed `frontend/openapi.json`, and `npm run gen:api` generates `schema.d.ts`. A test fails when the committed schema is stale. Hand-written domain types fail lint. Docs are at `/api/docs` (off when `APP_ENV=demo`).
- **Frontend is UI only:** no route handlers, no server actions and no `process.env.NEXT_PUBLIC_*`. All data goes through `src/shared/api/client.ts`: same-origin, credentials sent, the CSRF header on every non-GET/HEAD request, and errors parsed into a typed `ApiError`.
- **Sessions and CSRF:** an HS256 JWT (`sub` = user ID, 30 days) in an `httpOnly`, `SameSite=Lax` cookie, marked `Secure` only over HTTPS. When `JWT_SECRET` is empty, a secret is generated once and kept in `DATA_DIR/system/`. Known default secrets are refused at startup. Middleware refuses any non-GET/HEAD `/api` request without `X-Requested-With: aicoach` with a 403 before routing.
- **Identity rules:** emails are trimmed and lowercased, with a unique index. Passwords must be 8–72 UTF-8 bytes, checked before bcrypt runs. The consent `{version, text}` is defined once in the backend and served by `/api/config`. Sign-up must post the current version, and the version and timestamp are stored on the user. Inserts use `ON CONFLICT DO NOTHING`, and the code never calls `rollback()` on the shared session.
- **Auth guard:** every `/api` route is protected by default through `current_user`, except signup, signin, config and health. A test walks all routes to check this. The user row is loaded on every request. A token whose user no longer exists gets `401 session_invalid`, and the cookie is cleared. Repo functions take the owner key as a required argument. `identity.service.lock_user` (`SELECT … FOR UPDATE`) is the only per-user lock.
- **Data conventions:** backend-generated UUIDv4 IDs, UTC ISO 8601 with `Z`, snake_case JSON, one Alembic revision per story (exactly one head), `JSON().with_variant(JSONB, "postgresql")`, and SQLite tests with foreign keys switched on.
- **`/api/config`:** returns `mock_mode`, which is true when `LLM_MODE=mock` or no OpenRouter key is set. The app never fails because the key is missing. Fields are added only when their feature exists.

## UX & Interaction Patterns

- **Look:** a light-only "lesson notebook" built from DESIGN.md tokens in Tailwind `@theme` (paper/card/ink, clay for the coach and the one primary CTA per screen, teal only for measurements). Depth is tonal, with no shadows except the landing hero card, and no gradients, red fills or raw hex. Newsreader, Figtree and IBM Plex Mono are self-hosted with `next/font`.
- **Buttons:** primary (clay, 52px, 56px on the phone, one per screen), disabled primary (paper-2), secondary (card with a 1.4px ink border) and dark (ink, 44px, used for "New swing" and destructive confirmations).
- **Forms:** labels sit above the inputs. Errors appear only on submit, as one inline line under the field (a × mark; never a modal or banner), and clear when the input changes. The consent checkbox is native, 22px with a 44px hit area, and its label is the text from `/api/config`. "Create account" stays disabled until the box is ticked.
- **Shell:** at 1344px and wider: the rail (232px) + the thread (640px) + an empty 408px Evidence slot. From 1024px: rail + thread. From 768px: the rail becomes a ≡ menu sheet. Below 768px: a phone top bar and one column with a 20px gutter. The rail footer shows "Mock mode" when it is on.
- **Global states:** placeholders are dashed and laid out like the final page; there are no spinners. A load failure shows "Couldn't load this. Try again." A signed-out visitor on a protected URL goes to `/signin?next=…` and returns there after sign-in (same-origin paths only). Not-found and not-yours both show "This analysis doesn't exist or isn't yours."
- **Bottom sheet:** focus moves in, is trapped and returns on close. Esc, a swipe down or a scrim tap closes it, except while it is busy. Only one sheet is open at a time.
- **Banned:** autoplay, carousels, badges, score dials, hover-only or swipe-only actions, and the words "Save"/"Saved". Source scans in Vitest enforce this.

## Cross-Story Dependencies

- **Build order:** Story 1.1 is built first on branch `epic-1-scaffold`. All of Epic 2 follows. Stories 1.2–1.8 come after that on branch `epic-1`, created from the tip of `epic-2`. Never branch from `main`, push to `main` or merge.
- **Within the epic:** 1.1 provides the scaffold for everything. 1.2 provides the error envelope, the CSRF middleware, `/api/config`, the typed client and the lint boundaries. 1.3 provides the tokens and buttons used by every page. 1.4 creates `users`, the session cookie and the shared Input/Checkbox/InlineMessage components. 1.5 adds `current_user`, `/api/me`, the protected `(app)` layout, the `player_client` test fixture and the not-found view. 1.6 adds the shell, the Sheet component and `/account`, which 1.8 reuses for the delete confirmation. 1.7 replaces the 1.1 placeholder home page.
- **Later epics:** Epic 3 replaces the `/swing/new` placeholder, adds `swings.service.purge_user_files` to the post-commit step of `delete_account`, uses `lock_user` for uploads, wires the `/api/me` counts, and reuses the landing header for the public guide. Epic 5 builds `/library` and the rail's recent swings, and adds the analyses list to Account. Each later table joins the `users` cascade in its own migration, and each later slice adds its package to the import-linter contracts.
