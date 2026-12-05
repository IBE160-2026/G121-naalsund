---
title: 'Story 4.1: Check every coach text against the analysis'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: '436d00bf89a6dbb2afdeb86d7a2df46bc05ede27'
review_loop_iteration: 0
followup_review_recommended: true
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-4-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: ['oversized']
deferred: []
---

<intent-contract>

## Intent

**Problem:** Nothing yet stops coach text (explanation, observation) from naming a fault the engine did not verify, inventing a number, contradicting a confidence band, citing unknown evidence or seeing personal data. Stories 4.2/4.3 (gateway, writer) and Epic 6 (chat) need one projection of the result for the model and one grounding check.

**Approach:** Add the `coach` backend slice with `facts.py` (`CoachFacts` + `build_coach_facts(result, rules)`) and `grounding.py` (`CITATION_RE`, output models, `grounding_check(output, facts, kind)` with a per-kind rule table), a shared citation fixture at `tests/fixtures/citations.json`, and the SM-7 fixed-input suite. Make the no-fault template name no fault (AD-19) so every `rules.yaml` template passes the check.

## Boundaries & Constraints

**Always:**
- `build_coach_facts` takes only `AnalysisResult` and `RuleTable`; `CoachFacts` and all its nested models use `extra="forbid"`; it holds no user, clip, analysis ID, path, file name, URL or image.
- One compiled `CITATION_RE` (`[E<n>]`, n = `[1-9][0-9]*`, uppercase `E`, no spaces) in `coach/grounding.py`; it is the only citation parser in the backend.
- Violation codes exactly: `disallowed_name`, `unknown_number`, `band_mismatch`, `word_limit`, `jargon`, `feel_cue_count`, `unknown_evidence_id`. Result shape `{passed: bool, violations: [{code, detail}]}` (a Pydantic model).
- Rules are looked up per kind in one module-level table (`explanation`, `observation`); `kind="chat"` and any unknown kind raise `ValueError`.
- Word limits and blocklist come from `rules.yaml` `coach` (carried in `CoachFacts`), never hard-coded.
- On a failed check, log one line with only the violation codes, the kind and the `analysis_id` (keyword argument, may be None) — never the checked text.
- Tests run with no network and load `config/rules.yaml` through `aicoach_engine.load_rules`.

