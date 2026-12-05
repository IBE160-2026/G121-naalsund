---
title: 'Story 4.2: Reach the language model through one gateway, with mock mode by default'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: '1a77970969ad0a62e040a5834e66d9ef986f5efc'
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

**Problem:** The coach slice has facts and a grounding check (Story 4.1) but no way to reach a language model: no `CoachLLM` port, no Mock adapter, no OpenRouter adapter, no cost log, and `is_mock_mode` lives in the system slice instead of `app/core/settings.py`. Story 4.3's writer needs one gateway that works with no key and fails in typed ways it can fall back on.

**Approach:** Add `backend/app/modules/coach/llm.py` with the `CoachLLM` port, a deterministic Mock adapter built from `CoachFacts` + new `rules.yaml` `coach.mock_explanations` texts, an OpenRouter adapter on `pydantic-ai-slim[openrouter]` with structured output into `ExplainOut`, typed `CoachLLMError`, one `llm_call` log line per call, and one factory `get_coach_llm(settings, rules)`. Move `is_mock_mode` to `app/core/settings.py`; `/api/config` and the factory both use it. Add a `-m llm` real-model test path that is skipped without a key.

## Boundaries & Constraints

**Always:**
- Port: `async explain(facts: CoachFacts, *, analysis_id: str | None = None) -> ExplainOut` (`ExplainOut`, `FeelCue`, `BasedOnEvidence`, `BasedOnFact` reused from `coach/grounding.py`). `analysis_id` is only for the log line; it never reaches the model.
- One factory `get_coach_llm(settings, rules) -> CoachLLM`: Mock when `is_mock_mode(settings)`, else OpenRouter. Never raises because a key or model is missing.
- `is_mock_mode(settings)` is defined once in `app/core/settings.py` (`LLM_MODE == "mock"` or key blank after strip); `system/service.py` imports it from there.
- With an empty key, no `OpenRouterProvider`, `OpenRouterModel` or `Agent` object is constructed (import of the module is fine).
- OpenRouter adapter: model `OPENROUTER_MODEL`, timeout `LLM_TIMEOUT_SECONDS`, structured output `ExplainOut`, the request holds only the fixed instructions (plain words, at most `word_limits.explanation` words, exactly one feel cue per verified fault, cite numbers as `[E<n>]`, name only verified faults) plus `facts.model_dump_json()`. No retry for explanations (output retries 0, no transport retry loop).
- Errors raise `CoachLLMError(kind)` with `kind` in `unavailable | timeout | invalid_output`; the original exception is chained but its message is never logged.
- Exactly one `llm_call` log line per `explain` (ok or failed): `event=llm_call analysis_id=… adapter=mock|openrouter model=… kind=explanation input_tokens=… output_tokens=… cost_usd=…|null cost_nok=…|null duration_ms=… outcome=ok|timeout|error|invalid_output`. Never prompt text, output text, key or email. Mock logs `model=mock`, 0 tokens, cost 0.
- Mock texts live in `rules.yaml` and are validated by the engine loader (placeholders whitelisted in `ALLOWED_PLACEHOLDERS`).
- All automated tests run with no network and in mock mode; the `llm` marker never runs unless selected with `-m llm` and a key is set (D3).

**Never:**
- No writer, worker, registration, route, DB, migration or frontend change (Story 4.3 wires the writer). No change to `grounding_check` rules or `CoachFacts` fields.
- Never print, log, copy or commit `OPENROUTER_API_KEY` or `.env`; never edit `.env`. Do not choose a model (`.env.example` keeps `OPENROUTER_MODEL=` blank, OQ2 / Story 6.1).
- Do not run `-m llm` against the real model in this story (no model chosen yet); only prove it skips without a key.
- Do not edit `docs/prd/`, UX docs, `EVAL_DATA_DIR`, `sprint-status.yaml`. `swings` must never import `coach`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Mode: mock + key | `LLM_MODE=mock`, key set | `MockCoachLLM`; `/api/config` `mock_mode=true` | — |
| Mode: auto, no key | `LLM_MODE=auto`, key `""` or spaces | `MockCoachLLM`; `mock_mode=true`; no provider/model/agent constructed | never raises |
| Mode: auto + key | `LLM_MODE=auto`, key set | `OpenRouterCoachLLM`; `mock_mode=false` | — |
| Auto + key, blank model | key set, `OPENROUTER_MODEL=""` | OpenRouter adapter chosen, no model object built | `explain` raises `CoachLLMError("unavailable")`, logs `outcome=error` |
| Mock verified fault | any SM-7 fixture with verified faults | body = `mock_explanations.verified_fault` filled for the main finding; one feel cue (rule-table `feel_cue`) per verified fault in fault order; `based_on` = the cited evidence ID + fact keys used | — |
| Mock no fault | no-fault fixtures | body = `mock_explanations.no_fault`; no feel cues; names no fault | — |
| Mock observation | fixture with observation | `observation_text == facts.observation.template_text`; else `None` | — |
| Determinism | same facts twice | equal `ExplainOut` | — |
| Transport error | provider raises `ModelHTTPError`/connection error | — | `CoachLLMError("unavailable")`, outcome `error` |
| Timeout | model slower than `LLM_TIMEOUT_SECONDS` | — | `CoachLLMError("timeout")`, outcome `timeout` |
| Bad output | output that does not validate as `ExplainOut` | — | `CoachLLMError("invalid_output")`, outcome `invalid_output`, called once (no retry) |
| Cost | response usage carries OpenRouter cost | `cost_usd` = that cost, `cost_nok` = cost × `AI_USD_NOK` | missing → `cost_usd=null cost_nok=null` |

