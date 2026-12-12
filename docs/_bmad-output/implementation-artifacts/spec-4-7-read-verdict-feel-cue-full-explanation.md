---
title: 'Story 4.7: Read the verdict, the feel cue and the full explanation'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: '04afd52afa3c346fc046920e0a86ec070c572a0a'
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

**Problem:** A finished result shows only Epic 3's interim plain verdict summary (fault label, band, a cited value and the explanation fully open). There is no verdict card, no coach lead line with the band phrase, no feel cue, no collapsed "Read my full explanation" row, no mock label on the explanation, no library status or result meta in the page header — and the result does not even carry the fault's lead line, feel cue or what-to-film-better text, so the frontend has nothing to show without inventing coaching copy.

**Approach:** Snapshot three missing coaching texts into the engine result (fault `lead` + `feel_cue`, film-better `label` + `detail`, all from `rules.yaml`), then build a new `src/modules/result/` slice whose `ResultView` renders, per verified fault (high → medium → low), the coach lead line with its band phrase, the split verdict card and the feel cue, followed by the collapsed explanation row; it replaces `VerdictSummary`. The page header gains the result meta line and a shared `LibraryStatus` (also used on rejections).

## Boundaries & Constraints

**Always:**
- **Engine (snapshot, AR-28):** `config/rules.yaml` each fault gets `lead:` (one or two sentences, no band words, no trailing punctuation): early_extension "Your hips are moving toward the ball through impact. That's early extension"; loss_of_posture "Your head and chest rise out of your posture in the downswing. That's loss of posture"; over_the_top "Your hands start the downswing out and over the backswing path. That's over the top"; sway "Your hips slide away from the target in the backswing. That's sway". `rules.py` `Fault.lead: Text` (required). `result.py`: `FaultItem.lead: Text | None = None`, `FaultItem.feel_cue: Text | None = None`, `FilmBetter.label: Text | None = None`, `FilmBetter.detail: Text | None = None` (optional so stored results stay readable; `SCHEMA_VERSION` unchanged, precedent `MeasurementItem.ruler`). `decide.fault_items` sets `lead`/`feel_cue` from the rule for every fault item; every `FilmBetter` in a finished result carries its reason's `label`/`detail` from `rules.reasons[code]` (fill in one place, e.g. at the end of `film_better_for`/the decision, not at each construction site). Regenerate `frontend/openapi.json` (`uv run python -m app.export_openapi`) and `src/shared/api/schema.d.ts` (`npm run gen:api`). The lead lines pass the jargon blocklist (add them to the existing rules-text grounding/blocklist test if one iterates fault texts). CoachFacts and its allow-list stay unchanged.
- **Slice:** new `frontend/src/modules/result/` (`index.ts` exports `ResultView`; `copy.ts` holds only UI copy: band phrases, "Verified fault", "rule: …", "Feel cue · check it in the …", "Read my full explanation · n words", "Mock mode", guide link). `SwingThread` (upload) imports `ResultView` from `@/modules/result` and renders it below the collapsed system line / step log for `status: result`, in place of `VerdictSummary` (delete `VerdictSummary.tsx` and `citedValueOf` if nothing else uses them; keep `verdictOf` for announcements). `result` imports no other slice.
- **ResultView({ result, time })**: verified faults = `result.faults.filter(outcome === "verified")`, stable-sorted by band high → medium → low (null band last). For each, a `<section data-slot="verdict" data-fault={key}>` with, in order:
  1. a `CoachMessage` (time) whose lead is `` `${fault.lead ?? fault.label}, ${BAND_PHRASE[band]}.` `` (high "and I'm sure of it", medium "I'm fairly sure", low "but I can't be sure from this clip"). For `low` and a non-empty `result.film_better`: one more line from the first item — its `detail` (if any) then a clay link to `/guide/{guide_step}` reading "Filming guide · step n ›" (n = index in `/api/config` `guide_steps` + 1, else "Filming guide ›"; move `guideStepNumber` from `modules/upload/outcome.ts` to `@/shared/api` and use it in both slices).
  2. the **verdict card** (DESIGN.md verdict-card: card fill, hairline border, `rounded-md`): from `md` up split by a vertical hairline, below `md` stacked with a horizontal hairline (no horizontal scroll at 320px). Left: "Verified fault" meta label, the fault label in `type-fault-name`, `ConfidenceBand level={fault.band}`. Right (only when the deciding measurement and its `E<n>` measurement evidence item exist): `CitePin` + measurement label, then the value as a `CitedValue` button containing **only inline elements (`<span>`s)**: value in `type-measure-card` (46px) teal mono = `ruler.value_display` when the measurement has a ruler, else its `display`; the unit line (`ruler.unit_line`) in ink-2; then "rule: {ruler.fault.display ?? thresholds.fault.display}" in mono meta (`type-meta font-mono`). Pin and value cite through Story 4.6 (`cite`).
  3. the **feel cue** (when `fault.feel_cue` is non-empty): clay quote mark (`type-quote-mark`, `aria-hidden`), the cue in `type-feel-cue` (italic Newsreader 21px; `type-feel-cue-mobile` and `type-quote-mark-mobile` below `md`), and meta "Feel cue · check it in the {frame label, lower-cased first letter} " + `InlineCitation` of the fault's impact key frame: the `key_frame` evidence item with `event: "impact"` among the fault's chain `evidence_ids` (fallback: any `impact` key-frame item; none → meta "Feel cue" without citation).