**Never:**
- No LLM call, adapter, prompt or writer change (Stories 4.2/4.3); no DB table, migration, route or frontend change.
- Do not edit `docs/prd/`, the UX folder, `EVAL_DATA_DIR`, `.env`, `sprint-status.yaml`, or the engine's `tests/engine/fixtures/rules-pinned.yaml`.
- `swings` must never import `coach` (existing architecture test).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Citations | `[E3]`, `[E12]` vs `[e3]`, `[E]`, `[E 3]`, `E3`, `[3]`, `[E0]` | first two found as `E3`, `E12`; rest not citations | — |
| Allowed names | EE verified + LoP possible; text names Early extension, Restricted hip rotation, Wall drill, 90/90 hip rotation | passes | — |
| Disallowed names | same facts; text names Loss of posture / its cause / drill / mobility, or Over the top | `disallowed_name` | — |
| No fault | `main_finding="no_fault"`; any rule-table fault label, cause, drill or mobility name (any status, any letter case) | `disallowed_name`; text naming none passes | — |
| Numbers | display `7% of body height`, dose `3 × 10`; text "7%", "3 × 10", `[E3]` | passes | "12%" or "0.93" → `unknown_number` |
| Band | verified fault band `medium`; band word in the same sentence as its label | "medium" passes | "high"/"low" → `band_mismatch` |
| Word limit | body of 150 / 151 counted words | 150 passes | 151 → `word_limit` |
| Jargon | "KINEMATIC sequence" in body or a feel cue | — | `jargon` |
| Feel cues | 0 or 2 cues for a verified fault, or a cue keyed to a non-verified fault; none for no-fault | exactly one per verified fault passes; none for no-fault passes | `feel_cue_count` |
| Evidence | `[E9]` in text or `{type: evidence, id: E9}` in `based_on`, no `E9` in facts; fact key `foo` | — | `unknown_evidence_id` |
| Observation | sway observation text naming only its measurement and `display` | passes with `kind="observation"` | naming any rule-table fault/cause/drill/mobility or another measurement → `disallowed_name`; a number not equal to the observation's display numbers → `unknown_number` |
| Kind | `kind="chat"` or `"foo"` | — | `ValueError` |
| Not a result | `main_finding` `cannot_analyse` or None | — | `build_coach_facts` raises `ValueError` |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/result.py` -- `AnalysisResult`, `FaultItem` (chain/drill/mobility only for verified), `MeasurementItem` (`display`, `band`, `thresholds.*.display`), `ObservationItem` (`measurement_key`, `template_text`, `text`; no label/display -> take them from `measurements`, which include the reserve sway measurement), `EvidenceItem` (`id`, `kind`, `event`, `measurement_key`, `label`, `t_ms`, `display`), `KeyFrame.image` (a path: must never reach facts). Read only.
- `backend/engine/src/aicoach_engine/rules.py` -- `RuleTable` (`faults[key].label/cause/drill.name/mobility.name/status/feel_cue`, `coach.word_limits`, `coach.blocklist`, `coach.templates`, `observations`). `Band`, `Outcome`, `MeasurementKey`, `SwingEvent` literals to reuse. Read only.
- `backend/engine/src/aicoach_engine/formatting.py` -- display formats ("7% of body height", "12°"): numbers to allow come from these strings.
- `config/rules.yaml` -- `coach.templates.no_fault` currently names every checked fault (fails AD-19); `{checked_faults}` is allowed but not required by the loader's placeholder check.
- `backend/app/modules/swings/analysis/explanation.py` -- `TemplateExplanationWriter.render(result)` fills the templates; the template test uses it as the production text. Leave its code unchanged.
- `backend/tests/test_analysis_worker.py:197-204` -- asserts the no-fault explanation equals the old template with fault labels; update the expectation to the new template text.
- `backend/tests/swings_stub_engine.py` -- example of building a valid `AnalysisResult` from the rule table (pattern to copy for the coach fixtures; do not import its private helpers).
- `backend/.importlinter`, `backend/tests/test_architecture.py` -- slice contracts; new `app.modules.coach` is covered by the wildcards. `coach` may import `aicoach_engine`; it must not import `app.modules.*.{routes,repo,models,schemas}` of another slice.
- `backend/app/core/logging.py` -- `key=value` log style (`event=... k=v`).

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/coach/__init__.py` -- new slice package with a one-line docstring.
- `backend/app/modules/coach/facts.py` -- `CoachFacts` and nested models (all `extra="forbid"`): `main_finding`; `faults[]` {key, label, outcome, band|None, deciding_measurement, display, chain[] {role, label, likely, evidence_ids}, drill|None, mobility|None (each {name, dose, instructions[]})}; `measurements[]` {key, label, display, band, thresholds {potential, fault} as display strings}; `observation`|None {measurement_key, label, display, template_text, band "low"}; `evidence[]` {id, kind, label, measurement_key|None, event|None, t_ms|None}; `rule_table` {faults[] {key, label, cause, drill, mobility} for every rule-table fault (names only), word_limits {explanation, chat}, blocklist[]}. `build_coach_facts(result, rules)` projects them; raises `ValueError` when `main_finding` is None or `cannot_analyse`, or a fault's deciding measurement / the observation's measurement is missing from `result.measurements`.
- `backend/app/modules/coach/grounding.py` -- `CITATION_RE`; `count_words(text)`; output models `FeelCue {fault_key, text}`, `BasedOnEvidence {type: "evidence", id: str}`, `BasedOnFact {type: "fact", key: str}`, `ExplainOut {body, feel_cues, observation_text|None, based_on}`, `ObservationOut {text, based_on=[]}`; `Violation`, `GroundingResult`; `GROUNDING_RULES: dict[kind, tuple[check, ...]]`; `grounding_check(output, facts, kind, *, analysis_id=None)` (explanation takes `ExplainOut`, observation takes `ObservationOut`; wrong type -> `TypeError`). Rules in Design Notes.
- `config/rules.yaml` -- `coach.templates.no_fault` becomes the approved EXPERIENCE.md line "No verified fault found. None of my three rules fired. That's a real answer, so I won't invent a drill." (no placeholder).
- `tests/fixtures/citations.json` -- repository-root shared fixture: list of `{input, citations: [ids], words: n}` covering the matrix citation cases, punctuation next to citations, `3 × 10`, empty string, multiple spaces/newlines.
- `backend/tests/coach/__init__.py`, `backend/tests/coach/fixtures.py` -- SM-7 result builders from the loaded rule table: `ee_high` (EE verified high, LoP possible, OTT absent), `medium_fault` (one fault verified medium), `two_verified` (EE high + OTT medium), `no_fault_with_observation` (sway observation), `no_fault_without_observation`; optional display overrides for exact-number tests.
- `backend/tests/coach/test_facts.py` -- projection fields, `ValueError` cases, NFR-9 forbidden keys/suffixes/`DATA_DIR` prefix over every fixture, field-name allow-list comparison (dotted paths walked from the models) against committed `backend/tests/coach/coach_facts_fields.txt`, and `inspect.signature` shows only `(result, rules)`.
- `backend/tests/coach/test_citations.py` -- `CITATION_RE` and `count_words` against `tests/fixtures/citations.json`.
- `backend/tests/coach/test_grounding_sm7.py` -- every matrix row; per SM-7 fixture a passing output and at least one failing output per rule; `ValueError`/`TypeError` cases; log test (caplog: codes and analysis_id present, checked text absent); sockets blocked for the module.
- `backend/tests/coach/test_templates.py` -- `TemplateExplanationWriter(rules).render(...)` for each fault verified alone (each active fault), two verified and `no_fault`, wrapped in `ExplainOut` with the rule-table feel cue per verified fault, passes `kind="explanation"`; every `rules.observations` template passes `kind="observation"` on a fixture carrying that observation; assertion messages name the template key.
- `backend/tests/test_analysis_worker.py` -- no-fault expectation uses the new template text.

