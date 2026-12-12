---
title: 'Story 4.9: See what else was checked, the unverified observation and the no-fault answer'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: 'b266c4a63dd99485f5acf499aa38a4d6785a38c9'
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

**Problem:** The result thread (Stories 4.7, 4.8) shows verified faults only. The other faults the engine checked (`possible` / `absent` items in `result.faults`), the unverified observation (`result.observation`) and a proper no-fault answer (one coach line + "Checked: …") are not shown, so the player cannot see that nothing was forced.

**Approach:** Frontend only, in `src/modules/result/` plus a `StatusChip` in `src/shared/ui/`: an "Also checked" card after the per-fault Why/Practise sections, an observation card (after Also checked, or after the "Checked:" line on a no-fault result), and the full no-fault coach message — all rendered purely from the result.

## Boundaries & Constraints

**Always:**
- **Order in `ResultView`:**
  - With ≥1 verified fault: verdict sections → explanation row → per fault Why + Practise (unchanged) → Also checked (`<section data-slot="also-checked">`) → observation card (if `result.observation`).
  - With no verified fault: one `CoachMessage` (`data-slot="no-fault"`) holding the title "No verified fault found" (existing `type-fault-name`), the one coach line (`data-slot="no-fault-line"`), and the "Checked:" line (`data-slot="checked-line"`, `type-meta text-ink-2`) → observation card (if any) → explanation row. No verdict, chain, exercise card or Also checked card.
- **No-fault coach line:** with an observation "None of my three rules fired. That's a real answer, so I won't invent a drill."; without "None of my three rules fired, and nothing else stood out that I can measure. That's a real answer." (equal to `rules.yaml` `coach.ui_copy.no_observation`; a copy test checks it).
- **Checked line:** `"Checked: " + faults.map(f => lowerFirst(f.label) + (f.outcome === "possible" ? " (possible)" : "")).join(" · ")` over `result.faults` in result order. No faults → no line.
- **Also checked card** (`data-slot="also-checked-card"`, card fill, hairline border, `rounded-md`): header row with "Also checked" (`type-card-title-sm`) and a right-aligned count in `type-meta text-ink-2`: "{n} other fault(s) in my rule table" (n = 1 → "fault"). One row (`data-slot="also-checked-row" data-fault={key} data-outcome={outcome}`) per **non-verified** fault in result order, rows split by hairlines: name (`type-label-strong`), `StatusChip` ("possible" / "not found"), `ConfidenceBand` of the deciding measurement's `band` (fallback `fault.band`; neither → no band), a `CitePin` for the deciding measurement's numbered measurement evidence item (none → no pin); under it one `type-meta text-ink-2` line (`data-slot="also-checked-line"`). Zero non-verified faults → no section at all.
- **Row line:** `"{measurement.label}: {measurement.display}, {below|above} the {faultDisplay} fault line."` where `faultDisplay` = `ruler.fault.display` if a ruler, else `thresholds.fault.display`; "below" when `thresholds.fault.value >= thresholds.potential.value` (fault side is up), else "above". A possible fault's line ends with " No drill.". Measurement missing → line is just "No drill." for possible, no line for not found.
- **StatusChip** (`shared/ui/status-chip.tsx`, exported from `shared/ui/index.ts`): `variant: "possible" | "not-found"`, `rounded-full`, `h-6`, `px-2.5`, `type-label-sm`, text only (no icon). `possible` = `bg-card border border-hairline text-confidence-medium` (UX-DR3 contrast decision); `not-found` = `bg-paper-2 text-ink-2`. Words "possible" / "not found" passed as children from the caller's copy.
- **Observation card** (`data-slot="observation-card"`, `role="note"` not required): paper fill, `rounded-md`, 1.2px ink-2 dashed 5 4 outline drawn as an SVG rect (pattern of `ChainCard.tsx` `DashedOutline`, with the `md` radius 14), padding 20px. Inside: label "Unverified — confirm with a coach" (`type-label-sm text-ink-2`, exact text), `observation.text` (`type-feel-cue-mobile md:type-feel-cue` = italic Newsreader, ink), `ConfidenceBand level="low"` (always low, never computed from anything else), "No drill: this is not in my rule table." (`type-meta text-ink-2`). At most one card; never inside verdict, why or practise sections. Text that is blank → no card.
- All new UI copy lives in `modules/result/copy.ts`; the label, no-drill and no-observation strings are asserted equal to `rules.yaml` `coach.ui_copy` in `copy.test.ts`.
- Pins cite through Story 4.6 (`CitePin`).

