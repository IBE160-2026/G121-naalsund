---
title: 'Story 3.7: See the Evidence panel, drawer and tray fill in while the swing is analysed'
type: 'feature'
created: '2026-12-04'
status: 'done'
baseline_revision: 'e18a57ef37efb4df79ca3d023861a03f330e1fa3'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-3-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** The shell has an empty evidence slot and an empty top-bar right slot. `/swing/new` and `/swing/{id}` show no Evidence area, so the player cannot see where to put the phone before sending, or which evidence (`progress.partial_evidence`) the coach has pinned while it works. The confidence band and pin exist only as landing pictures, and the placement diagram is locked inside the guide slice.

**Approach:** Create `src/shared/evidence/` with a registration context (pages publish an evidence model, like `PageHeader` publishes its header), the panel / drawer / tray / peek shells, chip, pin, placeholder and confidence band. Move the placement diagram to `shared/ui/`. The upload slice builds the model (pre-upload, or from the polled `AnalysisView`), and `(app)/layout.tsx` wires the provider, the panel column and the top-bar chip.

## Boundaries & Constraints

**Always:**
- `shared/evidence/` imports no slice and no `src/app` (ESLint boundaries). Its model is a view model (`EvidenceModel`, `EvidenceEntry`). It never declares a type named like an OpenAPI schema. `EvidenceItem` is exported from `@/shared/api` as a generated alias.
- Registration: `useRegisterEvidence(model)` (layout-effect, clears only its own model on unmount) inside `EvidenceProvider`. Without a provider, or with nothing registered, the chip, panel, drawer, tray and peek render nothing. Pages with no model (account, guide, …) keep the shell exactly as today (no third column).
- Viewports: ≥1344 px → sticky 408 px `aside data-slot="evidence"` (card fill, hairline left edge, panel padding 32 px) beside the thread. 768–1343 px → the chip sits in the `PageHeader` action slot and opens a right drawer (408 px, card, over `bg-scrim`, close button top right "Close evidence"). It traps focus, closes with Esc, the close button or a scrim click, and focus returns to the chip. <768 px → the chip sits at the top bar's right and opens the tray (the shared `Sheet`: 40×5 handle, swipe down / scrim closes). Its title is "Evidence · pinned live" in teal, with the entries in one horizontal scrolling row. Crossing to ≥1344 px closes an open drawer.
- Chip: "Evidence · {n}" (n = pinned entries). At 0 it is idle (`bg-paper-2 text-evidence-idle`); at n > 0 it is `bg-evidence-tint text-evidence-teal`. It is a pill 30 px high inside a 44 px hit area, with `aria-haspopup="dialog"` and `aria-expanded`.
- Panel content (shared by the aside and the drawer): a teal pin icon (aria-hidden), the title "Evidence" (`type-panel-title`), the count in mono teal at the right (aria-hidden) and one ink-2 subtitle line. Then the diagram block when `model.diagram` ("Where to put the phone" + `PlacementDiagram`). Then the entries: frame entries two per row (16 px gap), measurement entries full width, in model order.
- Entry boxes are dashed (`1.4px dashed hairline`, 5 4 look via `border-dashed`, paper fill, `rounded-frame`). A placeholder shows its name and, under it, the status ("drawing lines…" / "measuring…") when given, centred, in `type-meta text-ink-2`. There is never a spinner or an animation. A pinned entry is a `<button>` in the same box showing the pin (18 px teal square, `rounded-pin`, white mono number parsed from `E<n>`) and its label. Its accessible name is "Evidence {n}, {label with first letter lower-cased}". Activating it selects it (`bg-evidence-tint` + 2 px teal outline, `aria-current="true"`) and, below 1344 px, opens the drawer or tray and scrolls the entry into view. On the ≥1344 px panel it only selects.
- Peek (<768 px, only while `model.peek`, and not while the tray is open): a fixed bottom bar on card with a hairline top, the handle, the "Evidence · pinned live" title and the pins in a row. Each pin is a button (same accessible name) that opens the tray at it. The bar itself also has a button "Open evidence". `EvidencePeekSpacer` reserves its height at the end of the thread on phones while it peeks, so it never covers content.
- Upload slice copy (`modules/upload/copy.ts` `EVIDENCE_COPY`): placeholders "Address frame", "Impact frame", "Measurement"; status "drawing lines…" while the `pose` or `events` step is `running`, "measuring…" while `measurements` is `running`, otherwise none. Subtitle: 0 pins → "0 pins · Nothing measured yet."; queued/running with n ≥ 1 → "{n} pins so far" ("1 pin so far"); terminal with n ≥ 1 → "{n} pins" ("1 pin").
- Model building (`modules/upload/evidence.ts`, pure). Entries keep `partial_evidence` order (by ID). Address `key_frame` → the "Address frame" slot, impact → "Impact frame", every `measurement` item → the "Measurement" slot (the first replaces it, the rest follow it). Items with no placeholder (the top frame) come at the end as frame entries. Placeholders whose items have not arrived stay placeholders. The source is `view.progress.partial_evidence`, or `view.result.evidence` when it is set and longer. `peek` = status queued or running. `diagram` = true only before upload (`/swing/new`).
- Confidence band (`shared/evidence/ConfidenceBand.tsx`): three 4×11 px bars (high 3 lit, medium 2, low 1; unlit `opacity-25`, aria-hidden), then the text "confidence: high|medium|low" in the same colour (`text-confidence-*`). No "no band" variant, never a percentage. The landing slice uses this one and its own copy is removed (`CONFIDENCE_WORD`, `ConfidenceBand.tsx`, `Pin.tsx` → `EvidencePin`).
- The placement diagram moves to `shared/ui/placement-diagram.tsx` with its copy (`PLACEMENT_DIAGRAM_COPY`). The guide slice imports it from `@/shared/ui` and still re-exports `PLACEMENT_DIAGRAM_COPY` so `@/modules/guide` callers keep working.
- Tokens and utility classes only. 44 px touch targets. Teal focus ring (global). No horizontal page scroll at 390 px (only the tray row scrolls inside itself).