**Acceptance Criteria:**
- Given a stored result, when `build_coach_facts(result, rules)` runs, then it returns `CoachFacts` holding only the fields above, and its signature has only `result` and `rules`.
- Given `CoachFacts` from every SM-7 fixture serialised to JSON, then no key is `email`, `user_id`, `clip_id`, `analysis_id`, `path`, `filename`, `original_filename` or `url`, no string ends in `.jpg`/`.mp4`/`.mov` or contains the `DATA_DIR` prefix, and the field names equal the committed allow-list.
- Given the SM-7 suite, when `uv run pytest tests/coach -q` runs with sockets blocked, then every fixture has a passing output and at least one failing output per rule, and all pass.
- Given every `rules.yaml` explanation and observation template filled for every fixture main finding, then all pass `grounding_check`, and a failure names the template key.
- Given a failed check, then the log line carries only the codes, kind and `analysis_id`, never the text.

## Spec Change Log

- Implementation: `backend/tests/engine/test_rules.py::test_pinned_fixture_holds_the_patent_starting_values` compared `rules-pinned.yaml` with `config/rules.yaml` in everything but values, so the new no-fault copy broke it. The pinned fixture stays unedited (Never list); the test now compares `coach.templates.no_fault` by presence only. Socket blocking for the whole `tests/coach` folder lives in `backend/tests/coach/conftest.py`.

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 35 findings — high 0, medium 4, low 25, false 6, maybe-false 0
- findings:
  - `[medium]` `[patch]` (blind) `ExplainOut.observation_text` judged by explanation rules — real: it could name a verified drill and a failing observation would sink the explanation, breaking 4.3's independent fallback. Patched: explanation check covers body + feel cues only; observation text is checked as `ObservationOut` with kind="observation"; test added.
  - `[medium]` `[patch]` (blind) names/jargon matched only in exact form ("Pump drills", "over-the-top", "kinematic sequences" passed) — patched: `_phrase_re` treats spaces/hyphens alike and allows a plural ending; tests added.
  - `[low]` `[reject]` (blind) masking allowed names first can hide a banned name containing an allowed phrase — no current rule-table name contains another; fix needs a new overlap algorithm.
  - `[low]` `[patch]` (blind) "three rules" hard-coded in the no-fault copy, wrong after a FR-9 status swap — patched: test that the non-reserve fault count is 3 when the template says "three". Spelled-out numbers stay unchecked (rejected: digits-only is the AD-19 reading; word-number parsing adds complexity, and the approved copy uses "three").
  - `[low]` `[reject]` (blind) numbers pooled across displays, units/signs ignored — by AD-19 design (allowed numbers = displays + exercise text); unit pairing would be new behaviour.
  - `[low]` `[patch]` (blind) `unknown_number` detail shows "2E+2" — patched to fixed-point; test added. Ordinals/thousands separators rejected (unlikely in coach text).
  - `[low]` `[reject]` (blind) band rule false positives (two faults in one sentence, "low" as an ordinary word) and band phrases unchecked — AC defines band words in the same sentence [ASSUMPTION]; a false positive only falls back to the safe template; phrase checking would add rule-table data to facts.
  - `[low]` `[reject]` (blind) `CoachFacts` lacks feel-cue texts and unverified mechanisms — AC field list does not include them; Story 4.2's mock reads feel cues from the rule table it is given.
  - `[low]` `[reject]` (blind) `based_on` fact keys not checked for applicability / not a Literal — AC requires only membership in the key set.
  - `[low]` `[patch]` (blind) shared citation fixture has no non-ASCII or glued-citation cases — patched: six cases added (Norwegian letters, lone °/%, `word[E3]word`).
  - `[low]` `[reject]` (blind) the "only citation parser" test is easy to bypass — a guard against accidental duplicates, not adversaries; hardening adds complexity.
  - `[false]` `[reject]` (blind) data-minimisation test misses .jpeg/.png — AC names exactly .jpg/.mp4/.mov, and the engine writes only `.jpg` key frames.
  - `[low]` `[patch]` (blind) kind="observation" with no observation in facts passes plain text — patched: one `disallowed_name` "no observation in the analysis"; test added.
  - `[low]` `[reject]` (blind) SM-7 coverage test compares counts; no-fault line literal in several tests — tests per rule exist individually; pinning the approved literal in tests is intended.
  - `[false]` `[reject]` (blind) spec unfinished / presence-only pinned comparison leaves no_fault unchecked — spec status is mid-workflow; the text is pinned exactly in `test_templates.py` and `test_analysis_worker.py` (confirmed by the verification-gap layer).
  - `[false]` `[reject]` (intent) the check is not wired into a runtime path — Story 4.3 owns the writer wiring; 4.1's slice is facts + grounding.
  - `[low]` `[reject]` (intent) one no-fault template for with/without observation, while Story 4.9 has two UI lines — 4.9's lines are UI coach copy; the explanation sentence ("so I won't invent a drill") is true in both cases.
  - `[false]` `[reject]` (intent) `CoachFacts` carries `rule_table` despite "only analysis data" — recorded design decision (grounding gets only facts; rule-table copy is not personal data; `based_on` has `rule_table`); allow-list reviewed.
  - `[false]` `[reject]` (intent) stricter observation numbers / explanation limit for observations / bands on possible faults — conservative readings recorded in Design Notes; all AC examples hold.
  - `[low]` `[reject]` (intent) adding `chat` will touch `_checked` — the per-kind rules stay unchanged as the AC asks; a new output type branch is expected.
  - `[low]` `[reject]` (intent) template test supplies feel cues itself — the template writer emits none; Story 4.3 owns the writer output.
  - `[false]` `[reject]` (intent) log line also has `kind`/`event` — the AC forbids the checked text, not metadata; no text is logged (tested).
  - `[medium]` `[patch]` (edge) plural/hyphen variants — same root cause as the blind phrase finding; patched there.
  - `[low]` `[reject]` (edge) number words — as above.
  - `[low]` `[patch]` (edge) rule count in no-fault copy — same as blind; test added.
  - `[low]` `[reject]` (edge) sign ignored for sway display — by design; only the reserve sway observation is signed and it is not a direction claim.
  - `[medium]` `[patch]` (edge) observation_text checked with explanation rules — same as blind; patched.
  - `[low]` `[patch]` (edge) observation_text with no observation in facts — covered by the separate observation check plus the no-observation violation.
  - `[low]` `[patch]` (edge) kind="observation" with no observation runs silently — same patch (violation, not exception, so a caller falls back to template).
  - `[low]` `[reject]` (edge) two banded faults in one sentence always fail — as above; safe fallback.
  - `[low]` `[reject]` (edge) "low" as an ordinary word — as above.
  - `[low]` `[reject]` (edge) masking hides banned names containing allowed ones — as above.
  - `[low]` `[reject]` (edge) "sway" used as a verb fails `disallowed_name` — conservative false positive; falls back to the template.
  - `[low]` `[reject]` (edge) `based_on` fact key applicability — as above.
  - `[low]` `[patch]` (verification-gap) `unknown_number` detail in exponent form — same as blind; patched.

