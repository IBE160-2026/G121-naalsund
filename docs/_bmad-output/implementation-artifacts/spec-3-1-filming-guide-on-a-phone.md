---
title: 'Story 3.1: Read the filming guide on a phone before filming'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: 'b2a32d6b07121630f808aba4ba22d2efec0ba886'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/epics.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/DESIGN.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** `/guide` does not exist (the landing's "Read the filming guide" CTA and the rail's "Filming guide" link both show the not-found view), and `/api/config` does not expose the six guide-step slugs that rejection reasons will link to. A player cannot learn how to film a clip AIcoach can read.

**Approach:** Build Story 3.1 of `epics.md` (lines 1512–1557; every AC binding, `[ASSUMPTION]`s and copy accepted, D1). Backend: the app loads `rules.yaml` once through `aicoach_engine.load_rules()` and `/api/config` returns `guide_steps` as a typed, ordered enum; regenerate `openapi.json` + `schema.d.ts`. Frontend: a new `src/modules/guide/` slice (slug list, copy keyed by slug, overview, step page, placement diagram) and public routes `src/app/guide/` and `src/app/guide/[slug]/` that show the landing header when signed out and the app shell when signed in.

## Boundaries & Constraints

**Always:**
- **Rules loading (backend):** new `app/core/rules.py` with `rules_path(settings) -> Path` (absolute as is; relative → the current working directory if the file exists there, else the repository root `BACKEND_DIR.parent`, so `uv run uvicorn` from `backend/` and Docker's `/app` both find `config/rules.yaml`) and a cached `get_rule_table() -> RuleTable` (`load_rules(rules_path(get_settings()))`, `lru_cache`, plus `cache_clear` reachable for tests). `lifespan` calls `get_rule_table()` first (after the JWT secret check), so an invalid file stops startup (spine: "A file that doesn't pass stops the app"). Core imports the engine only (no `app.modules`).
- **`/api/config`:** `ConfigOut` gains `guide_steps: list[GuideStep]` where `GuideStep` is a named string enum component built from `get_rule_table().guide_steps` in rules order (functional `Enum("GuideStep", [(s, s) for s in steps], type=str)` or equivalent), so OpenAPI shows `components.schemas.GuideStep.enum` = `["view","position","distance","frame-rate","framing","one-swing-light"]` and the config's `guide_steps` is that list in the same order. `service.get_config` fills it from `get_rule_table()`. Public, no auth, HEAD unchanged. Regenerate with `uv run python -m app.export_openapi` then `npm run gen:api`.
- **Backend tests:** `test_config.py` expects `guide_steps` in every response, asserts it equals `load_rules(<repo>/config/rules.yaml).guide_steps` and that every `reasons.*.guide_step` in that table is in the list (AR-7); `rules_path` resolution (absolute, cwd, repo-root fallback); `test_openapi.py` asserts the `ConfigOut` properties include `guide_steps` (array of `$ref GuideStep`) and the `GuideStep` enum order.
- **Guide slice `src/modules/guide/`:** `slugs.ts` exports `GUIDE_STEPS` (the six slugs, ordered, typed from `components["schemas"]["GuideStep"]`); `copy.ts` holds all guide strings keyed by slug: `rule` (one line, used as overview row and step headline), `reason` (2–4 lines); `GuideOverview`, `GuideStepPage`, `PlacementDiagram`, `StepDots`; `index.ts` public surface; tests. Imports only `@/shared/*`.
- **Step copy** (FR-4; rows 1–5 from `mockups/05-other-pages.svg`, step 6 adds light per the AC): 1 `view` "Down the line only"; 2 `position` "Phone at hand height, level"; 3 `distance` "2.4–3.7 m away, stable"; 4 `frame-rate` "120 fps recommended"; 5 `framing` "Whole body + club in frame"; 6 `one-swing-light` "One swing per clip, in good light". Reasons (2–4 short lines each, ink-2): step 3 verbatim from the mockup "Put the phone on a stand or your bag, behind your hands. Closer cuts off the club; further makes your joints too small to read."; the others written so the six together state every FR-4 item: DTL only (behind the player, looking down the target line; face-on cannot be read); hand height at address, level, on or parallel to the hands line; 2.4–3.7 m (8–12 ft) on a tripod or stable surface; 120 fps or higher recommended (slow motion), below 30 fps cannot be read; whole body and club in frame for the full swing; one swing per clip, good even light.
- **Overview `/guide`** (UX-DR37, mockup x=1005): `<h1>` "Film a readable swing" (`type-page-title`/`type-page-title-mobile`, or via `PageHeader` when in the shell), meta "6 steps · about a minute to read"; an `<ol>` of six rows, each one `<Link href="/guide/{slug}" id="{slug}">` filling the row (≥44px tall): paper-2 numbered circle, the rule in one line, a chevron (`lucide-react` `ChevronRight`, `aria-hidden`); under the rows one mono meta line exactly "AIcoach reads right-handed swings for now." (`type-meta font-mono text-ink-2`, check existing mono class); primary "I'm ready to film" `Link` to `/swing/new` styled with `buttonVariants({variant:"primary"})`, full width on phone, in the bottom third.
- **Step page `/guide/{slug}`** (UX-DR37/43, mockup x=1475): root element `id="{slug}"`; "Step n of 6" (`type-label-strong text-clay`); the rule as `<h1>` (`type-screen-headline-mobile`, larger from `md` allowed); a `bg-card` hairline `rounded-lg` card with `PlacementDiagram`; the reason in `type-body text-ink-2`; six 8px step dots (`size-2 rounded-full`, current `bg-clay`, others `bg-hairline`, wrapped in a labelled element e.g. `aria-label="Step n of 6"` with dots `aria-hidden`); Back (`buttonVariants({variant:"secondary"})`) and Next step (primary) side by side at the end of the column (bottom third on phone). Back on step 1 → `/guide`, otherwise previous step; Next → next step; on step 6 the primary reads "I'm ready to film" → `/swing/new`. Exactly one clay primary per screen.
- **`PlacementDiagram`** (`modules/guide/`; Story 3.7 moves it to `shared/ui`): inline SVG with `viewBox` and `className="h-auto w-full"` (no fixed width) drawn from the mockup step frame: dashed target line with an arrow and "target" label, a phone block labelled "phone", a ghost-body player ellipse labelled "you", teal mono "2.4–3.7 m · 8–12 ft". Token classes only (`stroke-ink-2`/`stroke-hairline`, `fill-ghost-body`, `fill-ink`, `fill-evidence-teal`…; pin any new arbitrary class in `tailwind-compile.test.ts`); `role="img"` + `aria-label` "Top-down placement: phone 2.4–3.7 m (8–12 ft) behind the player, at hand height, on the target line"; teal only on the distance text (measured-value colour rule).
- **Routes:** `src/app/guide/layout.tsx` composes a client frame that renders, signed out (or while `/api/me` loads / fails), `LandingHeader` with guide links (`links=[{href:"/signin",label:"Sign in"},{href:"/signup",label:"Create account",variant:"primary"}]`) + one `<main>` with the 20px phone gutter / centred 640px column; signed in (`useMe({ authRedirect: false })` returns data) the `AppShell` with empty slots (`recentSwings={null} topBarRight={null} evidence={null}`). Put the frame in `src/shared/layout/` (e.g. `PublicOrShellFrame`, imports only `@/shared/*`) or in `src/app/guide/` — never in a slice that `shared` would import. On the signed-out landing variant the "Create account" pill is not a second clay primary conflict: it is the header nav (as on the landing). `src/app/guide/page.tsx` (metadata "Filming guide · AIcoach") renders `GuideOverview`; `src/app/guide/[slug]/page.tsx` uses `generateStaticParams` from `GUIDE_STEPS`, calls `notFound()` for any slug not in `GUIDE_STEPS` (the Epic 1 `not-found.tsx` view), metadata "Step n · Filming guide · AIcoach". Neither route is under `(app)`, so `instant = false` is not required; if Next's dev instant-navigation check reports an error for these pages in the browser check, add `export const instant = false` to them and record it.
- **Signed in on a phone:** the step page's header registers `backHref="/guide"` via `PageHeader` (or `useRegisterShellHeader`) so the top bar shows the back chevron; the overview registers title "Filming guide" with no back target.
- **Frontend tests (Vitest):** `slugs.test.ts` reads `frontend/openapi.json` and asserts `GUIDE_STEPS` equals `components.schemas.GuideStep.enum` (same values, same order) and the `ConfigOut.guide_steps` items reference it (AR-28/AR-32); copy has an entry for every slug with a one-line rule and 2–4 reason lines (or ≤ 4 sentences); the six rules + reasons together contain "down the line", "hand height", "level", "2.4–3.7 m", "8–12 ft", "tripod" or "stable", "120 fps", "whole body", "club", "one swing", "light"; overview renders six links in order with `href` and `id` = slug, number circles, the exact meta line and the CTA `/swing/new`; step page renders "Step n of 6", headline, diagram `role="img"`, dots (current clay), Back/Next hrefs for steps 1, 3 and 6 (6 → "I'm ready to film" `/swing/new`), `id` = slug, one clay primary; unknown slug → `notFound` called; frame: signed out → landing header + one `<main>`; signed in → app shell rail with "Filming guide". Existing guards stay green (`style-rules.test.ts`, `design-tokens.test.ts`, `tailwind-compile.test.ts`, `eslint-boundaries.test.ts`, `schema-fresh.test.ts`).
- Styling only with Story 1.3 tokens (`p-7`=32px, `p-8`=64px, `gap-*` from the 4/8/12/16/20/24 scale, `type-*` utilities, colour tokens); no stock Tailwind sizes off the token scale; Tailwind `md`=768, `lg`=1024. Phone: no element wider than the viewport at 360px; controls ≥44×44px; focus ring untouched.

**Never:**
- No upload, no drop zone, no `/swing/new` change (Story 3.6), no rejection UI (3.8). No new dependency, no `NEXT_PUBLIC_*`, no middleware, no server actions/route handlers, no images/photos, no animation.
- The frontend never parses `rules.yaml` or maps reason codes; guide copy is UI copy in the guide module (not in `rules.yaml`, not in the backend).
- Do not hard-code the slug list anywhere in the backend; do not touch `docs/prd/`, the UX folder, `EVAL_DATA_DIR`, `.env`, `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Config | `GET /api/config`, signed in or out | `{mock_mode, consent, guide_steps:[6 slugs in rules order]}` | — |
| Bad rules file | `rules.yaml` fails `load_rules` | app startup raises `RulesError` (stops) | not caught |
| Relative `RULES_PATH` from `backend/` | `config/rules.yaml`, cwd=`backend/` | resolves to `<repo>/config/rules.yaml` | — |
| Signed out `/guide` | `/api/me` → 401 | landing header + overview, no redirect | 401 not shown |
| Signed in `/guide` | `/api/me` → 200 | app shell (rail with "Filming guide") + overview | — |
| `/api/me` fails | 500 / network | landing-header variant stays | ignored |
| Known slug | `/guide/frame-rate` | "Step 4 of 6", rule, diagram, Back→`/guide/distance`, Next→`/guide/framing` | — |
| Unknown slug | `/guide/sway` | Epic 1 not-found view (HTTP 404) | — |
| Ready to film signed out | click "I'm ready to film" | `/swing/new` → `/signin?next=/swing/new` → back after sign-in | existing guard |

</intent-contract>

## Code Map

- `backend/app/modules/system/{schemas.py,service.py,routes.py}` -- `ConfigOut(mock_mode, consent)`; `get_config(settings)`; routes add GET/HEAD `/api/config`. Add `GuideStep` + `guide_steps`.
- `backend/app/core/settings.py:41` -- `RULES_PATH="config/rules.yaml"` (relative; Docker cwd `/app`, compose mounts `./config:/app/config:ro`; dev runs uvicorn from `backend/`). `BACKEND_DIR` = `backend/`.
- `backend/app/main.py` `lifespan` -- add rule loading after `security.init_jwt_secret`. Tests use `ASGITransport` (no lifespan), so `get_rule_table()` must also work lazily.
- `backend/engine/src/aicoach_engine/rules.py:348` `load_rules(path) -> RuleTable`; `RuleTable.guide_steps: list[str]`, `reasons[code].guide_step` (cross-checked at load, `rules.py:289–296`). `config/rules.yaml:214` `guide_steps`.
- `backend/.importlinter` -- `app.core` must not import `app.modules`; core importing `aicoach_engine` is allowed.
- `backend/tests/test_config.py` -- exact-dict assertions `{"mock_mode", "consent"}` to extend (lines ~42–51, `set(ConfigOut.model_fields)`). `backend/tests/test_openapi.py::test_system_routes_are_in_the_contract` -- exact `ConfigOut` properties to extend. `backend/tests/engine/conftest.py:20` shows `REPO_ROOT / "config" / "rules.yaml"`.
- `backend/app/export_openapi.py` -- writes `frontend/openapi.json` (`uv run python -m app.export_openapi`); `frontend` `npm run gen:api` → `src/shared/api/schema.d.ts` (fresh-checked by `schema-fresh.test.ts`).
- `frontend/src/shared/layout/LandingHeader.tsx` -- `LandingHeader({links, end})`, `LandingHeaderLink {href,label,variant,desktopOnly}`; Server Component. `AppShell.tsx` -- slots `recentSwings/topBarRight/evidence`, owns `<main>`. `PageHeader.tsx` -- `title/meta/backHref` registers with the top bar. `RailContent.tsx:24` already links `/guide`.
- `frontend/src/app/(app)/layout.tsx` -- pattern for AppShell composition (`instant = false` comment). `src/app/not-found.tsx` + `shared/layout/NotFoundView.tsx` -- the not-found view (renders its own `<main>`).
- `frontend/src/shared/api/{useMe.ts,useConfig.ts,schema.d.ts}` -- `useMe({authRedirect:false})`; update `useConfig` doc comment.
- `frontend/src/shared/ui/button-variants.ts` -- `buttonVariants({variant})` usable from Server Components; landing uses `LANDING_CTA`-style `h-auto min-h-14 whitespace-normal` for 200 % text (`src/modules/landing/layout.ts`) — copy the idea, not the import.
- `frontend/src/modules/landing/*` -- pattern for a slice with `copy.ts`, inline SVG illustrations with token classes, `role="img"` labels, and tests (`LandingPage.test.tsx`).
- Mockup: `docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/mockups/05-other-pages.svg` -- phone frames "Filming guide" (x≈1005–1395, y≈150–800) and "Filming guide · step" (x≈1475–1865): overview title y=168, rows y=252…552, CTA y≈750; step label y=152, headline y=188, diagram card (target 346,266; phone 77,356; you 256,356; distance 166,408), reason y=506, Back/Next y≈750.
- Guards: `src/style-rules.test.ts` (no raw hex in `.tsx`, no gradients/shadows except `shadow-hero`, no "save"), `src/app/tailwind-compile.test.ts` (pin new arbitrary classes), `src/eslint-boundaries.test.ts` (shared never imports modules/app; app imports slices only via index).

## Tasks & Acceptance

**Execution:**
- `backend/app/core/rules.py` -- `rules_path`, cached `get_rule_table` -- single loader entry for the app.
- `backend/app/main.py` -- load the rule table at startup.
- `backend/app/modules/system/schemas.py`, `service.py` -- `GuideStep` enum from the rule table, `guide_steps` in `ConfigOut`/`get_config`.
- `backend/tests/test_config.py`, `backend/tests/test_rules_loading.py` (new), `backend/tests/test_openapi.py` -- the assertions above.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate.
- `frontend/src/modules/guide/{slugs.ts,copy.ts,GuideOverview.tsx,GuideStepPage.tsx,PlacementDiagram.tsx,StepDots.tsx,index.ts,*.test.ts(x)}` -- the slice and its tests.
- `frontend/src/shared/layout/PublicOrShellFrame.tsx` (+ export, test) or `frontend/src/app/guide/frame.tsx` -- signed-out landing header / signed-in shell.
- `frontend/src/app/guide/{layout.tsx,page.tsx}`, `frontend/src/app/guide/[slug]/page.tsx` (+ route tests for `notFound` and static params) -- routes.
- `frontend/src/app/tailwind-compile.test.ts` -- pin any new arbitrary classes.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- append the D2 checks below.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest -q` and `uv run lint-imports` run, then all pass and `frontend/openapi.json` is fresh.
- Given the frontend, when `npm test`, `npx tsc --noEmit` and `npm run build` run, then all are clean, and `/guide` plus the six `/guide/{slug}` pages build without errors.
- Given the running stack with `LLM_MODE=mock`, when the D12 browser check below runs, then every step shows what it names and the console has no app errors.

## Spec Change Log

- Step 3 reason: the mockup sentence is kept verbatim, preceded by "Keep it 2.4–3.7 m (8–12 ft) from you, on a tripod or anything stable." The verbatim mockup text alone does not state "8–12 ft" or "tripod", which the copy test (and FR-4) require; 3 sentences, within the 2–4 limit.
- Verification line for step 3 said "Next step → `/guide/framing`"; step 4 is `frame-rate`, so step 3's Next goes to `/guide/frame-rate` (consistent with the I/O matrix row for `/guide/frame-rate`). Tests and the browser check use the correct order.
- `src/app/guide/[slug]/page.tsx` sets `export const instant = false`: the dev instant-navigation check reported "Route /guide/[slug]: Next.js encountered URL data during prerendering or a navigation" in the browser console on client navigation from the overview. The six slugs are still prerendered via `generateStaticParams`.
- The overview and step pages register the phone top-bar header through a small client island `GuideShellHeader` (`useRegisterShellHeader`, now exported from `@/shared/layout`); `GuideStep` is exported as a type from `@/shared/api` (the ESLint rule forbids re-declaring an API schema name).
- The guide slice also imports `@/lib/utils` (`cn`), as the landing slice does.

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 26 findings — high 0, medium 0, low 17, false 9, maybe-false 0
- findings:
  - `[low]` `[patch]` (blind) `schemas.py` loads the rule table at import while `rules.py` says schemas call it lazily — docstring in `app/core/rules.py` and the `main.py` comment now say the system schemas load it at import (a bad file stops the app on `import app.main`), the lifespan call stays as the explicit startup step.
  - `[false]` `[reject]` (blind) `test_bad_rules_file_stops_the_app_lifespan` may pass from the import, not the lifespan — the test imports `create_app` before setting the bad `RULES_PATH` and the fixture clears the cache, so only `lifespan` can raise inside `pytest.raises`; an import failure would error outside it.
  - `[low]` `[reject]` (blind) diagram aria-label says "on the target line" while the phone sits on the hands line — the label text is fixed by the spec's intent contract; DTL means behind the player looking down the target line, so the wording is defensible; changing it means editing the spec.
  - `[false]` `[reject]` (blind) slugs hard-coded in tests break the "no hand-written list" rule — the rule is for backend source; the test literals are deliberate pins and the backend tests also compare with `load_rules()`.
  - `[false]` `[reject]` (blind) frontend never reads runtime `guide_steps` — the AC specifies a module slug list tested against the committed `openapi.json`, and `test_openapi_is_fresh` guards regeneration.
  - `[false]` `[reject]` (blind) missing `dynamicParams = false`; `instant` not a Next option — unknown slugs call `notFound()` and returned 404 in the browser check; `instant` is the option this Next version uses across `(app)`.
  - `[low]` `[patch]` (blind) "Step n of 6" announced twice (visible label + dots `role="img"`) — dots container is now `aria-hidden` with no role/label; test asserts it.
  - `[low]` `[reject]` (blind) top-bar back (to `/guide`) differs from in-page Back (previous step) — the spec sets `backHref="/guide"` (up to the overview, like other sub-pages); in-page Back walks the steps per the AC.
  - `[low]` `[reject]` (blind) step headline has no desktop size — the spec allows but does not require a larger `md` size; the mockup is phone-only; cosmetic.
  - `[false]` `[reject]` (blind) no focus ring on row links — `globals.css:475` sets the teal `:focus-visible` outline on every element.
  - `[false]` `[reject]` (blind) unrelated HEAD test — the spec says HEAD stays unchanged; the test guards that.
  - `[low]` `[patch]` (blind) `main.py` import out of sorted order — moved between `app.core.logging` and `app.core.settings`.
  - `[low]` `[reject]` (blind) frame loading state / one-way switch untested — the loading branch is the same code path as the 401 branch (tested); sign-out and delete clear the query cache.
  - `[low]` `[reject]` (blind) small cleanups (`md:h-auto` repeat, step-3 copy repetition, `StrEnum`) — cosmetic; the step-3 copy is recorded in the Spec Change Log.
  - `[low]` `[patch]` (edge) import-time loading runs before the lifespan — same root cause as the first row; docstring fixed. The app still stops on a bad file.
  - `[low]` `[reject]` (edge) stale `GuideStep` after `get_rule_table.cache_clear()` with a different file — only tests clear the cache; no runtime path reloads rules.
  - `[low]` `[reject]` (edge) the import-time failure path has no test — same stop behaviour as the tested lifespan path; a fresh-process test adds cost for no new outcome.
  - `[low]` `[reject]` (edge) repo-root fallback in Docker resolves to `/config/rules.yaml` silently — only when the mounted file is missing; `load_rules` then fails naming that path, so the error is traceable.
  - `[low]` `[reject]` (edge) stale `me.data` after a later 401 keeps the shell — React Query keeps data on error, but sign-out/delete clear the cache and the shell shows no personal data; rare and the fix adds state handling.
  - `[false]` `[reject]` (edge) unknown slug via unsafe cast gives `/guide/undefined` — the route guards with `isGuideStep` and the prop is typed `GuideStep`; unreachable.
  - `[low]` `[reject]` (edge) top-bar back vs in-page Back disagree — same as the blind row above; spec-defined.
  - `[low]` `[patch]` (verification-gap) no test renders a guide page in the signed-in shell — new `modules/guide/GuideInShell.test.tsx`: step page → top bar "Filming guide" + Back `/guide`; overview → ≡ Menu, no Back.
  - `[low]` `[patch]` (verification-gap) the route layout's header links are untested — new `app/guide/layout.test.tsx` asserts exactly Sign in `/signin` and clay Create account `/signup`.
  - `[false]` `[reject]` (intent) `schema.d.ts` missing from the patch — it was left out of the review diff on purpose (generated); it is committed and checked by `schema-fresh.test.ts`.
  - `[false]` `[reject]` (intent) 360px / 200 % checks are pending, not done — the AC says checked manually; D2 records them in `manual-checks.md` without blocking; the browser check measured 360×740 at 100 %.
  - `[low]` `[reject]` (intent) `max-w-[1440px]` arbitrary value on the header — matches the landing frame width; layout bound, not a type/spacing size.

## Design Notes

- **Enum from the rule table, not a hand-written list.** The spine says guide-step slugs are defined in `rules.yaml` and exposed in OpenAPI. Building `GuideStep` from `get_rule_table()` at schema import keeps one source: renaming a slug in `rules.yaml` makes `test_openapi_is_fresh` fail until the export is regenerated, and then the frontend `slugs.test.ts` fails until `GUIDE_STEPS` and the copy are updated (AR-28, AR-32). Loading at import also means a bad `rules.yaml` stops the app before it serves.
- **`RULES_PATH` resolution:** relative to cwd first (Docker `/app`, CLI from the repo root), then the repo root (dev `uvicorn` from `backend/`, pytest). Absolute paths unchanged.
- **Static pages, client frame.** Overview and step pages are server-rendered static content; only the frame decides landing header vs app shell after `/api/me`. A signed-in player sees the landing-header variant for one round trip — never the reverse (same trade-off as `/` in Story 1.7). Filling `AppShell` slots outside `(app)/layout.tsx` is a second composition root with all-null slots; recorded here as the conservative reading of AR-28.
- **Signed-out header links:** only "Sign in" and "Create account": the landing's in-page anchors do not exist on the guide.
- **Step 6 rule** adds "in good light" to the mockup's "One swing per clip" because the AC requires the six steps to state good light (ACs win over the mockup, D1.7). Reasons other than step 3 are written here (the mockup shows only step 3), within FR-4.
- **One diagram for all six steps** (UX-DR37 describes one placement diagram); Story 3.7 moves it to `shared/ui`.

## Verification

**Commands:**
- `cd backend; uv run pytest -q; uv run lint-imports` -- expected: all pass.
- `cd frontend; npm test; npx tsc --noEmit; npm run build` -- expected: clean; build lists `/guide` and `/guide/[slug]` (six params).

**Browser check (D12, story key `3-1-filming-guide-on-a-phone`):**
- Start as in Story 1.7: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `http://localhost:8080/api/config` → `guide_steps` = the six slugs in order.
- `playwright-cli -s=3-1`, signed out, 390×844, open `/guide`: landing header (wordmark, Sign in, Create account); h1 "Film a readable swing"; six row links in order with `href=/guide/{slug}` and `id={slug}`; meta "AIcoach reads right-handed swings for now."; "I'm ready to film" → `/swing/new`; `scrollWidth` = `clientWidth`; row links and buttons ≥44px tall.
- Click row 3 → `/guide/distance`: "Step 3 of 6" (clay), headline, diagram SVG with "2.4–3.7 m · 8–12 ft", six dots (third clay), Back → `/guide/position`, Next step → `/guide/framing`; root `id="distance"`; no horizontal scroll at 390 and at 360×740. Open `/guide/view` → Back goes to `/guide`; `/guide/one-swing-light` → primary "I'm ready to film" → `/swing/new` → redirected to `/signin?next=%2Fswing%2Fnew` (signed out).
- `/guide/sway` → the not-found view.
- Sign up a fresh account, open `/guide` at 1344×900: app shell with the rail ("Filming guide"), overview inside; open `/guide/frame-rate` at 390: top bar back chevron to `/guide`.
- Console: no app errors (the expected `/api/me` 401 line allowed).
- Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/3-1-filming-guide-on-a-phone/`: overview signed out 390, step 3 at 390, overview signed in 1344.
- Clean up: `playwright-cli -s=3-1 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).

**Verification result (2026-12-04):**
- Backend: `uv run pytest -q` 864 passed, 28 skipped (pg/models/eval markers); `uv run lint-imports` 4 contracts kept; `frontend/openapi.json` regenerated and fresh.
- Frontend: `npm test` (ESLint + Vitest) 31 files / 528 tests passed; `npx tsc --noEmit` clean; `npm run build` clean, lists `/guide` and `/guide/[slug]` with the six slugs.
- Browser (D12, `LLM_MODE=mock`, via Caddy on 8080): `/api/config` `guide_steps` = the six slugs in order. Signed out at 390×844: landing header (wordmark, Sign in, Create account), h1, six row links (href/id = slug, 50px tall), the right-handed meta line, "I'm ready to film" → `/swing/new` (56px, bottom third), scrollWidth = clientWidth. `/guide/distance`: "Step 3 of 6" in clay, headline, diagram with "2.4–3.7 m · 8–12 ft", third dot clay, Back → `/guide/position`, Next → `/guide/frame-rate`, root id `distance`, no horizontal scroll at 390 and 360×740. `/guide/view` Back → `/guide`; `/guide/frame-rate` Back → `/guide/distance`, Next → `/guide/framing`; `/guide/one-swing-light` "I'm ready to film" → `/signin?next=%2Fswing%2Fnew`. `/guide/sway` → not-found view (HTTP 404). Signed up a fresh account: `/guide` at 1344×900 in the app shell, rail "Filming guide" `aria-current=page`, one `<main>`; `/guide/frame-rate` at 390 shows the top-bar back chevron → `/guide` and title "Filming guide"; overview shows ≡. Console: only the expected `/api/me` 401 signed out; no errors signed in.
- Screenshots: [overview signed out 390](screenshots/3-1-filming-guide-on-a-phone/overview-signed-out-390.png), [step 3 at 390](screenshots/3-1-filming-guide-on-a-phone/step-3-distance-390.png), [overview signed in 1344](screenshots/3-1-filming-guide-on-a-phone/overview-signed-in-1344.png).

**Manual checks pending** (D2, in `manual-checks.md`): 200 % text at 360px on all seven guide pages; real phone over Wi-Fi + visual sign-off; remove the test account `guide-3-1-…@example.com`.

**Manual checks (D2), recorded in `manual-checks.md`:**
- Overview and all six step pages at 360px with browser text at 200 %: no horizontal scroll, all text readable, Back/Next in the bottom third, 44×44 hit areas, teal focus ring on every control.
- Guide on a real phone over the laptop's Wi-Fi; visual sign-off against `mockups/05-other-pages.svg`.

## Auto Run Result

Status: done

**Summary:** The public filming guide is built. `/guide` shows six numbered step rows (each a link with `id` = slug), the right-handed meta line and "I'm ready to film" → `/swing/new`; `/guide/{slug}` shows "Step n of 6" in clay, the rule as headline, the top-down placement diagram (SVG with `viewBox`, teal "2.4–3.7 m · 8–12 ft"), the reason, six step dots and Back / Next step (step 6: "I'm ready to film"). Signed out the pages use the Story 1.7 `LandingHeader` (Sign in, Create account); signed in they sit in the app shell. Unknown slugs show the Epic 1 not-found view. The backend loads `rules.yaml` once via `load_rules()` and `/api/config` returns `guide_steps` as the `GuideStep` enum built from it; `openapi.json` and `schema.d.ts` are regenerated, and a Vitest test ties the frontend slug list to the committed contract.

**Files changed:**
- `backend/app/core/rules.py` -- `rules_path()` (cwd, then repo root) and cached `get_rule_table()`.
- `backend/app/main.py` -- loads the rule table at startup.
- `backend/app/modules/system/{schemas,service}.py` -- `GuideStep` enum from the rule table; `guide_steps` in `ConfigOut`.
- `backend/tests/{test_config,test_openapi,test_rules_loading}.py` -- config, contract and loader tests.
- `frontend/openapi.json`, `frontend/src/shared/api/{schema.d.ts,index.ts,useConfig.ts}` -- regenerated contract, `GuideStep` type.
- `frontend/src/modules/guide/*` -- slugs, copy, overview, step page, placement diagram, step dots, shell-header island, tests.
- `frontend/src/shared/layout/{PublicOrShellFrame.tsx,publicOrShellFrame.test.tsx,index.ts,AppShell.tsx}` -- signed-out landing header / signed-in shell frame.
- `frontend/src/app/guide/{layout,page,[slug]/page}.tsx` (+ tests) -- the routes.
- `frontend/src/app/tailwind-compile.test.ts` -- new token classes pinned.
- `docs/_bmad-output/implementation-artifacts/{manual-checks.md,screenshots/3-1-filming-guide-on-a-phone/*}` -- D2 checks, D12 screenshots.

**Review findings:** 26 findings (high 0, medium 0, low 17, false 9). Patched (all low): rules-loading docstring/comment and import order; step dots hidden from screen readers (no double announcement); new test of guide pages in the signed-in shell (top-bar title and back target); new test of the route layout's header links. Deferred: none. Rejected: see the Review Triage Log above, each with its reason.

**Follow-up review recommendation:** false — patched entries: high 0, medium 0, low 5 (four entries; one grouped).

**Verification:** after the patches, `uv run pytest -q` 864 passed, 28 skipped; `uv run lint-imports` 4 contracts kept; `npm test` (ESLint + Vitest) 33 files / 531 tests passed; `npx tsc --noEmit` clean; `npm run build` clean (`/guide` static, the six `/guide/{slug}` prerendered). D12 browser check passed (see Verification result above); the review patches change only screen-reader attributes and tests, so the screenshots stand.

**Residual risks:** a signed-in player sees the landing-header variant for one `/api/me` round trip; the `GuideStep` enum is fixed at import, so changing `rules.yaml` needs a restart and a contract regeneration; the step-3 reason adds one sentence in front of the mockup text, and steps 1, 2, 4, 5, 6 reasons are new copy (recorded under D1.7) for the author's visual sign-off.

**Manual checks pending (D2):** 200 % text at 360px on all seven guide pages; the guide on a real phone over Wi-Fi with visual sign-off against `mockups/05-other-pages.svg`; remove the test account `guide-3-1-…@example.com`.
