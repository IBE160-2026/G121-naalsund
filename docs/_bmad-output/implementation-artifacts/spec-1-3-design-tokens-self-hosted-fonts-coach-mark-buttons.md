---
title: 'Story 1.3: Make AIcoach look like itself: design tokens, self-hosted fonts, coach mark and buttons'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: '3d3fb9a2efc2c94592054c98e1f7ba96f67b488d'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/DESIGN.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** The frontend still carries shadcn's neutral oklch theme (with a `.dark` block), system fonts and an unstyled placeholder, so nothing renders in AIcoach's paper/clay/teal look and there are no shared brand or button primitives for the page stories (1.4+) to build on.

**Approach:** Replace the shadcn theme in `globals.css` with a light-only Tailwind v4 `@theme` holding every DESIGN.md frontmatter token, load Newsreader / Figtree / IBM Plex Mono through `next/font/google` (self-hosted at build), add the `CoachMark`, `Wordmark` and restyled `Button` primitives, global focus-ring and reduced-motion rules, and Vitest guards (token parity with DESIGN.md, banned-pattern source scans). The placeholder home page shows the 34px wordmark and the "Mock mode" line in `meta` ink-2.

## Boundaries & Constraints

**Always:**
- DESIGN.md (`docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/DESIGN.md`) frontmatter is the single source of token values; the frontend only reads it (in the test).
- `@theme` variable naming: colours `--color-<name>`, radii `--radius-<name>`, spacing `--spacing-<name>` (keys `1`…`8` and the named ones), typography `--text-<name>` (size) with `--text-<name>--line-height` (where given), `--text-<name>--font-weight`, `--text-<name>--font-family` (`var(--font-serif|--font-sans|--font-mono)` by family) and `--text-<name>--font-style: italic` (only `coach-name`, `feel-cue`, `feel-cue-mobile`). Font families: `--font-serif`, `--font-sans`, `--font-mono` built from the `next/font` CSS variables plus fallbacks Georgia / Arial / Consolas.
- Every typography token is usable as one class `type-<name>` that applies family, size, weight, line height and italic (e.g. `type-wordmark-large`, `type-meta`, `type-button`).
- Light only: `html { color-scheme: light }`, `body` on `paper` with `ink` text in `font-sans`; default border colour `hairline`.
- Global `:focus-visible` = `2px solid` evidence-teal outline, `outline-offset: 2px`; under `prefers-reduced-motion: reduce`, `scroll-behavior: auto` and transitions/animations off.
- `measure-in-serif` utility: `font-family` mono, `font-size: 0.86em`.
- Colours in components only through token classes or `var(--color-*)`; SVG fills/strokes too.
- `CoachMark` is always `aria-hidden` and not focusable; `Wordmark` has accessible name "AIcoach".
- `Button` renders a native `<button type="button">` by default (overridable via `type`), radius full, `type-button` text; the disabled primary uses the native `disabled` attribute.
- English-only copy; `<html lang="en">`.