## Design Notes

- **Why `rule_table` is in `CoachFacts`:** `grounding_check(output, facts, kind)` gets no `RuleTable`, yet must know every rule-table name (FR-14 bans unverified faults' causes/drills, which the result does not carry) and the coach limits/blocklist. They are rule-table copy, not personal data, and `based_on` already has the fact key `rule_table`.
- **Names:** match case-insensitively on whole phrases (`(?<!\w)` + `re.escape(name)` + `(?!\w)`). Explanation: allowed = verified faults' label, cause, drill, mobility; disallowed = every other `rule_table` name (all statuses, so reserve sway too). Mask allowed occurrences before scanning disallowed ones. Observation: disallowed = every `rule_table` name plus every other measurement's label. Check body, feel cue texts and observation text.
- **Numbers:** `NUMBER_RE = r"\d+(?:\.\d+)?"` on text with citations removed; signs and units ignored. Explanation allowed = numbers inside every `display` in facts (fault, measurement, threshold, observation) plus drill/mobility name, dose and instructions. Observation allowed = numbers in the observation's `display` only. `t_ms` is not a display.
- **Bands:** split sentences on `[.!?]` + whitespace or newlines; for each sentence naming a fault in facts with a band, every `\b(high|medium|low)\b` word must equal that fault's band.
- **Words:** remove citations, split on whitespace, count tokens containing a letter or digit (`[^\W_]`), so `×` is not a word. Limit = `word_limits.explanation` on `body` (explanation) and on `text` (observation — rules.yaml has no observation limit; the explanation limit is the conservative bound). AD-19 counts `body`/`text` only; Story 4.3's body+feel-cue limit is its own concern.
- **Feel cues:** count per `fault_key`: each verified fault exactly 1; any cue for a non-verified key fails.
- **Evidence:** cited IDs (body, feel cues, observation text) and `based_on` evidence IDs must exist in `facts.evidence`; a fact key outside `drill|mobility|observation|rule_table|explanation` fails with `unknown_evidence_id` (the AC's code list has no separate fact-key code).
- **No-fault template [review]:** the old text named every checked fault, which AD-19/FR-14 forbid for a no-fault explanation and Story 4.3 expects "the template explanation, which names no fault". Replaced with the approved EXPERIENCE.md climax line; "Checked: early extension · …" remains a UI line (Story 4.9). The frontend does not render explanation text yet, so no visible page changes.
- **Mock explanation texts:** `rules.yaml` has none yet (Story 4.2 adds them with the Mock adapter and extends `test_templates.py`); `mock_answers` are chat texts and join with `kind="chat"` in Epic 6.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/coach -q` -- expected: all pass, no network.
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval skipped).
- `cd backend; uv run lint-imports` -- expected: 4 kept, 0 broken.

**Browser check (D12):** skipped -- backend-only story (coach facts and grounding check); no page, component, API route or flow changes, and the frontend does not render explanation text.

## Verification Result

- `cd backend; uv run pytest tests/coach -q` -- 144 passed (sockets blocked for the folder by `backend/tests/coach/conftest.py`).
- `cd backend; uv run pytest -q` -- 1121 passed, 34 skipped (pg/models/eval need env), after the review patches.
- `cd backend; uv run lint-imports` -- 4 kept, 0 broken.
- Browser check (D12): skipped -- backend-only story; no page, component, route or flow changed, and the frontend does not render explanation text.

**Manual checks pending (D2):** none.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** new `coach` backend slice. `build_coach_facts(result, rules)` projects an `AnalysisResult` into `CoachFacts` (extra="forbid", no personal data, paths or images; carries the rule-table names, word limits and blocklist for grounding). `grounding_check(output, facts, kind, *, analysis_id=None)` runs a per-kind rule table (`explanation`, `observation`; `chat` raises `ValueError`) with the codes `disallowed_name`, `unknown_number`, `band_mismatch`, `word_limit`, `jargon`, `feel_cue_count`, `unknown_evidence_id`, and logs only codes, kind and analysis ID on failure. One `CITATION_RE` and a shared `tests/fixtures/citations.json` for Story 4.6. The no-fault template now names no fault ("No verified fault found. None of my three rules fired. That's a real answer, so I won't invent a drill.") [review].
- **Files:**
  - `backend/app/modules/coach/__init__.py`, `facts.py`, `grounding.py` -- the slice, facts projection and grounding check.
  - `config/rules.yaml` -- no-fault template copy (AD-19).
  - `tests/fixtures/citations.json` -- shared citation and word-count fixture.
  - `backend/tests/coach/` -- SM-7 fixtures, facts/NFR-9/allow-list, citations, grounding and template tests, socket-blocking conftest, `coach_facts_fields.txt`.
  - `backend/tests/test_analysis_worker.py` -- no-fault expectation uses the new text.
  - `backend/tests/engine/test_rules.py` -- pinned-fixture comparison checks `no_fault` by presence (pinned file left unedited).
- **Review:** 35 findings (high 0, medium 4, low 25, false 6). Patched entries: observation text checked separately (medium), plural/hyphen name and jargon variants (medium), fixed-point number detail (low), observation kind without an observation fails (low), "three rules" count guard test (low), non-ASCII/glued citation fixture cases (low). Nothing deferred; all rejected findings carry their reasons in the triage log.
- **Follow-up review recommended:** true -- two medium entries were patched (patched by verdict: medium 2, low 4). Unverified risk: the widened phrase pattern (`[\s-]+` and an optional plural ending) now also drives the band-sentence label match and the allowed-name mask; its effect on real model output (new false positives) is untested beyond the fixtures.
- **Residual risks:** the band rule can fail a correct sentence naming two faults with different bands or using "low" as an ordinary word (falls back to the safe template); spelled-out numbers are not checked; Story 4.2 must add the mock explanation texts to `rules.yaml` and extend `test_templates.py`.
