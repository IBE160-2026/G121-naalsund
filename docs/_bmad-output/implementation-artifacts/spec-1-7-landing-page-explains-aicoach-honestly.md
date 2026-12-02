---
title: 'Story 1.7: Land on a page that explains AIcoach honestly before I sign up'
type: 'feature'
created: '2026-12-02'
status: 'done'
baseline_revision: '431fb330decacae02dd5c1380f1321f4935d249c'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-1-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/epics.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/DESIGN.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** `/` is still the Story 1.1 placeholder (wordmark + "Mock mode"). A visitor cannot learn what AIcoach says, how sure it is and when it refuses to guess before creating an account, and Epic 3's public filming guide has no landing header to reuse.

**Approach:** Build Story 1.7 of `epics.md` (lines 753–791; every AC binding, `[ASSUMPTION]`s and copy accepted as written, D1). A static landing page in a new `src/modules/landing/` slice with copy and layout from `mockups/01-landing.svg`, a shared `LandingHeader` with slots in `src/shared/layout/`, and `src/app/page.tsx` composing it plus a signed-in redirect to `/swing/new`. Frontend only; no backend change.

## Boundaries & Constraints

**Always:**
- **Header** (`src/shared/layout/LandingHeader.tsx`, exported from the layout index): `<header>` with the wordmark (`Wordmark size="rail"` or larger, link to `/`, accessible name "AIcoach"), then a `<nav aria-label="Main">` with "How it works" (`#how-it-works`, the film → send → read section) · "When it says no" (`#when-it-says-no`, the honesty section) · "Sign in" (`/signin`) · "Create account" (`/signup`, clay pill). Slots so Epic 3's guide can reuse it: at least an optional `links` (the nav items; defaults to the four above) or equivalent props; it imports no `@/modules/*`/`@/app/*`. Every header link ≥44px tall hit area. Below 768px the four items still fit at 390px with no horizontal scroll (e.g. the two in-page anchors may hide below `md` while "Sign in" and "Create account" stay; record the choice in Design Notes).
- **Hero** (1440): 80px outer margin (`px-[80px]` at ≥1024, 20px gutter on phone), `type-display-hero` `<h1>` "Send one swing. Hear what a coach would tell you.", `type-body-lg text-ink-2` body "Film one swing down the line. The coach names the fault, says how sure it is, and gives you one drill. Then you can ask it why.", primary clay "Create account" (`/signup`, link styled with `buttonVariants({variant:"primary"})`), secondary "Read the filming guide" (`/guide`), meta line "For golfers between +2 and 15 handicap. A practice tool, not for competitive rounds." (`type-meta`/13.5 ink-2).
- **Example result card**: 720px wide on desktop beside the hero text (stacked under it below 1024), `bg-card` + hairline, `rounded-[20px]`-ish (token `rounded-lg` ok), `shadow-hero` (the only element using it). A visible "Example result" label (and the card is a `<figure>`/`section` labelled "Example result"). Content per mockup: date "Tue 11 Nov 2026", italic clay "Coach" + "18:04", coach lead "Your hips are moving toward the ball through impact. That's early extension, and I'm sure of it.", body "Hips moved **7% of body height** [3] from address to impact. Rule: 4%." with the measurement as `measure-in-serif text-evidence-teal` and pin `[3]` teal, the feel cue quote "It may feel like you stay down, but at impact your hips have moved toward the ball." (clay quote mark, italic), a pretend composer "Ask about this result…" + "Answers are based only on this analysis.", an Evidence column ("Evidence", "3 pins", Address and Impact key frames with pins 1 and 2, measurement card pin 3 "Hip movement toward the ball", "7%" / "of body height" / "address → impact", "confidence: high" as word + confidence-high colour + bars). The pretend composer and pins are plain non-focusable elements (no `button`/`input`/`a`/`tabindex`), the composer box is `aria-hidden` or rendered as text, so nothing in the card is announced as a control.
- **Sections below the hero**, in this order, separated by `section-gap-landing` (120px) on desktop, on full-bleed alternating bands (mockup: legend = card band, film row = paper, faults = card, honesty = paper, closing = ink), each a `<section>` with an `<h2>` in `type-display-section` (phone: `type-screen-headline-mobile`):
  1. Legend "The coach talks. The evidence stays pinned." + "Every number the coach says links to a pin: the measurement, the key frame it came from, and how sure the app is."; rows: "Coach says" (italic clay) — "Plain language, with a feel cue."; "7% of body height" (mono teal) — "Measured from your clip, pinned."; a dashed line sample — "Dashed means inferred, not measured."; right side the illustrated coach line "Your hips moved 7% [3] toward the ball." with "coach says"/"measured, pinned" captions and the measurement card with the ruler (0% · rule 4% · 10%).
  2. `id="how-it-works"`: "One swing fits inside a range session." + "Film on your phone, send it from the browser, read the answer before your next ball."; three step cards with mono meta "18:02 · film" / "18:03 · send" / "18:04 · read", titles "Film down the line" / "Send the clip" / "Read the answer", text "Phone at hand height, 2.4–3.7 m behind you." / "One swing, max 15 s. It goes into your swing library." / "One fault, how sure it is, one drill, one mobility exercise.", each with a small static illustration (camera distance "2.4–3.7 m" + "target"; file chip "7-iron_dtl.mov" "3.8 s"; "Early extension" · "confidence: high" · clay "Wall drill · 90/90 hip rotation").
  3. Faults: "Three faults, checked against a fixed rule table." + "If your swing shows something else, the coach says “No verified fault found”."; tiles Early extension ("hips toward the ball, address → impact", "Drill: Wall drill"), Loss of posture ("posture angle change, downswing vs address", "Drill: Alignment-stick drill"), Over the top ("hand path in transition, above the backswing", "Drill: Pump drill", "Capped at medium confidence"); each with a static key-frame skeleton SVG, name (`type-card-title-lg`), mono teal measurement, clay drill name.
  4. `id="when-it-says-no"`: "When it can’t tell, it says so." + "Three answers the coach gives instead of guessing."; cards: Cannot analyse ("I won’t guess from this clip. Here’s why:" + three reason/step pairs: Face-on view detected / Step 1 · Down the line only; Feet out of frame / Step 5 · Whole body + club; Filmed at 24 fps / Step 4 · 120 fps recommended), No verified fault found ("None of my three rules fired on Nelly’s swing, so I won’t prescribe a drill." + dashed (5 4) "Unverified — confirm with a coach" card "Your hips appear to move away from the target in the backswing." + "confidence: low" word + colour + bars), grounded refusal (player bubble "Should I change my grip as well?" in ink, coach "I didn’t measure your grip in this clip, so I can’t tell you. Stick with the wall drill for now, and ask a coach about grip.", "Answers are based only on this analysis.").
  5. Closing ink band (`bg-ink`): "Your coach is waiting for one swing." (`text-ink-on-dark`), "Create an account, film a down-the-line clip, and read the answer at the range." (`text-ink-on-dark-2`), clay "Create account" (`/signup`), privacy line "Your clips are private. Each one stays in your swing library until you delete it." in `text-ink-on-dark-2`, footer line "AIcoach is a practice tool — not for use during a competitive round. Mobility exercises are generic guidance, not medical advice." and the global "Mock mode" label (`type-meta text-ink-on-dark-2`, only when `/api/config` says `mock_mode`, D1.6).