**Never:**
- No dark tokens, `.dark` block, `@custom-variant dark` or `dark:` classes; no shadcn default palette variables (`--background`, `--primary`, `--muted`, `--sidebar*`, `--chart-*`, `--destructive`, …) and no Tailwind default colour palette usable (clear it with `--color-*: initial;` before the tokens).
- No `fonts.googleapis.com` / `fonts.gstatic.com` link or `@import`, no CDN, no `next/font/local` files committed.
- No shadows except `shadow-hero`, no gradients, no red fills, no raw hex / `rgb(`/`rgba(` in `src/**/*.tsx`.
- No new pages, shell, rail, inputs or sheets (Stories 1.4–1.6); no backend changes; do not touch `docs/prd/`, the UX folder, `EVAL_DATA_DIR` or `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Token parity | DESIGN.md frontmatter vs `globals.css` `@theme` | every colour, radius, spacing and typography value present and equal (hex compared case-insensitively, px strings exact) | test names each missing/different token |
| Token drift | a token removed or changed in `@theme` | parity test fails | — |
| Min size | any `--text-*` size | ≥ 12px | test fails below 12px |
| Raw colour | `"#A4462A"` or `rgb(` in a `src/**/*.tsx` | scan fails with file:line | — |
| Shadcn palette | `bg-primary`, `text-muted-foreground`, `bg-background`, `border-input`, `bg-red-500`, `text-neutral-600` in `src/` | scan fails | `bg-card`, `text-ink` pass |
| Depth rules | `shadow-md`, `shadow`, `bg-gradient-to-r`, `bg-linear-to-r`, `bg-red-50` | scan fails | `shadow-hero` passes; `--color-shadow-hero` in CSS passes |
| Banned patterns | `autoPlay`/`autoplay`, `"Save"`, `>Saved<`, a carousel package in `package.json` | scan fails | identifiers like `onSave`/`saveClip` pass (only string literals and JSX text are checked) |
| Fonts | `layout.tsx` source | three `next/font/google` imports with the listed weights/styles, `variable`, fallbacks; no Google hosts anywhere in `src/` | — |
| Button primary | `<Button>Go</Button>` | `type="button"`, `bg-clay text-on-clay rounded-full h-14 md:h-13 type-button` | — |
| Button disabled | `<Button disabled>` | native `disabled`, `bg-paper-2 text-ink-2` applied, click does not fire | — |
| Button secondary / dark | `variant="secondary"` / `"dark"` | card + `border-[1.4px] border-ink` at 52px / ink + `text-ink-on-dark` at 44px (`h-11`) | — |
| Home 390px | placeholder at 390×844 | 34px wordmark, "Mock mode" in `type-meta text-ink-2`, `scrollWidth <= clientWidth` | — |

</intent-contract>

## Code Map

- `frontend/src/app/globals.css` -- today: shadcn `@theme inline` mapping to oklch `:root` vars, a `.dark` block, `@custom-variant dark`, `@layer base` with `border-border outline-ring/50` and `bg-background text-foreground`. Replace entirely (keep `@import "tailwindcss"`, `tw-animate-css`, `shadcn/tailwind.css` — the latter only adds `data-*` variants and accordion keyframes, no colours).
- `frontend/src/app/layout.tsx` -- root layout with `<html lang="en" className="h-full antialiased">`; add the three `next/font/google` calls (`subsets: ["latin"]`, `display: "swap"`, `variable: "--font-newsreader" | "--font-figtree" | "--font-plex-mono"`, `fallback`), put the `.variable` classes on `<html>`. API reference: `frontend/node_modules/next/dist/docs/01-app/03-api-reference/02-components/font.md` (read it first, per `frontend/AGENTS.md`). Newsreader and Figtree are variable fonts; IBM Plex Mono is not (explicit weights).
- `frontend/src/app/page.tsx` + `mock-mode-label.tsx` -- placeholder `<h1>AIcoach</h1>` + `MockModeLabel` (`<p>Mock mode</p>`). `page.test.tsx` asserts `getByRole("heading", {level: 1, name: "AIcoach"})` and "Mock mode" — keep both green.
- `frontend/src/shared/ui/.gitkeep`, `frontend/src/shared/layout/.gitkeep` -- empty dirs to fill; ESLint forbids `src/shared/**` importing `@/modules` or `@/app`.
- `frontend/src/lib/utils.ts` -- `cn` re-export (shadcn alias `@/lib/utils`); reuse for class merging. `class-variance-authority` and `@base-ui/react` (`@base-ui/react/button`) are installed: the shadcn base-nova Button is `ButtonPrimitive` from Base UI + `cva`.
- `frontend/components.json` -- shadcn `base-nova`, `ui` alias `@/components/ui`; set `aliases.ui` to `@/shared/ui` and `components` to `@/shared` so later `shadcn add` lands in the slice; `baseColor` stays (unused once the vars are gone).
- Coach mark geometry (from `mockups/02-upload.svg`, rail mark r=13.2): `viewBox="0 0 26.4 26.4"`, circle `cx=13.2 cy=13.2 r=13.2` clay; flag `M9.9 19.8 L9.9 5.94 L19.14 9.24 L9.9 12.54` fill+stroke on-clay, stroke-width 1.58, round caps/joins; ground `M5.28 20.06 Q13.2 17.16 21.12 20.06` stroke on-clay, width 1.32, no fill, round cap. Wordmark: mark then ~6px gap then `<span class="text-clay italic">AI</span><span class="text-ink">coach</span>`.
- `frontend/vitest.config.ts` -- jsdom, includes `src/**/*.test.{ts,tsx}`; tests read files with `node:fs` relative to the repo (`frontend/..` = repo root for DESIGN.md).
- `frontend/package.json` -- add devDependency `yaml` (DESIGN.md frontmatter parsing; `js-yaml` is only transitive). `typescript` is available for AST-based scanning of string literals / JSX text.

## Tasks & Acceptance

**Execution:**
- `frontend/src/app/globals.css` -- light-only `@theme` with `--color-*: initial;` then all tokens per the naming rule; `--font-serif/sans/mono`; `type-<name>` utilities for all 45 typography tokens; `measure-in-serif` utility; base layer (color-scheme, body paper/ink/sans, border hairline), `:focus-visible` ring, reduced-motion block -- UX-DR1, UX-DR2, UX-DR49.
- `frontend/src/app/layout.tsx` -- `next/font/google` Newsreader (400/500/600 + italic 400/500), Figtree (400–700), IBM Plex Mono (400/500/600); variables on `<html lang="en">`; metadata description in English -- UX-DR2, NFR-2, NFR-6.
- `frontend/src/shared/layout/CoachMark.tsx`, `Wordmark.tsx`, `index.ts` -- `CoachMark({size = 28, className})` inline SVG with token colours, `aria-hidden="true"`, `focusable="false"`; `Wordmark({size: "rail" | "signin" = "rail"})` → `type-wordmark` + 26px mark / `type-wordmark-large` + 26px mark (DESIGN: mark is 26px inside the wordmark at both sizes), accessible name "AIcoach" -- UX-DR6.
- `frontend/src/shared/ui/button.tsx`, `index.ts` -- restyled shadcn Button (Base UI primitive + `cva`), variants `primary` (default) / `secondary` / `dark`, disabled styles for primary, `type="button"` default, usage comment "one clay primary per screen; later page stories assert it" -- UX-DR43, UX-DR3.
- `frontend/src/app/page.tsx` -- `<main>` on paper with `px-gutter-mobile`, `<h1>` wrapping `<Wordmark size="signin" />`, then `MockModeLabel`; `mock-mode-label.tsx` → `<p className="type-meta text-ink-2">` -- UX-DR1, UX-DR6.
- `frontend/components.json` -- aliases point to `@/shared/ui` / `@/shared` -- AR-28.
- `frontend/src/app/design-tokens.test.ts` -- parse DESIGN.md frontmatter (`yaml`), parse `@theme` custom properties from `globals.css`; assert every colour, radius, spacing and typography token (size, weight, line height, family, italic) is present with the exact value; every `--text-*` size ≥ 12px; no `.dark`/`dark:`/`prefers-color-scheme: dark`; `color-scheme: light`; body paper/ink; a `type-<name>` utility exists for each typography token; focus-visible and reduced-motion rules present; `measure-in-serif` is mono at 0.86em -- UX-DR1, UX-DR2, UX-DR49.
- `frontend/src/app/fonts.test.ts` -- source scan of `layout.tsx` (families, weights, italic, `variable`, fallbacks, `lang="en"`); scan of all `src/` files (and `next.config.ts`) for `fonts.googleapis.com`/`fonts.gstatic.com` -- UX-DR2, NFR-6.
- `frontend/src/style-rules.test.ts` -- recursive scan of `src/` (excluding this test file) per the matrix: raw hex/`rgb(`/`rgba(` in `.tsx`; shadcn default palette and Tailwind default colour classes; `shadow*` except `shadow-hero`; gradient utilities (`bg-gradient-*`, `bg-linear-*`, `bg-radial*`, `bg-conic*`); red fills (`(bg|fill)-(red|rose)-*`, `bg-destructive`); `autoPlay`/`autoplay`; `Save`/`Saved` (case-insensitive whole word) in string literals, template text and JSX text via the TypeScript AST; carousel packages (`carousel`, `swiper`, `slick`, `embla`, `keen-slider`, `flickity`, `glide`) in `package.json`; each rule also has a fixture assertion proving it fires on a bad snippet and passes a good one -- UX-DR1, UX-DR3, UX-DR50, AR-28.
- `frontend/src/shared/ui/button.test.tsx`, `frontend/src/shared/layout/brand.test.tsx` -- every variant's token classes, `type="button"`, disabled attribute + no click; mark size defaults (28 / 26 in the wordmark), `aria-hidden`, wordmark name "AIcoach" and its two sizes -- UX-DR6, UX-DR43.
- `frontend/src/app/page.test.tsx` -- additionally assert the h1 contains the signin wordmark and "Mock mode" carries `type-meta text-ink-2`.

**Acceptance Criteria:**
- Given the frontend, when `npm test` runs, then ESLint is clean and every Vitest test passes, including the token parity, font, style-rule, button and brand tests.
- Given `npx next build` on the host, when it finishes, then it succeeds and the three families are emitted as self-hosted files under `.next/static/media/`.
- Given the running dev stack on :8080 with `LLM_MODE=mock` and requests to `fonts.googleapis.com`/`fonts.gstatic.com` blocked in the browser, when the home page loads at 1344×900 and 390×844, then the 34px wordmark ("AI" clay italic Newsreader, "coach" ink) and "Mock mode" in 12.5px Figtree ink-2 render on paper, `document.fonts.check` is true for Newsreader, Figtree and IBM Plex Mono, no request goes to a Google font host, there is no horizontal scroll at 390px, and the console has no errors.
- Given keyboard focus on a focusable element in the browser, when it is focused with Tab, then the computed outline is 2px solid evidence-teal with 2px offset.

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 36 findings — high 0, medium 5, low 22, false 9, maybe-false 0
- findings:
  - `[false]` `[reject]` (intent) visible result only checked at source/jsdom level — the D12 browser check ran against the running app (computed colours, fonts, focus ring, 390px width), and `tailwind-compile.test.ts` now compiles the CSS.
  - `[false]` `[reject]` (intent) offline-phone manual check not recorded — recorded under Manual checks pending and in `manual-checks.md` at finalisation.
  - `[low]` `[patch]` (intent) spacing 7/8 choice undocumented — same root cause as the spacing row below; comment added in `globals.css` and pinned in the compile test.
  - `[low]` `[reject]` (intent) Newsreader/Figtree loaded as `weight: "variable"` instead of the listed weights — the variable files cover 400–700 and italic, so every listed weight renders (browser: Newsreader 200–800 normal+italic, Figtree 300–900 loaded).
  - `[low]` `[reject]` (intent) DESIGN.md `components` block not parity-checked — the AC lists colours, typography, radii and spacing; button and mark dimensions are asserted by the component tests.
  - `[false]` `[reject]` (intent) Button is not a "restyled shadcn file" — it is the shadcn base-nova structure (Base UI `Button` + `cva`), restyled through tokens.
  - `[low]` `[reject]` (intent) Save scan is case-insensitive and wider than the AC — stricter on purpose (banned copy in any case); no false positive today.
  - `[low]` `[patch]` (blind) `--spacing-1…8` override Tailwind's numeric 7/8 (32/64px) — comment in `globals.css` states numeric 1–8 follow DESIGN.md and stock shadcn sizes must be restyled; compile test pins `h-8` → `var(--spacing-8)`, `h-13` → base multiplier.
  - `[medium]` `[patch]` (blind) default `--text-*`, `--radius-*` and other shadow scales still usable (`text-sm`, `rounded-2xl`) — `--text-*`, `--radius-*`, `--inset-shadow-*`, `--drop-shadow-*`, `--text-shadow-*` reset to `initial` before the tokens; test asserts the order; compile test shows `text-sm`/`rounded-2xl` generate nothing.
  - `[low]` `[patch]` (blind) parity is one-directional — reverse check added for `--color|radius|spacing|text-*`, with an extra-`--color-foo` fixture.
  - `[medium]` `[patch]` (blind) Tailwind's default `dark:` variant is active and no scan catches `dark:` in TSX — "dark: variant" scan rule with fixtures; `layout.tsx` exports `viewport = { colorScheme: "light" }`.
  - `[low]` `[patch]` (blind) raw-colour rule misses `hsl(`/`oklch(` (`.ts` files and `#feed`-style anchors rejected: AC scope is `.tsx`; anchor false positive is unlikely and loud) — regex extended to `hsla?(`/`oklch(` with fixtures.
  - `[low]` `[reject]` (blind) Button has no hover/active and no disabled style for secondary/dark — DESIGN.md defines neither; native `disabled` still blocks the action; inventing styles would add unspecified design.
  - `[low]` `[reject]` (blind) `components.json` `cssVariables: true` would re-add the shadcn palette on `shadcn add` — `design-tokens.test.ts` and the style scan fail loudly on exactly that.
  - `[false]` `[reject]` (blind) lockfile missing — `package-lock.json` is changed; it was only excluded from the review diff.
  - `[false]` `[reject]` (blind) Plex Mono 500 unused / range comment wrong — the AC requires 400/500/600; the comment states the covered weights, not the full axis.
  - `[low]` `[reject]` (blind) reduced-motion `animation: none` too blunt — spinners are banned (dashed placeholders), Base UI waits on running animations only; the AC asks for transitions off.
  - `[low]` `[reject]` (blind) source-format regex tests brittle — they fail loudly on reformatting; the new render test covers the font wiring behaviourally.
  - `[low]` `[reject]` (blind) DESIGN.md parser gives unhelpful errors on missing sections/number values — loud failure on a file that only changes deliberately.
  - `[false]` `[reject]` (blind) `shadow-none` flagged — the AC bans every `shadow-*` other than `shadow-hero`; the uncleared shadow namespaces part is grouped with the default-scales row and patched there.
  - `[low]` `[patch]` (edge) spacing 7/8 — same root cause and fix as the blind spacing row.
  - `[medium]` `[patch]` (edge) `cn("text-label","text-ink")` drops the size (verified: returns `"text-ink"`) — `cn` built with `createCn` from `cn/config`, `font-size` group extended with the 41 token names; `src/lib/utils.test.ts` covers it and checks the list against DESIGN.md.
  - `[low]` `[reject]` (edge) disabled secondary/dark look enabled — same as the blind Button row.
  - `[low]` `[reject]` (edge) `type="button"` forced with `render`/`nativeButton={false}` — no caller; adds a branch.
  - `[medium]` `[patch]` (edge) caller `type-*` in className does not override — same root cause as the `cn` row; a `type-token` class group makes the last `type-*` win (tested).
  - `[low]` `[reject]` (edge) build host needs internet for `next/font/google` — accepted in Design Notes (same as `npm ci`); the phone never needs internet.
  - `[low]` `[reject]` (edge) YAML numbers/unquoted hex in DESIGN.md — same as the parser row; DESIGN.md quotes every value.
  - `[low]` `[reject]` (edge) `href="#face"` false positive — unlikely, loud, trivial to adjust then.
  - `[low]` `[reject]` (edge) prose in test titles / import paths may be flagged — the scan passes today; a false positive fails loudly.
  - `[low]` `[patch]` (edge) RAW_RULES match CSS comments — RAW_RULES now run on comment-stripped CSS (line numbers kept); fixture added.
  - `[low]` `[patch]` (edge) reduced-motion block misses `::backdrop`/`::marker` — selectors added.
  - `[low]` `[reject]` (edge) default outline colour removed with `outline-ring/50` — intended: the teal `:focus-visible` ring replaces it.
  - `[low]` `[reject]` (edge) spec says 45 typography tokens, DESIGN.md has 41 — fix would edit the spec; the test reads the real list.
  - `[medium]` `[patch]` (verification-gap) nothing proves component classes compile from the tokens — `src/app/tailwind-compile.test.ts` compiles `globals.css` with `@tailwindcss/node` 4.3.3 (exact devDependency) and checks each used class against its token.
  - `[medium]` `[patch]` (verification-gap) font variables on `<html>` only regex-checked — `fonts.test.ts` renders `RootLayout` with `next/font/google` mocked and asserts the three classes sit on `<html lang="en">`, none on `<body>`.
  - `[low]` `[patch]` (verification-gap, other) spacing 7/8 — same root cause and fix as the blind spacing row.

## Design Notes

- **Clearing the Tailwind palette** (`--color-*: initial`) makes shadcn/Tailwind default colour classes generate nothing, so the scan is a second line of defence, not the only one. `--spacing` (0.25rem base) stays, so `h-11/13/14` still give 44/52/56px; the explicit `--spacing-1…8` equal the base multiples for 1–6 only (correction after review: 7 = 32px, 8 = 64px per DESIGN.md, 9+ follow the 4px base).
- **Typography utilities:** Tailwind v4 `--text-*` only carries size/line-height/weight/letter-spacing, so the family and italic live as extra `--text-<name>--font-family/--font-style` variables (read by the test) and the `type-<name>` utilities set all properties. Use `@theme` (not `inline`) so the values are emitted as real CSS variables and can be inspected in the browser.
- **Fonts offline:** `next/font/google` downloads at build/dev time on the laptop and serves the files from `/_next/static/media`, so a phone without internet still gets them. The Docker build needs internet once, like `npm ci`.

## Verification

**Commands:**
- `cd frontend; npm test` -- expected: eslint clean, all Vitest tests pass.
- `cd frontend; npx tsc --noEmit` -- expected: no errors.
- `cd frontend; npx next build` -- expected: success; `ls .next/static/media/*.woff2` lists the font files.
- `cd backend; uv run pytest -q` -- expected: still green (no backend change; sanity only).

**Browser check (D12, story key `1-3-make-aicoach-look-like-itself-design-tokens-self-hosted-font`):**
- Start: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000` and `FRONTEND_UPSTREAM=host.docker.internal:3000` in the process env; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200 and the page.
- `playwright-cli -s=1-3 …`: block `**fonts.googleapis.com/**` and `**fonts.gstatic.com/**` (route abort), open `http://localhost:8080/` at 1344×900; `eval` computed styles: body background `rgb(244, 239, 230)`, wordmark "AI" colour clay + italic + Newsreader 34px/600, "Mock mode" 12.5px Figtree ink-2; `document.fonts.check('16px Newsreader')`, Figtree and `IBM Plex Mono` true (render a hidden mono probe only via `eval`, not in source); network list has no Google host; console clean; Tab to focus something focusable (or eval-focus the body-level element if none) and read `outline` computed style; screenshot. Resize 390×844: `document.documentElement.scrollWidth <= clientWidth`; screenshot.
- Clean up: `playwright-cli -s=1-3 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).
- Screenshots: `docs/_bmad-output/implementation-artifacts/screenshots/1-3-make-aicoach-look-like-itself-design-tokens-self-hosted-font/`.

**Manual checks (D2):**
- A phone on the laptop's Wi-Fi with mobile data off renders Newsreader, Figtree and IBM Plex Mono on `http://<laptop-ip>:8080/` (UX-DR2, NFR-2).
- Visual sign-off of the coach mark, wordmark and button variants against `mockups/02-upload.svg`.

## Verification Result

- `cd frontend; npm test` -- eslint clean, Vitest 135 passed (11 files); `npx tsc --noEmit` clean.
- `cd frontend; npx next build` -- success; 26 self-hosted `.woff2` files in `.next/static/media/`.
- `cd backend; uv run pytest -q` -- 718 passed, 23 skipped (no backend change).
- Browser check (D12) after the review patches, on :8080 (`docker compose up -d db proxy` + uvicorn with `LLM_MODE=mock` + `npm run dev`), Google font hosts routed to 404 in `playwright-cli -s=1-3`, 1344×900: body `rgb(244, 239, 230)` (paper); "AI" `rgb(164, 70, 42)` (clay) italic Newsreader 34px/600; "coach" `rgb(37, 32, 27)` (ink); "Mock mode" Figtree 12.5px/400 `rgb(98, 88, 77)` (ink-2); `document.fonts.check` true for Newsreader (normal and italic 600), Figtree and IBM Plex Mono (after loading a probe via eval); every font resource from `localhost:8080`, none from a Google host; `color-scheme: light`; a focused button shows `solid 2px rgb(30, 83, 104)` with 2px offset; console 0 errors (1 Next dev cache warning). At 390×844: `scrollWidth` 390 = `clientWidth` 390.
  - [desktop](screenshots/1-3-make-aicoach-look-like-itself-design-tokens-self-hosted-font/desktop-1344.png), [phone](screenshots/1-3-make-aicoach-look-like-itself-design-tokens-self-hosted-font/phone-390.png) (the orange "Cache disabled" pill is Next's dev overlay).
  - Cleaned up: browser closed, uvicorn and `next dev` stopped, `docker compose stop` (no `down -v`).

## Auto Run Result

Status: done

**Summary:** The frontend now renders in AIcoach's own look. `globals.css` holds a light-only Tailwind v4 `@theme` with every DESIGN.md colour, radius, spacing and typography token (Tailwind/shadcn defaults cleared), one `type-<name>` utility per typography token, `measure-in-serif`, the teal focus ring and reduced-motion rules. Newsreader, Figtree and IBM Plex Mono come from `next/font/google` (self-hosted). New shared primitives: `CoachMark`, `Wordmark` and a restyled `Button` (primary / disabled primary / secondary / dark). Vitest guards cover token parity both ways, compiled classes, fonts, banned patterns and the components. The placeholder home shows the 34px wordmark and "Mock mode" in `meta` ink-2.

**Files changed:**
- `frontend/src/app/globals.css` — tokens, resets, typography utilities, base, focus, reduced motion.
- `frontend/src/app/layout.tsx` — `next/font/google` families on `<html lang="en">`, light `viewport`, English description.
- `frontend/src/app/page.tsx`, `mock-mode-label.tsx`, `page.test.tsx` — wordmark + meta line.
- `frontend/src/shared/layout/{CoachMark,Wordmark,index}.tsx/ts`, `brand.test.tsx` — coach mark and wordmark.
- `frontend/src/shared/ui/{button,index}.tsx/ts`, `button.test.tsx` — restyled Button.
- `frontend/src/lib/utils.ts`, `utils.test.ts` — `cn` knows the typography tokens.
- `frontend/src/app/{design-tokens,fonts,tailwind-compile}.test.ts`, `frontend/src/style-rules.test.ts` — guards.
- `frontend/components.json` — shadcn aliases to `@/shared`; `frontend/package.json`/lock — `yaml`, `@tailwindcss/node` dev deps.

**Review findings:** 36 (high 0, medium 5, low 22, false 9). Patched 10 entries (5 medium: default scales cleared, `dark:` scan + light viewport, `cn` token groups, Tailwind compile test, layout render test; 5 low: spacing documentation, reverse parity, `hsl`/`oklch` scan, CSS comment handling, reduced-motion pseudo-elements). Deferred: none. Rejected: every `false` and the low findings listed in the Review Triage Log with their reasons.

**Follow-up review recommendation:** `true` — first pass with five medium entries patched (medium 5, low 5, high 0). The unverified risk is the cleared Tailwind defaults (`--text-*`, `--radius-*`, shadows) together with the custom `cn` config: shadcn primitives added in Stories 1.4–1.6 use classes like `text-sm`, `rounded-lg` (now the 18px token) and `size-8` (now 64px), which will silently produce no or different CSS unless restyled.

**Manual checks pending (D2):**
- A phone on the laptop's Wi-Fi with mobile data off renders Newsreader, Figtree and IBM Plex Mono on `http://<laptop-ip>:8080/` (only a desktop browser with Google hosts blocked was checked).
- Visual sign-off of the coach mark, wordmark and button variants against `mockups/02-upload.svg`.

**Residual risks:**
- The style scan is regex/AST-based: class names assembled at runtime slip past, and a hex-like anchor (`#add`) would be a false positive.
- Spacing 7/8 differ from Tailwind's stock scale by design (DESIGN.md values).
- The Docker frontend build needs internet once for the font download.
- The CLAUDE.md `sesjonslogg` session log was not written (skill not available in this run).
