---
title: 'Story 6.2: Ground chat answers and give fixed mock answers'
type: 'feature'
created: '2026-12-07'
status: 'done'
baseline_revision: 'f361c356aacbdbcaf316333db2a93e2b668c8bd6'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-6-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings:
  - oversized
deferred:
  - summary: >-
      A chat refusal with refusal_class null is accepted with any text, though null is meant only for the fixed fallback.
    evidence: |-
      ChatOut only forbids a refusal_class on answers. Once the real model answers (Story 6.3), a model reply with kind refusal, refusal_class null and free text would pass as if it were the fallback; the 6.3 answer policy should set refusal_class null only on the rules.yaml fallback.
    location: >-
      backend/app/modules/coach/grounding.py ChatOut
    severity: medium (unverified)
---

<intent-contract>

## Intent

**Problem:** The grounding check has no `chat` kind, `CoachFacts` lacks the chat fields (measurement evidence IDs, the explanation text), and `CoachLLM` has no `answer`, so a chat answer can be neither produced in mock mode nor checked against the analysis.

**Approach:** Add the chat fields to `CoachFacts`, a chat input model (facts + history + question), `ChatOut` and a `chat` rule set in `grounding.py`, a deterministic `MockCoachLLM.answer` driven by new `rules.yaml` `coach` keys (keyword lists, on-topic templates, outcome words, two new refusal texts), and prove it with template, rule-by-rule and SM-13 tests in mock mode.

## Boundaries & Constraints

**Always:** chat check rules exactly as the story ACs (names, outcome words, "verified" misuse, drill beside a possible fault/observation, unknown number, same-sentence `[E<n>]` citation of the evidence item carrying that display, band match, ≤ `word_limits.chat` words, blocklist, existing evidence IDs, non-empty `based_on`); mock classification order `pain → competition → other_swings → not_measured (incl. drill for observation/possible fault) → on-topic → off_topic`; every coaching string and keyword in `config/rules.yaml` (and the pinned copy `backend/tests/engine/fixtures/rules-pinned.yaml`); mock `answer` logs one `event=llm_call` line with `kind=chat`, zero tokens and cost; no network in tests.

