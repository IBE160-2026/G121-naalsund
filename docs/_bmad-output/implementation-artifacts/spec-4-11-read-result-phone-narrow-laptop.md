---
title: 'Story 4.11: Read my result on the phone at the range and on a narrow laptop'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: 'f5babee9f5e30e44e3dc4b5bfdd3a6869bd63e39'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-4-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Below 768px the result reads like the desktop thread: the top bar shows the title and the page header repeats it with the library status under it, the verdict card has no key-frame thumbnails and uses the 46px value, practice comes after the chain, and nothing leads from the feel cue to the exercises. The narrow-laptop layout (drawer, header chip) exists from Epic 3 but is not pinned by tests for the result.

**Approach:** Give the phone result its own reading order (verdict → "Next: what to practise" row → explanation → practise → Also checked → chain → observation), a phone verdict card (40px value, two key-frame thumbnails that open the frame sheet), and a top bar that carries the title, meta and library status while the page header collapses to a screen-reader-only `h1`. Pin the 768–1343px header chip + drawer and the 390/320px no-horizontal-scroll rules with tests and the browser check.

## Boundaries & Constraints

**Always:**
- **Phone detection:** one hook in the result slice, `usePhoneLayout()` = `!useMedia(MD_QUERY)` (from `@/shared/evidence`), so the server/no-matchMedia snapshot is the desktop layout. DOM order = visual order on every width (never CSS `order`), so tab order follows reading order.
- **Phone order in `ResultView` (verified faults):** every `VerdictSection` (band order) → `PractiseNextRow` → `ExplanationRow` → every `PractiseSection` → `AlsoChecked` → every `WhySection` → `ObservationCard` → `ResultComposer`. Desktop order unchanged. No-fault branch unchanged on every width.
- **Jump chips follow the same order:** `jumpTargetsOf(result, layout?: "desktop" | "phone")` (default desktop, unchanged output); phone: Verdict(s), Practise(s), Also checked, Why(s); same labels and ids. `JumpChips` passes the layout from `usePhoneLayout()`.
- **"Next: what to practise" row** (`modules/result/PractiseNextRow.tsx`, `data-slot="practise-next"`): phone only and only when at least one verified fault has a drill or mobility exercise (`exercisesOf`). A `<button>` styled as a card pill (`bg-card border border-hairline rounded-full`, `min-h-11`, full width): "Next: what to practise" in `type-label-strong text-ink` left, count in `type-meta text-ink-2` right. Count = drills and mobility exercises summed over every verified fault, nonzero parts only, "1 drill" / "n drills", "n mobility", joined by " · ". Activation scrolls the first `PractiseSection` into view (`block: "start"`, `behavior` `"smooth"`, `"auto"` under `REDUCED_MOTION_QUERY`) and focuses its jump heading with `preventScroll` — the same mechanism as `JumpChips.jump` (extract a shared helper, e.g. `jumpTo(id, reduced)` in `JumpHeading.tsx`, used by both).
- **Phone verdict card:** below `md` `VerdictCard` shows the value in `type-measure-mobile` (`md:type-measure-card` from md up), and next to the fault/value block the fault's two key-frame thumbnails (`md:hidden`). Thumbnails = the pinned key-frame entries of the registered Evidence model (`useEvidence().model.entries`, `kind: "pin"` with `frame`) whose key is among the fault's chain `evidence_ids`, in event order (address, top, impact), at most two; if none is cited, the address and impact frame entries; missing entries are skipped (no placeholder). Each is rendered with `EvidenceEntryBox` (pin in the corner, caption, cited outline when selected, dashed fallback on an image error) with `onOpenFrame` = `openFrame(key, opener)` → the enlarged frame sheet (Story 4.4). Layout: `flex flex-wrap`; the fault/value column `min-w-0 flex-1`; the thumbnails in a row of two (each ≈76–88px wide) beside it at 390px; at 320px they may wrap under it rather than overflow. Desktop card unchanged.
- The coach lead keeps `type-coach-lead-mobile md:type-coach-lead`; the feel cue keeps `type-feel-cue-mobile` + `type-quote-mark-mobile` below md (pin with tests).
- **Top bar + page header (phone):** `ShellHeader` gains `library?: { clipId: string | null }` (absent = no status); `PageHeader` gains `library?: { clipId: string | null }` and `phoneCompact?: boolean` and registers `library` with the shell. `TopBar` below md renders `<LibraryStatus clipId>` under the meta (same component, so "In your swing library ›" link / "Clip deleted"). The top-bar title and meta wrap (`break-words`) instead of `truncate`, so 200% text loses nothing. With `phoneCompact`, below md the page header shows only its `h1` as `sr-only`, renders no meta/action content there (no second focusable library link or chip), draws no hairline, and leaves no empty gap. `SwingThread` uses `phoneCompact` and passes `library` whenever it shows the library status today (terminal outcome).
- **Narrow laptop (existing, keep and test):** 768–1343px no panel column; `HeaderEvidenceChip` sits in the header before the library status and opens the drawer (408px, scrim); 768–1023px the rail is the ≡ sheet and the thread is full width up to 640px.
- **Tray (existing, keep and test):** the phone chip "Evidence · n" or a pin opens the tray (handle, "Evidence · pinned live", horizontal row; at the item when a pin opened it).
- Touch targets ≥44×44px on the phone (thumbnail buttons, Next row, library link, chips, pins via `PHONE_HIT_AREA`).
- New copy in `modules/result/copy.ts` (`practiseNext`, `practiseCount(drills, mobility)`).