- After the verdict sections: when no verified fault exists, one `CoachMessage` with `OUTCOME_COPY.noFault` text equivalent ("No verified fault found") — Story 4.9 extends it. Then the **explanation row** when `result.explanation?.text` is non-empty: shared `Disclosure` with a new `variant="text"` (no fill, no border, `type-row-title` + meta count, ≥44px), summary "Read my full explanation" + meta "· n words" (n = `countWords(text)` from `shared/evidence`), collapsed by default, content `<p>` with `CitedText`; state never persisted. When `explanation.source === "mock"`, a plain `<p>` "Mock mode" in `type-meta text-ink-2` beside the row, outside the button. `template`/`llm`: no label, no error.
- Possible / absent faults never get a section, card, lead or feel cue. All fault names, leads, cues, measurement labels and displays come from the result; no fault-keyed constants in the frontend.
- **Header** (`SwingThread`): for `status: result`, `PageHeader` meta = "Analysed in {s} s · {fps} fps · down the line" (s = `analysedSeconds(view)`, fps = `result.clip?.fps ?? view.fps`; missing parts dropped). For `result` and `rejection`, the action slot holds `HeaderEvidenceChip` then `LibraryStatus`. New `src/shared/layout/LibraryStatus.tsx` (exported from the layout index): `clipId: string | null`; with an id a `next/link` to `/library/{clipId}` reading "In your swing library ›" (`type-label text-ink-2`, no pill/border, ≥44px tall hit area); null → plain text "Clip deleted", not a link. Never a save control or the word "Saved".
- **Cold load** (`view === undefined`, not failed): `ThreadPlaceholders` shows dashed placeholders in the final positions: system line, coach lead, verdict card (~150px), feel cue (~80px), explanation row (44px). A load failure keeps the existing `LoadFailed` ("Couldn't load this. Try again.").

**Never:**
- No chain card, exercise card, Also checked, observation, jump chips, chat or "Ask the coach" (Stories 4.8–4.10, Epic 6). No phone thumbnails / "Next: what to practise" row (Story 4.11).
- No number formatting, no computed band, no renumbered pins in the frontend; no coaching-text constants (only UI copy listed above).
- No change to `CoachFacts`, grounding, the LLM adapters, `tests/fixtures/citations.json`, migrations, `SCHEMA_VERSION`.
- Never print `.env`; never touch `sprint-status.yaml`, `docs/prd/`, the UX folder or `EVAL_DATA_DIR` (read only).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| One verified, high | early_extension verified high, E3 hip measurement, E2 impact frame | lead "Your hips … That's early extension, and I'm sure of it."; card "Verified fault · Early extension · confidence: high" ‖ pin 3, "Hip movement toward the ball", "7%" 46px, "of body height", "rule: 9%"; cue + "Feel cue · check it in the impact frame [2]" | — |
| Two verified | over_the_top medium (first in result), early_extension high | early_extension section first, then over_the_top | — |
| Tie | two verified, both medium | result order kept | — |
| Low band | verified low, film_better `[{low_visibility, framing, detail…}]` | lead ends "but I can't be sure from this clip."; a line with the detail and a link to `/guide/framing` | config not loaded → "Filming guide ›" |
| Possible only | one possible, none verified | no verdict section; "No verified fault found" | — |
| Old result | fault without `lead`/`feel_cue`, film_better without `detail`, measurement without ruler | lead = "{label}, {phrase}."; no feel cue; link only; value = full `display`, rule = `thresholds.fault.display` | — |
| Explanation mock | `explanation: {source: mock, text: "… [E3]."}` | row "Read my full explanation · n words" collapsed; open → text with `[3]` citation; "Mock mode" label next to row | — |
| Explanation template / none | `source: template` / `explanation: null` | row without label / no row; no error | — |
| Header | clip present / `clip: null` | "In your swing library ›" → `/library/{clipId}` / "Clip deleted" (no link); never "Saved" | — |
| Cold load | first fetch pending / failed | dashed placeholders / "Couldn't load this. Try again." | — |

