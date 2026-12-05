---
title: 'Story 4.8: See why the fault happens and what to practise'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: '2bb57b7c91c6ebbc40ea55869760eec2c5d8276c'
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

**Problem:** A finished result (Story 4.7) shows the verdict, feel cue and explanation, but not why the fault happens or what to practise: the engine already puts a three-link `chain`, a `drill` and a `mobility` exercise (with `notice` = `rules.yaml` `coach.medical_notice`) on every verified fault item, and the frontend shows none of it.

**Approach:** Frontend only, in `src/modules/result/`: for each verified fault (same order as the verdict sections) a "Why" section with the fault-chain card and its dashed legend, and a "Practise" section with the exercise card (drill ‖ mobility with the undismissible medical notice), both rendered purely from the result.

## Boundaries & Constraints

**Always:**
- **Placement in `ResultView`:** verdict sections (all, unchanged) → no-fault message → explanation row → then, per verified fault in `verifiedFaults(result)` order: `<section data-slot="why" data-fault={key}>` followed by `<section data-slot="practise" data-fault={key}>`. Possible/absent faults, observations and a no-fault result produce neither section.
- **Why section:** a `CoachMessage` (time) with the intro line "Here's how it connects, from cause to what you see." (mockup 04), then the chain card, then the legend. Chain card (`data-slot="chain-card"`, card fill, hairline border, `rounded-md`): the fault's `chain` links in `cause → mechanism → fault` role order (links with an unknown/missing role are skipped; no link at all → no card and no legend). From `md` up the links sit left to right with 18px ink-2 arrow SVGs (`aria-hidden`) between them; below `md` they stack top to bottom with the arrow pointing down (no horizontal scroll at 320px). Link styling: cause = `chain-link-inferred` (paper fill, 1.2px ink-2 **dashed 5 4** outline drawn as an SVG rect like `shared/ui/placeholder.tsx`/landing `UnverifiedCard`, `rounded-frame`), mechanism = `chain-link-measured` (card fill, 1.2px solid ink-2, `rounded-frame`), fault = `chain-link-verified` (paper-2 fill, 1.4px solid ink, `rounded-frame`). Each link (`data-slot="chain-link" data-role={role}`), top to bottom: role label in `type-label-sm` ink-2 — "Likely cause" / "Mechanism" / "Fault · verified" (UI copy; the cause label is "Likely cause" whenever `role === "cause"` or `likely`); title = `link.label` in `type-card-title`; the value line = the deciding measurement value (same value as the verdict card: `ruler.value_display` if a ruler, else `display`) in inline mono teal (`type-measure-inline` or `font-mono text-evidence-teal`), followed by one `CitePin` per `link.evidence_ids` item in the given order (measurement and key frames); then `ConfidenceBand` of the deciding measurement's `band` (fallback `fault.band`; none → no band). No measurement found → the value text is omitted but the pins still show.
- **Legend:** directly under the chain card, a dashed 5 4 ink-2 swatch SVG (`aria-hidden`) + "Dashed = inferred from a pointer, not measured directly." in `type-meta text-ink-2` (`data-slot="chain-legend"`).
- **Practise section:** a `CoachMessage` (time) with "One drill and one mobility exercise. Nothing else this bucket." — with more than one verified fault the line is "One drill and one mobility exercise." — then the exercise card (`data-slot="exercise-card"`, card fill, hairline border, `rounded-md`): two halves split by a hairline (vertical from `md`, horizontal below). Drill half (`data-slot="exercise-drill"`): label "Drill · for {lowerFirst(fault.label)}" in `type-label-sm` ink-2, `drill.name` in `type-exercise-name text-clay`, `drill.dose` in `type-dose` (mono), `drill.instructions` as a list in `type-body text-ink-2` (all items the result gives). Mobility half (`data-slot="exercise-mobility"`): "Mobility · for the likely cause", name, dose, instructions, then the medical notice (`data-slot="medical-notice"`, `role="note"`, paper-2 fill, `type-meta text-ink-2`, `rounded-frame`, no close control) with the text `mobility.notice` from the result. A mobility exercise with an empty/missing `notice` is **not rendered** (the drill half alone fills the card); missing `drill` or `mobility` → that half is omitted; both missing → no Practise section.
- New UI copy lives in `modules/result/copy.ts` only (role labels, intro lines, legend, "Drill · for …", "Mobility · for the likely cause"). No fault-keyed constants; the medical notice text is never in frontend source (only in the result).
- Pins cite through Story 4.6 (`CitePin` → highlights in panel/drawer/tray).

