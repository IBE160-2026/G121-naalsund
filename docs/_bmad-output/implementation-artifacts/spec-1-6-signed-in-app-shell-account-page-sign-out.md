---
title: 'Story 1.6: Find my way around: the signed-in app shell, my account page and sign out'
type: 'feature'
created: '2026-12-02'
status: 'done'
baseline_revision: 'f709f6d90ff6ae273f063ce772dbabcd76c605b4'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/epics.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/spec-1-5-sign-in-and-reach-my-protected-pages.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** A signed-in player lands on a bare `/swing/new` with no way to move around, no account page and no way to sign out. Every later slice needs one shell (rail / ≡ menu / top bar / page header / slots) and one shared `Sheet`, which Story 1.8 reuses for the delete confirmation.

**Approach:** Build Story 1.6 of `epics.md` (lines 696–751; every AC is binding, `[ASSUMPTION]` variants/targets and copy accepted as written, D1). Backend: `POST /api/auth/signout`. Frontend: the app shell in `src/shared/layout/` (rail, top bar, menu sheet, `PageHeader`, slots), the shared `Sheet` in `src/shared/ui/`, the `account` slice with `/account`, sign-out, and `(app)/layout.tsx` composing it all.

## Boundaries & Constraints

**Always:**
- `POST /api/auth/signout` (operation_id `signout`, `status_code=204`, `responses=error_responses(401, 403, 500)`) depends on `CurrentUser`, returns an empty 204 whose `Set-Cookie` expires `aicoach_session` via `security.clear_session_cookie`, and logs `event=signout outcome=signed_out user_id=…` (never email/cookie). CSRF header required (existing middleware → 403 before routing). Signed out → 401 `not_authenticated`; deleted row → 401 `session_invalid` + clearing cookie (existing `current_user`). Regenerate `frontend/openapi.json` and `schema.d.ts`.
- Breakpoints (UX-DR4): ≥1344px three columns: rail 232px (`rail-width`, paper-2, hairline right edge, sticky full height) · thread column whose content is 640px (`thread-width`) starting 64px (`spacing-8`) from the rail · third-column slot 408px (`evidence-width`) at the right edge rendering nothing (no element or an empty `aside` with no visible box) while the slot is empty. 1024–1343px: rail + thread, no third column. 768–1023px: no rail; a top bar with ≡ (and the wordmark); thread full width, max 640px. <768px: top bar = ≡ or back chevron · title in `type-page-title-mobile` with meta under it · right slot; one column, 20px gutter (`px-gutter-mobile`); page actions sit in the bottom third (content column fills the viewport height and actions are pushed to its end).
- Rail content (one component used by both rail and menu sheet), inside `<nav aria-label="Main">`: 24px wordmark (`<Wordmark size="rail" />`, link to `/swing/new`, accessible name "AIcoach"); dark "New swing" 44px link to `/swing/new` (Next `Link` with `buttonVariants({ variant: "dark" })`); the recent-swings slot (renders nothing when empty — no "Swings" heading); links "Swing library" `/library`, "Filming guide" `/guide`, "Account" `/account`, each ≥44px tall, current one `aria-current="page"` (match `usePathname()`; "New swing" gets it on `/swing/new`); footer "Mock mode" in `type-meta text-ink-2`, a plain `<p>` (no link, no badge, no colour), only when `useConfig().data?.mock_mode === true`.
- Top bar: ≡ is a button with an accessible name ("Menu"), `aria-expanded` reflecting the sheet, `aria-controls`/`aria-haspopup="dialog"` optional; a page that declares a back target shows a back-chevron link (accessible name "Back") instead of ≡. Pages declare title/meta/back through `PageHeader` (it publishes them to the shell via a context in `src/shared/layout/`); `PageHeader` renders the page's single `<h1>` (`type-page-title`), meta line (`type-meta text-ink-2`), and one action/status slot at the right, above a 1px hairline. Below 768px the top bar shows the same title/meta as text (not a heading).
- Shared `Sheet` (`src/shared/ui/sheet.tsx`): props at least `open`, `onOpenChange`, `title`, optional `hideTitle` (visually hidden title, still labels the dialog), `description`/children, `actions`, `busy`. Bottom variant: `bg-card`, `rounded-t-lg` (18px), over a `bg-scrim` full-screen scrim, 40×5px hairline handle, `type-panel-title` title, ink-2 consequences, actions stacked full width; content scrolls when taller than the viewport; full width on phone, centred max ~480px on wider screens. Role `dialog`, `aria-modal`, labelled by the title. Focus moves in on open, is trapped, returns to the opener on close. Esc, scrim tap, a downward swipe/drag of ≥80px on the sheet, or the caller's own action close it — none of them while `busy`. One open sheet at a time: opening a sheet closes any other open one (module-level registry). Base UI `@base-ui/react/dialog` (or `drawer`) is allowed; no new dependency.
- The menu sheet uses `Sheet` with `hideTitle` title "Menu" and the rail content; following a link in it closes it.
- Composition (AR-28): `src/app/(app)/layout.tsx` is the only place that passes slice content into shell slots (`recentSwings`, `topBarRight`, `evidence`, all `null` now). `src/shared/layout/` and `src/shared/ui/` import no `@/modules/*` or `@/app/*` (ESLint passes). The shell wraps the existing `RequireSignIn` guard: shell (static nav, public config) renders immediately; the guard's placeholders fill the thread column. Exactly one `<main>` per page: the shell owns `<main>`; the guard's placeholder/failed views and pages render non-`main` wrappers. DOM order: rail (or top bar) before `<main>` (tab order = reading order).
- `/swing/new` renders inside the shell with `PageHeader title="New swing"` and its existing dashed "Drop zone" placeholder (h1 "New swing" kept).
- `/account` (`src/app/(app)/account/page.tsx`, metadata title "Account · AIcoach", `export const instant = false`, renders `AccountPage` from `@/modules/account`): `PageHeader title="Account"`, the email from `useMe()` in `type-body text-ink-2`, then a secondary "Sign out" `Button`. While `/api/me` loads: dashed `Placeholder`s in the final layout (email line + button). Non-401 failure: `LoadFailed` ("Couldn't load this. Try again."). No clay primary on this page.
- Sign out (in `src/modules/account/`): `apiSend("post", "/api/auth/signout", { authRedirect: false })`; on 204 **or** a signed-out 401 (`isSignedOutError`) → clear the query cache and navigate to `/`; it must end on `/`, never on `/signin?next=…` (navigate away from `(app)` without the guard's `/api/me` refetching first; prove it in the browser check). Button disabled while in flight. Network or other error → `InlineMessage` "Couldn't sign you out. Try again." under the button; still signed in.
- Every page/layout under `(app)` exports `instant = false` (Story 1.5 note). Styling only with Story 1.3 tokens; remember `p-7`=32px, `h-8`/`p-8`=64px (spacing tokens override the 4px scale); new arbitrary classes get pinned in `tailwind-compile.test.ts`. Touch targets ≥44×44px, focus ring untouched, no hover-only or swipe-only actions.

**Never:**
- No "Your analyses" list, "Delete account", `DELETE /api/me` (1.8 / Epic 5); no recent-swing rows, Evidence panel/chip content, `/library` or `/guide` pages; no landing changes (1.7) — sign-out lands on today's `/` placeholder.
- No middleware/proxy, route handlers, server actions, `NEXT_PUBLIC_*`, modals other than the `Sheet`, banners, spinners, raw hex, shadows, red fills, "Save"/"Saved", new runtime dependency.
- Do not touch `docs/prd/`, the UX folder, `EVAL_DATA_DIR`, `.env` or `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Sign out OK | signed in, POST + CSRF | 204, empty body, `Set-Cookie: aicoach_session=""; Max-Age=0; Path=/; HttpOnly; SameSite=lax` | — |
| Sign out no CSRF | signed in, no header | 403 `csrf_header_missing`, cookie untouched | — |
| Sign out signed out | no cookie | 401 `not_authenticated` | — |
| Sign out deleted user | valid token, row gone | 401 `session_invalid` + clearing cookie | — |
| Frontend sign-out 204 / 401 | click "Sign out" | cache cleared, `router.replace("/")` (or equivalent), no sign-in redirect | — |
| Frontend sign-out fails | network error / 500 | "Couldn't sign you out. Try again.", button enabled again | — |
| After sign-out | open `/account` | `/signin?next=%2Faccount` | — |
| Mock mode | config `mock_mode` true / false | "Mock mode" in rail footer and menu sheet / absent | — |
| Sheet | open; Esc; scrim click; swipe ≥80px; `busy` + Esc/scrim/swipe; open B while A open | focus inside; closes + focus back to opener; same; same; stays open; A closes | — |
| Top bar | page with / without back target | back chevron link / ≡ button with `aria-expanded` false→true | — |

</intent-contract>

## Code Map

- `backend/app/modules/identity/routes.py` -- add `signout` route next to `get_me` (pattern: `response: Response`, `security.clear_session_cookie(response, request)`; return `Response(status_code=204)` with the cookie set on it, or set `status_code=204` + `response_class=Response`). Log in `service.py` (`log = logging.getLogger("app.identity")`, pattern lines 84/112).
- `backend/app/core/security.py:190` -- `clear_session_cookie` (reuse). `backend/app/core/auth.py` -- `CurrentUser`, session_invalid clearing already done.
- `backend/tests/test_signin.py`, `test_auth.py` -- patterns (`player_client`, CSRF headers, `caplog`, Set-Cookie parsing). New `tests/test_signout.py`. `tests/test_access.py` walk picks the route up automatically (401 parametrised test sends CSRF). `tests/test_openapi.py:98` -- add `test_signout_is_in_the_contract` (operationId, 204 with no content, 401/403 refs). Then `uv run python -m app.export_openapi`; `cd frontend; npm run gen:api`.
- `frontend/src/shared/api/{client,index}.ts` -- `apiSend`, `isSignedOutError`, `ApiError`; `SuccessBody` maps 204 → `undefined`. `useConfig`, `useMe`, `queryKeys`.
- `frontend/src/shared/ui/{button,placeholder,load-failed,inline-message,index}.tsx` -- `buttonVariants({variant:"dark"})` (h-11), secondary (h-13). New `sheet.tsx` + `sheet.test.tsx`; export from `index.ts`. Base UI dialog at `node_modules/@base-ui/react/dialog` (also `drawer`).
- `frontend/src/shared/layout/` -- existing `Wordmark`, `NotFoundView`, `index.ts`. New `AppShell.tsx` (slots + breakpoints + menu state), `RailContent.tsx` (nav), `TopBar.tsx`, `PageHeader.tsx`, `shellContext` (title/meta/back registration), tests `shell.test.tsx` (rail content/order/aria-current/mock mode on-off/empty slot, top bar ≡ vs back, `aria-expanded`, menu sheet content, PageHeader). May import `@/shared/api`, `@/shared/ui`, `next/link`, `next/navigation`.
- `frontend/src/modules/identity/RequireSignIn.tsx` -- change its `<main>` wrappers to `<div>` (shell owns `<main>`); keep behaviour; update `src/app/protected.test.tsx` if it queries `main`.
- `frontend/src/modules/account/` (new) -- `index.ts` (exports `AccountPage`), `AccountPage.tsx`, `useSignOut.ts` (or inside page), `copy.ts`, `AccountPage.test.tsx` (email, title, secondary Sign out, placeholders while loading, load failure + retry, sign-out success → cache cleared + navigate `/`, 401 → same, network → inline line, disabled in flight).
- `frontend/src/app/(app)/layout.tsx` -- compose `<AppShell recentSwings={null} topBarRight={null} evidence={null}><RequireSignIn>{children}</RequireSignIn></AppShell>`; keep `instant = false`. `src/app/(app)/swing/new/page.tsx` (+ test) -- div wrapper + `PageHeader`. New `src/app/(app)/account/page.tsx` (+ render test).
- Guards to keep green: `src/style-rules.test.ts`, `design-tokens.test.ts` (only `--color|radius|spacing|text-*` are compared; a custom `--breakpoint-*` is allowed, or use `min-[1344px]:`), `tailwind-compile.test.ts`, `eslint-boundaries.test.ts`, `schema-fresh.test.ts`. Tailwind defaults: `md` = 768px, `lg` = 1024px.
- Mockups: rail in `ux-designs/ux-AIcoach-2026-11-11/mockups/02-upload.svg` (wordmark, dark "New swing", nav labels 14px/500 at x=60, page header at x=296 = 232+64, title 23px, meta 13px); phone account in `mockups/05-other-pages.svg` (top bar title 18.5px "Account", email, "Sign out" lower on the page).

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/identity/{routes,service}.py` -- signout route + log line.
- `backend/tests/test_signout.py`, `tests/test_openapi.py` -- every backend matrix row (cookie cleared with `Max-Age=0`/`Path=/`; after signout the client jar has no cookie and `/api/me` is 401; log has user id, no email); regenerate `frontend/openapi.json`, `schema.d.ts`.
- `frontend/src/shared/ui/sheet.tsx` + `sheet.test.tsx` -- Sheet with Vitest for focus in, focus return, Esc, scrim tap, swipe, `busy` blocking close, no stacking, title/handle/actions markup.
- `frontend/src/shared/layout/{AppShell,RailContent,TopBar,PageHeader,shellContext,index}` + `shell.test.tsx` -- shell, rail, menu sheet, top bar both modes, PageHeader.
- `frontend/src/modules/identity/RequireSignIn.tsx` -- non-`main` wrappers.
- `frontend/src/modules/account/*` + tests -- account page and sign out.
- `frontend/src/app/(app)/{layout.tsx,swing/new/page.tsx,account/page.tsx}` + tests -- composition, `instant = false`, metadata.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest -q`, `uv run lint-imports` and (with `TEST_DATABASE_URL`) `uv run pytest -m pg -q` run, then all pass, including `test_openapi_is_fresh` and the deny-by-default walk.
- Given the frontend, when `npm test`, `npx tsc --noEmit` and `npm run build` run, then all are clean.
- Given the running stack with `LLM_MODE=mock`, when the D12 browser check below runs, then every step shows what it names and the console has no app errors.

## Spec Change Log

## Review Triage Log

### 2026-12-02 — Review pass
- verdicts: 31 findings — high 0, medium 0, low 21, false 10, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) sign-out does not revoke the JWT server-side — the AC asks for 204 + a clearing `Set-Cookie`; sessions are stateless by the 1.5 design (account deletion ends them via `session_invalid`); a deny-list adds new state and surface.
  - `[low]` `[reject]` (blind) the shared 401 response description lists `invalid_credentials` for signout — cosmetic contract text, same shared `error_responses` as 1.5 (rejected there too); per-route descriptions add surface.
  - `[low]` `[reject]` (blind) no signout test for an expired/malformed cookie — that path is `current_user`, covered for every protected route by `test_auth.py`/`test_access.py`; the frontend handles both signed-out codes (tested).
  - `[low]` `[reject]` (blind) cache cleared only on unmount; `busy` stuck if `router.replace("/")` never lands — the hook is only used by the account page under `(app)`, which always unmounts on `/`; browser check confirmed; a timeout fallback adds branches for an unseen case.
  - `[low]` `[reject]` (blind) other tabs are not told about the sign-out — their next request answers 401 and the existing handler sends them to sign in; cross-tab broadcast is new surface not in the intent.
  - `[false]` `[reject]` (blind) the title shows twice on phones — mockup `05-other-pages.svg` (Account) shows the top-bar title and the in-page heading both; the top-bar copy is plain text, not a second heading.
  - `[false]` `[reject]` (blind) rail links to `/library`/`/guide` lead to the not-found view — the AC says exactly that (`[ASSUMPTION]`, D1).
  - `[low]` `[reject]` (blind) `aria-current` matches exact paths only — no nested routes exist yet; later slices that add them adjust the matcher.
  - `[low]` `[patch]` (blind) an unmounting `PageHeader` can wipe a newer one's top-bar title — cleanup now clears only the header this hook registered (`prev === mine`); test with two headers added.
  - `[false]` `[reject]` (blind) `closeOthers` can close a busy sheet — a second sheet cannot be opened while a modal sheet is up (scrim and focus trap block every opener).
  - `[low]` `[patch]` (blind) sheet on phones: mouse drag while selecting text closes it; no safe-area padding — mouse/pen drag now starts only on the handle (tests added); safe-area padding rejected (the 24px bottom padding clears the home indicator's typical inset; recorded for visual sign-off).
  - `[low]` `[patch]` (blind) menu close on path change / widening untested — same as the verification-gap rows; tests added.
  - `[low]` `[reject]` (blind) `AccountPage`'s own loading branch is unreachable under the guard — it keeps the page correct when rendered alone; the composed route still shows dashed placeholders (the guard's) with no spinner; changing the guard to render children while loading is a wider change.
  - `[low]` `[patch]` (edge) mouse drag ≥80px to select text or drag the scrollbar closes the sheet — same root cause and fix as the blind sheet row.
  - `[low]` `[reject]` (edge) touch gesture that scrolls up then down in one swipe can close — needs a net 80px downward finger move from a top-scrolled start; rare and the fix needs gesture tracking.
  - `[low]` `[reject]` (edge) multi-touch measures across fingers — rare on a bottom sheet; identifier tracking adds code.
  - `[low]` `[reject]` (edge) `router.replace("/")` never unmounting leaves the button disabled — same as the blind row.
  - `[low]` `[reject]` (edge) a `/api/me` refetch (reconnect) between the 204 and the unmount would redirect to `/signin` — the window is one navigation tick; the browser check saw no `/api/me` call after the 204.
  - `[low]` `[reject]` (edge) nested-path `aria-current` — same as the blind row.
  - `[low]` `[reject]` (edge) replayed JWT after sign-out — same as the blind row.
  - `[low]` `[patch]` (edge) two `PageHeader`s, one unmounts — same fix as the blind row.
  - `[low]` `[patch]` (verification-gap) menu close on a pathname change (browser back) untested — test added (open menu, change pathname, rerender → no dialog, `aria-expanded="false"`).
  - `[low]` `[patch]` (verification-gap) the `matchMedia("(min-width: 1024px)")` listener never runs in jsdom — test added with a stubbed `matchMedia` (change → dialog closes, listener removed).
  - `[false]` `[reject]` (intent) widths checked only as classes — the D12 browser check measured 1440 (rail 232, heading x=296, thread 640, no third column), 1200, 900 and 390.
  - `[false]` `[reject]` (intent) page header action is a `PageHeader` prop, not a layout slot — pages under `src/app/` are part of the composition root; shared layout imports no slice (ESLint clean).
  - `[low]` `[reject]` (intent) account placeholders at the route are the guard's generic ones — same as the blind row.
  - `[false]` `[reject]` (intent) the post-sign-out `/account` redirect is not tested in the frontend — verified in the browser (`/signin?next=%2Faccount`), `next` encoding pinned in 1.5 tests.
  - `[false]` `[reject]` (intent) `instant = false` only checked as exports — the browser check's console had no app errors.
  - `[false]` `[reject]` (intent) 200 % text / a11y only in completion notes — recorded under manual checks (D2) here and in `manual-checks.md`.
  - `[false]` `[reject]` (intent) unbuilt routes' rendering not tested — browser check: "Swing library" opened the not-found view.
  - `[false]` `[reject]` (intent) mock-mode footer only in the menu below 1024px — DESIGN.md: "rail footer (phone: menu sheet footer)".

## Design Notes

- **Title/meta via context.** The shell cannot know each page's title, and the top bar must show it on the phone. `PageHeader` registers `{title, meta, backHref}` in a shell context (layout effect, cleared on unmount); `TopBar` reads it. Pages stay in charge of their own header, and the layout stays the only place passing slice content into slots.
- **Shell outside the guard.** The rail holds only static links and the public `mock_mode`, so showing it during the `/api/me` load keeps the final layout (UX-DR45) with no player data.
- **Menu as the bottom sheet.** The AC names one `Sheet` with a bottom variant; the menu reuses it (hidden title "Menu", the wordmark visible at the top) rather than adding a side drawer.
- **Copy not given by the AC** (conservative): sign-out failure "Couldn't sign you out. Try again."; ≡ accessible name "Menu"; back chevron accessible name "Back".
- **Sign-out landing.** `/` is still the Story 1.1 placeholder; Story 1.7 replaces it.

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval skipped).
- `cd backend; uv run lint-imports` -- expected: all contracts kept.
- `docker compose up -d db`; `cd backend; TEST_DATABASE_URL=postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach_test uv run pytest -m pg -q` -- expected: pass.
- `cd frontend; npm test; npx tsc --noEmit; npm run build` -- expected: clean.

**Browser check (D12, story key `1-6-signed-in-app-shell-account-page-sign-out`):**
- Start as in Story 1.5: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000` and `FRONTEND_UPSTREAM=host.docker.internal:3000`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=1-6`, 1440×900: sign up a fresh account → `/swing/new` inside the shell: rail (`nav` "Main") with wordmark, "New swing" (`aria-current="page"`), no "Swings" heading, "Swing library", "Filming guide", "Account", footer "Mock mode"; thread content starts 64px right of the 232px rail; no third-column box. Click "Account" → `/account` with "Account" heading, the email, secondary "Sign out", `aria-current` on "Account". Click "Swing library" → not-found view. Resize 1200×900: rail, no third column. Resize 900×900: no rail, ≡ visible; click ≡ → sheet with the rail content, `aria-expanded="true"`; Esc closes, focus back on ≡. Resize 390×844 on `/account`: top bar ≡ · "Account"; `scrollWidth` = `clientWidth`; ≡ and "Sign out" ≥44px. Open ≡ and close via scrim tap. Click "Sign out" → lands on `/`; `aicoach_session` cookie gone; open `/account` → `/signin?next=%2Faccount`. Console: no app errors (browser lines for expected 401s allowed).
- Screenshots (1–3) to `docs/_bmad-output/implementation-artifacts/screenshots/1-6-signed-in-app-shell-account-page-sign-out/`: account at 1440, menu sheet at 390, account at 390.
- Clean up: `playwright-cli -s=1-6 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).