</intent-contract>

## Code Map

- `config/rules.yaml:22-135` -- faults (`label`, `mechanism`, `feel_cue`); `reasons` (`label`, `detail`) incl. hints `low_visibility`, `unclear_events`, `low_fps` (:264-275); `coach.band_phrases` (same wording as the UI band phrases).
- `backend/engine/src/aicoach_engine/rules.py:135-147` -- `Fault` model (add `lead`); loader refuses unknown keys.
- `backend/engine/src/aicoach_engine/result.py:172-190` -- `FaultItem`, `FilmBetter`; `MeasurementItem.ruler` optional precedent (:146).
- `backend/engine/src/aicoach_engine/decide.py:65-90,126-160` -- `fault_items` (builds `FaultItem`), `film_better_for` / decision film-better list; `ingest` also builds `FilmBetter` hints.
- `backend/engine/src/aicoach_engine/evidence.py:173-190` -- `with_practice` rebuilds fault items (keep `lead`/`feel_cue` — uses `model_copy`/fields; verify) and chain `evidence_ids` = deciding measurement + the fault's key frames.
- `backend/tests/engine/test_rules.py`, `test_decide.py`, `test_result.py`, `backend/tests/coach/test_templates.py`, `tests/coach/fixtures.py` -- inline rule tables / FaultItem builders to update.
- `backend/app/export_openapi.py`, `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts`, `schema-fresh.test.ts`, `backend/tests/test_openapi.py` -- contract regeneration.
- `frontend/src/modules/upload/SwingThread.tsx:95-230` -- header, `ThreadPlaceholders`, `VerdictSummary` mount (:166); `outcome.ts` (`verdictOf`, `citedValueOf`, `analysedSeconds`, `guideStepNumber`); `copy.ts:138-152` (`guideLink`, `noFault`).
- `frontend/src/modules/upload/RejectionOutcome.tsx` -- uses `guideStepNumber`, `COPY.guideLink`.
- `frontend/src/shared/evidence/Cite.tsx` -- `CitePin`, `InlineCitation`, `CitedText`, `CitedValue` (button is `flex-col`; pass only spans); `citations.ts` `countWords`; `Disclosure.tsx` (add `text` variant); `ConfidenceBand.tsx`; `model.ts` `pinNumber`.
- `frontend/src/shared/conversation/CoachMessage.tsx` -- coach message frame.
- `frontend/src/shared/layout/PageHeader.tsx`, `index.ts` -- header slots; add `LibraryStatus`.
- `frontend/src/shared/api/useConfig.ts`, `index.ts` -- `/api/config` (`guide_steps`, `mock_mode`).
- `frontend/src/app/globals.css` -- `type-feel-cue(-mobile)`, `type-quote-mark(-mobile)`, `type-measure-card`, `type-row-title`, `type-fault-name` utilities exist.
- `frontend/src/test/fixtures/results.ts` -- typed result fixtures; add `lead`, `feel_cue`, film-better detail, explanation sources, a two-verified fixture.
- `frontend/src/modules/upload/SwingThread.test.tsx` -- existing verdict-summary tests to migrate.
- `docs/.../ux-designs/ux-AIcoach-2026-11-11/DESIGN.md:607-615,679` -- library status, verdict card, feel cue, disclosure row (read only).

## Tasks & Acceptance