**Never:**
- No key-frame images, rulers or measurement values in entries (Epic 4). No outcome views (3.8/3.9). No backend, API-contract or env change. No `sprint-status.yaml` edit. No PRD/UX edits. No live composer.
- No spinners or pulsing placeholders. Pins are never renumbered, and their numbers are never computed from position.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Pre-upload | `/swing/new` | diagram + 3 placeholders (names only), "0 pins · Nothing measured yet.", chip "Evidence · 0" idle, no peek | — |
| Queued | status queued, no items | 3 placeholders, no status label, subtitle 0-pins line, peek on phone | — |
| Pose running | steps pose running | all 3 placeholders show "drawing lines…" | — |
| Events done, measurements running | items E1 address, E2 impact, E7 top | pins 1, 2 in place, "Measurement" shows "measuring…", top frame pin 7 at the end; "3 pins so far"; chip "Evidence · 3" teal | — |
| Measurements done | + E3–E6 | measurement slot replaced by pins 3–6 in order; "7 pins so far" | — |
| Result | status result, `result.evidence` 7 items | 7 pins, subtitle "7 pins", no peek | — |
| Rejection at pose | no items, pose stopped | 3 placeholders without status, 0-pins line, chip idle, no peek | — |
| Not loaded / load failed | view undefined | nothing registered → no panel/chip | — |
| Pin activated <1344 | click pin "Evidence 3, …" in peek | tray opens, entry 3 selected and scrolled into view | — |
| Unknown ID format | `id` not `E<n>` | entry skipped (never a guessed number) | — |

</intent-contract>

## Code Map

