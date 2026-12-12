---
title: 'Story 1.4: Create an account with the library consent'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: 'cd1851d305b33b7bc3a6e389c61617e5d854e905'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/epics.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/DESIGN.md'
warnings: [oversized]
deferred:
  - summary: >-
      Postgres-only sign-up paths (ON CONFLICT on Postgres, timestamptz read-back, migration downgrade) are covered only by opt-in `pytest -m pg` tests that the default `uv run pytest` skips.
    evidence: |-
      tests/test_pg.py tests are skipped unless TEST_DATABASE_URL is set (conftest pytest_collection_modifyitems); README documents -m pg as opt-in and there is no CI. A dialect regression in repo.insert_user would keep the default run green. They passed in this story's verification against a scratch aicoach_test database. Cheap mitigation later: a dialect-compile unit test of the insert statement, or making the pg run part of the standard verification.
    location: >-
      backend/app/modules/identity/repo.py
    severity: medium
---

<intent-contract>

## Intent

**Problem:** There is no `users` table, no way to create an account, no session cookie and no sign-up page, so no later slice (sign in, upload, library) can know who the player is or prove they accepted the one library consent.

**Approach:** Build Story 1.4 of `epics.md` (lines 546–624, every AC is binding, `[ASSUMPTION]` copy and codes accepted as written): an `identity` backend slice with one Alembic revision for `users`, `POST /api/auth/signup` (validation → bcrypt → `INSERT … ON CONFLICT DO NOTHING RETURNING id` → HS256 session cookie), the persisted/generated JWT secret, `consent {version, text}` in `/api/config`; and on the frontend the shared `Input`, `Checkbox`, `InlineMessage` and dashed `Placeholder` primitives, the `/signup` page from `src/modules/identity/`, and the `/swing/new` placeholder.

## Boundaries & Constraints