**Never:**
- No backend, engine, `rules.yaml`, OpenAPI or schema change; no `/api/config` change.
- No sway/reserve row invented or filtered in the UI: the engine never lists reserve faults in `faults` (`decide.py`), and the card lists exactly the result's non-verified faults.
- No jump chips (4.10), no phone ordering/"Next: what to practise" (4.11), no chat, no suggested prompt "What did you check in my swing?", no "Ask the coach about this" button.
- No number formatting, computed band or renumbered pin in the frontend; never a drill or mobility name in the observation card.
- Never print `.env`; never touch `sprint-status.yaml`, `docs/prd/`, the UX folder or `EVAL_DATA_DIR` (read only).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Verified + others | `earlyExtension` (EE verified, LoP + OtT absent) | Also checked after practise: count "2 other faults in my rule table"; rows Loss of posture / Over the top with "not found" chip, band, pin 4 / 5, lines "Posture angle change: 6°, below the 30° fault line." etc.; no observation card | — |
| Possible row | verified EE + LoP possible medium | LoP row chip "possible" (card fill + hairline, medium colour), "confidence: medium", line ends "No drill." | — |
| Verified + observation | EE verified + observation | observation card after Also checked, outside verdict/why/practise | — |
| No fault + observation | `noFaultWithObservation` | coach: title, "None of my three rules fired. That's a real answer, so I won't invent a drill.", "Checked: early extension · loss of posture · over the top", then observation card (label, italic text, "confidence: low", no-drill line); no verdict/chain/exercise/Also checked | — |
| No fault, no observation | `noFaultNoObservation` | line "None of my three rules fired, and nothing else stood out that I can measure. That's a real answer."; no observation card; no suggested prompt / ask button | — |
| Possible only | `possibleFault` | no-fault message; "Checked: early extension (possible) · loss of posture · over the top" | — |
| All verified | 3 verified faults | no Also checked section | — |
| One other | 1 non-verified fault | count "1 other fault in my rule table" | — |
| Missing parts | measurement or evidence item missing | row still shows name + chip; band falls back to `fault.band`, no pin; line per rule above | — |

</intent-contract>

## Code Map

- `frontend/src/modules/result/ResultView.tsx` -- composition; add the no-fault message parts, Also checked and observation card in the order above.
- `frontend/src/modules/result/select.ts` -- `verifiedFaults`, `lowerFirst`, `cardValueOf` pattern (measurement + numbered measurement evidence lookup); add `otherFaults`, `alsoCheckedRowOf(result, fault)` (band, pin key, line parts), `checkedLine(result)`.
- `frontend/src/modules/result/copy.ts` -- `RESULT_COPY` (`noFault` exists); add Also checked / chip / observation / no-fault copy.
- `frontend/src/modules/result/copy.test.ts` -- reads `config/rules.yaml` via `yaml`; extend with `coach.ui_copy` equality.
- `frontend/src/modules/result/ChainCard.tsx:20-48` -- `DashedOutline` SVG-rect pattern (5 4, 1.2px ink-2) to copy for the observation card (radius `md` = 14 px, `shared/ui/placeholder.tsx` `RADIUS_PX`).
- `frontend/src/modules/result/FeelCue.tsx` -- italic Newsreader classes `type-feel-cue-mobile md:type-feel-cue`.
- `frontend/src/shared/evidence/Cite.tsx` -- `CitePin` (falls back to a plain pin without cite target); `ConfidenceBand.tsx` (`level`).
- `frontend/src/shared/ui/index.ts` -- export the new `StatusChip`; `frontend/src/app/globals.css` -- tokens `bg-card`, `bg-paper-2`, `border-hairline`, `text-confidence-medium`, `text-ink-2`, `type-label-sm`, `type-card-title-sm`, `type-label-strong`, `type-meta`.
- `frontend/src/test/fixtures/results.ts` -- `fault()` builder, `RESULT_FIXTURES` (`earlyExtension`, `possibleFault`, `noFaultWithObservation`, `noFaultNoObservation`, `twoVerifiedFaults`); add e.g. `verifiedWithPossibleAndObservation` (EE verified, LoP possible medium, OtT absent, sway observation) and keep existing fixtures valid.
- `frontend/src/modules/result/practise.test.tsx`, `result.test.tsx` -- render harness (registered cite model, `/api/config` stub) to reuse.
- `frontend/src/modules/upload/SwingThread.tsx:185` -- mounts `ResultView` (no change expected; check `SwingThread.test.tsx` assertions on no-fault text still hold).
- `backend/engine/src/aicoach_engine/decide.py:1-30` (read only) -- faults = active + possible_only only (no reserve), observation at most one, band low.
- `config/rules.yaml:213-218` (read only) -- `coach.ui_copy` strings.