**Execution:**
- `config/rules.yaml`, `backend/engine/src/aicoach_engine/rules.py` -- `lead` per fault.
- `backend/engine/src/aicoach_engine/result.py`, `decide.py` (and `evidence.py` if it rebuilds items) -- snapshot `lead`, `feel_cue`, film-better `label`/`detail`.
- `backend/tests/engine/*` -- tests: every fault item carries its rule's `lead`/`feel_cue`; every film-better item its reason's `label`/`detail`; a stored result without the new fields still validates; lead lines pass the blocklist; update inline fixtures.
- `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerate.
- `frontend/src/shared/api/` -- move `guideStepNumber` here; update upload imports.
- `frontend/src/shared/layout/LibraryStatus.tsx` (new), `index.ts` -- library status.
- `frontend/src/shared/evidence/Disclosure.tsx` -- `text` variant.
- `frontend/src/modules/result/{index.ts,copy.ts,ResultView.tsx,VerdictSection.tsx,VerdictCard.tsx,FeelCue.tsx,ExplanationRow.tsx,select.ts}` (new; split as you see fit) -- the view and pure selection (ordering, impact frame, value parts).
- `frontend/src/modules/upload/SwingThread.tsx`, `outcome.ts`, `copy.ts` -- mount `ResultView`, header meta + `LibraryStatus` for result/rejection, placeholders; remove `VerdictSummary`.
- `frontend/src/modules/result/result.test.tsx` (new), `select.test.ts` (new), `shared/layout` test, `SwingThread.test.tsx` -- every matrix row; verdict card markup has no block element inside the value button (`button div, button p` absent); pin/value click cites (panel at 1344px via the existing harness); no fault-keyed constants (grep test over `modules/result` for fault keys); explanation collapsed by default and not persisted across remount.

**Acceptance Criteria:**
- Given a finished result with a verified fault, when the thread opens at 1344px, then below the collapsed system line the coach lead with band phrase, the split verdict card (46px teal value, "rule: …"), the feel cue with its impact-frame citation and the collapsed "Read my full explanation · n words" row show, and Epic 3's plain verdict summary is gone.
- Given that result, when the player activates the card's pin, value or the feel cue's `[n]`, then the Evidence panel highlights that item (Story 4.6).
- Given `explanation.source: mock` and `/api/config` `mock_mode: true`, then "Mock mode" shows on the explanation row and in the rail footer.
- Given the page header of a result or rejection, then it shows the library status link (or "Clip deleted"), and a result also shows "Analysed in n s · f fps · down the line".
- Given a 390px and a 320px viewport, then the verdict section has no horizontal page scroll.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 35 findings — high 0, medium 0, low 18, false 17, maybe-false 0
- findings:
  - `[false]` `[reject]` (blind) `test_decide.py` uses an undefined `LOW_FPS_HINT` — it is defined there as a `FilmBetter` (line 36); the suite passes (1308 passed).
  - `[low]` `[reject]` (blind) `describe_film_better` import not alphabetical — no import-sorting linter is configured for the backend; cosmetic.
  - `[false]` `[reject]` (blind) `describe_film_better` raises `KeyError` for a code missing from `rules.reasons` — the loader refuses a rule table missing any `ReasonCode` (`rules.py:313`), and `code` is that Literal.
  - `[false]` `[reject]` (blind) required `Fault.lead` breaks other rule YAMLs — the only rule tables are `config/rules.yaml` and the pinned fixture, both updated; all tests pass; the `rules_hash` change is intended.
  - `[low]` `[patch]` (blind) band phrases duplicated from `coach.band_phrases` with nothing tying them — new `modules/result/copy.test.ts` parses `config/rules.yaml` and asserts equality.
  - `[low]` `[reject]` (blind) film-better line not tied to its fault; repeated under two low-band faults — spec design ("one more line", first hint); two low verified faults are rare and tying hints to faults needs new engine data.
  - `[false]` `[reject]` (blind) announcement (from `main_finding`) and first section can name different faults — `main_finding` is the highest-band verified fault with ties in rule order, which is the result order `verifiedFaults` keeps.
  - `[low]` `[patch]` (blind) `resultMetaText` docstring promises null that never comes — returns `string` now, docstring fixed, dead `?? undefined` removed.
  - `[low]` `[patch]` (blind) explanation row name runs together ("explanation· 36 words") — a real space between title and count; test updated.
  - `[low]` `[patch]` (blind) "without config" test waits a fixed 30 ms — now waits until `/api/config` was fetched, then flushes.
  - `[false]` `[reject]` (blind) library link never shown in fixtures; header may overflow on phones — `SwingThread.test.tsx` asserts the link to `/library/c1`; the browser check at 390 and 320px showed no horizontal scroll.
  - `[false]` `[reject]` (blind) feel cue falls back to any impact frame, wrong for over the top — every active fault's `key_frames` includes `impact`, and `with_practice` puts those frame IDs in the chain.
  - `[low]` `[reject]` (blind) `guideLink`/`noFault` copy duplicated across slices — each slice owns its UI copy (rule 3 only moves components); the orphaned upload `noFault` was removed (edge patch below).
  - `[low]` `[reject]` (blind) hint `label` ignored without `detail`; `LOW_FPS_HINT` hard-codes rules copy — `label` and `detail` are always snapshotted together; the test literal is a deliberate pin.
  - `[low]` `[reject]` (edge) lead with surrounding whitespace — `rules.yaml` strings carry none and are tested (`test_lead_lines_…`); a guard adds nothing users meet.
  - `[low]` `[reject]` (edge) explanation text with surrounding whitespace — renders as normal whitespace inside a `<p>`; not visible.
  - `[false]` `[reject]` (edge) blank impact-frame label — `EvidenceItem.label` is `Text` (min length 1) from `KEY_FRAME_LABELS`.
  - `[false]` `[reject]` (edge) verified fault with null band — the engine sets `band` for every non-absent fault (`decide.fault_items`).
  - `[false]` `[reject]` (edge) `main_finding` naming a missing fault — engine invariant (`main_finding` is picked from `faults`).
  - `[false]` `[reject]` (edge) `KeyError` in `describe_film_better` — same refutation as the blind finding.
  - `[low]` `[patch]` (edge) `OUTCOME_COPY.noFault` orphaned after `VerdictSummary` was deleted — deleted; the result copy comment points to `OUTCOME_COPY.announce.noFault`.
  - `[low]` `[patch]` (verification-gap) no test ties `RESULT_COPY.bandPhrase` to `rules.yaml` — same patch as the blind band-phrase finding.
  - `[low]` `[patch]` (verification-gap) the feel cue's no-impact-frame caption never rendered — new `result.test.tsx` case: caption exactly "Feel cue", no button.
  - `[low]` `[patch]` (verification-gap) `resultMetaText` docstring — same patch as the blind finding.
  - `[low]` `[reject]` (verification-gap) the no-fault-constants test only greps source — intended as a lint-style guard; behaviour is covered by the render tests.
  - `[low]` `[reject]` (intent) backend reached beyond the frontend slice — required to make the AC's accepted `[ASSUMPTION]`s true without frontend coaching copy (Design Notes [review]); engine tests cover it.
  - `[false]` `[reject]` (intent) composition sits in the upload slice, not the route — the boundaries rule allows a slice to import another through its index; Design Notes record it.
  - `[low]` `[reject]` (intent) layout checked by class names in jsdom — the D12 browser check covered 1344, 390 and 320px on the real page.
  - `[false]` `[reject]` (intent) the engine emits `chain=[]`, so only the fallback runs — `evidence.with_practice` fills the chain with the deciding measurement and the fault's key frames.
  - `[false]` `[reject]` (intent) cold load covers only the first fetch — a running analysis shows its step log and typing indicator (Story 3.5); placeholders are for "not loaded yet".
  - `[false]` `[reject]` (intent) the rail "Mock mode" label is not tested together with the row label — the rail label is Epic 1's, tested in `shell.test.tsx`; the browser check saw both.
  - `[low]` `[reject]` (intent) template source tested only through a fixture — the frontend only sees `source`; the model-unavailable path is a backend writer test (Story 4.3).
  - `[false]` `[reject]` (intent) "down the line" hard-coded — UI copy; any other view is rejected (`not_dtl`), so a result is always down the line.
  - `[false]` `[reject]` (intent) fallbacks for old results are additions — they follow from keeping `SCHEMA_VERSION` (spec matrix "Old result") and are tested.
  - `[false]` `[reject]` (intent) announcement still from `main_finding` — same refutation as the blind finding.

## Design Notes

- **Snapshot fields instead of frontend copy [review]:** the AC's `[ASSUMPTION]`s (D1: accepted) say the lead line and feel cue are snapshotted from `rules.yaml` in the result, but the result had neither, and `film_better` had only `code`/`guide_step`. Adding optional result fields (as Story 4.5 did with `ruler`) is the reading that keeps AR-28 (no coaching copy in components). The four lead lines are new coaching copy: early extension is the EXPERIENCE.md / mockup line; the other three are built from each fault's own `mechanism` wording. The UI joins `{lead}, {band phrase}.`.
- **Feel cue duplicates the explanation tail:** the writer appends feel cues to `explanation_text`; the separate cue shows the rule-table cue (stable), the explanation keeps its own copy.
- **Composition:** `SwingThread` (upload) owns the polling query, header and evidence registration, so it imports `ResultView` through the result slice's index (allowed by the boundaries rule); `src/app` remains the route's composition root.
- **One film-better line:** the low band shows one line (the first `film_better` item, engine order), per UX-DR11 "one more line".
- **Where film-better copy is filled:** one helper, `decide.describe_film_better`, adds `label`/`detail` from `rules.reasons`; `film_better_for` and the pipeline's final `AnalysisResult` both pass their list through it (idempotent), so ingest hints on a rejected clip carry the copy too.
- **Header fps:** "Analysed in n s · f fps · down the line" rounds the engine fps (`Math.round`), as the existing fps coach line does; the engine has no fps display string to show instead.

## Verification

**Commands:**
- `cd backend; uv run pytest -q` -- expected: all pass (engine, coach, openapi freshness).
- `cd backend; uv run lint-imports` (if configured) -- expected: contracts kept.
- `cd frontend; npm run test` -- expected: eslint clean, all Vitest files pass (incl. `schema-fresh`).
- `cd frontend; npx tsc --noEmit` -- expected: no errors.

**Browser check (D12, story key `4-7-read-verdict-feel-cue-full-explanation`):**
- Start: `docker compose up -d db proxy`; backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models`, scratch `DATA_DIR`, plus the worker as in Story 4.6; `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=4-7` at 1344×900: sign up `d12-47-a@example.com`; send tuning clip `early-extension/IMG_3359.MOV` (read only; verified early extension in 4.6). Check: lead line + band phrase, verdict card (value, rule), feel cue with `[n]`, explanation row collapsed → open shows text with citations, "Mock mode" on the row and in the rail, header meta + "In your swing library ›" link, no "Saved". Activate the value → panel card highlighted. Resize 390×844 and 320×700: no horizontal scroll. Console clean. Screenshots (desktop verdict, explanation open, phone) to `docs/_bmad-output/implementation-artifacts/screenshots/4-7-read-verdict-feel-cue-full-explanation/`.
- Clean-up: `playwright-cli -s=4-7 close`, stop uvicorn, worker and `next dev`, `docker compose stop`.