**Never:**
- No change to desktop (≥768px) result order or the desktop verdict card; no change to other pages' headers (`phoneCompact` is opt-in).
- No new API field, backend, schema, `rules.yaml` change; no number formatting in the frontend.
- No "Ask the coach" chip, suggested prompt or composer change (Epic 6).
- Never print `.env`; never touch `sprint-status.yaml`, `docs/prd/`, the UX folder or `EVAL_DATA_DIR`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Phone, one fault | `earlyExtension`, width <768 | verdict, Next row "1 drill · 1 mobility", explanation, practise, also checked, why, observation; chips Verdict · Practise · Also checked · Why | — |
| Phone, two faults | `twoVerifiedFaults` | verdict A, verdict B, Next row counts all ("2 drills · 2 mobility"), practise A, B, also checked, why A, B | — |
| Phone, no exercise | faults without drill/mobility | no Next row | — |
| Phone, no fault | no-fault fixtures | same as desktop; no Next row, no thumbnails | — |
| Desktop | width ≥768 | order and chips exactly as Story 4.10; no Next row; thumbnails hidden | — |
| Next row click | phone | `scrollIntoView` on the first practise section (smooth / auto reduced), focus on its h2 | — |
| Thumbnails | evidence model registered | two `EvidenceEntryBox` frames; click → frame sheet open for that key | no model / no frame entries → no thumbnails |
| Top bar | result, phone | title, meta, library status (link or "Clip deleted") in the top bar; page header only an sr-only h1 | no library → no status |
| Narrow laptop | 1024–1343 / 768–1023 | header chip before library status; chip opens drawer; no panel column | — |

</intent-contract>

## Code Map