**Manual checks (D2):**
- Shell and `/account` at 200 % browser text: no lost content.
- On a real phone over the laptop's Wi-Fi: ≡ menu opens, swipe down closes it, sign out works.

## Verification Result

- `cd backend; uv run pytest -q` -- 843 passed, 26 skipped (pg/models/eval need env).
- `TEST_DATABASE_URL=…/aicoach_test uv run pytest -m pg -q` (scratch database on the Compose `db`) -- 4 passed.
- `uv run lint-imports` -- 4 kept, 0 broken.
- `cd frontend; npm test` -- ESLint clean, Vitest 362 passed (22 files, after the review patches); `npx tsc --noEmit` clean; `npm run build` clean (`/account` prerendered with the other routes).
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams, uvicorn with `LLM_MODE=mock`, `npm run dev`), `playwright-cli -s=1-6`:
  - 1440×900 after sign-up: rail 232px (`nav` "Main": wordmark, dark "New swing" with `aria-current="page"`, no "Swings" heading, "Swing library", "Filming guide", "Account", footer "Mock mode"); page heading at x=296 (64px from the rail), thread 640px, no third column.
  - "Account" → `/account` with the "Account" heading, the email, secondary "Sign out", `aria-current` on "Account". "Swing library" → not-found view.
  - 1200×900: rail, no third column. 900×900: no rail, ≡ opens the menu sheet with the rail content, `aria-expanded="true"`; Esc closes it and focus returns to ≡.
  - 390×844 on `/account`: top bar ≡ · "Account"; `scrollWidth` = `clientWidth`; ≡ 44×44, "Sign out" 52px high near the bottom; scrim tap closes the menu.
  - "Sign out" → `/`, `aicoach_session` cookie gone, no `/api/me` call after the 204; `/account` then → `/signin?next=%2Faccount`.
  - Console: only the browser's own lines for the expected 401 responses; no instant-navigation error.
  - Screenshots: [account 1440](screenshots/1-6-signed-in-app-shell-account-page-sign-out/01-account-1440.png), [menu sheet 390](screenshots/1-6-signed-in-app-shell-account-page-sign-out/02-menu-sheet-390.png), [account 390](screenshots/1-6-signed-in-app-shell-account-page-sign-out/03-account-390.png).
  - Cleaned up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop` (no `down -v`).
  - The review patches (handle-only mouse drag, header cleanup, two tests) were verified with Vitest only; they do not change the browser-checked paths (Esc, scrim, touch swipe, navigation).

## Auto Run Result

Status: done

**Summary:** A signed-in player now moves around AIcoach in one shell and can sign out. Backend: `POST /api/auth/signout` (auth + CSRF) answers 204 and expires `aicoach_session`, logging only the user id. Frontend: the shared bottom `Sheet` (Base UI dialog: focus trap and return, Esc / scrim / 80px swipe close unless `busy`, never stacked); the app shell in `src/shared/layout/` (232px paper-2 rail, 640px thread 64px from it, a 408px evidence slot from 1344px that renders nothing while empty, ≡ top bar and menu sheet below 1024px, phone top bar with title/meta or a back chevron, `PageHeader` publishing title/meta/back through a shell context); `(app)/layout.tsx` as the only place filling the slots; `/swing/new` inside the shell; the `account` slice with `/account` (title, email, secondary "Sign out"), sign-out that leaves for `/` and clears the query cache on unmount so it never bounces to `/signin`.

**Files changed:**
- `backend/app/modules/identity/{routes,service}.py` — signout route and log line.
- `backend/tests/{test_signout,test_openapi}.py` — signout cases and contract.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` — regenerated.
- `frontend/src/shared/ui/{sheet.tsx,sheet.test.tsx,index.ts}` — the shared Sheet.
- `frontend/src/shared/layout/{AppShell,RailContent,TopBar,PageHeader,shellContext}.tsx`, `shell.test.tsx`, `index.ts` — the shell.
- `frontend/src/modules/account/*` — account page, `useSignOut`, copy, tests.
- `frontend/src/modules/identity/RequireSignIn.tsx` — `div` wrappers (the shell owns `<main>`).
- `frontend/src/app/(app)/{layout.tsx,account/page.tsx,swing/new/page.tsx(+test)}`, `src/app/protected.test.tsx`, `src/app/tailwind-compile.test.ts` — composition, `instant = false`, new classes pinned.
- `docs/_bmad-output/implementation-artifacts/screenshots/1-6-…/*.png`, `manual-checks.md` — evidence and pending manual checks.