**Verification result (2026-12-05):**
- `cd backend; uv run pytest -q`: 1308 passed, 39 skipped. `uv run lint-imports`: 5 kept, 0 broken.
- `cd frontend; npm run test`: eslint clean, 54 files / 954 tests passed. `npx tsc --noEmit`: clean.
- Browser check (D12) on :8080, `playwright-cli -s=4-7`, account `d12-47-a@example.com`, tuning clip `early-extension/IMG_3359.MOV` (read only), `LLM_MODE=mock`, scratch `DATA_DIR`. Result: verified early extension, confidence low.
  - 1344×900: header "Analysed in 46 s · 120 fps · down the line" + "In your swing library ›" (`/library/<clipId>`), no "Saved"; lead "Your hips are moving toward the ball through impact. That's early extension, but I can't be sure from this clip." + "I couldn't pin down the top or impact frame exactly." + "Filming guide · step 4 ›"; split card (value "10%" at 46px, "of body height", "rule: 9%", no block element inside the button); feel cue + "Feel cue · check it in the impact frame [2]"; "Read my full explanation · 57 words" collapsed, "Mock mode" on the row and in the rail. Value click → panel card E3 `aria-current`, value lit; `[2]` → E2 current; row opened shows the text with one `[3]` citation.
  - 390×844 and 320×700: card stacked (column), scrollWidth = viewport width (no horizontal scroll).
  - Console: 0 errors, 0 warnings.
  - Screenshots: [desktop verdict](screenshots/4-7-read-verdict-feel-cue-full-explanation/desktop-verdict.png), [explanation open](screenshots/4-7-read-verdict-feel-cue-full-explanation/desktop-explanation-open.png), [phone](screenshots/4-7-read-verdict-feel-cue-full-explanation/phone-verdict.png).
  - Clean-up: browser closed, uvicorn and `next dev` stopped, `docker compose stop`.