- **Illustrations**: static inline SVG React components inside `src/modules/landing/` drawn only with token classes (`fill-keyframe-ground`, `stroke-body-line`, `stroke-ghost-body`, `stroke-club`, `fill-ball`, `fill-keyframe-floor`, …) — no raw hex, no photos, no graph paper; the skeleton geometry may be copied from the mockup's `<symbol>` defs. Each figure has a text label (visible caption or `role="img"` + `aria-label`, e.g. "Impact key frame: hips moved toward the ball"); purely decorative parts `aria-hidden="true"` + `focusable="false"`.
- **Colour/line rules**: teal only on measured values, pins and the ruler; clay only on the coach mark, "Coach" names, drill names, feel-cue quote mark and CTAs; dashed only on the dashed legend sample, the address line in key frames and the unverified card; no gradients, carousels, autoplay, score dials, badges, "Save"/"Saved". Existing `style-rules.test.ts` must stay green. Confidence = word + colour + bars (three small bars, filled count 3/2/1 for high/medium/low).
- **Phone (<768)**: one column, 20px gutter, example card under the hero text, hero CTAs full width and 56px tall (primary variant already `h-14`; secondary gets `h-14` + `w-full` on phone), section gaps shrink (e.g. 64px), no horizontal scroll at 390px (no fixed widths wider than the viewport: use `max-w-[720px] w-full` etc.). Tab order = DOM order = reading order; focus ring untouched.
- **Signed-in redirect**: `/` stays a server-rendered static landing for everyone (so a signed-out visitor never sees signed-in content); a small client component checks `/api/me` with `authRedirect: false` and `router.replace("/swing/new")` when signed in (reuse identity's `useRedirectIfSignedIn` exported via `@/modules/identity` index, e.g. as a `RedirectIfSignedIn` component composed in `src/app/page.tsx`). A 401 leaves the landing in place with no error shown; any other failure is ignored (landing stays).
- `src/app/page.tsx`: metadata title "AIcoach" (root) is fine; composes `<RedirectIfSignedIn />` + `<LandingPage />`; exactly one `<main>` (landing owns it, header before it). Remove `src/app/mock-mode-label.tsx` if unused (move the label into the landing slice) and rewrite `src/app/page.test.tsx` (keep the `shouldRetry` test).
- Styling only with Story 1.3 tokens; `p-7`=32px, `p-8`/`h-8`=64px; new arbitrary classes are pinned in `tailwind-compile.test.ts`; Tailwind `md`=768, `lg`=1024.

**Never:**
- No `/guide` page (Epic 3) — the secondary CTA links to `/guide` which shows the not-found view for now (accepted). No backend change, no new dependency, no images/photos/video, no animation, no `NEXT_PUBLIC_*`, no server actions/route handlers/middleware.
- No coaching copy from `rules.yaml`: the example copy is static marketing illustration owned by the landing module (AR-28 `[ASSUMPTION]`).
- Do not touch `docs/prd/`, the UX folder, `EVAL_DATA_DIR`, `.env` or `sprint-status.yaml`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Signed out | `/api/me` → 401 | landing stays, no redirect, no error text | — |
| Signed in | `/api/me` → 200 | `router.replace("/swing/new")` | — |
| `/api/me` fails | network / 500 | landing stays | ignored |
| Mock mode | config `mock_mode` true / false | "Mock mode" in the closing band / absent | — |
| Anchors | click "How it works" / "When it says no" | page scrolls to `#how-it-works` / `#when-it-says-no` | — |

</intent-contract>

## Code Map

- `frontend/src/app/page.tsx` -- the Story 1.1 placeholder to replace (Wordmark h1 + `MockModeLabel`). `src/app/page.test.tsx` -- placeholder tests to rewrite; keep the `query retry policy` test. `src/app/mock-mode-label.tsx` -- only used by `page.tsx`.
- `frontend/src/shared/layout/{Wordmark,CoachMark,index}.tsx` -- reuse `Wordmark` (sizes `rail` 24px, `signin` 34px; mockup header wordmark is 26px — `rail` is acceptable) and `CoachMark` (coach messages in the example card). New `LandingHeader.tsx` + test; export from `index.ts`.
- `frontend/src/shared/ui/button.tsx` -- `buttonVariants({ variant })`: primary `h-14 md:h-13` clay, secondary `h-13` card + ink border. Use on Next `Link`s (pattern: `RailContent.tsx` "New swing").
- `frontend/src/shared/api` -- `useConfig`, `useMe({ authRedirect: false })`.
- `frontend/src/modules/identity/useRedirectIfSignedIn.ts` -- reuse; export a `RedirectIfSignedIn` client component (or the hook) from `src/modules/identity/index.ts`.
- `frontend/src/modules/landing/` (new slice) -- `index.ts` (exports `LandingPage`), `LandingPage.tsx`, section components, `copy.ts` (all strings), `illustrations/*.tsx` (key frames, camera, file chip), `ConfidenceBars`, `LandingPage.test.tsx`. Mockup geometry: `docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/mockups/01-landing.svg` (key-frame symbols `r3-01-1-kf-adr`/`-imp` etc. in `<defs>`; hero card at x=640 w=720 y=120; sections: legend card band y=780–1300, film row paper ~1360–1820, faults card band 1880–2320, honesty paper ~2380–2820, ink band 2880–3250). Colour → token map: #36312B keyframe-ground, #4A433A keyframe-floor, #5A5246 keyframe-floor-line, #8ED3E6 body-line, #D8CCB6 ghost-body, #9A907F club, #EFE8DA ball, #1E5368 evidence-teal, #E2ECEC evidence-tint, #2D6A4A confidence-high, #8C5D0F confidence-medium, #8E3F33 confidence-low, #CFC5B4 ink-on-dark-2.
- Guards to keep green: `src/style-rules.test.ts` (raw hex in .tsx, shadows other than `shadow-hero`, gradients, "save"), `design-tokens.test.ts`, `tailwind-compile.test.ts` (pin new arbitrary classes), `eslint-boundaries.test.ts`, `fonts.test.ts`.

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/layout/LandingHeader.tsx` + `landingHeader.test.tsx`, `index.ts` -- shared header with slots; tests for links/hrefs/order/nav label and custom links slot.
- `frontend/src/modules/landing/*` -- slice: copy, sections, illustrations, confidence bars, mock-mode label; `LandingPage.test.tsx` covering header, hero copy + CTA hrefs, example card label + `shadow-hero` only there + no focusable/interactive element inside it, section order and headings, anchor ids, fault tiles, honesty cards (dashed unverified card), closing band copy, illustrations labelled and decorative parts `aria-hidden`, mock mode on/off.
- `frontend/src/modules/identity/{index.ts,RedirectIfSignedIn.tsx}` -- export the redirect component.
- `frontend/src/app/page.tsx`, `page.test.tsx` -- compose; test signed-in → `replace("/swing/new")`, 401 → no redirect; delete `mock-mode-label.tsx` if unused.
- `frontend/src/app/tailwind-compile.test.ts` -- pin new arbitrary classes.

**Acceptance Criteria:**
- Given the frontend, when `npm test`, `npx tsc --noEmit` and `npm run build` run, then all are clean and `/` is prerendered static.
- Given the running stack with `LLM_MODE=mock`, when the D12 browser check below runs, then every step shows what it names and the console has no app errors.

## Spec Change Log

## Review Triage Log

### 2026-12-02 — Review pass
- verdicts: 24 findings — high 0, medium 0, low 16, false 8, maybe-false 0
- findings:
  - `[low]` `[patch]` (verification-gap) `/` 401 test registers no unauthorized handler, so a regression to `useMe()` with `authRedirect: true` would bounce signed-out visitors to `/signin` unseen — `page.test.tsx` now registers `setUnauthorizedHandler(onUnauthorized)` and asserts it is not called on 401.
  - `[low]` `[reject]` (edge) stale cached `me` after a 401 refetch could redirect a signed-out visitor — pre-existing hook shared with `/signin`/`/signup`; a fresh visit to `/` has an empty cache and an in-session 401 elsewhere already sends the player to sign in; fix adds state handling for a rare case.
  - `[low]` `[patch]` (edge) landing header never wraps, overflowing at 200 % text on 390 px — `flex-wrap` on the header and the nav list (`justify-end`).
  - `[low]` `[patch]` (edge) full-width CTAs keep `whitespace-nowrap` and a fixed height, so "Read the filming guide" overflows at 200 % text — `LANDING_CTA` (`h-auto min-h-14 md:min-h-13 py-3 whitespace-normal text-center`) on the hero and closing CTAs; re-measured 350×56 at 390 and 52px tall at 1440.
  - `[low]` `[patch]` (edge) film → send → read illustration box `h-[138px] overflow-hidden` clips text at large sizes — now `min-h-[138px]` without `overflow-hidden`.
  - `[low]` `[patch]` (edge) example card header row (date + "Example result") cannot wrap inside an `overflow-hidden` card — `flex-wrap` added.
  - `[low]` `[reject]` (edge) measurement ruler labels are absolutely positioned on a 16px row and may overlap at large text — illustration only, no content lost; restructuring the ruler is more than a direct correction; covered by the pending 200 % manual check.
  - `[low]` `[reject]` (edge) duplicate React keys if a caller passes two identical links — no caller does; contrived input.
  - `[low]` `[reject]` (edge) default header links point to in-page anchors that other pages lack — the `links` slot exists for exactly this; Epic 3's guide passes its own links.
  - `[low]` `[reject]` (blind) "Tue 11 Nov 2026" is a Wednesday — the date is mockup copy that D1.7 and the spec fix verbatim; changing it means editing the spec/approved copy (recorded as a residual risk for the author).
  - `[false]` `[reject]` (blind) "Read the filming guide" goes to a 404 — the AC says `/guide` is built in Epic 3; the epic context states links to `/guide` show the not-found view until then.
  - `[false]` `[reject]` (blind) three clay "Create account" buttons break "one clay primary per screen" — the AC names clay for the header, hero and closing-band CTAs (UX-DR44, mockup).
  - `[low]` `[reject]` (blind) anchor ids/hrefs duplicated between `shared/layout` and `landing/copy.ts` — both tests pin the same literal strings (`#how-it-works`, `#when-it-says-no`), so drift fails a test; moving the defaults adds surface.
  - `[false]` `[reject]` (blind) signed-in flash and a 401 on every anonymous visit; use middleware — middleware is forbidden by the spec, the AC forbids only signed-in content shown to a signed-out visitor, and `/signin`/`/signup` behave the same (Design Notes).
  - `[low]` `[reject]` (blind) tailwind compile test misses some token utilities — those come from `@theme`/`@utility` definitions already covered by `design-tokens.test.ts`; only arbitrary classes are pinned by convention.
  - `[low]` `[reject]` (blind) `[3]` superscript is read literally by screen readers — matches the visible text; pin semantics for real results belong to Epic 4.
  - `[low]` `[patch]` (blind) legend illustration `<figure>` has no accessible name — `aria-label` "Example: the coach’s words with a pinned measurement" from `copy.ts`, asserted in `LandingPage.test.tsx`.
  - `[low]` `[reject]` (blind) the pretend composer looks clickable — the card is labelled "Example result" and is static per EXPERIENCE.md; styling changes are cosmetic.
  - `[low]` `[reject]` (blind) one test covers both 500 and network failure; `end` slot layout untested — both cases are asserted; `end` is unused today.
  - `[false]` `[reject]` (intent) sizes/spacing/no-scroll only checked as class names — the D12 browser check measured them at 1440 and 390 (card x=640 w=720, CTAs 350×56, `scrollWidth` = 390) and was re-run after the patches.
  - `[false]` `[reject]` (intent) anchors hidden below 768px is the diff's own reading — the spec's Always section allows it and Design Notes record it.
  - `[false]` `[reject]` (intent) `shadow-hero` uniqueness not enforced site-wide — a grep of `src/` shows it only on the example card; the landing test asserts uniqueness on the page.
  - `[false]` `[reject]` (intent) teal/clay exclusivity not scanned — "Story 1.3 scans pass" is the AC's measure and they pass; colour placement was checked in review and is in the pending visual sign-off.
  - `[false]` `[reject]` (intent) copy not tested against the SVG — tests pin the mockup strings and the auditor confirmed they match the mockup.

## Design Notes

- **Static page + client redirect.** The landing is a server component so it paints with no data; only the redirect and the mock label are client islands. A signed-in visitor may see the landing for one `/api/me` round trip before the redirect — that is the reverse of the forbidden flash (signed-in content for a signed-out visitor) and matches `/signin`/`/signup`.
- **Mock-mode label on the landing** is not in the ACs; kept from the placeholder (D1.6, examiner sees mock mode) in the closing band, ink-on-dark-2.
- **Copy not in the AC** comes from the mockup verbatim (D1.7).
- **Header below 768px:** the two in-page anchors ("How it works", "When it says no") hide below `md`; the wordmark, "Sign in" and the clay "Create account" pill stay (all 44px tall). Slots: `links` (items with `variant: "link" | "primary"` and `desktopOnly`) and an optional `end` node.
- **`buttonVariants` moved** to `src/shared/ui/button-variants.ts` (no `"use client"`): a function exported from a client module cannot be called from a Server Component, and the static landing styles its CTA links with it. `button.tsx` re-exports it; the `@/shared/ui` surface is unchanged.
- **Hero layout:** flex row from 1024px, text `flex-1` with a 360px floor, card `max-w-[720px]` (x=640, 720 wide at 1440; it shrinks between 1024 and 1279). The card uses a container query (`@min-[640px]`) to put the Evidence column beside the conversation, so it stacks inside the card on the phone. The h1 is `type-display-section` below 1024 and `type-display-hero` from 1024 (62px breaks single words at 390).
- **Section spacing:** each band pads half of `section-gap-landing` (60px) above and below from 1024px, so content is 120px apart; 32px + 32px = 64px on the phone.
- **Colour/line rules win over the mockup:** the honesty card's "Step n · …" lines are ink-2 (not clay links); the legend's "measured, pinned" caption and its connector are ink-2 and solid; the camera sketch's target and distance lines are solid ink-2. Dashes remain only on the legend sample, the address line/pose in key frames (plus the address/backswing reference lines in the posture and over-the-top tiles), and the unverified card (SVG rect, 5 4).
- **Grounded-refusal card** has a screen-reader-only h3 "Grounded refusal" (the mockup shows no title), so the three cards share one heading structure.
- **Example-card text sizes** use the nearest tokens (`type-coach-lead-mobile`, `type-coach-body`, `type-feel-cue-mobile`) rather than the mockup's scaled px values.

## Verification

**Commands:**
- `cd frontend; npm test; npx tsc --noEmit; npm run build` -- expected: clean.
- `cd backend; uv run pytest -q` -- expected: unchanged, all pass (sanity, no backend change).

**Browser check (D12, story key `1-7-landing-page-explains-aicoach-honestly`):**
- Start as in Story 1.6: `docker compose up -d db proxy` with `BACKEND_UPSTREAM=host.docker.internal:8000`, `FRONTEND_UPSTREAM=host.docker.internal:3000`; backend `uv run uvicorn app.main:app --port 8000 --host 0.0.0.0` with `LLM_MODE=mock`; frontend `npm run dev`. Wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=1-7`, 1440×900, signed out, open `http://localhost:8080/`: header wordmark + "How it works" · "When it says no" · "Sign in" · "Create account"; hero h1 text, body, both CTAs (`/signup`, `/guide`), meta line; example card labelled "Example result" with x≈640, width 720, computed `box-shadow` set only on it; no focusable element inside the card (Tab from "Read the filming guide" goes past the card); sections in order with the five headings; "Mock mode" visible; click "When it says no" → URL hash `#when-it-says-no` and section in view. No placeholder wordmark h1.
- Resize 390×844: `scrollWidth` = `clientWidth`; card under hero text; hero CTAs full width, 56px tall; header links ≥44px.
- Sign up a fresh account, then open `/` → lands on `/swing/new`.
- Console: no app errors (browser lines for the expected 401 allowed).
- Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/1-7-landing-page-explains-aicoach-honestly/`: hero at 1440, full page at 1440 (or the honesty section), phone 390.
- Clean up: `playwright-cli -s=1-7 close`, stop uvicorn and `npm run dev`, `docker compose stop` (never `down -v`).

**Manual checks (D2):**
- Landing at 200 % browser text (1440 and 390): no lost content; tab order and focus ring on header links and CTAs.
- Landing on a real phone over the laptop's Wi-Fi; visual sign-off against `mockups/01-landing.svg`.

**Manual checks pending (D2):** both checks above, recorded in `manual-checks.md`.

## Verification Result

- `cd frontend; npm test` -- eslint clean, 24 files / 470 tests passed. `npx tsc --noEmit` -- clean. `npm run build` -- clean, `/` is `○ (Static)`.
- `cd backend; uv run pytest -q` -- 843 passed, 26 skipped (unchanged; no backend change).
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams, uvicorn with `LLM_MODE=mock`, `npm run dev`), `playwright-cli -s=1-7`:
  - 1440×900 signed out: header wordmark + "How it works" (`#how-it-works`) · "When it says no" (`#when-it-says-no`) · "Sign in" (`/signin`) · "Create account" (`/signup`), all 44px tall; h1 62px with the AC text; both CTAs and the meta line; example card labelled "Example result" at x=640, width 720; computed `box-shadow` on that element only; nothing focusable in it (Tab from "Read the filming guide" lands on the closing "Create account"); the five h2s in order; "Mock mode" in the closing band; "When it says no" → hash `#when-it-says-no`, section top at 0. No placeholder wordmark h1.
  - 390×844: `scrollWidth` = `clientWidth` = 390, no element past the viewport; card (x=20, 350 wide) under the hero text; both hero CTAs 350×56; header shows wordmark, "Sign in", "Create account", all 44px.
  - Signed up a fresh account → `/swing/new`; opening `/` then lands on `/swing/new`.
  - Console: only the browser's line for the expected `/api/me` 401.
  - Screenshots: [hero 1440](screenshots/1-7-landing-page-explains-aicoach-honestly/01-hero-1440.png), [full page 1440](screenshots/1-7-landing-page-explains-aicoach-honestly/02-full-page-1440.png), [phone 390](screenshots/1-7-landing-page-explains-aicoach-honestly/03-phone-390.png).
  - Cleaned up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop` (no `down -v`).
- After the review patches: `npm test` 474 passed (ESLint clean), `npx tsc --noEmit` clean, `npm run build` clean (`/` static). Browser re-check on `next start` (no backend needed for layout): 390×844 `scrollWidth` = 390, hero and closing CTAs 350×56, header pill 44px; 1440×900 CTAs 52px tall, example card x=640 width 720. Session closed and server stopped.

## Auto Run Result

Status: done

**Summary:** `/` is now the landing page from `mockups/01-landing.svg`: a shared `LandingHeader` (wordmark, "How it works" · "When it says no" anchors, "Sign in", clay "Create account"; `links`/`end` slots for Epic 3's public guide), the hero with the 62px headline, CTAs and meta line, the non-interactive "Example result" card (the only `shadow-hero`), the legend, film → send → read row, three fault tiles with token-coloured key-frame skeleton SVGs, three honesty cards and the ink closing band with the privacy line and the "Mock mode" label. The page is a static server component; a `RedirectIfSignedIn` client island sends signed-in visitors to `/swing/new` and ignores 401/other failures.

**Files changed:**
- `frontend/src/shared/layout/{LandingHeader.tsx,landingHeader.test.tsx,index.ts}` — shared public header with slots.
- `frontend/src/modules/landing/*` — new slice: sections, example card, measurement card, confidence band, pins, icons, illustrations, copy, layout classes, mock-mode label, tests.
- `frontend/src/modules/identity/{RedirectIfSignedIn.tsx,index.ts}` — signed-in redirect island.
- `frontend/src/app/page.tsx`, `page.test.tsx` (placeholder removed, `mock-mode-label.tsx` deleted) — composition and redirect tests.
- `frontend/src/shared/ui/{button-variants.ts,button.tsx,index.ts}` — `buttonVariants` moved out of the client module so server components can use it.
- `frontend/src/app/tailwind-compile.test.ts` — new arbitrary classes pinned.
- `docs/_bmad-output/implementation-artifacts/screenshots/1-7-…/*.png`, `manual-checks.md` — evidence and pending manual checks.

**Review findings:** 24 (high 0, medium 0, low 16, false 8). Patched 6 entries (all low): `/` 401 test asserts no global sign-in redirect; header and example-card header wrap; landing CTAs wrap with min heights; illustration boxes no longer clip; legend figure has an accessible name. Deferred: none. Rejected: all `false` rows and the remaining low rows with their reasons in the Review Triage Log (pre-existing stale-cache edge, contrived duplicate keys, mockup date copy fixed by D1.7, anchor strings pinned by tests, token utilities covered elsewhere, screen-reader `[3]`, cosmetic composer, test granularity, ruler label overlap at large text).

**Follow-up review recommendation:** `false` — patched entries at entry verdict: high 0, medium 0, low 6.

**Manual checks pending (D2):**
- Landing at 200 % text at 1440 and 390: no lost content, focus ring and tab order on header links and CTAs.
- Landing on a real phone over plain HTTP, and visual sign-off against `mockups/01-landing.svg`.

**Residual risks:**
- The example card's date "Tue 11 Nov 2026" is mockup copy kept verbatim (D1.7), but 11 Nov 2026 is a Wednesday; the author may want to fix the mockup and copy.
- A signed-in visitor sees the landing for one `/api/me` round trip before the redirect (allowed by the AC; same as `/signin`).
- Where the mockup used teal/clay/dashes outside the colour rules, the spec's rules won (Design Notes); visual sign-off may want to confirm.
- The review patches were re-checked in the browser at 390 and 1440 only, not at 200 % text (manual check).
- Test account `landing17-…@example.com` left in the dev database (listed in `manual-checks.md`).
- The CLAUDE.md `sesjonslogg` session log was not written (skill not available in this run).