## Tasks & Acceptance

**Execution:**
- `frontend/src/shared/ui/status-chip.tsx` (new) + `shared/ui/index.ts` -- `StatusChip` with the two variants.
- `frontend/src/modules/result/copy.ts` -- add copy: `alsoChecked`, `otherFaults(n)`, `status.possible/notFound`, `faultLine`, `noDrillShort` ("No drill."), `unverifiedLabel`, `noDrill`, `noFaultLineWithObservation`, `noFaultLineNoObservation`, `checked(list)`, `possibleTag`.
- `frontend/src/modules/result/select.ts` -- `otherFaults`, `alsoCheckedRowOf`, `checkedLine` pure helpers (+ `select.test.ts` cases).
- `frontend/src/modules/result/AlsoChecked.tsx` (new) -- section + card + rows.
- `frontend/src/modules/result/ObservationCard.tsx` (new) -- dashed card.
- `frontend/src/modules/result/NoFaultMessage.tsx` (new, or inline in ResultView) -- title, coach line, Checked line.
- `frontend/src/modules/result/ResultView.tsx` -- order per Boundaries.
- `frontend/src/test/fixtures/results.ts` -- the extra fixture(s).
- `frontend/src/modules/result/also-checked.test.tsx` (new) -- every matrix row; chip classes (possible on card fill + hairline, not on paper-2); observation card position (after also-checked; after checked line; never inside verdict/why/practise); exact copy; band shown with every row and the observation over every `RESULT_FIXTURES` entry; no "What did you check in my swing?" / "Ask the coach about this" text; pin click on a row lights the item (4.6).
- `frontend/src/modules/result/copy.test.ts` -- `ui_copy` equality.