- After the review patches: `npm run test` eslint clean, 55 files / 956 tests passed; `npx tsc --noEmit` clean; backend unchanged since the full run (1308 passed, 39 skipped; lint-imports 5 kept). The patches are test, doc and copy changes plus one space in the explanation row's text, so the browser check was not repeated.

**Manual checks pending (D2):** screen reader pass over the verdict section (lead, card value name, feel-cue citation, disclosure row); remove the `d12-47-a@example.com` test account.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** A finished result now opens with the coach's verdict. For each verified fault, ordered high → medium → low with ties kept in result order, it shows the coach lead plus band phrase ("… That's early extension, and I'm sure of it."), and on a low band one film-better line with a filming-guide link. Below that come the split verdict card (fault, band ‖ pin, measurement, 46px teal value, unit line, "rule: …"; the value button holds only inline `<span>`s) and the feel cue citing the impact frame. After the sections comes the collapsed "Read my full explanation · n words" row, with "Mock mode" beside it for mock text. The page header shows "Analysed in n s · f fps · down the line" and the shared library status ("In your swing library ›" or "Clip deleted"), on rejections too. Cold load shows dashed placeholders in those positions. Epic 3/4.6's plain verdict summary is gone. To keep coaching copy out of the frontend (AR-28), the engine now snapshots each fault's `lead` (new in `rules.yaml`) and `feel_cue`, and each film-better hint's `label`/`detail`, into the result. These are optional fields, so stored results stay readable.
- **Files:**
  - `config/rules.yaml`, `backend/engine/src/aicoach_engine/rules.py` -- `lead` per fault.
  - `backend/engine/src/aicoach_engine/result.py`, `decide.py`, `pipeline.py` -- optional `FaultItem.lead`/`feel_cue`, `FilmBetter.label`/`detail`; `describe_film_better`.
  - `backend/tests/engine/*` (incl. `fixtures/rules-pinned.yaml`) -- snapshot, schema and lead-line tests.
  - `frontend/openapi.json`, `frontend/src/shared/api/schema.d.ts` -- regenerated contract.
  - `frontend/src/modules/result/*` (new) -- `ResultView`, `VerdictSection`, `VerdictCard`, `FeelCue`, `ExplanationRow`, `select.ts`, `copy.ts` and tests.
  - `frontend/src/shared/layout/LibraryStatus.tsx` (new) -- library status; `frontend/src/shared/api/guide.ts` -- `guideStepNumber` moved here; `frontend/src/shared/evidence/Disclosure.tsx` -- `text` variant.
  - `frontend/src/modules/upload/SwingThread.tsx`, `outcome.ts`, `copy.ts`, `RejectionOutcome.tsx` -- mount `ResultView`, header meta + library status, placeholders; `VerdictSummary.tsx` and `citedValueOf` deleted.
  - `frontend/src/test/fixtures/results.ts` -- lead/cue copy, two-verified, tie and low-band fixtures.
  - `docs/_bmad-output/implementation-artifacts/screenshots/4-7-read-verdict-feel-cue-full-explanation/` -- browser check; `manual-checks.md` -- 4.7 lines.