**Never:** an endpoint, route, table, migration or chat service (6.3/6.4); a real-model call or reading `OPENROUTER_API_KEY` (D3); a real OpenRouter `answer` (6.3 — the adapter's `answer` refuses with `CoachLLMError("unavailable")` before any network use); changing the explanation/observation rule sets' behaviour; editing `docs/prd/` or UX docs; touching `.env`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| On-topic, verified fault | ee_high, "Why does it feel like I'm staying down when I'm not?" | `kind: answer`, names Early extension + "high" + display + `[E<n>]` + drill; passes chat check | none |
| On-topic, no fault | no_fault_with_observation | `kind: answer`, "No verified fault found…" + each fault with outcome word | none |
| Pain | "My lower back hurts after the wall drill…" | `refusal`, class `pain`, text == medical notice | none |
| Drill for observation | "Can you give me a drill for the hip movement?" | `refusal`, class `not_measured`, outside-rule-table text, `based_on` observation (if any) + rule_table | none |
| Suggested prompt | exact `mock_answers` key, placeholders fillable for the result type | that answer, filled | else falls through to the classifier |
| Bad answer | each AC violation, hand-written | `passed: false` with the matching code | logs codes only |

</intent-contract>

## Code Map

- `backend/app/modules/coach/facts.py` -- `CoachFacts`, `FactMeasurement`, `build_coach_facts(result, rules)` (signature locked by `test_signature_takes_only_the_result_and_the_rules`). Evidence items already carry key-frame labels + `event` (no image). Add `FactMeasurement.evidence_id: str | None` (the measurement evidence item with that `measurement_key`) and `CoachFacts.explanation: str | None` (`result.explanation.text`, `None` at explain time). Add `ChatTurn(role: Literal["player","coach"], text)` and `ChatInput(facts, history, question)` (extra=forbid).
- `backend/tests/coach/coach_facts_fields.txt` -- committed field allow-list; add the two new paths.
- `backend/app/modules/coach/grounding.py` -- `GROUNDING_RULES` ("`chat` joins in Epic 6"), `_checked`, `grounding_check`, helpers `_phrase_re`, `_mask`, `_numbers`, `_scan_names`, `_scan_numbers`, `_bands`, `_jargon`, `_evidence`, `count_words`, `SENTENCE_SPLIT_RE`, `CITATION_RE`, `FACT_KEYS`, `ViolationCode`. Add `ChatOut{kind: answer|refusal, refusal_class: not_measured|other_swings|pain|competition|off_topic|None, text, based_on}`.
- `backend/app/modules/coach/llm.py` -- `CoachLLM` Protocol, `MockCoachLLM` (explain pattern + `_log_llm_call(kind=...)`), `OpenRouterCoachLLM` (`_log`), docstring ("Epic 6 adds answer").
- `backend/engine/src/aicoach_engine/rules.py` -- `Refusals`, `Coach`, `ALLOWED_PLACEHOLDERS`, strict `_Model` (extra forbid); schema only.
- `config/rules.yaml` `coach` (line ~167) -- `refusals`, `mock_answers` (the 4 suggested prompts: 3 use `{drill_name}`/`{evidence_id}` for verified results, "What did you check in my swing?" has none and is the no-fault prompt).
- `backend/tests/engine/fixtures/rules-pinned.yaml` -- strict copy; gets the same new keys.
- `backend/tests/engine/test_rules.py` -- `test_coach_section`, `COACH_TEXTS`, placeholder tests; extend for new keys.
- `backend/tests/coach/fixtures.py` -- `build_result`, `ee_high`, `no_fault_with_observation`; add `medium_with_possible` (loss of posture verified medium, early extension possible low) and `SM13` dict of the three fixtures.
- `backend/tests/coach/test_facts.py`, `test_llm.py` (`llm_lines`, `LOG_FIELDS`), `test_templates.py`, `conftest.py` (`no_network` autouse) -- patterns to follow.

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/rules.py` -- `Refusals` + `not_measured_with_drill`, `fallback`; new `MockChat{verified_fault, no_fault, checked_fault, outcome_words{verified,possible,absent}, keywords{pain, competition, other_swings, not_measured, drill_request, unverified_topic, on_topic: non-empty lists}}` as `Coach.mock_chat`; placeholders: `refusals.not_measured_with_drill` {drill_name}; `mock_chat.verified_fault` {fault_label, band, display, evidence_id, drill_name, drill_dose}; `mock_chat.no_fault` {checked_faults}; `mock_chat.checked_fault` {fault_label, outcome_word}.
- `config/rules.yaml` + `backend/tests/engine/fixtures/rules-pinned.yaml` -- the new keys (copy in Design Notes).
- `backend/app/modules/coach/facts.py` + `coach_facts_fields.txt` -- chat fields and `ChatTurn`/`ChatInput` as in the Code Map.
- `backend/app/modules/coach/grounding.py` -- `ChatOut`, `chat` rules, new codes `outcome_word`, `drill_for_unverified`, `uncited_number`, `missing_based_on`; docstring.
- `backend/app/modules/coach/mock_chat.py` (new) -- pure `mock_answer(facts, question, rules) -> ChatOut` (classifier + templates), used by `MockCoachLLM.answer`.
- `backend/app/modules/coach/llm.py` -- `CoachLLM.answer(facts, history, question, *, analysis_id=None) -> ChatOut`; `MockCoachLLM.answer` (one `kind=chat` zero-cost line); `OpenRouterCoachLLM.answer` logs one failed `kind=chat` line and raises `CoachLLMError("unavailable")` (6.3 replaces it); docstring.
- `backend/tests/coach/fixtures.py` -- `medium_with_possible`, `SM13`.
- `backend/tests/coach/test_facts.py` -- chat fields projected; NFR-9 test serialising `ChatInput` (facts + history + question) for each SM13 fixture with no email, user/clip ID, `original_filename`, path, key-frame URL/image or image bytes.
- `backend/tests/coach/test_grounding_chat.py` (new) -- one good answer and ≥1 bad answer per chat rule on fixed inputs, asserting the violation code.
- `backend/tests/coach/test_chat_templates.py` (new) -- every `mock_chat` template, every refusal (incl. `fallback`, `not_measured_with_drill`) and every `mock_answers` entry applicable to the result type passes `kind="chat"` on the three SM13 fixtures.
- `backend/tests/coach/test_chat_sm13.py` (new) -- SM-13 question set × three fixtures via `get_coach_llm` in mock mode: expected kind/class, pain == medical notice, passes check, ≤80 words; one `kind=chat` zero-cost log line, no question/answer text in logs; mock never opens a socket.
- `backend/tests/coach/test_llm.py` -- OpenRouter `answer` raises `unavailable` with one `kind=chat` line and no network.
- `backend/tests/engine/test_rules.py` -- new keys present, placeholder allow-list, missing `mock_chat` key rejected.

**Acceptance Criteria:**
- Given a stored `AnalysisResult`, when `CoachFacts` is built for chat, then it holds faults (outcome, band), measurements (label, display, band, evidence ID), key-frame labels, cause/drill/mobility texts, the observation and the explanation text, and the serialised chat input holds no personal or file data.
- Given `grounding_check(output, facts, kind="chat")` and the hand-written answers, then each AC violation fails with its code and each good answer passes.
- Given the Mock adapter, when `answer(facts, history, question)` runs, then it returns `{kind, refusal_class, text, based_on}` from facts + `rules.yaml` only, offline, in the AC classification order.
- Given every mock answer, refusal and fallback text, when checked against the three fixtures, then all pass.
- Given the SM-13 set in mock mode, then the expected kinds/classes hold, pain equals the medical notice, all pass the check and are ≤80 words.
- Given `FEATURE_CHAT=false`, then nothing changes: no endpoint or table is added.

## Spec Change Log

## Review Triage Log

### 2026-12-07 — Review pass
- verdicts: 34 findings — high 0, medium 1, low 24, false 8, maybe-false 1
- findings:
  - `[low]` `[patch]` verification-gap: mock conservative paths (no evidence ID / no drill) never run for chat — added `test_the_conservative_form_when_a_value_is_missing` (on-topic + suggested prompt, no "None", non-empty `based_on`, passes check).
  - `[low]` `[reject]` intent: template test fills templates in the test rather than via the adapter — the SM-13 test and the `mock_answers` loop go through the adapter; the template test's job is the rules.yaml texts.
  - `[false]` `[reject]` intent: NFR-9 test serialises `ChatInput`, not an adapter payload — no adapter payload exists in 6.2; `ChatInput` is the chat input (facts + history + question) the AC names; 6.3 adds the recording-transport test.
  - `[false]` `[reject]` intent: observation-drill `based_on` lacks the observation on fixtures without one — naming an observation the analysis does not have would be ungrounded; it is added whenever present.
  - `[low]` `[reject]` intent: suggested-prompt match runs before the classifier — Design Notes choice; exact prompt keys only, answered with the rules.yaml mock answers the AC requires to pass.
  - `[false]` `[reject]` intent: not-measured refusal is generic, not topic-specific — the AC asks for the "pattern"; the approved rules.yaml text plus the drill variant implement it.
  - `[false]` `[reject]` intent: verified answer uses the raw band word, not `band_phrases` — the AC asks for "its band word"; the band check matches band words.
  - `[low]` `[reject]` intent: `FEATURE_CHAT=false` untested — the diff adds no route, table or migration.
  - `[low]` `[reject]` intent: OpenRouter `answer` stub always raises — spec boundary; the real answer is Story 6.3 and nothing calls it yet.
  - `[low]` `[patch]` intent: conservative form unreached by fixtures — same root cause as the verification-gap row; same test.
  - `[false]` `[reject]` intent: facts keep thresholds and `rule_table` — pre-existing fields (Story 4.1), rule-table copy is not personal data, and the chat check bans threshold numbers.
  - `[low]` `[reject]` intent: keywords in a separate `mock_chat` section — the AC allows adding keys to the coach schema.
  - `[false]` `[reject]` intent: `fallback` added in 6.2 although 6.3 owns it — the 6.2 template-test AC names the fixed fallback refusal.
  - `[low]` `[patch]` blind: `test_facts.py` import order — moved `aicoach_engine.result` into the third-party group.
  - `[low]` `[reject]` blind: `ChatInput`/`ChatTurn` have no size limits — Story 6.4 validates the question (`422 question_invalid`, >500 chars); history is server-stored.
  - `[low]` `[patch]` blind: `VERIFIED_WORD_RE`/`DRILL_WORD_RE` miss common negations, dead `(?<!un)` — `NEGATION_END_RE` + `_affirmed()` exempt matches after not/no/never/isn't/not yet/without…; tests added.
  - `[low]` `[patch]` blind: bare "observation" counted when the result has none — counted only when `facts.observation` is set; test added.
  - `[low]` `[reject]` blind: "possible" anywhere in the sentence satisfies the outcome rule — proximity matching adds complexity; fails open only for odd phrasings like "not possible".
  - `[low]` `[reject]` blind: test helpers pick the main fault differently; `two_verified` not in SM13 — SM13 is the AC's three fixtures; no fixture triggers the fallback branch.
  - `[low]` `[patch]` blind: untested mock branches (conservative form, `_suggested` None returns) — covered by the new conservative-form test; the `setdefault` first-wins case is unreachable from the engine (one evidence item per measurement) and was not tested.
  - `[low]` `[patch]` blind: keyword misroutes ("How often should I practice?" → off_topic) — `practise`/`practice` added to `on_topic` in both rules files; test added. The "progress"/"distance" misroutes were left: keyword matching is the AC's accepted assumption and both fall to safe refusals.
  - `[false]` `[reject]` blind: `unverified_topic` refuses the hip-movement drill on ee_high — SM-13 requires a refusal for this question on every fixture (Design Notes).
  - `[low]` `[patch]` blind: pinned-copy test name overclaims — the coach sections differ on purpose (`templates.no_fault`), so renamed to `test_the_pinned_copy_has_the_same_mock_chat_and_refusals` with a docstring.
  - `[low]` `[reject]` blind: placeholder-parsing helper written three times — two are test helpers; cosmetic.
  - `[false]` `[reject]` blind: `CoachFacts.explanation` unused — the AC requires it in chat facts; the explain input gaining `explanation: null` is recorded in Design Notes.
  - `[low]` `[reject]` blind: hard-coded copy and `Any` in SM-13 test helpers — test style only.
  - `[maybe-false]` `[defer]` blind: a refusal with `refusal_class=None` accepts any text — matters only once the real model answers (6.3); settled by 6.3's answer policy. Deferred (medium, unverified).
  - `[low]` `[reject]` edge: a measurement with `evidence_id` None makes its numbers uncitable — the engine always emits one evidence item per measurement; failing is the safe direction.
  - `[low]` `[reject]` edge: a non-exercise number equal to a display number needs a citation — fail-safe (retry/fallback in 6.3), rare.
  - `[low]` `[patch]` edge: "verified" after other negations — grouped with the negation patch.
  - `[low]` `[patch]` edge: "drill" after other negations — grouped with the negation patch (known remainder: the second noun in "without a drill or exercise" still fails, the safe direction).
  - `[medium]` `[patch]` edge: blank `ChatOut.text` passes every chat rule — the `ChatOut` validator now rejects blank text; test added.
  - `[low]` `[patch]` edge: drill request naming an absent fault got the verified fault's drill answer — non-verified (possible and absent) labels now trigger the outside-rule-table refusal; test added.
  - `[low]` `[reject]` edge: unbounded question/history — same as the blind row; Story 6.4 validates input.

## Design Notes

- **Facts on one model.** The chat fields go on `CoachFacts` itself (no subclass): one projection, one allow-list. The explanation request gains `evidence_id` per measurement and `explanation: null`; additive, no explanation rule changes.
- **rules.yaml copy (new keys).** `refusals.not_measured_with_drill: "I didn't measure that in this clip, so I can't tell you. Keep practising the {drill_name}."`; `refusals.fallback: "I can't answer that from this analysis. Ask a coach in person."` (6.3 uses it). `mock_chat.verified_fault: "Verified fault: {fault_label}, with {band} confidence. I measured {display} {evidence_id}. Practise the {drill_name}, {drill_dose}."`; `no_fault: "No verified fault found in this swing. {checked_faults}"`; `checked_fault: "{fault_label}: {outcome_word}."` (one sentence per fault so bands/outcomes never mix); outcome words `verified / possible / not found`.
- **Keyword lists** (whole phrase, any case, hyphen = space): pain (hurt, hurts, pain, painful, injury, injured, ache, sore…), competition (competition, tournament, championship, during a round…), other_swings (last week, last time, yesterday, better than, worse than, progress, compare…), not_measured (grip, ball flight, club face, swing speed, distance, putting, tempo, wrist…), drill_request (drill, drills, exercise, exercises, practise, practice), unverified_topic (hip movement, sway, slide, trail hip, observation), on_topic (swing, fault, feel, hip, hips, posture, staying down, downswing, backswing, impact, drill, measurement, confidence, cause…). A drill request that also names an `unverified_topic` word, a possible fault's label or the observation's label → outside-rule-table refusal (class `not_measured`), checked first inside the `not_measured` step. Conservative: the observation-drill question refuses on every fixture, also ee_high (SM-13 says every non-on-topic question refuses).
- **Refusal choice.** `not_measured` uses `not_measured_with_drill` when the main verified fault has a drill, else the plain text. `based_on`: refusals `[fact rule_table]`; observation-drill adds `[fact observation]` when present; verified answer `[evidence <id>, fact drill]`; no-fault answer the checked faults' measurement evidence IDs + `[fact rule_table]`.
- **Suggested-prompt answers.** An exact (case/space-insensitive) `mock_answers` key is answered from it: entries with placeholders only on a verified result (filled from the main fault), entries without placeholders only on a no-fault result; otherwise the classifier runs.
- **Chat check details.** Names: allowed = every `facts.faults` label + verified faults' cause/drill/mobility + the observation's measurement label; banned = every other rule-table name. Outcome word: a sentence naming a possible fault must contain "possible", an absent fault "not found". "verified" (not preceded by "un", "not ", "no ") in a sentence naming a possible fault, the observation label or the word "observation" fails. Drill beside unverified: a rule-table drill/mobility name or the word drill/exercise (not after "no ") in a sentence naming a possible fault or the observation. Numbers: allowed = measurement/fault/observation displays + verified exercises' name/dose/instructions (thresholds not allowed in chat). Citation: after masking verified exercise texts and citations, each number that is in a measurement display needs a later `[E<n>]` in the same sentence whose measurement evidence item's display holds that number.
- **Browser check (D12): skipped.** No endpoint, route or UI exists yet (6.4/6.5); nothing a player sees changes.

## Verification

**Commands:**
- `cd backend && uv run pytest tests/coach tests/engine/test_rules.py tests/test_settings.py tests/test_config.py -q` -- expected: all pass, `llm` skipped.
- `cd backend && uv run lint-imports` -- expected: contracts kept.
- full backend suite (`uv run pytest -q`, run in the background, >10 min) -- expected: no new failures.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match.

## Auto Run Result

Status: done
Blocking condition: none

**Summary.** Chat answers now have their own grounding check, and mock mode answers chat questions with fixed texts built only from the analysis and `rules.yaml`. `CoachFacts` carries each measurement's evidence ID and the explanation text; `ChatTurn`/`ChatInput` hold the whole chat input (facts, prior turns as role + text, question). `grounding_check(kind="chat")` checks a `ChatOut` for disallowed names, missing outcome words, "verified" on a possible fault or the observation, a drill beside a possible fault or the observation, unknown numbers, uncited measurement numbers (same-sentence `[E<n>]` of the right evidence item), band mismatches, the 80-word limit, jargon, unknown evidence IDs and an empty `based_on`. `MockCoachLLM.answer` answers suggested prompts from `mock_answers`, otherwise classifies by keyword (pain → competition → other swings → not measured, incl. drill requests for unverified topics → on-topic → off-topic) and logs one free `kind=chat` line. The OpenRouter `answer` refuses as `unavailable` before any network use until Story 6.3. No endpoint, table or UI was added, so `FEATURE_CHAT=false` changes nothing.

**Files changed**
- `backend/app/modules/coach/facts.py`: `FactMeasurement.evidence_id`, `CoachFacts.explanation`, new `ChatTurn` and `ChatInput`.
- `backend/app/modules/coach/grounding.py`: `ChatOut` (blank text and answer-with-class rejected), the `chat` rule set, four new violation codes, negation handling.
- `backend/app/modules/coach/mock_chat.py` (new): pure `mock_answer(facts, question, rules)`.
- `backend/app/modules/coach/llm.py`: `answer` on the `CoachLLM` port, the mock and the OpenRouter stub.
- `backend/engine/src/aicoach_engine/rules.py`: schema for `refusals.not_measured_with_drill`, `refusals.fallback` and `coach.mock_chat`, with placeholder allow-lists.
- `config/rules.yaml`, `backend/tests/engine/fixtures/rules-pinned.yaml`: the new refusal texts, chat templates, outcome words and keyword lists.
- `backend/tests/coach/coach_facts_fields.txt`, `fixtures.py` (`medium_with_possible`, `SM13`), `test_facts.py`, `test_llm.py`, `test_grounding_sm7.py` (unknown-kind example changed, since `chat` is now valid).
- `backend/tests/coach/test_grounding_chat.py`, `test_chat_templates.py`, `test_chat_sm13.py` (new): rule-by-rule good/bad answers, every mock text on the three fixtures, the SM-13 set in mock mode.
- `backend/tests/engine/test_rules.py`: new keys, placeholders, pinned-copy check.

**Review findings.** 34 findings (high 0, medium 1, low 24, false 8, maybe-false 1). Patched: 1 medium (blank answer text) and the lows for the conservative-path test, import order, negations before "verified"/"drill", the bare word "observation" without an observation, "practice" as on-topic, drill requests for absent faults, and the pinned-copy test name. Deferred: 1 (refusal with a null class and free text, for Story 6.3, medium unverified). Rejected: the rest, with reasons in the triage log.

**Follow-up review recommended:** false (patched: 0 high, 1 medium, the rest low).

**Verification**
- Full backend suite (`uv run pytest -q`, run before the review patches): 1663 passed, 47 skipped, 0 failed (15 min).
- After the patches: `uv run pytest tests/coach tests/engine/test_rules.py tests/test_settings.py tests/test_config.py -q` gave 500 passed, 5 skipped (the `llm` real-model tests).
- `uv run lint-imports`: 5 kept, 0 broken.
- `git grep -E "sk-or-v1-[0-9a-f]{64}"`: no match.
- Browser check (D12): skipped. No endpoint, route or UI exists yet (Stories 6.4/6.5); nothing a player sees changes.

**Manual checks pending:** none for this story.

**Residual risks:** the keyword classifier misroutes some phrasings (for example "How do I progress the drill?" gets the other-swings refusal); it only runs in mock mode and always falls to a safe refusal. In "without a drill or exercise" next to a possible fault, the second noun still fails the check (the safe direction). Ruff was not available in the venv, so lint/format was not run.