**Never:**
- No backend, engine, `rules.yaml`, OpenAPI or schema change; no `/api/config` change.
- No Also checked, observation card, no-fault "Checked:" line (4.9), no jump chips (4.10), no phone "Next: what to practise" row (4.11), no chat.
- No number formatting, computed band or renumbered pin in the frontend.
- Never print `.env`; never touch `sprint-status.yaml`, `docs/prd/`, the UX folder or `EVAL_DATA_DIR` (read only).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| One verified | early_extension verified high, chain 3 links citing E1,E2,E3, drill + mobility with notice | Why: intro, 3 links (cause dashed "Likely cause", "Mechanism", "Fault · verified"), each "7%" + pins 1,2,3 + "confidence: high"; legend. Practise: intro "… Nothing else this bucket.", "Drill · for early extension", "Mobility · for the likely cause", notice | — |
| Two verified | early_extension high + over_the_top medium (out of order in result) | why/practise for early_extension, then for over_the_top; intro "One drill and one mobility exercise." | — |
| Possible only / no fault / observation | no verified fault | no `why`, no `practise`, no chain-legend, no medical notice | — |
| Mobility without notice | `mobility.notice` null | mobility half absent; drill half shown | — |
| Missing parts | `chain: []` / `drill: null` | no Why section / no drill half | — |
| Old result | measurement without ruler | link value = full `display` | — |
| Pin click | activate a chain pin | Evidence panel highlights that item (4.6) | — |

</intent-contract>

## Code Map