**Acceptance Criteria:**
- Given a finished verified result at 1344px, when the thread is read, then Also checked sits after the practise section with the count and one row per other fault (chip, band, pin, line), and an observation (if any) follows it.
- Given a no-fault result, when it renders, then the coach message shows "No verified fault found", the matching coach line and the "Checked:" line built from the result's labels, followed by the observation card if one exists, and no verdict, chain, exercise or Also checked card.
- Given a 390px and a 320px viewport, then the Also checked rows and the observation card wrap without horizontal scroll.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 29 findings — high 0, medium 0, low 14, false 15, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) "below/above" comes from the thresholds, so a non-verified value past the fault line would read "below" — only a `possible_only` fault can be past its fault line without being verified (`rules.outcome`), and `config/rules.yaml` has none (all three are `active`); the fix needs an extra wording branch the spec does not define.
  - `[false]` `[reject]` (blind) `select.ts` may miss imports for `ConfidenceLevel`, `pinNumber`, `COPY` — all three were already imported at the top of the file; `tsc --noEmit` is clean.
  - `[false]` `[reject]` (blind) `otherFaults` does not guard a missing `faults` — `faults` is required in the generated schema (`schema.d.ts:216`) and in `AnalysisResult`; the `?? []` in `checkedLine` is redundant, not a missing guard.
  - `[false]` `[reject]` (blind) an unknown outcome shows "not found" — `Outcome` is the closed literal `verified|possible|absent`, and verified ones are filtered out first.
  - `[low]` `[reject]` (blind) "None of my three rules fired" next to a "(possible)" tag, and "three" hard-coded — the exact line is approved AC copy (UX-DR21, D1 item 7); a possible fault means no rule fired as verified.
  - `[low]` `[reject]` (blind) `noFaultLineWithObservation` has no `ui_copy` key to test against — the AC gives the exact string; adding a key means editing `rules.yaml`, which the spec excludes.
  - `[low]` `[reject]` (blind) on a no-fault result a possible fault loses its band, line and pin — the AC ties "Also checked" to a result with a verified fault and asks only for the "possible" label in the Checked line (out of scope by the intent).
  - `[false]` `[reject]` (blind) the no-fault coach line has no type class — `CoachMessage` wraps children in `type-coach-body text-ink` (`shared/conversation/CoachMessage.tsx:31`).
  - `[false]` `[reject]` (blind) moving `data-slot="no-fault"` to the wrapper breaks other users — no source outside `modules/result` selects it; all 57 test files pass.
  - `[low]` `[reject]` (blind) "Also checked" title is a `<p>` with `aria-label` instead of a heading — same pattern as the 4.7/4.8 sections; section headings for focus are Story 4.10's job.
  - `[low]` `[reject]` (blind) observation outline repeats stroke offsets and the 14px radius — same pattern as `ChainCard.tsx` `DashedOutline`; cosmetic.
  - `[false]` `[reject]` (blind) untrimmed observation text rendered — HTML collapses leading/trailing whitespace, and `ObservationItem.text` is `Text` (min length 1).
  - `[low]` `[reject]` (blind) missing tests (value past the line, unknown outcome, missing faults, standalone StatusChip test) — the first three cover unreachable inputs (see above); the chip's variants are tested in `also-checked.test.tsx`.
  - `[low]` `[reject]` (edge) possible_only fault past the fault line reads "below" — same as the first blind finding.
  - `[false]` `[reject]` (edge) equal fault and potential thresholds pick "below" — no fault in `config/rules.yaml` has equal thresholds, and the engine computes the outcome from the same thresholds.
  - `[false]` `[reject]` (edge) blank `display` gives a broken line — `display` and threshold `display` are `Text` (min length 1).
  - `[false]` `[reject]` (edge) `otherFaults` throws on missing `faults` — `faults` is required (see above).
  - `[low]` `[reject]` (edge) a pin without band or line when the measurement is missing — the engine writes a measurement evidence item only for a measured measurement (`evidence.py`), so a pin without its measurement cannot occur.
  - `[low]` `[reject]` (edge) coach line ignores empty `faults` / possible faults — approved AC copy; an empty `faults` never happens (the engine always lists the three active faults).
  - `[false]` `[reject]` (edge, claim) rows can render without band — every listed fault has its deciding measurement with a band (`measures` measures all four, `decide.fault_items` lists only measured faults); the over-every-fixture test and the browser check show the band on every row.
  - `[low]` `[patch]` (verification-gap) blank observation text: the test never checked that the no-observation coach line is chosen — added the `no-fault-line` assertion to "blank observation text → no card" in `also-checked.test.tsx`.
  - `[false]` `[reject]` (intent) sway is not filtered in the view — the engine never lists a reserve fault in `faults` (`decide.py`, `rules.outcome` docstring); the AC's guarantee holds at the player surface (Design Notes).
  - `[false]` `[reject]` (intent) "never names a drill" not enforced in the view — the observation text passes the grounding check (`kind="observation"`, `disallowed_name`) or falls back to the template before it is stored (Story 4.1/4.3).
  - `[false]` `[reject]` (intent) visual properties checked only as class names — the D12 browser check saw the chip, band, pin and line at 1344, 390 and 320 px (screenshots committed).
  - `[low]` `[reject]` (intent) row-line, count and "(possible)" wording differ from the mockup — the AC marks the line wording as an assumption; the chosen wording is recorded [review] in Design Notes and in `manual-checks.md` for copy sign-off.
  - `[low]` `[reject]` (intent) the observation-present line is not tied to `rules.yaml` — same as the blind `ui_copy` finding.
  - `[false]` `[reject]` (intent) line and band left out for an absent fault without a measurement — unreachable on engine output (every listed fault is measured).
  - `[false]` `[reject]` (intent) no-fault possible faults only as tags — matches the ACs as written (the auditor says so itself).
  - `[low]` `[reject]` (intent) no-fault answer and observation tested only on the isolated view, not inside `SwingThread` — `ResultView` is mounted unchanged by `SwingThread.tsx:185`, and the browser check ran the no-fault answer in the real thread.