- `frontend/src/shared/layout/AppShell.tsx:35-84` -- slots `topBarRight`/`evidence`; it currently wraps `evidence` in the `aside`. Change it to render `{evidence}` as is (the panel component owns its `aside`). `shell.test.tsx:137-147` asserts the aside classes and must follow.
- `frontend/src/shared/layout/shellContext.tsx` -- registration pattern to mirror (`useLayoutEffect`, clear-own-only).
- `frontend/src/shared/layout/PageHeader.tsx` -- `action` slot = the 768–1343 chip location. `TopBar.tsx` `right` = the phone chip location (TopBar is `lg:hidden`).
- `frontend/src/app/(app)/layout.tsx` -- composition root (AR-28): wrap in `EvidenceProvider`, pass `evidence={<EvidencePanel />}` and `topBarRight={<EvidenceChip className="md:hidden" />}`. `PublicOrShellFrame` keeps null slots.
- `frontend/src/shared/ui/sheet.tsx` -- shared bottom sheet (handle, swipe, scrim, focus). Reuse it for the tray. Add an optional `titleClassName` for the teal title.
- `@base-ui/react/dialog` -- use it for the drawer (as `sheet.tsx` does). The popup is fixed right, `w-evidence-width max-w-full`, `h-dvh`.
- `frontend/src/modules/guide/PlacementDiagram.tsx`, `copy.ts:58-64`, `index.ts:2,5`, `GuideStepPage.tsx:10` -- move to `shared/ui/placement-diagram.tsx`.
- `frontend/src/modules/landing/{ConfidenceBand,Pin}.tsx`, `copy.ts:49` `CONFIDENCE_WORD`, users `HonestySection`, `HowItWorksSection`, `MeasurementCard`, `ExampleResultCard` -- switch to the shared components (same `data-slot` names `confidence-band`, `pin`).
- `frontend/src/modules/upload/SwingThread.tsx` -- `view` from `useAnalysis`. Build the model with `useMemo` and register it. Chip in the `PageHeader action`. `EvidencePeekSpacer` at the end.
- `frontend/src/modules/upload/NewSwing.tsx:118,133` -- register the pre-upload model. Chip in `PageHeader action` (both header renders).
- `frontend/src/modules/upload/useIsDesktop.ts` -- `useSyncExternalStore` media pattern to copy into `shared/evidence/useMedia.ts` (queries `(min-width: 768px)`, `(min-width: 1344px)`).
- `frontend/src/shared/api/index.ts` -- add `export type EvidenceItem = components["schemas"]["EvidenceItem"]` (`kind: key_frame|measurement`, `event`, `id`, `label`).
- `backend/engine/src/aicoach_engine/evidence.py:1-12,134-158` -- read-only. IDs: E1 address, E2 impact, E3… measurements, top last. After `events` done, partial = 3 frame items. After `measurements` done, + measurement items.
- `frontend/src/app/globals.css` -- tokens: `evidence-teal/tint/idle`, `on-evidence`, `paper-2`, `card`, `hairline`, `scrim`, `rounded-pin`, `rounded-frame`, `w-evidence-width`, `p-panel-padding`, `type-panel-title`, `type-pin`, `type-meta`, `type-mono-meta`, `type-confidence-word`.
- `frontend/src/style-rules.test.ts`, `src/eslint-boundaries.test.ts` -- must stay green.
- Mockups `02-upload.svg` (panel pre-upload + analysing), `03-upload-mobile.svg` (chip + tray) -- visual reference.

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/ui/placement-diagram.tsx` (+ `index.ts`), `modules/guide/{copy,index,GuideStepPage}.ts(x)` -- move the diagram and its copy; delete `modules/guide/PlacementDiagram.tsx`; guide tests stay green.
- `frontend/src/shared/ui/sheet.tsx` -- optional `titleClassName` prop.
- `frontend/src/shared/api/index.ts` -- `EvidenceItem` alias.
- `frontend/src/shared/evidence/{copy.ts,model.ts,EvidenceProvider.tsx,useMedia.ts,EvidencePin.tsx,EvidenceEntryBox.tsx,EvidencePanel.tsx,EvidenceDrawer.tsx,EvidenceTray.tsx,EvidencePeek.tsx,EvidenceChip.tsx,ConfidenceBand.tsx,index.ts}` -- as in Boundaries. `model.ts` holds the types, `pinNumber(id)` (`E<n>` → n, else null) and `pinName(n,label)`. `EvidencePanel` renders the aside (≥1344), the drawer (768–1343), the tray and the peek (<768) from the context, and nothing when no model is registered. Copy: "Evidence", "Evidence · {n}", "Evidence · pinned live", "Where to put the phone", "Close evidence", "Open evidence", "Evidence {n}, {label}", "confidence: {level}".
- `frontend/src/shared/evidence/evidence.test.tsx` -- band bar count/lit per level, text, same colour class, bars aria-hidden; chip idle at 0 / active at n, the label text, null without a model; pin number and accessible name, an unknown ID is skipped; panel title/count/subtitle/diagram/entries; placeholder status text and no `role=progressbar`/spinner; pin click selects (`aria-current`); below 1344 (mock `matchMedia`) the chip opens the drawer: focus inside, Esc closes, focus back on the chip, scrim closes; <768 the chip opens the tray titled "Evidence · pinned live"; the peek shows only when `peek`, and a peek pin opens the tray with that entry selected.
- `frontend/src/shared/layout/AppShell.tsx`, `shell.test.tsx` -- render `{evidence}` directly; update the aside tests to use a slot that renders its own aside, plus the "empty slot → no third column" test.
- `frontend/src/app/(app)/layout.tsx` -- provider + slots.
- `frontend/src/modules/landing/*` -- use the shared `ConfidenceBand`/`EvidencePin`; delete the local copies; landing tests stay green.
- `frontend/src/modules/upload/evidence.ts` + `evidence.test.ts` -- `newSwingEvidence()` and `analysisEvidence(view)`, covering every row of the I/O matrix (placeholder replacement in place, extra top frame at the end, statuses per running step, subtitles incl. singular, result evidence preferred when longer, peek flags).
- `frontend/src/modules/upload/copy.ts` -- `EVIDENCE_COPY`.
- `frontend/src/modules/upload/{NewSwing,SwingThread}.tsx` (+ existing tests extended) -- register the model, chip in the header action (`hidden md:inline-flex min-[1344px]:hidden`), `EvidencePeekSpacer`. Tests: rendering inside `EvidenceProvider` + `EvidencePanel` shows "0 pins · Nothing measured yet." on New swing. A thread view with partial evidence shows the pins and "3 pins so far".

**Acceptance Criteria:**
- Given a signed-in player at 1344×900 on `/swing/new`, when the page renders, then a 408 px Evidence column beside the thread shows "Evidence", the count 0, "0 pins · Nothing measured yet.", "Where to put the phone" with the diagram and the three dashed placeholders.
- Given a clip is sent and the analysis runs, when polls return new `partial_evidence`, then pins 1, 2, … replace placeholders in place with their labels, the subtitle reads "n pins so far" and nothing spins.
- Given a 1024×800 viewport on a thread, when the header chip is activated, then the drawer opens with the same content, and Esc closes it with focus back on the chip.
- Given a 390×844 viewport during analysis, then the top bar chip reads "Evidence · n", the peek bar shows the pins at the bottom, tapping a pin opens the tray "Evidence · pinned live" at that entry, and `scrollWidth <= 390`.
- Given `npm test`, then ESLint boundaries, style rules and all Vitest tests pass.

## Design Notes

- **Registration, not route slots.** The evidence content depends on the page's data, and its chip has to sit both in the top bar and in the page header. A context mirrors the existing `PageHeader` → top bar pattern. The layout stays the only place that fills shell slots (AR-28), with shared components.
- **Subtitle after the outcome.** The AC gives "n pins so far" only for a running analysis. For a terminal one the 04-result mockup's "{n} pins" is used. Singular forms ("1 pin") are grammar, not new copy.
- **Entry mapping.** The engine pins the top frame (last ID) together with address and impact. It has no placeholder, so it follows the measurement entries rather than being dropped. The mockup example "Evidence · 2" predates the top frame, so the chip shows the real count (3).
- **Peek spacer.** The peek bar is fixed. The thread reserves its height on phones, so the last message is never hidden.

## Verification

**Commands:**
- `cd frontend; npm run gen:api; npm test; npx tsc --noEmit; npm run build` -- expected: clean, schema fresh.
- `cd backend; uv run pytest -q` -- expected: all pass (no backend change).

**Browser check (D12, story key `3-7-evidence-panel-drawer-tray-fill-in`):**
- Start: `docker compose up -d db proxy`, backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR`. Run `npm run dev` and wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=3-7` at 1344×900: sign up `d12-37-…@example.com`. On `/swing/new` check the panel (title, 0, subtitle, diagram, placeholders) and take a screenshot. Choose a tuning clip from `EVAL_DATA_DIR` (read only). On the thread, snapshot while running (pins, "n pins so far") and at the end, and take a screenshot.
- 1024×800 on the thread: the chip in the header opens the drawer; take a snapshot; Esc closes it and focus is on the chip.
- 390×844: send another clip; while analysing, the top-bar chip and the peek pins show; tap a pin to open the tray at it; take a screenshot; `scrollWidth` 390.
- Console: no app errors. Screenshots go to `docs/_bmad-output/implementation-artifacts/screenshots/3-7-evidence-panel-drawer-tray-fill-in/`. Clean up: `playwright-cli -s=3-7 close`, stop uvicorn and `next dev`, `docker compose stop`.

**Manual checks (D2):**
- Swipe-down on a real phone closes the tray; screen-reader reading of the pins and the band word; remove the `d12-37-…` test account.

## Verification Result

- Frontend after review patches: `npm run gen:api` (schema fresh), `npm test` (ESLint + 689 Vitest tests) passed, `npx tsc --noEmit` clean, `npm run build` compiled. Backend `uv run pytest -q`: 977 passed, 34 skipped (no backend change).
- Browser check (D12) on :8080 (`docker compose up -d db proxy` with host upstreams, uvicorn with `LLM_MODE=mock` and a scratch `DATA_DIR`, `npm run dev`), `playwright-cli -s=3-7`, account `d12-37-…@example.com`:
  - 1344×900 `/swing/new`: a 408 px Evidence column beside the thread with the title "Evidence", a teal pin icon, count 0, "0 pins · Nothing measured yet.", "Where to put the phone" with the diagram, and the dashed "Address frame", "Impact frame" and "Measurement" placeholders. Sent the tuning clip `early-extension/IMG_3359.MOV` (read only): while Pose ran, every placeholder read "drawing lines…"; at the end, pins 1–7 replaced them in place (1 Address frame, 2 Impact frame, 3–6 measurements, 7 Top frame) and the subtitle read "7 pins". Nothing spun.
  - The check caught the header chip showing at 1344 px: Tailwind put `min-[1344px]:hidden` before `md:inline-flex`. It is now `hidden md:max-[1344px]:inline-flex`. Visible chips: 767 px top bar only; 768 and 1343 px page header only; 1344 px none, with the aside.
  - 1024×800: the header chip "Evidence · 7" opens the drawer (dialog "Evidence", focus on "Close evidence", the same content). Esc closes it and focus returns to the chip.
  - 390×844: the top-bar chip "Evidence · 0" opens the tray "Evidence · pinned live". Sent `ren/IMG_3373.MOV` through the ready-to-send preview. The mock engine finishes between two polls, so the mid-analysis state was shown with a mocked `GET /api/analyses/{id}` (the real response edited to running, with Measurements running and only the key-frame items). Results:
    - The top-bar chip read "Evidence · 3" and the peek showed pins 1, 2 and 7.
    - The first peek (124 px) clipped its pins, so it is now a compact 84 px bar.
    - Tapping "Evidence 2, impact frame" opened the tray with entry 2 selected (tint and teal outline), "3 pins so far".
    - At 1344 px the panel read "3 pins so far" with "measuring…" in the Measurement slot.
    - `scrollWidth` stayed 390.
  - Console: no app errors (only the expected signed-out 401 on `/signup`).
  - Screenshots: [desktop analysing](screenshots/3-7-evidence-panel-drawer-tray-fill-in/desktop-analysing.png), [laptop drawer](screenshots/3-7-evidence-panel-drawer-tray-fill-in/laptop-drawer.png), [phone tray at a pin](screenshots/3-7-evidence-panel-drawer-tray-fill-in/phone-tray-at-pin.png).
  - Clean-up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop`.

**Manual checks pending (D2):**
- the peek, tray and swipe-down on a real phone;
- screen-reader reading of the pins, the dialogs and the band word;
- live pin fill-in seen on a slower real run, plus visual sign-off;
- remove the `d12-37-…` account.

All are recorded in `manual-checks.md`.

## Spec Change Log

## Review Triage Log

### 2026-12-04 — Review pass
- verdicts: 27 findings — high 0, medium 3, low 15, false 9, maybe-false 0
- findings:
  - `[low]` `[reject]` (intent) the route files are untouched; the evidence slot is filled by the layout and pages register a model — this is the spec's Design Notes decision, which keeps AR-28. The browser check showed the panel on both routes.
  - `[low]` `[reject]` (intent) no test covers several polls adding pins — `analysisEvidence` is pure per snapshot and tested for every stage; pin numbers come from IDs, never from position. The browser check saw placeholders, then the mid state, then 7 pins.
  - `[low]` `[reject]` (intent) the step-driven status (R5a) rather than a slot-driven one — R5a is the literal AC wording ("drawing lines…" while Pose or Swing events run, "measuring…" while Measurements runs).
  - `[low]` `[reject]` (intent) panel and chip are absent until the first analysis response — a few hundred ms; the thread itself shows placeholders, and there is no data to show yet.
  - `[medium]` `[patch]` (edge) a direct page swap never renders `model === null`, so the overlay and selection carry over — `useRegisterEvidence` now calls the context `reset()` when the page unmounts (not on polls), with a test.
  - `[medium]` `[patch]` (edge) same root cause, the cleanup ordering — same fix.
  - `[low]` `[patch]` (edge) a terminal view with a step still `running` would keep "measuring…" — `statusOf` returns nothing unless queued or running; test added.
  - `[false]` `[reject]` (edge) duplicate `E<n>` IDs — the engine builds IDs as a one-to-one map from the rule table (`evidence_ids`), so duplicates cannot occur.
  - `[false]` `[reject]` (edge) result evidence of the same length but different labels — the engine sets `partial[:] = evidence` after measurements, so the final list equals the partial one.
  - `[false]` `[reject]` (edge) the selected entry is not scrolled into view on reopen — the drawer and tray mount their content on open, so the `useEffect` runs on every open.
  - `[medium]` `[patch]` (blind) stale selection and overlay across pages — same fix as the edge row.
  - `[false]` `[reject]` (blind) result list chosen by length — same refutation as the edge row.
  - `[low]` `[reject]` (blind) "Nothing measured yet." after a rejection or failure — the approved copy; new copy for ended analyses would be unapproved, and 3.8/3.9 own the outcome views.
  - `[false]` `[reject]` (blind) the peek ignores the safe area — the app sets no `viewport-fit=cover`, so iOS keeps page content above the home indicator and the inset is 0.
  - `[false]` `[reject]` (blind) no visible focus style — `globals.css:475` draws the teal `:focus-visible` ring on every interactive element; `outline-none` is only on the popup container.
  - `[low]` `[reject]` (blind) `pinName` lower-cases acronyms — the spec's rule; rule-table labels are sentence case ("Hip movement toward the ball"), so no label starts with an acronym.
  - `[false]` `[reject]` (blind) duplicate IDs — same refutation as the edge row.
  - `[low]` `[reject]` (blind) a non-`E<n>` ID is dropped silently — the spec's behaviour (never guess a number); the backend contract is `E<n>`.
  - `[low]` `[reject]` (blind) breakpoints are defined in JS and in Tailwind literals — Tailwind needs literal class names; the browser check confirmed both agree at 767, 768, 1343 and 1344 px.
  - `[false]` `[reject]` (blind) phones hydrate in the wide layout — `(app)` pages render only after `/api/me` on the client (the sign-in guard), so the model registers after the client media snapshot is in use; no server-rendered peek exists to shift.
  - `[low]` `[reject]` (blind) the drawer has no `Dialog.Description` — the subtitle is read in order right after the title inside the dialog; the change would add a prop to the shared content for a cosmetic gain.
  - `[low]` `[reject]` (blind) pre-upload evidence shows next to a load failure — the diagram is static and still true; harmless.
  - `[false]` `[reject]` (blind) removed exports may still have importers — `tsc --noEmit`, ESLint and 689 tests pass, so no importer is left.
  - `[low]` `[patch]` (blind) missing tests (page swap, layout wiring, crossing a breakpoint) — added in `evidence.test.tsx` and `protected.test.tsx` (same as the verification-gap rows).
  - `[low]` `[patch]` (verification-gap) the layout composition is never asserted — case added to `protected.test.tsx` (`/swing/new` aside + top-bar chip `md:hidden`; `/account` neither).
  - `[low]` `[patch]` (verification-gap) the drawer-to-phone breakpoint and unregistering with an open overlay are untested — tests added (1024 → 390 closes the drawer; page A → B clears overlay and selection).
  - `[low]` `[patch]` (verification-gap) the default sheet title colour is not asserted — `text-ink` assertion added to `sheet.test.tsx`.

## Auto Run Result

Status: done
Blocking condition: none

**Summary:** `/swing/new` and `/swing/{id}` now have an Evidence area.
- **Viewports:** at 1344 px and wider, a sticky 408 px card column sits beside the thread. At 768–1343 px the page-header chip opens a right drawer: a modal over the scrim, closed by Esc, the close button or a scrim click, with focus returning to the chip. Below 768 px the top-bar chip opens the bottom-sheet tray "Evidence · pinned live", and during analysis a compact peek bar shows the live pins.
- **Registration:** pages register a view model with the new `shared/evidence` provider, like `PageHeader` publishes its header. The `(app)` layout wires the provider, the panel and the top-bar chip.
- **Upload slice:** builds the model. Before upload it shows the diagram, three placeholders and "0 pins · Nothing measured yet.". From `partial_evidence` (or the result's evidence) it shows pins in place of their placeholders, with "drawing lines…" or "measuring…" by running step and "n pins so far" (or "n pins" once finished).
- **Moved parts:** the confidence band and pin moved from the landing page to `shared/evidence`; the placement diagram moved from the guide to `shared/ui`.

**Files changed:**
- `frontend/src/shared/evidence/*` (new) -- provider and registration, media hook, model types/helpers, chip, pin, entry box, content, panel, drawer, tray, peek, confidence band, copy, tests.
- `frontend/src/shared/ui/placement-diagram.tsx`, `index.ts`, `sheet.tsx` (+ test) -- the moved diagram; `titleClassName` on `Sheet`.
- `frontend/src/shared/layout/AppShell.tsx` (+ test) -- renders the evidence slot as is (the panel owns its aside).
- `frontend/src/shared/api/index.ts` -- `EvidenceItem` alias.
- `frontend/src/app/(app)/layout.tsx`, `protected.test.tsx` -- provider, panel and top-bar chip wiring, and its test.
- `frontend/src/modules/upload/{evidence.ts,HeaderEvidenceChip.tsx,copy.ts,NewSwing.tsx,SwingThread.tsx}` + tests -- model building, header chip, registration, peek spacer.
- `frontend/src/modules/guide/*`, `frontend/src/modules/landing/*` -- use the shared diagram, band and pin; local copies removed.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`, `screenshots/3-7-evidence-panel-drawer-tray-fill-in/*` -- D2 checks, D12 evidence.

**Review findings:** 27 in total (high 0, medium 3 in one entry, low 15, false 9).
- **Patched:**
  - the medium entry: stale overlay and selection across page swaps (3 reviewer rows);
  - terminal step status;
  - missing tests: layout wiring, drawer → phone, page swap, sheet title colour.
- **Deferred:** none.
- **Rejected:** 9 false findings and 10 low ones; the reasons are in the triage log.
- **Fixed during the browser check, before review:** the header chip showing at 1344 px, and the peek clipping its pins.

**Follow-up review recommended:** false -- patched entries by verdict: high 0, medium 1, low 5. That is under the threshold (two or more medium, or any high).

**Verification:** frontend `npm test` (689 tests incl. ESLint), `tsc`, `build` and `gen:api` are clean after the patches; backend 977 passed, 34 skipped. D12 browser check passed at 1344×900, 1024×800 and 390×844, plus edge checks at 767, 768 and 1343 px.

**Residual risks:**
- The browser check ran before the review patches (reset on unmount, terminal status guard). Those patches were verified in jsdom only.
- The mid-analysis state in the browser came from a mocked response, because the mock engine finishes between polls.
- A real phone (swipe, Wi-Fi) and a screen reader remain manual checks (D2).