- `frontend/src/modules/result/ResultView.tsx` -- composition; add the per-fault why/practise sections after `ExplanationRow`.
- `frontend/src/modules/result/select.ts` -- `verifiedFaults`, `cardValueOf` (reuse for the link value), `lowerFirst`; add pure helpers (ordered chain links, link value + band).
- `frontend/src/modules/result/copy.ts` -- `RESULT_COPY`; add chain/exercise UI copy.
- `frontend/src/modules/result/VerdictSection.tsx`, `VerdictCard.tsx` -- patterns for `CoachMessage`, split card with hairline (`md:flex-row`, `border-t`/`md:border-l`).
- `frontend/src/shared/evidence/Cite.tsx` -- `CitePin` (pin button, falls back to plain pin without a target); `ConfidenceBand.tsx`.
- `frontend/src/shared/ui/placeholder.tsx`, `frontend/src/modules/landing/HonestySection.tsx:31-55` -- dashed 5 4 outline as an SVG rect (CSS dashed cannot set the pattern); `shared/evidence/EvidenceResult.tsx:44` `DashedLegend` (evidence-legend swatch pattern; do not reuse its copy).
- `frontend/src/app/globals.css` -- utilities `type-label-sm`, `type-card-title`, `type-exercise-name`, `type-dose`, `type-measure-inline`, `type-meta`, `rounded-frame` (10px), colours `paper`, `paper-2`, `card`, `ink`, `ink-2`, `clay`, `evidence-teal`, `hairline`.
- `backend/engine/src/aicoach_engine/evidence.py:166-193` (read only) -- `with_practice`: verified faults get chain (cause `likely: true`, all links cite deciding measurement + the fault's key frames), drill, mobility with `notice`; others get empty chain and null exercises.
- `backend/engine/src/aicoach_engine/result.py:158-184` (read only) -- `Exercise{name,dose,instructions,notice?}`, `ChainLink{role,label,likely,evidence_ids}`.
- `frontend/src/test/fixtures/results.ts:170-190,267-400` -- `fault()` builder (chain, drill, mobility with notice "Not medical advice."), `RESULT_FIXTURES`.
- `frontend/src/modules/result/result.test.tsx` -- render harness with registered cite model and `/api/config` stub.
- `docs/_bmad-output/planning-artifacts/ux-designs/ux-AIcoach-2026-11-11/DESIGN.md:327-351,575,617-619` (read only) -- chain-link and exercise-card tokens.

## Tasks & Acceptance

**Execution:**
- `frontend/src/modules/result/copy.ts` -- add chain/exercise copy.
- `frontend/src/modules/result/select.ts` -- `chainLinksOf(fault)` (role order, skips unknown) and `chainValueOf(result, fault)` (value text + band) helpers.
- `frontend/src/modules/result/ChainCard.tsx` (new) -- Why section: intro, chain card, links, arrows, legend.
- `frontend/src/modules/result/ExerciseCard.tsx` (new) -- Practise section: intro, drill/mobility halves, medical notice.
- `frontend/src/modules/result/ResultView.tsx` -- mount both per verified fault after the explanation row.
- `frontend/src/test/fixtures/results.ts` -- add a fixture with a mobility exercise without notice if needed (e.g. `mobilityNoNotice`), keeping existing fixtures valid.
- `frontend/src/modules/result/result.test.tsx` (or new `practise.test.tsx`) -- every matrix row; link order/labels/dashed outline only on the cause link; legend directly after the chain card; pins per evidence id; pin click lights the item; a test over **every** `RESULT_FIXTURES` entry asserting each rendered `exercise-mobility` contains a `medical-notice` with the result's `notice` text, and no mobility half renders without it; no medical-notice text literal in `modules/result` source (grep test).

**Acceptance Criteria:**
- Given a finished result with a verified fault, when the thread opens at 1344px, then below the explanation row the chain card shows three linked links left to right with "Likely cause" dashed, the legend sits directly under it, and the exercise card shows drill and mobility with the medical notice.
- Given that result, when the player activates a chain pin, then the Evidence panel highlights that item.
- Given a 390px and a 320px viewport, then the chain and exercise cards stack and the page has no horizontal scroll.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 25 findings — high 0, medium 0, low 13, false 12, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) Practise intro says "one drill and one mobility exercise" when only one half shows — only reachable on a malformed or very old result (the engine always sets drill, mobility and notice for a verified fault, `test_evidence.py:170`); a fix needs two more copy branches.
  - `[false]` `[reject]` (blind) the dashed cause link shows a measured value, contradicting the legend — required by the AC: "a likely cause that cannot be measured shows the measured pointer it rests on (e.g. "31° [4]" with its band)"; the legend says the link is inferred *from* that pointer.
  - `[false]` `[reject]` (blind) the same value and band on all three links is noise — the AC asks each link to show its value, pin and band; the engine gives every link the same evidence (Design Notes).
  - `[low]` `[patch]` (blind) a `likely` non-cause link gets the "Likely cause" label but solid styling — one `isInferred` now drives the label, the dashed outline and the `chain-link-inferred` class; test extended.
  - `[low]` `[patch]` (blind) the legend shows when no dashed link is on screen — the legend renders only when a shown link is inferred; new test (mechanism + fault only → no legend).
  - `[low]` `[reject]` (blind) screen readers lose the chain order — the links read in DOM order with their role labels ("Likely cause", "Mechanism", "Fault · verified"), which carry the direction; list markup around the arrow SVGs would be invalid. A screen reader pass is in the manual checks.
  - `[low]` `[reject]` (blind) "Mobility · for the likely cause" with no cause shown — unreachable: a verified fault always has a three-link chain (`evidence.with_practice`).
  - `[low]` `[reject]` (blind) every section adds a region landmark — the same pattern as Story 4.7's verdict sections; Story 4.10's jump chips target these sections.
  - `[false]` `[reject]` (blind) untested edge cases (duplicate roles, empty label or evidence ids, low band) — `ChainLink.label` is `Text` (min length 1), ids match `^E[1-9]\d*$`, `with_practice` builds exactly one link per role, and a low band changes nothing in Why/Practise.
  - `[low]` `[reject]` (blind) the source-scan test is fragile — a deliberate lint-style guard for this slice; the rendered-notice test over every fixture carries the behaviour.
  - `[low]` `[patch]` (blind) double blank line in `select.ts` — removed. The legend swatch radius (`rx=2` on a 22×12 swatch) is cosmetic and kept.
  - `[false]` `[reject]` (edge) null `instructions` crashes the render — `Exercise.instructions: list[Text]` is required and non-null in the schema.
  - `[low]` `[patch]` (edge) legend without a cause link — same patch as the blind legend finding.
  - `[low]` `[patch]` (edge) a `likely` non-cause link keeps its solid border — same patch as the blind `likely` finding.
  - `[false]` `[reject]` (edge) an empty chain-value paragraph when no pin is numbered — evidence ids always match `E<n>`, so `CitePin` always renders a pin.
  - `[false]` `[reject]` (edge) empty `display`/`value_display` — both are `Text` (min length 1).
  - `[false]` `[reject]` (edge) two verified faults with the same key — the engine emits one fault item per rule-table key; the verdict sections already key on it.
  - `[low]` `[patch]` (edge, claim) "Likely cause" without dashes — same patch as the blind `likely` finding.
  - `[false]` `[reject]` (intent) per-link values (reading A2) not implemented — every link cites the same deciding measurement and key frames (`evidence.py:186-188`), so resolving per link gives the same value on real results.
  - `[false]` `[reject]` (intent) the rendered notice is never compared with the `rules.yaml` text — the engine copies `coach.medical_notice` (`test_evidence.py:170`), and the browser check saw the exact text.
  - `[low]` `[reject]` (intent) a mobility exercise without notice is hidden instead of using a `/api/config` fallback — only a malformed result reaches this; `/api/config` has no notice, and adding one is a backend change the spec excludes (Design Notes).
  - `[low]` `[patch]` (intent) dashed styling driven by role, label by `likely` — same patch as the blind `likely` finding.
  - `[false]` `[reject]` (intent) layout only checked by class names — the D12 browser check measured left-to-right links at 1344px, and stacked links with no horizontal scroll at 390 and 320px.
  - `[false]` `[reject]` (intent) all verdicts first (D1) instead of grouping per fault (D2) — Story 4.7's AC puts the verdict section always first with one card per fault; Why/Practise follow per fault in the same order (Design Notes).
  - `[low]` `[reject]` (intent) the intro lines go beyond the AC — mockup 04 pattern (D1 item 3), marked [review] in Design Notes and listed for copy sign-off.