**Review findings:** 31 (high 0, medium 0, low 21, false 10). Patched 4 entries (all low): handle-only mouse/pen drag on the Sheet, `PageHeader` cleanup clears only its own header, tests for menu close on a path change and on widening past 1024px. Deferred: none. Rejected: all `false` rows and the low rows in the Review Triage Log with their reasons (stateless JWT by design, shared 401 description text, nested `aria-current`, cross-tab sign-out, rare gesture cases, guard-shaped placeholders at the route).

**Follow-up review recommendation:** `false` — patched entries at entry verdict: high 0, medium 0, low 4.

**Manual checks pending (D2):**
- Shell and `/account` on a real phone over plain HTTP (≡ menu, swipe down, scrim tap, sign out).
- 200 % text on the shell and `/account` at 1440 and 390, focus ring and tab order.
- Visual sign-off of rail, top bar, menu sheet and account page against the mockups.

**Residual risks:**
- Sign-out ends the session in this browser only; a copied cookie stays valid until it expires (stateless JWT, as in 1.5).
- While `/api/me` loads, `/account` shows the guard's generic dashed placeholders, not account-shaped ones.
- The menu sheet has no visible close button (Esc, scrim tap, swipe or following a link close it).
- No `env(safe-area-inset-bottom)` padding on the sheet; check on a notched phone during visual sign-off.
- Test account `d12-16-…@example.com` left in the dev database (listed in `manual-checks.md`).
- The CLAUDE.md `sesjonslogg` session log was not written (skill not available in this run).
