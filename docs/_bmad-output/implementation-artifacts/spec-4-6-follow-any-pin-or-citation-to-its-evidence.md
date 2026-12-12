---
title: 'Story 4.6: Follow any pin or citation to its evidence'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: '6c1d3104c6ca8a00caf7f1ae38a16fc6cbdb6b49'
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

**Problem:** The Evidence panel/drawer/tray can show every item of a finished result, but nothing in the thread links to it: there is no citation parser in the frontend, `[E3]` in coach text would show raw, there is no activatable pin or cited value, no lit-pin state for Epic 6, the wide panel never scrolls to a selected item, and pins have no full accessible names.

**Approach:** Add `shared/evidence/citations.ts` (one regex mirroring `CITATION_RE`, fixture-tested), a cite state in `EvidenceProvider` (cite = select + open at item + remember the opener; lit pins; `setLitPins`), shared `CitePin`, `InlineCitation`/`CitedText` and `CitedValue` components whose accessible names come from per-item targets in the Evidence model, and use them on the thread's interim verdict summary (cited value + explanation text with citations) so a player can follow them today; Stories 4.7–4.9 reuse the same components.

## Boundaries & Constraints

**Always:**
- `citations.ts`: `CITATION_PATTERN = String.raw\`\[(E[1-9][0-9]*)\]\`` (identical source to Python's `CITATION_RE.pattern`); `citationIds(text): string[]` (all matches in order, duplicates kept, like `findall`); `countWords(text): number` (citations replaced by a space, split on whitespace, count tokens holding `[\p{L}\p{N}]`, matching `count_words`); `splitCitations(text): ({type:"text", text} | {type:"citation", id, n, raw})[]` (text segments concatenated with the `raw` tokens give back the input). Use a fresh `RegExp`/`matchAll` per call (no shared `lastIndex` state). No other citation parser in `frontend/src` (a test greps for `\[(E` / `\[E` outside `citations.ts` and tests).
- Targets: `EvidenceModel.targets?: Readonly<Record<string, EvidenceTarget>>`, `EvidenceTarget = { n: number; name: string }`, built by `modules/upload/evidence.ts` for a `result` for **every** evidence item with a valid `E<n>` ID. Name copy in `shared/evidence/copy.ts`: measurement → `"Evidence {n}, {label lower-cased first letter}, {display}, confidence {band}"` (label/display/band from the joined `measurements[]` item); key frame → `"Evidence {n}, {item label lower-cased first letter}, {frameTime(t_ms)}"` (e.g. "Evidence 1, address frame, 0.84 s"); an item that cannot be joined → `pinName(n, label)`. The panel's pin buttons (`EvidenceEntryBox` frame/measurement pins) use the target name when there is one.
- Cite state (`EvidenceProvider`): `cite(key, opener?)` = `select(key)` (selects, below 1344px opens drawer/tray) and stores `opener`; `openOverlay()` (the chip) clears the stored opener; `litPins: readonly string[]` + `setLitPins(keys)` (Epic 6; does not change `selected`); `isLit(key) = key === selected || litPins.includes(key)`. The selected item stays selected (lit) until another is activated or the page unmounts; closing the drawer/tray does not clear it. `reset` also clears `litPins`.
- Focus return: drawer and tray `finalFocus` = the stored opener if still connected, else Base UI's default (`true`); the frame-sheet case (`overlay === "frame"` → `false`) is kept. Drawer keeps its focus trap and Esc/close/scrim close (Base UI).
- Scroll: `useScrollSelectedIntoView` runs in the panel (≥1344px) too, plus drawer and tray as now; `scrollIntoView({ block: "nearest", inline: "nearest", behavior })` with `behavior = "auto"` under `(prefers-reduced-motion: reduce)` (via `useMedia`), else `"smooth"`. It re-runs on every cite, also when the same key is cited again (a cite counter in the provider, or equivalent).
- Highlight: the selected panel item keeps its existing styles (entry tint + 2px teal outline; key frame 3px outline outside; measurement card switches to the cited measurement via `citedMeasurement`, outlined, `aria-current`). Lit thread elements: `CitePin` gets a static 2px teal outline offset 2px; `InlineCitation` and `CitedValue` get `bg-evidence-tint`; `data-lit` attribute on all three. No pulse or other animation.
- `CitePin({ evidenceKey })`: a `<button type="button">` with the 18px `EvidencePin` look, `aria-label` = target name, `onClick → cite(key, currentTarget)`; a pseudo-element hit area of 44×44px below 768px (`max-md:after:absolute max-md:after:-inset-[13px]` or equivalent), visible global focus ring. Key without target → renders the plain `EvidencePin` (non-interactive) only if `n` is parseable, else nothing.
- `InlineCitation`/`CitedText({ text })`: renders `splitCitations(text)`; a citation whose ID is in `model.targets` → `<button>` showing `[n]` (n from the ID, never renumbered), teal, mono `type-pin`, raised (`relative -top-[7px]` or `align-super`, DESIGN.md `baseline-shift: -7px`), `aria-label` = target name, same hit-area rule on the phone; an unknown ID (or no model) → its `raw` text verbatim as plain text.
- `CitedValue({ evidenceKey, children })`: a `<button>` wrapping its children (pin look + label + `MeasurementValue`), `aria-label` = target name, activates like `CitePin`; unknown key → children rendered without the button.
- Interim thread surface (`modules/upload/VerdictSummary.tsx`, replaced by Story 4.7): for a verified main fault whose `deciding_measurement` has an evidence item, under the band a `CitedValue` row: `EvidencePin` + measurement label + `MeasurementValue` (full `display`, measurement `band`, size `row`); then, when `result.explanation?.text` is non-empty, the explanation in a `<p>` via `CitedText` (for no-fault too). `verdictOf` (or a sibling pure function in `outcome.ts`) supplies the evidence key and measurement.
- Everything stays in `shared/evidence/` (imports no slice) and `modules/upload/` (no `modules/result/` yet, Story 4.4/4.5 Design Notes). Export new pieces from `shared/evidence/index.ts`.

**Never:**
- No renumbering, no number formatting, no computed band in the frontend; no new copy for coaching text (only the accessible-name pattern and the shared panel copy).
- No backend, contract, `rules.yaml` or schema change; no change to `tests/fixtures/citations.json` expectations.
- No chat, "Based on" footnote, jump chips, verdict card or "Read my full explanation" row (Stories 4.7–4.10, Epic 6).
- Never print `.env`; never touch `sprint-status.yaml`, `docs/prd/`, the UX folder or `EVAL_DATA_DIR` (read only).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Fixture parity | every row of `tests/fixtures/citations.json` | `citationIds` = `citations`, `countWords` = `words` | — |
| Known citation | "I measured 7% [E3].", E3 in targets | text + raised teal `[3]` button named "Evidence 3, hip movement toward the ball, 7% of body height, confidence high" | — |
| Unknown citation | "[E9]" not in targets | plain text "[E9]", no button | — |
| Invalid tokens | "[e3]", "[E0]", "[3]" | plain text, unchanged | — |
| Activate at ≥1344px | click / Enter / Space on a citation of a measurement | panel card shows that measurement, `aria-current`, scrolled into view; no drawer | — |
| Activate at 768–1343px | same | drawer opens with the item selected and scrolled to; Esc / close / scrim closes and focus returns to the citation | opener gone → default focus |
| Activate under 768px | same | tray opens at the item (row scrolled to it) | — |
| Key-frame pin | E1 (address frame) | frame lit (3px outside outline), name "Evidence 1, address frame, 0.84 s" | — |
| Lit state | cite E3, close drawer, then cite E4 | E3 lit until E4 is activated; `setLitPins(["E3","E5"])` lights both too | — |
| Reduced motion | `prefers-reduced-motion: reduce` | `scrollIntoView` with `behavior: "auto"`; no animation classes | — |
| No verified fault | `main_finding: no_fault` | no cited value row; explanation text still rendered (no citations) | — |

</intent-contract>

## Code Map

- `backend/app/modules/coach/grounding.py:63,139-141` -- `CITATION_RE`, `count_words` (the reference; read only).
- `tests/fixtures/citations.json`, `backend/tests/coach/test_citations.py` -- shared fixture and the pytest twin (read only).
- `frontend/src/shared/evidence/EvidenceProvider.tsx` -- context: `select`, `openOverlay`, `overlay`, `frameReturnFocus` (pattern for the cite opener), `reset`.
- `frontend/src/shared/evidence/EvidenceContent.tsx:16-22` -- `useScrollSelectedIntoView` (add behavior + cite counter); `EvidencePanel.tsx` passes no `scrollSelected` today (enable it).
- `frontend/src/shared/evidence/EvidenceDrawer.tsx`, `EvidenceTray.tsx` -- `finalFocus` (now `overlay !== "frame"`); tray row already scrolls to `aria-current`.
- `frontend/src/shared/evidence/EvidenceEntryBox.tsx:62,83` -- pin button `aria-label` (use target name); `CITED_FRAME`.
- `frontend/src/shared/evidence/MeasurementCard.tsx`, `EvidenceResult.tsx` -- card selected state, more-measurement rows (unchanged behaviour; card switches via `citedMeasurement`).
- `frontend/src/shared/evidence/model.ts` -- add `EvidenceTarget`, `targets`; `pinName`, `pinNumber`.
- `frontend/src/shared/evidence/copy.ts` -- `EVIDENCE_PANEL_COPY` (add the measurement/frame name functions).
- `frontend/src/shared/evidence/EvidencePin.tsx` -- visual pin (reuse inside `CitePin`).
- `frontend/src/shared/evidence/useMedia.ts` -- `useMedia(query)` for reduced motion.
- `frontend/src/shared/evidence/index.ts` -- exports.
- `frontend/src/modules/upload/evidence.ts:resultEvidence` -- build `targets` (items, `measurementsOf`, `frameTime(item.t_ms)`).
- `frontend/src/modules/upload/outcome.ts:verdictOf`, `VerdictSummary.tsx`, `SwingThread.tsx:166` -- interim thread surface.
- `frontend/src/shared/api/schema.d.ts` -- `AnalysisResult.explanation?: {source, text} | null`, `EvidenceItem` (`id, kind, label, event, t_ms, measurement_key`).
- `frontend/src/test/fixtures/results.ts` -- typed result fixtures (Story 4.5); add explanation text with `[E<n>]` where useful.
- `frontend/src/shared/evidence/evidence.test.tsx` -- existing matchMedia/viewport test harness to reuse.
- `config/rules.yaml:187-193` -- mock explanation puts `[E<n>]` after the measured display (verified fault).

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/evidence/citations.ts` (new) -- pattern, `citationIds`, `countWords`, `splitCitations`.
- `frontend/src/shared/evidence/model.ts`, `copy.ts` -- `EvidenceTarget`, `targets`, name copy.
- `frontend/src/shared/evidence/EvidenceProvider.tsx` -- `cite`, opener, `litPins`, `setLitPins`, `isLit`, cite counter; reset clears lit pins.
- `frontend/src/shared/evidence/EvidenceContent.tsx`, `EvidencePanel.tsx`, `EvidenceTray.tsx`, `EvidenceDrawer.tsx`, `EvidenceEntryBox.tsx` -- scroll behaviour/reduced motion, panel scrolls, focus return to the opener, target names on pins.
- `frontend/src/shared/evidence/Cite.tsx` (new) -- `CitePin`, `InlineCitation`, `CitedText`, `CitedValue`; export from `index.ts`.
- `frontend/src/modules/upload/evidence.ts` -- `targets` for a result.
- `frontend/src/modules/upload/outcome.ts`, `VerdictSummary.tsx`, `SwingThread.tsx` -- cited value row and explanation with citations.
- `frontend/src/shared/evidence/citations.test.ts` (new) -- every fixture row (read `../tests/fixtures/citations.json` from the repo root via `fs`), `CITATION_PATTERN` equals the pattern string in `backend/app/modules/coach/grounding.py`, split round-trip, no other parser in `src`.
- `frontend/src/shared/evidence/cite.test.tsx` (new) -- matrix rows: known/unknown/invalid rendering and names; click/Enter/Space activation per viewport (panel selection + `scrollIntoView` called, drawer open at item, tray open at item); drawer Esc and close button return focus to the citation; measurement pin switches the card; key-frame pin name and lit frame outline; lit persists until another, `setLitPins`; reduced motion → `behavior: "auto"`, else `"smooth"`; `CitePin` has the phone hit-area class.
- `frontend/src/modules/upload/evidence.test.ts`, `SwingThread.test.tsx` (or `VerdictSummary` test) -- targets for every valid item (names for measurement and frame), cited value row for a verified fault, none for no-fault, explanation citations rendered as buttons.

**Acceptance Criteria:**
- Given a finished result with a verified fault and a mock explanation citing `[E<n>]`, when the thread is open at 1344px and the player activates the `[n]` citation or the cited value, then the Evidence panel scrolls to and highlights that measurement card, and it stays lit until another pin is activated.
- Given the same result at 1100px, when a citation is activated, then the drawer opens at that item, traps focus, and Esc, its close button or a scrim tap closes it and returns focus to the citation.
- Given the same result at 390px, when a citation is activated, then the tray opens at that item; the pin/citation keeps a 44px hit area and shows the focus ring when focused by keyboard.
- Given any pin or citation in the thread or panel, when a screen reader reaches it, then its name states the evidence number, label, value and band (a key frame: its name and time).

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 26 findings — high 0, medium 0, low 16, false 10, maybe-false 0
- findings:
  - `[false]` `[reject]` (intent) page work lives in `modules/upload/`, not `modules/result/` — Story 4.4/4.5 Design Notes keep the result mapping in `modules/upload/` until the result sections move; spec Boundaries say so.
  - `[false]` `[reject]` (intent) the player-facing promise rests on the interim verdict summary — Design Notes [review]: the thread has no other pins before Story 4.7, which reuses `CitedValue`/`CitedText`.
  - `[low]` `[reject]` (intent) most cite behaviour is tested in a harness, only 1344px on the real page — the D12 browser check drove the real page at 1344, 1100 and 390 px (citation → panel card, drawer + Esc/scrim focus return, tray at the item).
  - `[low]` `[patch]` (intent) tray close / scrim / focus trap thinly covered — tray focus-return test added (with the VG finding); scrim close verified in the browser (jsdom cannot tap the scrim).
  - `[false]` `[reject]` (blind) selection and lit pins stay stale when the model is swapped without unmount — a new `[analysisId]` remounts the page segment, and `useRegisterEvidence` calls `reset` on unmount.
  - `[false]` `[reject]` (blind) the cited measurement is chosen in two places that can disagree — both take the verified main fault's `deciding_measurement`; with no verified fault `citedValueOf` returns null, so there is nothing to disagree with.
  - `[false]` `[reject]` (blind) unknown `[E9]` reaches the player raw — deliberate (Design Notes [review]); grounding rejects unknown IDs before text is stored, so only a fixture carries one.
  - `[low]` `[patch]` (blind) `CitedValue`'s fallback drops `data-slot`/`data-entry` — the fallback div keeps both.
  - `[low]` `[reject]` (blind) `CitedValue` button wraps block content (`MeasurementValue` div/p) — browsers render it and the `aria-label` names the button; the fix needs a new rendering option on a shared component. Recorded as a residual risk for Story 4.7's verdict card.
  - `[low]` `[patch]` (blind) a reduced-motion change re-ran the scroll effect — `behavior` now comes from a ref, out of the effect's dependencies (part of the scroll rework below).
  - `[low]` `[reject]` (blind) every consumer re-renders on each cite — a handful of pins per page; memo splitting adds structure without a measured cost.
  - `[low]` `[reject]` (blind) the one-parser guard greps substrings; `pinNumber` parses `E<n>` separately — `pinNumber` parses IDs, not text; the guard matches the backend's own test style.
  - `[false]` `[reject]` (blind) cross-tree reads break a frontend-only test run — the frontend Dockerfile runs no tests and there is no CI; tests always run in the full repo, like the pytest twin.
  - `[low]` `[patch]` (blind) missing/weak tests — tray focus return added, the chip test now asserts focus on the chip; the other listed cases (adjacent `[E3][E3]`, frame pin at drawer width) are covered by the split tests and the shared select path.
  - `[false]` `[reject]` (blind) `CitePin`/`setLitPins` unused — required by the AC (Epic 6 hand-off, Story 4.7–4.9 pins).
  - `[low]` `[patch]` (blind) copy/API inconsistencies — reflowed the docstrings; "confidence high" is the AC's own example wording; inline-citation hit-area overlap on phones is the AC's 44px rule (rejected); `InlineCitation` className not needed (rejected).
  - `[low]` `[reject]` (edge) a measurement item without a joined measurement still gets an active target — engine invariant: every measurement item has its `measurements[]` entry (Story 4.5 triage, same reasoning).
  - `[low]` `[patch]` (edge) the peek pin used `select`, so a tray opened from the peek returned focus to an older citation — the peek pin now calls `cite(key, element)`.
  - `[low]` `[reject]` (edge) invalid HTML in `CitedValue` — same as the blind finding.
  - `[low]` `[patch]` (edge) the fallback loses `data-slot` — same patch as the blind finding.
  - `[low]` `[patch]` (edge) reduced-motion toggle scrolls — same patch as the blind finding.
  - `[low]` `[reject]` (edge) `\s` vs Python `str.isspace` differ for U+FEFF and U+001C–U+001F — such characters do not occur in coach text; every fixture row matches.
  - `[false]` `[reject]` (edge) a huge citation ID loses precision — such an ID has no target, so it renders as its raw token; `n` is never shown.
  - `[false]` `[reject]` (edge) `partial_evidence` vs `result.evidence` mismatch for the cited value — for a `result` `itemsOf` takes the result's list (it is complete), the same list `citedValueOf` reads.
  - `[false]` `[reject]` (edge) claim: an unjoined item's name lacks value and band — same engine invariant as above; the item cannot occur.
  - `[low]` `[patch]` (verification-gap) focus-return tests passed without `overlayReturnFocus` (mutation-verified) — new drawer and tray tests move focus elsewhere and click without focusing; they fail with the old `finalFocus` and pass now; plus an `overlayReturnFocus()` fallback test.
- Browser-check findings (D12, fixed in this pass): (1) the line could break between `[3]` and the following "." — `CitedText` keeps trailing punctuation with its citation (`whitespace-nowrap`), test added; (2) the tray opened at a citation stayed scrolled to the start: the sheet focused the row's first entry on open, scrolling it back — the tray now focuses its title when opened at an item, the scroll runs after the next frame and is instant on open; tests added.

## Design Notes

- **Interim surface:** before Story 4.7 the thread has no pins, so the plain verdict summary gains the cited value and shows the explanation text with its citations. Story 4.7 replaces both with the verdict card and the collapsed "Read my full explanation" row, reusing `CitedValue`/`CitedText`. [review]
- **Unknown citation** stays as its raw token ("[E9]"), not "[9]": a number that looks like a pin but leads nowhere would mislead. [review]
- **No pulse:** lit pins use a static outline/tint, so reduced motion needs nothing extra; the scroll is smooth only without reduced motion.
- **Buttons, not anchors:** a citation acts on in-page state and must activate with Space, so it is a `<button>` styled as a raised teal link.
- **Frame names** use the event time (`frameTime`), the AC's `[ASSUMPTION]`; activating a frame *pin* in the thread cites it (highlight + scroll) — only the panel's frame entry opens the larger sheet (Story 4.4).

## Verification

**Commands:**
- `cd frontend; npm run test` -- expected: eslint clean, all Vitest files pass (incl. `schema-fresh`, the new citation and cite tests).
- `cd frontend; npx tsc --noEmit` -- expected: no errors.
- `cd backend; uv run pytest -q tests/coach/test_citations.py` -- expected: pass (fixture untouched).

**Browser check (D12, story key `4-6-follow-any-pin-or-citation-to-its-evidence`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR`; `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=4-6` at 1344×900: sign up `d12-46-a@example.com`; send a tuning clip (read only) whose result has a verified main fault (try `early-extension/IMG_3359.MOV`, then `IMG_3362.MOV`, `loss-of-posture/IMG_3365.MOV`); in the thread the verdict summary shows the cited value and the explanation with a raised `[n]`; activate the citation → panel card for that measurement outlined; activate a frame pin in the panel area for comparison; snapshot accessible names. Resize 1100×900: activate the citation → drawer open at the item; press Esc → focus back on the citation. 390×844: activate → tray open at the item. Console clean. Screenshots (panel cited, drawer, tray) to `docs/_bmad-output/implementation-artifacts/screenshots/4-6-follow-any-pin-or-citation-to-its-evidence/`. If no tuning clip gives a verified fault, record that and cover citations by Vitest only.
- Clean-up: `playwright-cli -s=4-6 close`, stop uvicorn and `next dev`, `docker compose stop`.

**Verification result (2026-12-05):**
- Before review: `npm run test` eslint clean, 50 files / 909 tests; `npx tsc --noEmit` clean; `uv run pytest -q tests/coach/test_citations.py` 25 passed.
- After the review patches and browser-check fixes: `npm run test` 50 files / 913 tests; `npx tsc --noEmit` clean; citations pytest 25 passed.
- Browser check (D12) on :8080, `playwright-cli -s=4-6`, account `d12-46-a@example.com`, tuning clip `early-extension/IMG_3359.MOV` (read only), `LLM_MODE=mock`, scratch `DATA_DIR`. Result: verified early extension (confidence low) with the mock explanation "… I measured 10% of body height [E3]. …".
  - 1344×900: the verdict summary shows the cited value (button "Evidence 3, hip movement toward the ball, 10% of body height, confidence low") and the explanation with a raised `[3]` of the same name; panel frame pins read "Evidence 1, address frame, 0.00 s", "Evidence 2, impact frame, 1.22 s", "Evidence 7, top frame, 0.91 s". With E4 selected from "3 more measurements", activating `[3]` switched the card back to E3 (`aria-current`, teal outline, in view), the citation `data-lit`, no drawer.
  - 1100×900: `[3]` opened the drawer with the E3 card current; Esc closed it and focus returned to the citation; reopened, a scrim click closed it and focus returned to the citation.
  - 390×844: `[3]` opened the tray at the E3 card (row scrolled to 198px, card fully visible, focus on the tray title); Esc returned focus to the citation; the citation's `::after` hit area is inset −13px (44px around the 18px glyph); no horizontal page scroll (scrollWidth 390).
  - Console: 0 errors, 0 warnings.
  - Two defects found and fixed during the check (see Review Triage Log): punctuation wrapping after a citation, and the tray not staying scrolled to the cited item.
  - Screenshots: [panel](screenshots/4-6-follow-any-pin-or-citation-to-its-evidence/desktop-citation-panel.png), [drawer](screenshots/4-6-follow-any-pin-or-citation-to-its-evidence/drawer-from-citation.png), [phone tray](screenshots/4-6-follow-any-pin-or-citation-to-its-evidence/phone-tray-from-citation.png).
  - Clean-up: browser closed, uvicorn and `next dev` stopped, `docker compose stop`.

**Manual checks pending (D2):** screen reader pass over pins and citations (names, focus order); keyboard focus ring on a real phone; reduced-motion setting on a real device (instant scroll); remove the `d12-46-a@example.com` test account.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** Every `[E<n>]` citation in coach text and every cited value now leads to its evidence. `shared/evidence/citations.ts` is the frontend's one citation parser (same pattern as `CITATION_RE`, fixture-tested against `tests/fixtures/citations.json` and the backend source). The Evidence model carries a target per evidence item with a full accessible name ("Evidence 3, hip movement toward the ball, 10% of body height, confidence low"; frames with their time). `EvidenceProvider` gains the cite state: `cite` (select + open drawer/tray at the item + remember the opener for focus return), `litPins`/`setLitPins`/`isLit` for Epic 6, and a cite counter so re-citing scrolls again. `CitePin`, `InlineCitation`/`CitedText` (raised teal `[n]` buttons; unknown IDs stay raw text) and `CitedValue` are shared components; the interim verdict summary shows the cited value and the explanation with its citations. The panel now scrolls to the selection too (smooth, instant under reduced motion and on open); the drawer and tray return focus to the citing element; the tray focuses its title when opened at an item.
- **Files:**
  - `frontend/src/shared/evidence/citations.ts`, `Cite.tsx` (new) -- parser; `CitePin`, `InlineCitation`, `CitedText`, `CitedValue`.
  - `frontend/src/shared/evidence/EvidenceProvider.tsx` -- cite state, opener, lit pins.
  - `frontend/src/shared/evidence/EvidenceContent.tsx`, `EvidencePanel.tsx`, `EvidenceDrawer.tsx`, `EvidenceTray.tsx`, `EvidencePeek.tsx`, `EvidenceEntryBox.tsx`, `useMedia.ts` -- scrolling, focus return, tray initial focus, target names, reduced-motion query.
  - `frontend/src/shared/evidence/model.ts`, `copy.ts`, `index.ts` -- `EvidenceTarget`, name copy, exports.
  - `frontend/src/modules/upload/evidence.ts`, `outcome.ts`, `VerdictSummary.tsx`, `SwingThread.tsx` -- targets, `citedValueOf`, interim thread surface.
  - `frontend/src/shared/evidence/citations.test.ts`, `cite.test.tsx` (new), `frontend/src/modules/upload/evidence.test.ts`, `SwingThread.test.tsx`, `frontend/src/test/fixtures/results.ts` -- tests and fixtures.
  - `docs/_bmad-output/implementation-artifacts/screenshots/4-6-follow-any-pin-or-citation-to-its-evidence/` -- browser check; `manual-checks.md` -- 4.6 lines.
- **Review:** 26 findings (high 0, medium 0, low 16, false 10). Patched by entry: low 6 (fallback markers, peek pin opener, reduced-motion scroll dependency, focus-return tests incl. tray, chip-focus assertion, docstring reflow). Nothing deferred; every rejected finding has its reason in the triage log. The browser check found and fixed two more defects (punctuation wrap after a citation; tray not staying at the cited item).
- **Follow-up review recommended:** false -- first pass patched no high and no medium (patched by verdict: low 6).
- **Browser check (D12):** passed at 1344×900 (panel), 1100×900 (drawer, Esc and scrim focus return) and 390×844 (tray at the item, 44px hit area); 3 screenshots committed.
- **Manual checks (D2, in `manual-checks.md`):** screen reader pass; focus ring on a real phone; reduced motion on a device; remove the `d12-46-a@example.com` test account.
- **Residual risks:** `CitedValue` wraps block markup in a `<button>` (valid rendering, invalid HTML) -- Story 4.7's verdict card should use inline markup; the inline citation's 44px phone hit area overlaps neighbouring words; the interim summary shows the explanation uncollapsed until Story 4.7.