- `frontend/src/modules/result/ResultView.tsx` -- section order; add phone branch.
- `frontend/src/modules/result/select.ts:205` `jumpTargetsOf` -- add `layout` param; `exercisesOf` (:112), `verifiedFaults`, `otherFaults`, `chainLinksOf` -- reuse for count and thumbnails; add `practiseCountOf(result)` and `verdictFrameKeysOf(result, fault)` (evidence ids of the fault's key frames, event order, ≤2, fallback address+impact).
- `frontend/src/modules/result/JumpChips.tsx:98` `jump` -- scroll+focus logic to share; targets call to pass layout.
- `frontend/src/modules/result/JumpHeading.tsx` -- home for the shared `jumpTo` helper.
- `frontend/src/modules/result/VerdictCard.tsx` -- value class `type-measure-mobile md:type-measure-card`; thumbnails block `md:hidden`.
- `frontend/src/modules/result/VerdictSection.tsx`, `FeelCue.tsx` -- mobile type classes already present.
- `frontend/src/shared/evidence/EvidenceEntryBox.tsx` -- reuse for thumbnails (exported from index); `EvidenceProvider.tsx` `useEvidence().openFrame/selected/model`; `useMedia.ts` `MD_QUERY`, `REDUCED_MOTION_QUERY`, `useMedia`.
- `frontend/src/modules/upload/evidence.ts:199` `resultEvidence` -- how frame entries are built (keys = evidence ids, `frame` set on a result).
- `frontend/src/shared/layout/shellContext.tsx` `ShellHeader`, `useRegisterShellHeader` -- add `library`; deps must compare `clipId` (primitive), not the object, to avoid re-register loops.
- `frontend/src/shared/layout/TopBar.tsx` -- library status under the meta (md:hidden column), wrap instead of truncate.
- `frontend/src/shared/layout/PageHeader.tsx` -- `library`, `phoneCompact`.
- `frontend/src/shared/layout/LibraryStatus.tsx` -- reuse.
- `frontend/src/modules/upload/SwingThread.tsx:217` -- PageHeader call; `HeaderEvidenceChip.tsx` (768–1343 chip).
- `frontend/src/shared/layout/AppShell.tsx` -- rail `lg:block`, top bar `lg:hidden`, thread `max-w-thread-width`.
- Tests: `modules/result/result.test.tsx`, `jump-chips.test.tsx` (matchMedia mocking pattern), `practise.test.tsx` (render harness + config stub), `shared/layout/shell.test.tsx`, `modules/upload/SwingThread.test.tsx`, `src/test/fixtures/results.ts` `RESULT_FIXTURES`.

## Tasks & Acceptance

**Execution:**
- `frontend/src/modules/result/copy.ts`, `select.ts` (+ `select.test.ts`) -- copy, `practiseCountOf`, `verdictFrameKeysOf`, `jumpTargetsOf(result, layout)` phone order over every fixture.
- `frontend/src/modules/result/JumpHeading.tsx`, `JumpChips.tsx` -- shared `jumpTo`; phone targets.
- `frontend/src/modules/result/usePhoneLayout.ts` (new), `PractiseNextRow.tsx` (new), `ResultView.tsx` -- phone order and row.
- `frontend/src/modules/result/VerdictCard.tsx` -- 40px phone value, thumbnails.
- `frontend/src/shared/layout/shellContext.tsx`, `TopBar.tsx`, `PageHeader.tsx` -- library in the top bar, compact phone header.
- `frontend/src/modules/upload/SwingThread.tsx` -- `phoneCompact` + `library`.
- `frontend/src/modules/result/phone.test.tsx` (new) -- matrix rows with matchMedia mocked to phone/desktop: section order by `data-slot`, Next row text/count/classes and click → scrollIntoView args + focus, absent cases, thumbnails (two entry boxes, click opens frame sheet / calls openFrame), value classes, lead/feel-cue mobile classes, every interactive element in the phone result has `min-h-11`/`size-11` or the hit-area class, tab order (DOM order of focusables) equals section order.
- `frontend/src/shared/layout/shell.test.tsx`, `SwingThread.test.tsx` -- top bar shows library status under meta on phone, page header compact (h1 sr-only, no second library link); header chip before library status; chip opens drawer at 768–1343 (matchMedia mocked).

**Acceptance Criteria:**
- Given a result at 390×844 and 320×700, when it loads, then `document.documentElement.scrollWidth` equals the viewport width, the top bar shows ≡, title, meta, library status and "Evidence · n", and the content is one column with a 20px gutter.
- Given a phone result with a verified fault, when it renders, then one verdict card holds the fault, band, the value at 40px and two key-frame thumbnails; a thumbnail opens the enlarged frame sheet; below the feel cue the "Next: what to practise · 1 drill · 1 mobility" row scrolls to the exercise card, followed by Also checked, then the chain and the observation.
- Given 1024–1343px and 768–1023px, when a result loads, then there is no Evidence panel column, the header chip sits before the library status and opens the 408px drawer over the scrim; at 768–1023px the ≡ menu replaces the rail and the thread is at most 640px wide.
- Given the phone chip or a pin, when tapped, then the tray opens with the grab handle, "Evidence · pinned live" and the horizontal row (at the pinned item).

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 26 findings — high 0, medium 0, low 12, false 14, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) the Next row calls `jumpTo` without the chip bar's click lock, so during the smooth scroll the ink chip passes through the sections in between — the final state is right (the Practise heading lands at 64px, inside JumpChips' 32px slack, browser check confirmed focus and position); sharing the lock needs a new context/callback across components for a transient flicker.
  - `[false]` `[reject]` (blind) phones paint the desktop order first (server snapshot = desktop) — the result mounts only after `RequireSignIn` has `/api/me`, i.e. after hydration, so `useSyncExternalStore` reads the client snapshot on first render; the browser check at 390px saw only the phone order.
  - `[low]` `[patch]` (blind) crossing 768px remounts every section (explanation disclosure collapses) — both branches now render one flat list of keyed children in the same `result-view` div; test flips 390 → 1024 → 390 and the disclosure stays open on the same node.
  - `[low]` `[patch]` (blind) no test for "first fault has no exercise, a later one does" — test added (Next row targets `jump-practise-loss_of_posture`, "1 drill · 1 mobility").
  - `[low]` `[reject]` (blind) `PractiseNextRow` runs `exercisesOf` twice and has a redundant zero guard — both read the same helper, so they cannot drift; no user or developer harm.
  - `[false]` `[reject]` (blind) one cited key frame → one thumbnail — every rule-table fault lists exactly two `key_frames` (`config/rules.yaml` lines 35, 65, 95, 124) and the engine cites both (`evidence.py` `with_practice`).
  - `[false]` `[reject]` (blind) `"use client"` on `VerdictCard` changes its render mode — its parent `ResultView` and the whole result slice are already client components.
  - `[false]` `[reject]` (blind) the "inline elements only inside the value button" check does not run on the phone — the value button's content is identical on both widths; the thumbnails are siblings outside it, and `phone.test.tsx` checks they are separate buttons.
  - `[low]` `[patch]` (blind) `jump-chips.test.tsx` stub hard-codes "(min-width: 768px)" — now imports `MD_QUERY`.
  - `[low]` `[patch]` (blind) stale `useRegisterShellHeader` doc comment — now names the library status and the `clipId` comparison.
  - `[low]` `[reject]` (blind) the Next row's accessible name reads label and count together — label and count are separate spans with a space; "Next: what to practise 1 drill · 1 mobility" is understandable; screen-reader pass listed in manual checks.
  - `[false]` `[reject]` (blind) `LibraryStatus` mounted twice doubles work and links — it is a plain `Link` (no fetch); the page-header copy is `display: none` below md (browser check: 2 in DOM, 1 visible), so it is not in the tab order.
  - `[false]` `[reject]` (blind) import order in `select.test.ts` — eslint (with the project's import rules) passes.
  - `[low]` `[patch]` (edge) crossing 768px remounts sections and loses the open explanation — same root cause as the blind finding; same fix.
  - `[false]` `[reject]` (edge) SSR/hydration paints the desktop order — same refutation as the blind finding.
  - `[low]` `[reject]` (edge) Next row bypasses the chip lock — same as the blind finding; rejected for the same reason.
  - `[low]` `[patch]` (edge) the keep-active-chip-visible effect depends only on `[active]`, so a reorder at 768px can leave it off-row — deps now `[active, ids]`.
  - `[false]` `[reject]` (edge) fallback picks two impact frames / none for top-only — the engine emits one key-frame item per event, and with cited frames (always two, see above) the fallback is not used.
  - `[false]` `[reject]` (edge) chain cites exactly one key frame → one thumbnail — cannot happen with the rule table (two `key_frames` per fault).
  - `[false]` `[reject]` (edge) AC "two thumbnails" vs code returning only cited frames — same refutation; the browser check showed Address + Impact.
  - `[low]` `[patch]` (verification-gap) no test for the disabled composer in the phone branch — config mock made switchable; chat-enabled cases assert the composer is the last child of the phone result view.
  - `[false]` `[reject]` (intent) pixel claims (scroll width, 40px, 20px gutter, 44px) only checked as class names — the D12 browser check measured them: `scrollWidth` 390/320, value 40px, `main` padding 20px, every target ≥44px or with the hit-area pseudo-element.
  - `[false]` `[reject]` (intent) the narrow-laptop half has no production change — it already met the AC (Epic 3/4.10); the browser check confirmed 1200px (rail, no panel, chip before library status, 408px drawer) and 900px (≡ top bar, no rail, thread 640px, drawer with scrim).
  - `[false]` `[reject]` (intent) the two narrow bands are not told apart — the browser check measured rail `block` at 1200 and `none` with the top bar at 900.
  - `[low]` `[reject]` (intent) tray swipe-down / scrim close / open-at-pin not tested here — open-at-pin was checked in the browser (measurement card E3 selected); swipe and scrim are the shared `Sheet` from Story 3.7 and are listed as a real-phone manual check.
  - `[false]` `[reject]` (intent) explanation placement and dropped zero parts diverge from the AC — the AC does not place the explanation; both are recorded in Design Notes [review].

## Design Notes

- **Phone order [review]:** the AC fixes verdict → Next row → practice → Also checked → chain → observation; the explanation row is not placed by the AC or the phone mockup, so it goes right after the Next row (the Next row stays directly below the feel cue, the explanation stays near the verdict). With several faults, all verdicts first (as desktop), then one Next row.
- **JS reorder, not CSS `order`:** keeps tab order = reading order (UX-DR49). Server snapshot = desktop; the app pages render client-side behind the sign-in guard, so there is no visible flash.
- **Chips follow phone order [review]:** Story 4.10 made chip order = reading order; on the phone reading order changes, so the chips change with it.
- **Next row scrolls, not expands:** UX-DR22 lists it among disclosure rows, but the AC and EXPERIENCE.md say it scrolls to the exercise card, which is always rendered.
- **Count wording:** "1 drill · 1 mobility" from the AC/mockup; plural "drills"; "mobility" is uncountable; zero parts are dropped.
- **Thumbnails:** the fault's own cited frames (the rule's events), fallback address + impact, like the Evidence panel's lead frames; they reuse `EvidenceEntryBox`, so pin, cited outline and image fallback behave the same as in the tray. At 320px they may wrap below the value rather than squeeze it [review].
- **Compact phone header:** the top bar is the phone header (mockup 03); the page `h1` stays for screen readers only, so the title is not shown twice and the library link is focusable once.