## Design Notes

- **Section intros [review]:** the two coach lines come from mockup 04 (D1 item 3: patterns from existing mockups). "Nothing else this bucket." is dropped when several faults each get a drill and a mobility exercise, so the line never contradicts the page.
- **Per-fault pairing:** with several verified faults each Why is followed by its own Practise, because "Mobility · for the likely cause" refers to the chain just above it. Jump chips (4.10) can still target the first `why`/`practise` per fault.
- **Link value and band:** the engine gives no per-link measurement; every link cites the deciding measurement and the fault's key frames, so each link shows that measurement's value, its pins and its band — for the cause this is "the measured pointer it rests on" (FR-10).
- **Missing notice:** `/api/config` carries no medical notice and the text must not be typed into a component, so a mobility exercise without `notice` (only possible on a malformed or very old result) is hidden rather than shown bare.
- **Phone:** chain links stack vertically below `md`; the phone order and "Next: what to practise" row are Story 4.11.

## Verification

**Commands:**
- `cd frontend; npm run test` -- expected: eslint clean, all Vitest files pass.
- `cd frontend; npx tsc --noEmit` -- expected: no errors.

**Browser check (D12, story key `4-8-see-why-fault-happens-what-to-practise`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR`, plus the worker as in Story 4.7; `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=4-8` at 1344×900: sign up a fresh account; send tuning clip `early-extension/IMG_3359.MOV` (read only). Check: intro line, chain card with "Likely cause" / "Mechanism" / "Fault · verified", value + pins + band in each link, legend under the card, exercise card with "Drill · for early extension", "Mobility · for the likely cause", the medical notice. Activate a chain pin → panel item highlighted. Resize 390×844 and 320×700: stacked, no horizontal scroll. Console clean. Screenshots (desktop chain, desktop exercise, phone) to `docs/_bmad-output/implementation-artifacts/screenshots/4-8-see-why-fault-happens-what-to-practise/`.
- Clean-up: `playwright-cli -s=4-8 close`, stop uvicorn, worker and `next dev`, `docker compose stop`.

**Verification result (2026-12-05):**
- `cd frontend; npx tsc --noEmit`: clean. `npm run test`: eslint clean, 56 files / 987 tests passed; after the review patches, 56 files / 988 tests passed.
- Browser check (D12) on :8080, `playwright-cli -s=4-8`, account `d12-48-a@example.com`, tuning clip `early-extension/IMG_3359.MOV` (read only), `LLM_MODE=mock`, scratch `DATA_DIR`. Result: verified early extension, confidence low.
  - 1344×900:
    - Order: verdict → explanation row → why → practise.
    - Why: intro "Here's how it connects, from cause to what you see."; three links left to right (x 313 / 504 / 696) with two arrows: "Likely cause · Restricted hip rotation" (dashed 5 4), "Mechanism · Hips move toward the ball", "Fault · verified · Early extension". Each shows "10%" + pins 1 2 3 + "confidence: low". Legend directly under the card.
    - Practise: "One drill and one mobility exercise. Nothing else this bucket."; "Drill · for early extension" Wall drill 3 × 10; "Mobility · for the likely cause" 90/90 hip rotation 2 × 8; notice "Generic guidance, not medical advice — see a physiotherapist if you feel pain."
    - Pins: cause pin 3 → panel measurement card E3 `aria-current`; mechanism pin 2 → impact frame E2 current.
  - 390×844 and 320×700: chain and exercise cards stacked (column), scrollWidth = viewport width.
  - Console: only the expected 401 from `/api/me` on the signed-out sign-up page; 0 warnings.
  - Screenshots: [desktop chain](screenshots/4-8-see-why-fault-happens-what-to-practise/desktop-chain.png), [desktop practise](screenshots/4-8-see-why-fault-happens-what-to-practise/desktop-practise.png), [phone 320 chain](screenshots/4-8-see-why-fault-happens-what-to-practise/phone-320-chain.png), [phone 390 practise](screenshots/4-8-see-why-fault-happens-what-to-practise/phone-390-practise.png).
  - Clean-up: browser closed, uvicorn and `next dev` stopped, `docker compose stop`.
- The review patches only change a `likely` non-cause link and a chain without an inferred link, and no real result produces either, so the browser check was not repeated.

**Manual checks pending (D2):** a screen reader pass over the Why and Practise sections; visual and copy sign-off (mockup intro lines [review]); remove the `d12-48-a@example.com` test account.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** Each verified fault now gets a "Why" section and a "Practise" section in the result, in the same order as the verdict cards. Frontend only.
  - **Why:** a coach intro line, then the fault-chain card: Likely cause (dashed 5 4) → Mechanism → Fault · verified. Each link shows its title, the deciding measurement's teal value, one pin per cited evidence item and the band. The legend "Dashed = inferred from a pointer, not measured directly." sits under the card.
  - **Practise:** a coach intro line, then the exercise card: "Drill · for {fault}" and "Mobility · for the likely cause" (clay 23px names, mono doses, instructions). The mobility half carries the undismissible medical notice, taken from the result.
  - Nothing shows for possible faults, observations or no-fault results.
- **Files:**
  - `frontend/src/modules/result/ChainCard.tsx` (new) -- Why section, chain links, arrows, legend.
  - `frontend/src/modules/result/ExerciseCard.tsx` (new) -- Practise section, drill/mobility halves, medical notice.
  - `frontend/src/modules/result/select.ts` -- `chainLinksOf`, `chainValueOf`, `exercisesOf`.
  - `frontend/src/modules/result/copy.ts` -- chain/exercise UI copy.
  - `frontend/src/modules/result/ResultView.tsx` -- mounts Why + Practise per verified fault after the explanation row.
  - `frontend/src/shared/api/index.ts` -- exports the `ChainLink` and `Exercise` types.
  - `frontend/src/test/fixtures/results.ts` -- `mobilityNoNotice` fixture.
  - `frontend/src/modules/result/practise.test.tsx` (new), `frontend/src/modules/upload/SwingThread.test.tsx` -- matrix rows, notice over every fixture, chain pin cites into the panel.
  - `docs/_bmad-output/implementation-artifacts/screenshots/4-8-see-why-fault-happens-what-to-practise/` -- browser check; `manual-checks.md` -- 4.8 lines.
- **Review:** 25 findings (high 0, medium 0, low 13, false 12). Patched 3 entries, all low: `likely` links styled as inferred, the legend shown only with an inferred link, a stray blank line. Nothing deferred. Every rejected finding has its reason in the triage log.
- **Follow-up review recommended:** false -- this first pass patched no high and no medium entry (patched by verdict: low 3).
- **Verification:** `tsc --noEmit` clean; `npm run test` eslint clean, 56 files / 988 tests.
- **Browser check (D12):** passed at 1344×900, 390×844 and 320×700 (tuning clip `early-extension/IMG_3359.MOV`, mock mode). Console clean apart from the expected signed-out 401. 4 screenshots committed.
- **Manual checks (D2, in `manual-checks.md`):** a screen reader pass over Why/Practise; visual and copy sign-off of the chain and exercise cards and the two mockup intro lines [review]; remove the `d12-48-a@example.com` test account.
- **Residual risks:**
  - The two coach intro lines are mockup copy that is not in EXPERIENCE.md or the AC, so they need author review.
  - All three links repeat the same value and band, because the engine has no per-link measurement.
  - A mobility exercise without a notice is hidden; only a malformed result can have one.