</intent-contract>

## Code Map

- `backend/app/modules/coach/grounding.py` -- `ExplainOut` (`body`, `feel_cues`, `observation_text`, `based_on`), `FeelCue`, `BasedOnEvidence`, `BasedOnFact`, `CITATION_RE`, `grounding_check(output, facts, kind, *, analysis_id=None)`. Reuse; do not change rules. Allowed fact keys: `drill|mobility|observation|rule_table|explanation`.
- `backend/app/modules/coach/facts.py` -- `CoachFacts` (`main_finding`, `faults[]` with `key/label/outcome/band/deciding_measurement/display/chain[{role,label,...}]/drill/mobility`, `measurements[]`, `observation` {`template_text`, ...}, `evidence[]` {`id`, `kind`, `measurement_key`}, `rule_table`). The Mock adapter fills placeholders from here; feel cues come from `rules.faults[key].feel_cue` (not in facts).
- `backend/app/modules/swings/analysis/explanation.py` -- `TemplateExplanationWriter._verified_fault`: the pattern for filling `verified_fault` placeholders (evidence = measurement evidence for the deciding measurement, rendered `[E3]`). Mirror it from `CoachFacts`; do not import or change it.
- `backend/app/core/settings.py` -- `Settings` (`LLM_MODE`, `OPENROUTER_API_KEY`, `OPENROUTER_MODEL`, `LLM_TIMEOUT_SECONDS`, `AI_USD_NOK`); add `is_mock_mode` here.
- `backend/app/modules/system/service.py:14-16` -- current `is_mock_mode`; replace with an import from `app.core.settings` (no re-definition).
- `backend/tests/test_config.py` -- imports `is_mock_mode` from `system.service`; switch to `app.core.settings`, keep the three-combination tests, add a test that `system.service.is_mock_mode is settings.is_mock_mode` (same function).
- `backend/engine/src/aicoach_engine/rules.py` -- `Coach`, `Templates`, `ALLOWED_PLACEHOLDERS`. Add a `MockExplanations {verified_fault, no_fault}` model as required `coach.mock_explanations`, placeholders: `verified_fault` = the same set as `coach.templates.verified_fault`; `no_fault` = none.
- `backend/tests/engine/fixtures/rules-pinned.yaml` + `backend/tests/engine/test_rules.py` -- the pinned fixture must keep loading: add the same `coach.mock_explanations` block (shape change, not a threshold change); extend shape/placeholder tests if they enumerate coach keys.
- `config/rules.yaml` -- `coach` section (lines ~163-212); add `mock_explanations` after `templates`.
- `backend/.venv/Lib/site-packages/pydantic_ai/` (v2.77.0) -- `models/openrouter.py` (`OpenRouterModel`, cost in `ModelResponse.provider_details['cost']`), `providers/openrouter.py` (`OpenRouterProvider(api_key=...)`), `models/function.py` (`FunctionModel`, `AgentInfo`), `usage.py` (`RunUsage.input_tokens/output_tokens/cost`), `exceptions.py` (`ModelHTTPError`, `UnexpectedModelBehavior`, `UserError`). Verify exact names in the installed package before use.
- `backend/app/core/logging.py` -- `key=value` line style.
- `backend/tests/coach/conftest.py` -- autouse socket block; must not apply to items marked `llm`.
- `backend/tests/coach/fixtures.py` -- `SM7` builders, `rules()`, `build_result`.
- `backend/tests/coach/test_templates.py` -- extend so every mock text passes grounding (docstring already says "Mock explanation texts join here with Story 4.2").
- `backend/tests/conftest.py:44-61` -- `pytest_collection_modifyitems` skip pattern; `backend/pyproject.toml` markers list.