## Design Notes

- **Row line wording [review]:** the AC's mockup line ("Posture angle changed 6°, below the 9° fault line. No drill.") needs a verb phrase the result does not carry, so the row uses the measurement label: "Posture angle change: 6°, below the 30° fault line. No drill." The direction word comes from the thresholds (fault above potential → "below"). A "not found" row gets the same line without "No drill." (UX-DR18 asks one ink-2 line under every row; the mockup's "Capped at medium…" line has no source in the result).
- **Count wording [review]:** from mockup 04: "2 other faults in my rule table".
- **No-fault order:** the observation card follows the coach message directly (AC: "follows the Checked line"); the explanation row comes after it.
- **Reserve faults:** the UI lists `result.faults` as given; the engine never puts a reserve fault there (`decide.py`, tested in the engine), so the UI has no sway-specific code.

## Verification

**Commands:**
- `cd frontend; npm run test` -- expected: eslint clean, all Vitest files pass.
- `cd frontend; npx tsc --noEmit` -- expected: no errors.

**Browser check (D12, story key `4-9-see-what-else-checked-observation-no-fault`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` and the worker with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR` (as Story 4.8); `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=4-9` at 1344×900: sign up a fresh account; send tuning clip `early-extension/IMG_3359.MOV` (read only): Also checked after practise with count, rows with chip, band, pin, line; activate a row pin → panel item highlighted. Send a tuning clip that yields no verified fault (a `clean/` tuning clip): "No verified fault found", coach line, "Checked:" line, observation card if the result has one; no Also checked/verdict/chain/exercise. Resize 390×844 and 320×700: no horizontal scroll. Console clean. Screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/4-9-see-what-else-checked-observation-no-fault/`.
- If no tuning clip gives an observation, the observation card is covered by Vitest only, noted in the result.
- Clean-up: `playwright-cli -s=4-9 close`, stop uvicorn, worker and `next dev`, `docker compose stop`.

**Verification result (2026-12-05):**
- `cd frontend; npx tsc --noEmit`: clean. `npm run test`: eslint clean, 57 files / 1022 tests passed (plus one SwingThread test added afterwards: an Also checked row pin lights the panel's E4 measurement card).
- Browser check (D12) on :8080, `playwright-cli -s=4-9`, account `d12-49-a@example.com`, `LLM_MODE=mock`, scratch `DATA_DIR`.
  - `early-extension/IMG_3359.MOV` at 1344×900: order verdict → explanation → why → practise → also-checked. Card "Also checked" · "2 other faults in my rule table"; Loss of posture "possible" (card fill + hairline), "confidence: low", pin 4, "Posture change in the downswing: 16°, below the 30° fault line. No drill."; Over the top "not found", "confidence: medium", pin 5, "Hand path above the backswing path: 2% of body height, below the 4% fault line.". Row pin 4 → lit, panel measurement card E4 `aria-current`. No observation in this result.
  - `ren/IMG_3373.MOV` (clean) at 1344×900: "No verified fault found", "None of my three rules fired, and nothing else stood out that I can measure. That's a real answer.", "Checked: early extension · loss of posture (possible) · over the top (possible)", then the explanation row; no verdict/chain/exercise/Also checked. No observation.
  - 390×844 and 320×700 (both results): scrollWidth = viewport width.
  - Console: only the expected 401 from `/api/me` on the signed-out sign-up page.
  - Screenshots: [desktop also checked](screenshots/4-9-see-what-else-checked-observation-no-fault/desktop-also-checked.png), [phone 320 also checked](screenshots/4-9-see-what-else-checked-observation-no-fault/phone-320-also-checked.png), [desktop no fault](screenshots/4-9-see-what-else-checked-observation-no-fault/desktop-no-fault.png).
  - No tuning clip produced an observation, so the observation card is covered by Vitest only (`also-checked.test.tsx`).
  - Clean-up: browser closed, uvicorn and `next dev` stopped, `docker compose stop`.

**Manual checks pending (D2):** visual sign-off of the observation card in a real result; a screen reader pass over Also checked and the no-fault message; remove the `d12-49-a@example.com` test account.
- After the review patch (a test assertion only): `tsc --noEmit` clean; `npm run test` eslint clean, 57 files / 1023 tests passed. The patch changes no UI, so the browser check was not repeated.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** The result thread now shows what else was checked, the unverified observation and a full no-fault answer. Frontend only.
  - **Also checked** (after Why/Practise, only with a verified fault): title, right-aligned "n other faults in my rule table", one row per non-verified fault with a "possible" (card fill + hairline, medium colour) or "not found" (paper-2, ink-2) status chip, the deciding measurement's band, its pin and one ink-2 line ("{label}: {display}, below the {fault} fault line." plus "No drill." for a possible fault).
  - **Observation card:** dashed 5 4 ink-2 outline on paper, "Unverified — confirm with a coach", the result's text in italic Newsreader, "confidence: low", "No drill: this is not in my rule table."; after Also checked, or after the no-fault message.
  - **No verified fault:** one coach message with "No verified fault found", the coach line (with/without observation, exact AC copy) and "Checked: early extension · loss of posture · over the top" from the result's labels, possible ones tagged "(possible)"; then the observation card, then the explanation row. No verdict, chain, exercise or Also checked. No chat prompt or "Ask the coach" button.
- **Files:**
  - `frontend/src/shared/ui/status-chip.tsx` (new), `shared/ui/index.ts` -- `StatusChip` (possible / not-found).
  - `frontend/src/modules/result/AlsoChecked.tsx` (new) -- Also checked section, card and rows.
  - `frontend/src/modules/result/ObservationCard.tsx` (new) -- dashed observation card.
  - `frontend/src/modules/result/NoFaultMessage.tsx` (new) -- no-fault coach message with the Checked line.
  - `frontend/src/modules/result/ResultView.tsx` -- new order for verified and no-fault results.
  - `frontend/src/modules/result/select.ts` -- `otherFaults`, `alsoCheckedRowOf`, `checkedLine`.
  - `frontend/src/modules/result/copy.ts`, `copy.test.ts` -- new UI copy; four strings checked against `rules.yaml` `coach.ui_copy`.
  - `frontend/src/test/fixtures/results.ts` -- `verifiedWithPossibleAndObservation` fixture.
  - `frontend/src/modules/result/also-checked.test.tsx` (new), `select.test.ts`, `modules/upload/SwingThread.test.tsx` -- matrix rows, band over every fixture, row pin lights the panel item.
  - `docs/_bmad-output/implementation-artifacts/screenshots/4-9-see-what-else-checked-observation-no-fault/` -- browser check; `manual-checks.md` -- 4.9 lines.
- **Review:** 29 findings (high 0, medium 0, low 14, false 15). Patched 1 entry (low): the blank-observation test now also checks the coach line. Nothing deferred. Every rejected finding has its reason in the triage log.
- **Follow-up review recommended:** false -- this first pass patched no high and no medium entry (patched by verdict: low 1).
- **Verification:** `tsc --noEmit` clean; `npm run test` eslint clean, 57 files / 1023 tests.
- **Browser check (D12):** passed at 1344×900, 390×844 and 320×700 with `early-extension/IMG_3359.MOV` (Also checked: Loss of posture possible, Over the top not found; row pin lights E4) and the clean clip `ren/IMG_3373.MOV` (no-fault answer with the Checked line). Mock mode, console clean apart from the expected signed-out 401. 3 screenshots committed. No clip produced an observation, so the observation card is covered by Vitest only.
- **Manual checks (D2, in `manual-checks.md`):** the observation card in a real result; a screen reader pass over Also checked and the no-fault message; visual and copy sign-off (row line and count wording [review]); remove the `d12-49-a@example.com` test account.
- **Residual risks:**
  - The row line wording and the count are derived from the mockup, not given by the AC, so they need author review.
  - "below/above the fault line" is taken from the thresholds; a future `possible_only` fault past its fault line would read "below" (none exists in `rules.yaml` today).
  - The observation card has not been seen in a real result.