- **Review:** 35 findings (high 0, medium 0, low 18, false 17). Patched 6 low entries: band-phrase parity test against `rules.yaml`, feel-cue fallback test, deterministic "without config" test, a real space in the explanation row's name, `resultMetaText` return type and doc, orphaned `OUTCOME_COPY.noFault`. Nothing deferred. Every rejected finding has its reason in the triage log.
- **Follow-up review recommended:** false -- first pass patched no high and no medium entry (patched by verdict: low 6).
- **Verification:** backend `pytest` 1308 passed / 39 skipped, `lint-imports` 5 kept; frontend `npm run test` 55 files / 956 tests, eslint clean; `tsc --noEmit` clean.
- **Browser check (D12):** passed at 1344×900, 390×844 and 320×700 (tuning clip `early-extension/IMG_3359.MOV`, mock mode); console clean; 3 screenshots committed.
- **Manual checks (D2, in `manual-checks.md`):** screen reader pass over the verdict section; visual sign-off of the verdict card and the four new lead lines [review]; remove the `d12-47-a@example.com` test account.
- **Residual risks:** the three new lead lines (loss of posture, over the top, sway) are new coaching copy awaiting author review; the film-better line uses the first hint regardless of which fault is low; the fps in the header meta is rounded in the frontend (no engine display string exists).