## Tasks & Acceptance

**Execution:**
- `config/rules.yaml`, `backend/engine/src/aicoach_engine/rules.py`, `backend/tests/engine/fixtures/rules-pinned.yaml`, `backend/tests/engine/test_rules.py` -- add required `coach.mock_explanations {verified_fault, no_fault}` with the texts in Design Notes; whitelist placeholders; keep the pinned fixture loading; add a loader test that a missing/unknown placeholder in a mock explanation fails.
- `backend/app/core/settings.py` -- add `is_mock_mode(settings) -> bool`.
- `backend/app/modules/system/service.py` -- use `is_mock_mode` from `app.core.settings`.
- `backend/app/modules/coach/llm.py` -- `CoachLLMError(kind)`, `CoachLLM` Protocol, `MockCoachLLM(rules)`, `OpenRouterCoachLLM(settings, rules)` (builds provider/model/agent in `__init__` only when key and model are set), `get_coach_llm(settings, rules)`, private `_log_llm_call(...)`. Module docstring states the port, the factory, the data rule and that Epic 6 adds `answer(facts, history, question)` beside `explain`.
- `backend/pyproject.toml` -- add marker `llm: runs the real OpenRouter adapter (needs OPENROUTER_API_KEY and -m llm)`.
- `backend/tests/conftest.py` -- skip `llm` items unless the `-m` expression selects `llm` and `Settings().OPENROUTER_API_KEY` (real env/.env) is non-blank. Never print the key.
- `backend/tests/coach/conftest.py` -- socket block skips items marked `llm`.
- `backend/tests/coach/test_llm.py` -- factory over the three combinations (+ spaces key, blank model); empty key constructs nothing (monkeypatch `OpenRouterProvider`, `OpenRouterModel` and `Agent` in `llm`'s namespace to raise); Mock on every SM-7 fixture: shape, feel cues, observation, `based_on`, determinism, passes `grounding_check` (explanation, and `ObservationOut(text=observation_text)` with kind observation); OpenRouter adapter driven by `FunctionModel` (inject via a constructor/test seam, key `sk-test-not-real`): captured request text contains the fixed instruction phrases and the facts JSON and none of email/`user_id`/`analysis_id`/`clip_id`/`.jpg`/`.mp4`/`/data`/the passed `analysis_id` value, no image/binary part; structured output parsed into `ExplainOut`; error mapping for transport error, timeout (tiny timeout + slow async function), invalid output — each called once; `llm_call` log lines via caplog for mock and OpenRouter ok/fail cases: all fields present, cost from usage or `null`, `cost_nok` = cost × `AI_USD_NOK`, never body/feel-cue/instruction text, key or email.
- `backend/tests/coach/test_llm_real.py` -- `pytestmark = pytest.mark.llm`; for each SM-7 fixture call `get_coach_llm(Settings(), rules())` (real adapter) and assert `grounding_check` passes or record violations; skipped without key.
- `backend/tests/coach/test_templates.py` -- every `mock_explanations` text (via `MockCoachLLM`) passes grounding for every case in `CASES`; message names the key.
- `backend/tests/test_config.py` -- import change + same-function test.

**Acceptance Criteria:**
- Given the three settings combinations, when the factory and `GET /api/config` run, then mock+key and auto+no-key give Mock / `mock_mode=true`, auto+key gives OpenRouter / `mock_mode=false`, and nothing raises.
- Given an empty key, when `get_coach_llm` runs, then no OpenRouter provider, pydantic-ai model or agent is constructed.
- Given the OpenRouter adapter on a capturing `FunctionModel`, when `explain` runs, then the request holds only the fixed instructions plus the `CoachFacts` JSON (no personal data, IDs, paths, file names or image parts) and the output is an `ExplainOut`.
- Given the Mock adapter on every SM-7 fixture with sockets blocked, then output is deterministic, built from facts + `rules.yaml` mock texts, and passes `grounding_check`.
- Given a transport error, timeout or unparseable output, then `CoachLLMError` with `unavailable` / `timeout` / `invalid_output` is raised after one attempt.
- Given any `explain` call, then exactly one `llm_call` line with all listed fields is logged and it never contains prompt or output text or an email.
- Given `uv run pytest -m llm` with no key, then the `llm` tests are skipped; given a plain `uv run pytest`, they are skipped even if a key is set.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 39 findings — high 0, medium 7, low 18, false 14, maybe-false 0
- findings:
  - `[medium]` `[patch]` (blind) `CancelledError` skips the `except Exception` branch, so a cancelled (possibly paid) call logs no `llm_call` line — patched: `except asyncio.CancelledError` logs one line `outcome=error` and re-raises unchanged; test added.
  - `[low]` `[patch]` (blind) `_cost_usd` can raise after a successful run on a non-numeric cost — patched: returns None on ArithmeticError/ValueError/TypeError; test that output is kept and `cost_usd=null`.
  - `[low]` `[reject]` (blind) `_error_kind` maps unknown exceptions and HTTP 408/504 to `unavailable` — per spec mapping; the caller falls back to the template either way and the line still records an outcome; mapping status codes adds branches for no user-visible gain.
  - `[false]` `[reject]` (blind) mock drops a feel cue when a verified fault is not in the rule table / verified + `no_fault` — `CoachFacts.faults` are built from `result.faults`, whose keys the engine takes from the same rule table, and the engine sets `main_finding="no_fault"` only with no verified fault.
  - `[low]` `[reject]` (blind) the real model writes its own feel-cue text while the mock uses the rule-table cue — the AC asks for "exactly one feel cue per verified fault" in the instructions, not a copy; grounding checks the cue text (names, numbers, jargon).
  - `[false]` `[reject]` (blind) nothing checks the mock word limit — `grounding_check` enforces `word_limit` on the body, and `test_every_mock_explanation_passes` runs it on every case.
  - `[false]` `[reject]` (blind) rules.yaml comment "no band words" contradicts `{band_phrase}` — band phrases ("and I'm sure of it", …) contain no band word high/medium/low; the comment is accurate.
  - `[low]` `[patch]` (blind) socket guard misses DNS / Proactor async connects — grouped with edge E10; patched: `socket.getaddrinfo` refuses non-loopback hosts; guard test extended. UDP/127.x variants rejected (unlikely, guard is for accidental calls).
  - `[medium]` `[patch]` (blind) `_llm_selected` relies on private pytest API — grouped with the verification-gap `-m` gate finding (patched there); private-API part rejected: pytest is locked in `uv.lock` and the gate now has a test that fails on a behaviour change.
  - `[low]` `[reject]` (blind) `BANNER_ENABLED = False` set in the constructor — idempotent, harmless global; moving it to app setup touches files outside this slice for no visible gain.
  - `[low]` `[reject]` (blind) untested fallback paths (`verified[0]`, no evidence, httpx timeout mapping) — engine invariants make them unreachable from real results; the missing-value fallback is tested via the missing drill case.
  - `[low]` `[reject]` (blind) log values unquoted — model names are slash-separated slugs, analysis IDs UUIDs; no space or `=` occurs.
  - `[false]` `[reject]` (blind) `test_llm_real.py` `.strip()` on a None model; no spend guard — `OPENROUTER_MODEL` is `str` with default `""`, never None; spend is bounded by five fixtures and runs only with `-m llm`.
  - `[medium]` `[patch]` (edge) cancelled task logs no line — same root cause as blind #1; patched there.
  - `[low]` `[patch]` (edge) cost parse raises after success — same as blind #2; patched there.
  - `[low]` `[reject]` (edge) mock render raising escapes untyped — the loader validates the placeholders and `ExplainOut` is built from validated facts; no reachable failure shown.
  - `[low]` `[reject]` (edge) `LLM_TIMEOUT_SECONDS` ≤ 0 not validated — pre-existing setting, documented default 20; a misconfiguration only causes the template fallback.
  - `[false]` `[reject]` (edge) verified faults with `main_finding == "no_fault"` — engine invariant, as blind #4.
  - `[false]` `[reject]` (edge) `main_finding` naming no verified fault — engine sets `main_finding` to a verified fault key on any result with one.
  - `[false]` `[reject]` (edge) feel cue key missing from `rules.faults` — as blind #4.
  - `[medium]` `[patch]` (edge) `-m "not pg"` selects the llm tests — same as the verification-gap gate finding; patched there.
  - `[low]` `[reject]` (edge) `Settings()` ValidationError during collection when llm selected — only with `-m llm` and a broken `.env`; a loud failure is acceptable there.
  - `[low]` `[patch]` (edge) Proactor ConnectEx bypasses the patched `socket.connect` — patched with the `getaddrinfo` guard (blind #8).
  - `[low]` `[reject]` (edge) loopback variants (127.0.0.2, ::ffff:127.0.0.1) fail as network — no test uses them; would only fail loudly.
  - `[low]` `[reject]` (edge) loopback allowed lets tests reach local services — required for the Windows event loop self-pipe; coach tests use no local services.
  - `[medium]` `[patch]` (edge, claim) "exactly one line per call" broken by cancel/cost errors — patched by blind #1/#2.
  - `[low]` `[patch]` (edge, claim) "every failure raises CoachLLMError" — cost-parse part patched (blind #2); mock-render part rejected as above.
  - `[medium]` `[patch]` (verification-gap) the `llm` gate selects real-model tests for any negated `-m` expression and is untested — patched: selected only if the expression is true for an item marked only `llm` and false for an unmarked item; parametrized test over "", "not llm", "pg", "not pg", "not models", "llm", "pg or llm".
  - `[low]` `[patch]` (verification-gap) the timeout log line is never checked — patched: slow-model test asserts one `llm_call` line with `outcome=timeout`, `cost_usd=null`.
  - `[medium]` `[patch]` (verification-gap, other) the `-m` check is a real bug — same root cause; patched above.
  - `[false]` `[reject]` (intent A) factory not wired at app start — writer registration at startup is Story 4.3 (epic context, Cross-Story Dependencies); the factory itself never raises, proven by tests.
  - `[false]` `[reject]` (intent B) no HTTP test of `mock_mode` across combinations — `test_config_mock_mode` already calls `GET /api/config` for mock+empty, mock+key, auto+empty, auto+spaces, auto+key.
  - `[false]` `[reject]` (intent C) no caller falls back yet — Story 4.3 owns the writer; 4.2's AC is the typed error "for the caller to fall back on".
  - `[low]` `[reject]` (intent D) blank model with a key — recorded design decision (Design Notes) pending Story 6.1's model choice; `.env.example` keeps `OPENROUTER_MODEL=` blank.
  - `[false]` `[reject]` (intent E) `analysis_id` keyword extends the port — the AC requires `analysis_id` in the log line; keyword-only with default keeps the specified call shape working.
  - `[false]` `[reject]` (intent F) one shared mock template — matches "the mock explanation for the main finding"; deterministic and grounded on every fixture.
  - `[false]` `[reject]` (intent G) loopback allowed narrows "sockets blocked" — non-loopback is the network; guard strengthened with `getaddrinfo`.
  - `[false]` `[reject]` (intent H) modules imported with empty key — the AC forbids constructing objects, not importing.
  - `[low]` `[reject]` (intent I/J) third-party loggers not scanned; files beyond the slice line — pydantic-ai/httpx log no prompt text at INFO by default; the rules.yaml mock texts require the engine schema change.

## Design Notes

- **Mock texts [review]** (new copy, voice of the approved template; no band words, so `band_mismatch` cannot fire):
  - `verified_fault`: "I found {fault_label}, {band_phrase}. I measured {display} {evidence_id}. The likely cause is {cause}. Practise the {drill_name}, and do the {mobility_name} to free up the movement."
  - `no_fault`: "No verified fault found in this swing. None of my three rules fired, so I have no drill to give you."
  - `{evidence_id}` renders `[E<n>]`; `based_on` = `{type: evidence, id}` for it + `{type: fact, key: drill}`, `mobility`, and `observation` when an observation exists. No-fault: `based_on` = `[{type: fact, key: explanation}]` plus `observation` when present. Main finding not found in facts' verified faults → use the first verified fault; if a placeholder value is missing, body = "{fault_label}, {band_phrase}." (template writer's conservative form).
- **`analysis_id` keyword:** `CoachFacts` deliberately holds no IDs (NFR-9), yet the log line needs one; a keyword-only argument mirrors `grounding_check` and never enters the request.
- **Blank model with a key:** choosing a model is Story 6.1. Mock mode stays tied to the key only (AC), so the OpenRouter adapter is chosen but refuses with `unavailable` before any network use; Story 4.3's writer then falls back to the template.
- **Cost:** OpenRouter reports cost per response (pydantic-ai stores it in `provider_details["cost"]` and/or `RunUsage.cost`). Use the reported value; `null` when absent [ASSUMPTION accepted, D1].
- **Error mapping:** `asyncio.timeout`/`TimeoutError` (and httpx timeout) → `timeout`; `ModelHTTPError`, `httpx.HTTPError`, `OSError`, other provider errors → `unavailable`; `UnexpectedModelBehavior` / `ValidationError` on output → `invalid_output`.
- **`llm` marker:** skip unless the `-m` expression selects it, so `.env`'s real key never makes a default run hit the network (D3).

## Verification

**Commands:**
- `cd backend; uv run pytest tests/coach -q` -- expected: all pass, no network.
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval/llm skipped).
- `cd backend; $env:OPENROUTER_API_KEY=''; uv run pytest -m llm -q` -- expected: llm tests skipped (env var overrides `.env`).
- `cd backend; uv run lint-imports` -- expected: all kept, 0 broken.

**Browser check (D12):** skipped -- backend-only story: no page, component or flow changes; `/api/config` keeps the same response (only the function's home moves) and the writer is not wired until Story 4.3.

## Verification Result

- `cd backend; uv run pytest tests/coach -q` -- 203 passed, 5 skipped (the `llm` tests), sockets blocked for non-loopback hosts.
- `cd backend; uv run pytest -q` -- 1186 passed, 39 skipped (pg/models/eval/llm need env), after the review patches.
- `cd backend; OPENROUTER_API_KEY='' uv run pytest -m llm -q` -- 5 skipped, 1220 deselected; `-m "not pg"` also skips them.
- `cd backend; uv run lint-imports` -- 4 kept, 0 broken.
- Browser check (D12): skipped -- backend-only story; `/api/config` response unchanged, no page or flow changed, the writer is wired in Story 4.3.

**Manual checks pending (D2):** real-model `-m llm` run (pending: needs `OPENROUTER_MODEL`, Story 6.1); sign-off of the new mock copy `coach.mock_explanations` [review]. Both recorded in `manual-checks.md`.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** one language-model gateway in `backend/app/modules/coach/llm.py`: `CoachLLM.explain(facts, *, analysis_id=None) -> ExplainOut`, factory `get_coach_llm(settings, rules)` (Mock when `is_mock_mode`, else OpenRouter; never raises on a missing key or model), deterministic offline `MockCoachLLM` from `CoachFacts` + new `rules.yaml` `coach.mock_explanations`, `OpenRouterCoachLLM` on `pydantic-ai-slim[openrouter]` with structured output, no retries, `LLM_TIMEOUT_SECONDS`, typed `CoachLLMError(unavailable|timeout|invalid_output)`, and exactly one `event=llm_call` line per call (tokens, cost in USD and NOK, outcome; never text, key or email). `is_mock_mode` now lives once in `app/core/settings.py`. A `-m llm` real-model path is skipped unless selected positively and a key is set.
- **Files:**
  - `backend/app/modules/coach/llm.py` -- the gateway (new).
  - `backend/app/core/settings.py`, `backend/app/modules/system/service.py` -- `is_mock_mode` moved; config uses it.
  - `config/rules.yaml`, `backend/engine/src/aicoach_engine/rules.py`, `backend/tests/engine/fixtures/rules-pinned.yaml`, `backend/tests/engine/test_rules.py` -- required `coach.mock_explanations` with placeholder whitelist and loader tests.
  - `backend/pyproject.toml`, `backend/tests/conftest.py` -- `llm` marker and its gate.
  - `backend/tests/coach/conftest.py` -- socket guard (loopback allowed for the Windows event loop, `getaddrinfo` guarded, `llm` exempt).
  - `backend/tests/coach/test_llm.py`, `test_llm_real.py`, `test_templates.py`, `backend/tests/test_config.py` -- tests.
- **Review:** 39 findings (high 0, medium 7, low 18, false 14). Patched: cancelled calls now log one line (medium), the `-m` gate no longer selects real-model tests for negated expressions and is tested (medium), non-numeric cost logs null (low), timeout log line tested (low), `getaddrinfo` guard (low). Nothing deferred; every rejected finding carries its reason in the triage log.
- **Follow-up review recommended:** true -- two medium root causes were patched (patched by verdict: medium 2, low 3). Unverified risk: the `-m` gate evaluates pytest's private `_pytest.mark.expression.Expression` with a matcher signature that may change on a pytest upgrade (now covered by a test, but the test uses the same private API).
- **Residual risks:** with a key set and `OPENROUTER_MODEL` blank, the app reports `mock_mode=false` while every explanation call refuses as `unavailable` (template fallback arrives with Story 4.3); real-model output against the grounding check is untested until Story 6.1 picks a model.