**Always:**
- Every `/api` failure uses the existing envelope; new codes `password_invalid`, `email_invalid`, `consent_required`, `consent_outdated`, `email_taken` go into `ErrorCode` + `MESSAGES` in `app/core/errors.py`. Body-type errors FastAPI raises itself stay `422 validation_error` (handler exists). The signup route declares `responses=error_responses(403, 409, 422, 500)` (add a `409` entry) so FastAPI does not add `HTTPValidationError` to the schema; regenerate `openapi.json` and `schema.d.ts`.
- Signup request model is lenient so the service, not Pydantic, decides the specific codes: `email: str = ""`, `password: str = ""`, `consent: StrictBool | None = None`, `consent_version: str = ""`. Check order: email → password → consent → version → insert. All checks run before bcrypt; no row and no cookie on any failure.
- Email rule (server and client identical): `strip()` then lowercase; invalid if empty, if `count("@") != 1`, if either part is empty, or if longer than 254 characters (after trimming).
- Password rule: 8–72 UTF-8 bytes (`len(p.encode("utf-8"))`; a string that cannot be encoded, e.g. a lone surrogate, is `password_invalid`). Client measures with `TextEncoder`.
- bcrypt (`bcrypt.hashpw`, `$2b$`) runs in `asyncio.to_thread`. Never `session.rollback()` explicitly; on conflict nothing was written.
- Cookie `aicoach_session`: HS256 JWT `{sub: str(user_id), exp: now + ACCESS_TOKEN_EXPIRE_MINUTES}`, `HttpOnly`, `SameSite=Lax`, `Path=/`, `Max-Age = ACCESS_TOKEN_EXPIRE_MINUTES*60` (2592000 by default), `Secure` only if `request.url.scheme == "https"` or the first `X-Forwarded-Proto` value is `https`.
- JWT secret: resolved once in the lifespan before migrations. Non-empty `JWT_SECRET` → used, unless `strip().lower()` is in `{changeme, change-me, secret, jwt-secret}` → log `event=startup_refused reason=known_default_secret variable=JWT_SECRET` and raise (message names the variable, never the value). Empty → read `DATA_DIR/system/jwt_secret`; if missing, write `secrets.token_urlsafe(48)` (creating the folder); an existing file with fewer than 32 characters stops startup the same way (`reason=jwt_secret_file_invalid`). Never log the secret.
- Logs: `event=signup outcome=<created|code> [user_id=<uuid>]` only; never email, password, cookie, token or secret.
- Slice rules: `system.service` reads the consent only through `identity.service.current_consent()`; `ConsentOut` lives in `system/schemas.py`; `core` never imports a slice. Frontend: `src/app/signup/page.tsx` and `src/app/(app)/swing/new/page.tsx` are thin and import `@/modules/identity` / `@/shared/*` only.
- Styling only with the Story 1.3 tokens: `type-<token>` classes (e.g. `type-label-sm`, `type-body`, `type-meta`, `type-page-title`), `rounded-sm` (=12px), `rounded-pin` (=4px), token colours; sizes from the 4px spacing base (`h-11` = 44px, `h-14` = 56px) or exact arbitrary px (`h-[50px]`, `size-[22px]`), never numeric 7/8 (they are DESIGN.md's 32/64px). Stock shadcn classes (`text-sm`, `rounded-lg` meaning 8px, `size-8` meaning 32px) do NOT mean what shadcn expects — do not copy shadcn defaults.
- Forms: no error while typing; on submit, each error under its field as `InlineMessage` (one line ink text, small × in `confidence-low`; `warning` variant uses a `!` in `confidence-medium`), wired with `aria-describedby` + `aria-invalid`; cleared when that input changes. Tab order: email → password → checkbox → Create account → links. Exactly one clay primary on the page.
- Consent label text comes only from `useConfig().data.consent.text`; while config is loading the label slot is a dashed placeholder; if it fails, "Couldn't load this. Try again." and the button stays disabled.

**Never:**
- No email-validator dependency, no new runtime dependency (bcrypt, pyjwt already installed).
- No sign-in, `current_user`, `/api/me`, protected layout, redirects of signed-in users or not-found view (Story 1.5); no shell/rail (1.6). `/swing/new` is an unprotected placeholder in this story.
- No modals, banners, spinners, red fills, raw hex, `NEXT_PUBLIC_*`, server actions or route handlers; no "Save"/"Saved" copy.
- Do not touch `docs/prd/`, the UX folder, `EVAL_DATA_DIR`, `.env` or `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Happy path | `{" Rory@Example.COM ", "hunter22", true, current}` + CSRF header | 201 `{email:"rory@example.com", analyses_count:0, clips_count:0}`, `Set-Cookie: aicoach_session=…; HttpOnly; Max-Age=2592000; Path=/; SameSite=lax`, no `Secure`; row has `$2b$` hash, version, aware UTC `consent_accepted_at`/`created_at` | — |
| HTTPS | same + `X-Forwarded-Proto: https` | cookie has `Secure` | — |
| Short/long password | 7 bytes; 73 bytes (`"é"*36+"a"`) | 422 `password_invalid`, bcrypt not called | `"é"*36` (72 bytes) → 201 |
| Bad email | `""`, `"a@@b"`, `"ab"`, `"@b"`, `"a@"`, 255 chars | 422 `email_invalid` | — |
| Consent | missing / `false` / `"true"` (string) | 422 `consent_required` | — |
| Version | `consent_version:"2020-01-01"` | 422 `consent_outdated` | — |
| Duplicate | existing `rory@example.com`, post `" RORY@example.com "` | 409 `email_taken`, existing row's hash/created_at unchanged, no cookie | — |
| No CSRF header | any | 403 `csrf_header_missing` | — |
| Body not JSON object / wrong types | `{"email": 5}` | 422 `validation_error`, input not echoed | — |
| Race (pg) | two concurrent identical sign-ups | statuses `{201, 409}`, one row | — |
| Secret empty, first start | no file | file created (≥32 chars), restart reuses it, a cookie from before restart decodes | — |
| Secret default | `JWT_SECRET=ChangeMe` | startup raises; log names `JWT_SECRET`, not the value | — |
| UI submit errors | 409 / 422 consent_outdated / fetch throws | email-field message with "Sign in instead?" link, values kept / refetch config, untick, message under checkbox / "Can't reach AIcoach. Check you're on the same Wi-Fi as the laptop." under the button | other ApiError → "Couldn't create your account. Try again." under the button |

</intent-contract>

## Code Map

- `backend/app/core/errors.py` -- `ErrorCode`, `MESSAGES`, `ERROR_RESPONSES` (add 409; extend 422 description with the new codes), `_validation_error` already maps FastAPI 422 to the envelope.
- `backend/app/core/db.py` -- engine/sessionmaker (`lru_cache`), `get_session`. Add `Base(DeclarativeBase)`, `JSONType = JSON().with_variant(JSONB(), "postgresql")`, a `connect` event on the sync engine that runs `PRAGMA foreign_keys=ON` when the dialect is sqlite, and `utcnow()` (aware UTC).
- `backend/app/core/security.py` (new) -- `password_is_valid`, `hash_password` (sync, called via `to_thread`), `verify_password` (for 1.5), `KNOWN_DEFAULT_SECRETS`, `init_jwt_secret(settings)` / `get_jwt_secret()` (module-level holder; raises if uninitialised), `create_session_token(user_id)`, `decode_session_token` (for tests and 1.5), `SESSION_COOKIE = "aicoach_session"`, `set_session_cookie(response, request, token)`, `request_is_https(request)`.
- `backend/app/main.py` -- lifespan: `security.init_jwt_secret(get_settings())` before `run_migrations`; `include_router(identity_router)`.
- `backend/app/migrations/env.py` -- `target_metadata = None` today; set to `Base.metadata` after importing `app.modules.identity.models` (allowed: migrations are not `app.core`). Revision goes in `backend/app/migrations/versions/` (only `.gitkeep` there now): file `0001_create_users.py`, `revision = "0001"`, `down_revision = None`, `sa.Uuid()`, `sa.Text()`, `sa.DateTime(timezone=True)`, unique index `ix_users_email`; downgrade drops index and table.
- `backend/app/modules/identity/` (new) -- `__init__.py`, `consent.py` (`CONSENT_VERSION = "2026-11-25"`, `CONSENT_TEXT` exact AC text, frozen dataclass `Consent`), `models.py` (`User`: `id` uuid4 default, `email`, `password_hash`, `consent_version`, `consent_accepted_at`, `created_at`), `schemas.py` (`SignupIn`, `MeOut`), `repo.py` (`insert_user(...) -> UUID | None`: dialect insert from `sqlalchemy.dialects.postgresql`/`sqlite` chosen by `session.bind.dialect.name`, `.on_conflict_do_nothing(index_elements=["email"]).returning(User.id)`), `service.py` (`current_consent()`, `normalize_email`, `signup(session, data) -> MeOut-ready user`, raises `ApiError`), `routes.py` (`POST /api/auth/signup`, `status_code=201`, `response_model=MeOut`, `operation_id="signup"`, sets cookie on the `Response`).
- `backend/app/modules/system/{schemas,service}.py` -- `ConfigOut` gains `consent: ConsentOut {version, text}`; `get_config` fills it from `identity.service.current_consent()`.
- `backend/tests/conftest.py` -- `app_env` must also `setenv("DATA_DIR", str(tmp_path / "data"))` and `setenv("JWT_SECRET", "")` so tests never touch `/data` or `D:/aicoach-data`; `_client_for` runs the lifespan (secret + migrations). `pg_client` needs the same DATA_DIR override.
- `backend/tests/test_config.py`, `test_openapi.py` -- update exact-equality assertions (`{"mock_mode": True}`, `ConfigOut` properties) for `consent`; add signup operation checks (201 `MeOut`, 409/422 envelope, no `HTTPValidationError`).
- `backend/tests/test_pg.py` -- pattern for pg tests (`pytestmark = pytest.mark.pg`, `pg_client`). Alembic programmatic use: `main.run_migrations` builds `Config` with `script_location`; `env.py` reads `config.attributes["database_url"]` — use that for upgrade/downgrade/upgrade against `TEST_DATABASE_URL` from a sync test (env.py calls `asyncio.run`).
- `frontend/src/shared/api/{client,index,useConfig,queryKeys}.ts` -- `apiSend("post", "/api/auth/signup", {body})` is typed from `schema.d.ts` after `npm run gen:api`; export `MeOut`, `SignupIn`, `ConsentOut` type aliases from `index.ts` (the `local/no-handwritten-api-types` lint forbids redeclaring schema names elsewhere). Network failure = `fetch` rejects with a non-`ApiError`.
- `frontend/src/shared/ui/{button,index}.tsx/ts` -- `Button` (primary/secondary/dark, `disabled` → paper-2). Add `input.tsx` (label above `type-label-sm`, 50px card field, 1px hairline, `rounded-sm`, `type-body`; `error` prop renders `InlineMessage`, sets `aria-invalid`/`aria-describedby`), `checkbox.tsx` (native `<input type="checkbox">` with `appearance-none`, 22px, `rounded-pin`, card + 1.4px ink-2 border, checked ink fill + paper check SVG via `peer-checked`; wrapped in a `<label>` with min 44×44 hit area, label `type-body text-ink`; `error` prop), `inline-message.tsx` (`variant: "error" | "warning"`; rendered only after submit, so `role="alert"` is acceptable), `placeholder.tsx` (dashed ink-2 border box with a label, final-layout size via props/className).
- `frontend/src/app/` -- `layout.tsx` (Providers + fonts), `page.tsx` placeholder home. Add `signup/page.tsx` (metadata title "Create account · AIcoach") and `(app)/swing/new/page.tsx` ("New swing" `<h1>` + `Placeholder` "Drop zone").
- `frontend/src/modules/identity/` (new) -- `index.ts`, `SignupPage.tsx`/`SignupForm.tsx`, `validation.ts` (`validateEmail`, `passwordByteLength`), tests. Layout and copy from `docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/mockups/05-other-pages.svg` ("Create your account" panel) and DESIGN.md `text-input` / `consent-checkbox` (lines ~447–475, 629, 669–671). Use `useRouter().push("/swing/new")` on success; use `useQueryClient().refetchQueries({queryKey: queryKeys.config})` on `consent_outdated`.
- `frontend/src/style-rules.test.ts`, `design-tokens.test.ts`, `tailwind-compile.test.ts` -- existing guards that must stay green; `tailwind-compile.test.ts` can be extended to pin new classes used (e.g. the 50px/22px/44px sizes).

## Tasks & Acceptance

**Execution:**
- `backend/app/core/errors.py` -- five new codes + messages; 409 entry; 422 description lists codes.
- `backend/app/core/db.py` -- `Base`, `JSONType`, sqlite FK pragma listener, `utcnow`.
- `backend/app/core/security.py` -- as in Code Map.
- `backend/app/modules/identity/*` -- consent, models, schemas, repo, service, routes as in Code Map.
- `backend/app/migrations/versions/0001_create_users.py`, `env.py` -- the one revision; metadata wired.
- `backend/app/modules/system/{schemas,service}.py`, `backend/app/main.py` -- consent in config; secret init; router.
- `backend/tests/conftest.py` -- DATA_DIR/JWT_SECRET isolation; a `signup_body(**overrides)` helper or fixture.
- `backend/tests/test_signup.py` -- I/O matrix rows (except race), cookie attributes and JWT claims, stored row, bcrypt-not-called (monkeypatch `bcrypt.hashpw` or `security.hash_password`), `caplog` never contains email/password/token, no row/cookie on each failure.
- `backend/tests/test_security.py` -- secret generated/persisted/reused across two app lifespans (cookie from the first decodes after the second start), deny-list (parametrised, case-insensitive) stops startup with a log naming `JWT_SECRET` but not the value, short file refused, secret never in `caplog`.
- `backend/tests/test_db.py` -- one Alembic head; migration creates `users` with the AC columns/types and unique index (inspect via SQLite after lifespan); `PRAGMA foreign_keys` = 1 on two separate connections; `JSONType` compiles to `JSONB` on the postgresql dialect and `JSON` on sqlite.
- `backend/tests/test_pg.py` -- `pg`: upgrade → downgrade base → upgrade head; concurrent sign-ups give `{201, 409}` and one row (unique email per run).
- `backend/tests/test_config.py`, `test_openapi.py`, `test_errors.py` (REQUIRED_CODES) -- updated; `uv run python -m app.export_openapi`.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `index.ts` -- regenerated / type exports.
- `frontend/src/shared/ui/{input,checkbox,inline-message,placeholder}.tsx`, `index.ts`, tests -- primitives + Vitest (Space toggles checkbox; label click toggles; error rendering/aria; × vs `!` variants).
- `frontend/src/modules/identity/*` + tests -- sign-up page and form; Vitest with `fetch` stubbed: copy present, consent text from config, disabled button + `aria-describedby` → meta line, tick/untick, no error while typing, submit errors + clearing on change, mapping of each server code, 409 link + kept values, `consent_outdated` refetch + untick + message, network message, button disabled in flight, redirect on 201, one clay primary, DOM tab order.
- `frontend/src/app/signup/page.tsx`, `frontend/src/app/(app)/swing/new/page.tsx` + a render test for the placeholder.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest -q` runs (and `uv run pytest -m pg -q` with `TEST_DATABASE_URL` set to a scratch database on the Compose `db`), then everything passes, including `test_openapi_is_fresh` and the import-linter contracts.
- Given the frontend, when `npm test` and `npx tsc --noEmit` run, then ESLint is clean and every Vitest test passes, including `schema.d.ts is fresh` and the style/token guards.
- Given the running stack with `LLM_MODE=mock`, when a visitor opens `/signup` in a browser at 1344×900 and 390×844, then the page shows the AC copy and consent text from `/api/config`, the button is the disabled primary until the box is ticked, a sign-up with a new email lands on `/swing/new` ("New swing", dashed "Drop zone") with an `aicoach_session` cookie, the same email again shows the 409 line with its "Sign in instead?" link and kept values, at 390px there is no horizontal scroll and the primary is 56px high, and the console has no errors.

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 35 findings — high 0, medium 2, low 22, false 11, maybe-false 0
- findings:
  - `[false]` `[reject]` (blind) several workers can each generate a different JWT secret — the backend runs exactly one Uvicorn process (AD-5, compose `command` has no `--workers`); the exclusive create added below also closes the window.
  - `[low]` `[patch]` (blind) secret file readable before chmod / a crash mid-write leaves a short file — now created with `os.open(O_WRONLY|O_CREAT|O_EXCL, 0o600)` and written through the fd; `FileExistsError` falls through to reading the stored file.
  - `[low]` `[patch]` (blind) configured `JWT_SECRET` has no minimum length and is used unstripped — the stripped value is now returned (`test_configured_secret_is_stripped`); a new minimum-length refusal is rejected: the AC defines only the deny-list, and refusing would add an unspecified startup rule.
  - `[low]` `[reject]` (blind) unwritable `DATA_DIR` crashes startup with a raw `OSError` — it fails loudly at startup, which is correct behaviour; the structured line is cosmetic.
  - `[false]` `[reject]` (blind) `session.bind` None picks the SQLite insert — sessions always come from `get_sessionmaker()` bound to the one engine; no unbound session exists in the code.
  - `[low]` `[reject]` (blind) no rate limit on sign-up; 409 reveals that an email exists — the 409 `email_taken` line is required by FR-1/the AC; rate limiting is not in the intent for a LAN MVP.
  - `[low]` `[reject]` (blind) email rule accepts spaces, no DB `lower(email)` check — the rule is the AC's `[ASSUMPTION]` rule exactly; all writes go through `normalize_email`.
  - `[false]` `[reject]` (blind) natively disabled button hides the hint from keyboard users — the AC mandates the disabled primary with `aria-describedby` to the meta line; the hint is also visible text directly under it.
  - `[low]` `[patch]` (blind) server errors move focus inconsistently — `email_taken` now focuses the email input, `consent_outdated` focuses the checkbox after the refetch (tests assert focus).
  - `[low]` `[reject]` (blind) `/signin` links 404 and signed-in users are not redirected — both are Story 1.5 (epic context: links to later slices show not-found until they exist).
  - `[false]` `[reject]` (blind) `test_migrations_upgrade_downgrade_upgrade` raises KeyError without `TEST_DATABASE_URL` — the collection hook skips every `pg` test when it is unset (confirmed by the verification-gap layer).
  - `[low]` `[patch]` (blind) `UtcDateTime` guards untested — `test_utc_datetime_refuses_naive_and_reads_back_utc` added.
  - `[low]` `[reject]` (blind) consent text duplicated in tests — the AC demands the exact text, so the tests pin the literal on purpose; a change must be deliberate.
  - `[low]` `[reject]` (blind) JWT has no `iat`/`jti` — the AC specifies `sub` + `exp`; revocation is not in scope.
  - `[false]` `[reject]` (blind) `X-Forwarded-Proto` trusted from any client — the AC requires `Secure` when the request scheme or `X-Forwarded-Proto` is https; Caddy is the only entry point.
  - `[low]` `[patch]` (verification-gap) lone-surrogate email branch untested — `"\ud800@b.c"` added to `test_bad_email_is_refused`.
  - `[low]` `[patch]` (verification-gap) "refused secret stops before migrations" only checked as "raises" — the lifespan test now asserts no `alembic_version`/`users` table in the test DB.
  - `[medium]` `[defer]` (verification-gap) Postgres-only paths only covered by opt-in `pg` tests — pre-existing project choice (opt-in `-m pg`); recorded in `deferred`; they ran and passed here.
  - `[false]` `[reject]` (edge) secret race between two processes — same as the blind row: one process (AD-5).
  - `[low]` `[reject]` (edge) secret path a directory/unreadable/non-UTF-8 gives a raw traceback — loud startup failure on a hand-broken file.
  - `[low]` `[patch]` (edge) secret file written with umask permissions — same root cause and fix as the blind permissions row.
  - `[low]` `[patch]` (edge) short or whitespace-padded `JWT_SECRET` — same root cause and fix as the blind configured-secret row (strip patched, minimum rejected).
  - `[low]` `[reject]` (edge) `ACCESS_TOKEN_EXPIRE_MINUTES` ≤ 0 — operator misconfiguration of a documented 43200 default; adding settings validation is new surface.
  - `[low]` `[reject]` (edge) explicit `null` for email/password/version gives `validation_error` — `null` is a wrong JSON type, consistent with the documented split (wrong types → `validation_error`); the form never sends null.
  - `[false]` `[reject]` (edge) token creation can raise after commit — the secret is initialised in the lifespan before any request; `jwt.encode` with a str key and claims dict does not fail.
  - `[false]` `[reject]` (edge) unsupported dialect silently uses SQLite insert — only Postgres (app) and SQLite (tests) are configured.
  - `[low]` `[reject]` (edge) `consent_outdated` with a failing refetch loops — needs a version change plus a network failure at the same moment; the message is shown each time, nothing is written.
  - `[low]` `[reject]` (edge) JS `trim` vs Python `strip` differ on exotic whitespace — unlikely input; the server is authoritative and answers `email_invalid` either way.
  - `[false]` `[reject]` (edge) `test_pg` KeyError — same as the blind row.
  - `[false]` `[reject]` (intent) layout ACs only checked as classes in jsdom — the D12 browser check measured them on the running app (56px button, 22px box, 85px target, 50px inputs, no horizontal scroll at 390px).
  - `[false]` `[reject]` (intent) the 422 code split on borderline bodies is the diff's own — it is the spec's documented choice (Design Notes) and pinned by tests.
  - `[low]` `[patch]` (intent) `rounded-lg` + `rounded-frame` both kept on the Drop zone — `cn` now knows the radius tokens (last wins; test added); browser shows 18px (`radius-lg`, DESIGN drop-zone).
  - `[medium]` `[defer]` (intent) Postgres criteria covered only with `TEST_DATABASE_URL` — same root cause as the verification-gap pg row; deferred.
  - `[low]` `[reject]` (intent) cookie-survives-restart checked by decoding, not by a request — no route reads the cookie until `/api/me` (Story 1.5).
  - `[low]` `[reject]` (intent) trimming relies on the browser in the frontend test; label click tested only on the primitive — the server trims (tested) and the page uses the same primitive.

## Design Notes

- **Where the specific 422 codes come from.** FastAPI's own validation only fires for structurally broken bodies (not an object, wrong JSON types) and keeps answering `validation_error`. Everything the AC names a code for is decided in `identity.service`, which is why the request model is deliberately lenient. `StrictBool` keeps `"true"`/`1` from counting as consent.
- **Error copy not given by the AC** (conservative choices): `consent_required` from the server → "Tick the box to create your account." under the checkbox; any other non-network failure → "Couldn't create your account. Try again." under the button.
- **Secret lifetime.** One secret for the process, resolved in the lifespan so `export_openapi` and tests that build the app without a lifespan never need `DATA_DIR`. A short or empty secret file is treated as corruption and stops startup instead of silently rotating (which would sign every player out).
- **pg tests** use a scratch database (`docker compose exec db createdb -U aicoach aicoach_test`), never the dev database, because the migration test downgrades to base.

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval skipped).
- `docker compose up -d db`; `docker compose exec db createdb -U aicoach aicoach_test` (ignore "already exists"); `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q` -- expected: pass.
- `cd backend; uv run lint-imports` -- expected: 4 kept, 0 broken.
- `cd frontend; npm test; npx tsc --noEmit` -- expected: clean.

**Browser check (D12, story key `1-4-create-an-account-with-the-library-consent`):**
- Start: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000` and `FRONTEND_UPSTREAM=host.docker.internal:3000` in the process env; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock` in the process env (DB and `DATA_DIR` from `.env`); frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=1-4`: open `http://localhost:8080/signup` at 1344×900; snapshot: "Create your account", "Email, password and one consent.", Email/Password inputs, checkbox with the consent text, disabled "Create account" + "Tick the box to create your account.", the stored/delete lines, "AIcoach reads right-handed swings for now.", "Have an account? Sign in". Submit empty-ish values (tick box, invalid email) → inline errors; type → cleared. Fill a unique email (e.g. `d12-<timestamp>@example.com`) + password, tick, submit → URL `/swing/new` with "New swing" and "Drop zone"; `cookie-list` shows `aicoach_session` httpOnly. Back to `/signup`, same email → 409 line with link, values kept. Console clean. Screenshots: unticked form, 409 state, `/swing/new`. Resize 390×844: `scrollWidth <= clientWidth`, primary button height 56px; screenshot.
- Clean up: `playwright-cli -s=1-4 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).
- Screenshots: `docs/_bmad-output/implementation-artifacts/screenshots/1-4-create-an-account-with-the-library-consent/`.

**Manual checks (D2):**
- Sign up from a real phone on the laptop's Wi-Fi over plain HTTP (cookie without `Secure` is kept, form usable with the on-screen keyboard).
- 200 % text on `/signup` without loss of content or function.

## Verification Result

- `cd backend; uv run pytest -q` -- 784 passed, 26 skipped (pg/models/eval need env).
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q` (scratch database on the Compose `db`) -- 4 passed (health, upgrade → downgrade → upgrade, concurrent sign-ups 201/409 with one row, aware UTC timestamps).
- `uv run lint-imports` -- 4 kept, 0 broken.
- `cd frontend; npm test` -- ESLint clean, Vitest 210 passed (15 files, incl. `schema.d.ts is fresh`, token/style/compile guards); `npx tsc --noEmit` clean.
- Browser check (D12), after the review patches, on :8080 (`docker compose up -d db proxy` with host upstreams, uvicorn with `LLM_MODE=mock`, `npm run dev`), `playwright-cli -s=1-4`:
  - 1344×900 `/signup`: title "Create account · AIcoach"; "Create your account", "Email, password and one consent.", Email/Password inputs, the consent checkbox labelled with the `/api/config` text, disabled "Create account" + "Tick the box to create your account.", both storage/deletion lines, "AIcoach reads right-handed swings for now.", "Have an account? Sign in" (→ `/signin`).
  - Ticked box with `not-an-email` / `short` → "Enter a valid email address." and "Use a password of 8 to 72 characters." under the fields (invalid, focus on email); retyping cleared both.
  - New email with surrounding spaces → `/swing/new` with "New swing" and the dashed "Drop zone" (radius 18px); `aicoach_session` cookie set (path `/`), not visible to `document.cookie` (httpOnly).
  - Same email in upper case → "An account with this email already exists. Sign in instead?" (link) under the email, values and ticked box kept, focus on the email field. The console shows only the browser's own "Failed to load resource: 409 (Conflict)" line for the expected 409; no app errors or warnings on any page.
  - 390×844: `scrollWidth` 390 = `clientWidth` 390, primary 56px, box 22px, label target 85px high, inputs 50px, exactly one clay button.
  - Screenshots: [unticked 1344](screenshots/1-4-create-an-account-with-the-library-consent/01-signup-unticked-1344.png), [409 1344](screenshots/1-4-create-an-account-with-the-library-consent/02-signup-409-1344.png), [/swing/new 1344](screenshots/1-4-create-an-account-with-the-library-consent/03-swing-new-1344.png), [ticked 390](screenshots/1-4-create-an-account-with-the-library-consent/04-signup-ticked-390.png).
  - Cleaned up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop` (no `down -v`).

## Auto Run Result

Status: done

**Summary:** A visitor can create an account. The backend has a new `identity` slice: Alembic revision `0001` creates `users`; `POST /api/auth/signup` validates email → password (8–72 UTF-8 bytes) → consent → consent version before bcrypt, inserts with `ON CONFLICT DO NOTHING RETURNING id` (409 `email_taken` on conflict) and sets the `aicoach_session` HS256 cookie (`Secure` only over HTTPS). The JWT secret is generated once into `DATA_DIR/system/jwt_secret` (owner-only, exclusive create) or taken from `JWT_SECRET`; known defaults stop startup before migrations. `/api/config` now returns `consent {version, text}`. Five new error codes share the envelope; the route declares its 4xx as `ErrorResponse`, so `openapi.json`/`schema.d.ts` stay free of FastAPI's validation schema. The frontend has `Input`, `Checkbox`, `InlineMessage` and `Placeholder` primitives on the Story 1.3 tokens, the `/signup` page (`src/modules/identity`) and the `/swing/new` placeholder.

**Files changed:**
- `backend/app/core/{errors,db,security}.py` — new codes + 409 entry; `Base`, `JSONType`, `UtcDateTime`, SQLite FK pragma; passwords, JWT secret, session cookie.
- `backend/app/modules/identity/*` — consent, `User` model, schemas, repo, service, signup route.
- `backend/app/migrations/{env.py,versions/0001_create_users.py}` — metadata wired; the one revision.
- `backend/app/main.py`, `backend/app/modules/system/{schemas,service}.py` — secret init in lifespan, router; consent in config.
- `backend/tests/{conftest,test_signup,test_security,test_db,test_pg,test_config,test_openapi,test_errors}.py` — isolation (DATA_DIR, JWT_SECRET) and coverage.
- `frontend/openapi.json`, `frontend/src/shared/api/{schema.d.ts,index.ts,useConfig.ts}` — regenerated contract and type exports.
- `frontend/src/shared/ui/{input,checkbox,inline-message,placeholder,describedby,index}.ts(x)`, `primitives.test.tsx` — shared primitives.
- `frontend/src/modules/identity/*`, `frontend/src/app/signup/page.tsx`, `frontend/src/app/(app)/swing/new/page.tsx` (+ tests) — sign-up page and placeholder.
- `frontend/src/lib/utils.ts` (+ test) — `cn` knows the radius tokens; `frontend/src/app/tailwind-compile.test.ts` — new classes pinned.

**Review findings:** 35 (high 0, medium 2, low 22, false 11). Patched 7 low entries (secret file exclusive 0600 create, stripped configured secret, focus on 409/`consent_outdated`, `cn` radius group, tests for `UtcDateTime`, surrogate email, startup ordering). Deferred 1 (medium: Postgres-only paths covered only by opt-in `pg` tests). Rejected: every `false` and the low findings listed in the Review Triage Log with their reasons.

**Follow-up review recommendation:** `false` — patched entries were all low (high 0, medium 0, low 7).

**Manual checks pending (D2):**
- Sign up from a real phone on the laptop's Wi-Fi over plain HTTP (cookie without `Secure` is kept; form usable with the on-screen keyboard; check whether iOS Safari zooms into the 14px inputs).
- `/signup` at 200 % text without loss of content or function.

**Residual risks:**
- The browser logs its own console error for the expected 409 response; it cannot be suppressed by the app.
- `/signin` links lead to the not-found page until Story 1.5; `/swing/new` is unprotected until Story 1.5.
- The browser check left test accounts (`d12-…@example.com`, `d12b-…@example.com`) in the dev database and a generated `jwt_secret` in the dev `DATA_DIR`.
- While the config loads, the dashed placeholder `div` sits inside a `label` (not strictly valid HTML; no React warning).
- The CLAUDE.md `sesjonslogg` session log was not written (skill not available in this run).