## Verification

**Commands:**
- `cd frontend; npx tsc --noEmit` -- expected: no errors.
- `cd frontend; npm run test` -- expected: eslint clean, all Vitest files pass.

**Browser check (D12, story key `4-11-read-result-phone-narrow-laptop`):**
- Start as Story 4.10: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` and the worker with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR`; `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=4-11`: sign up a fresh account at 1344×900; send tuning clip `early-extension/IMG_3359.MOV` (read only); wait for the result.
- 390×844: top bar ≡ · title · meta · "In your swing library ›" · "Evidence · n"; no visible second title; `scrollWidth` = 390; verdict card with 40px value (computed font-size) and two thumbnails; tap a thumbnail → frame sheet; close; Next row text, tap → practise heading focused and in view; section order by `data-slot`; tap the chip → tray with "Evidence · pinned live"; close with scrim; tap a pin → tray at the item. 320×700: `scrollWidth` = 320. Every visible interactive element ≥44×44 (evaluate bounding boxes incl. `::after` hit areas where used).
- 1200×900: no `aside[data-slot=evidence]`; header chip before library status; chip → drawer 408px wide. 900×900: ≡ top bar, no rail, thread ≤640px wide.
- Console clean (apart from the expected signed-out 401 on sign-up).
- Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/4-11-read-result-phone-narrow-laptop/`.
- Clean-up: `playwright-cli -s=4-11 close`, stop uvicorn, worker and `next dev`, `docker compose stop`.

**Manual checks (D2):** a real phone on the Wi-Fi (Safari/Chrome) reading the result and swiping the tray down; text at 200% on the phone; screen reader pass over the compact header and the Next row; visual sign-off of the phone verdict card against mockup 03.

**Verification result (2026-12-05):**
- Frontend: `npx tsc --noEmit` clean; `npm run test` eslint clean, 59 files / 1112 tests passed before review, 1116 after the review patches. No backend change.
- Browser check (D12) on :8080, `playwright-cli -s=4-11`, account `d12-411-a@example.com`, `LLM_MODE=mock`, scratch `DATA_DIR`, tuning clip `early-extension/IMG_3359.MOV` (read only; verified early extension, confidence low).
  - 390×844: `scrollWidth` 390; top bar text "Sat 5 Dec 2026 · Analysed in 36 s · 120 fps · down the line · In your swing library › · Evidence · 7"; the page `h1` is `sr-only` and the page header is `display: contents` (one visible library link); `main` padding 20px. Section order verdict → practise-next → explanation → practise → also-checked → why → composer; chips Verdict · Practise · Also checked · Why. Value 40px; two thumbnails (Address, Impact, 80px) beside the fault/value column; tapping Impact opened the frame sheet. Next row 350×44, "1 drill · 1 mobility"; tap → focus on `jump-practise-early_extension`, section top at 64px. Top-bar chip → tray "Evidence · pinned live" with the horizontal row; the verdict value pin → tray with measurement card E3 selected. Every visible button/link under 44px has the absolute `::after` hit area (34px chips, 18px pins, citation).
  - 320×700: `scrollWidth` 320; thumbnails wrap under the value inside the card.
  - 1200×900: no Evidence `aside`, rail shown, top bar hidden, header status "Evidence · 7" before "In your swing library ›", thread 640px, desktop order; chip → drawer 408px wide at the right edge.
  - 900×900: rail hidden, ≡ top bar, thread 640px, same header status; chip → drawer 408px at the right with the scrim.
  - Console: only the expected 401 from `/api/me` on the signed-out sign-up page.
  - Screenshots: [phone 390 verdict](screenshots/4-11-read-result-phone-narrow-laptop/phone-390-verdict.png), [phone 390 tray](screenshots/4-11-read-result-phone-narrow-laptop/phone-390-tray.png), [phone 320 verdict](screenshots/4-11-read-result-phone-narrow-laptop/phone-320-verdict.png), [laptop 1200 drawer](screenshots/4-11-read-result-phone-narrow-laptop/laptop-1200-drawer.png).
  - Clean-up: browser closed, uvicorn (and its worker child) and `next dev` stopped, `docker compose stop`.
- The browser check ran before the review patches (keyed flat children in `ResultView`, chip-row effect deps, tests); the patches keep the same order and markup and are covered by Vitest; the browser check was not repeated.

**Manual checks pending (D2, in `manual-checks.md`):** real phone at the range (Safari/Chrome; swipe-down and scrim close of the tray); text at 200% on the phone; screen reader over the compact header and the Next row; visual sign-off of the phone verdict card, Next row and section order against mockup 03 [review]; remove the `d12-411-a@example.com` test account.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** Below 768px a result now reads in the phone order — verdict(s) → "Next: what to practise · n drill(s) · n mobility" row (scrolls to the first exercise card and focuses its heading) → explanation → practise → Also checked → chain → observation → composer — with the jump chips following the same order. The phone verdict card shows the value at 40px and the fault's two key-frame thumbnails (they open the enlarged frame sheet; at 320px they wrap under the value). The phone top bar carries the title, meta, library status and Evidence chip, and the result's page header collapses to a screen-reader-only `h1`; top-bar text wraps instead of truncating. The narrow-laptop layout (header chip before the library status, 408px drawer, ≡ menu, 640px thread) was already in place and is now pinned by tests and the browser check. Desktop is unchanged.
- **Files:**
  - `frontend/src/modules/result/ResultView.tsx` -- one keyed child list, phone or desktop order.
  - `frontend/src/modules/result/PractiseNextRow.tsx` (new) -- the "Next: what to practise" row.
  - `frontend/src/modules/result/usePhoneLayout.ts` (new) -- below-768px hook.
  - `frontend/src/modules/result/VerdictCard.tsx` -- 40px phone value, phone thumbnails.
  - `frontend/src/modules/result/select.ts`, `copy.ts` -- `jumpTargetsOf(result, layout)`, `practiseCountOf`, `verdictFrameKeysOf`, copy.
  - `frontend/src/modules/result/JumpHeading.tsx`, `JumpChips.tsx` -- shared `jumpTo`, phone chip order, effect deps.
  - `frontend/src/shared/layout/shellContext.tsx`, `TopBar.tsx`, `PageHeader.tsx` -- library status in the top bar, opt-in `phoneCompact` header, wrapping title/meta.
  - `frontend/src/modules/upload/SwingThread.tsx` -- uses `phoneCompact` and passes the library status.
  - Tests: `phone.test.tsx` (new), `select.test.ts`, `jump-chips.test.tsx`, `result.test.tsx`, `shell.test.tsx`, `SwingThread.test.tsx`.
  - `docs/_bmad-output/implementation-artifacts/screenshots/4-11-read-result-phone-narrow-laptop/` -- 4 screenshots; `manual-checks.md` -- 4.11 lines.
- **Review:** 26 findings (high 0, medium 0, low 12, false 14). Patched (all low): section remount across 768px (keyed flat list), chip-row effect deps, phone composer test, first-fault-without-exercise test, `MD_QUERY` in the test stub, doc comment. Deferred: none. Rejected: Next row without the chip lock (transient flicker; final state correct), duplicate `exercisesOf` call (no harm), Next row accessible name (understandable; manual screen-reader check), tray swipe/scrim untested here (shared Sheet; manual check); every false finding is refuted in the triage log.
- **Follow-up review recommended:** false -- no high or medium entry was patched (patched: low 6 entries).
- **Verification:** `tsc --noEmit` clean; `npm run test` 59 files / 1116 tests; D12 browser check passed at 390, 320, 1200 and 900px.
- **Browser check (D12):** passed — see Verification result above; 4 screenshots committed.
- **Residual risks:** the browser check ran before the (structure-preserving) review patches; the phone section order, the explanation position and chips following the phone order are [review] interpretations; swipe-to-close, 200% text and a real phone remain manual checks.
