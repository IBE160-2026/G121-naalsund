---
title: 'Story 4.3: Write the grounded explanation and observation when the analysis finishes'
type: 'feature'
created: '2026-12-05'
status: 'done'
baseline_revision: '5a067a807e73f13320520c9ea7d811773f02cd9a'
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

**Problem:** The worker's `explanation` step still uses Epic 3's template-only writer. The coach slice has facts, grounding (4.1) and the `CoachLLM` gateway (4.2), but nothing turns them into the stored explanation and observation, and with a key set but a blank `OPENROUTER_MODEL` every gateway call refuses with no fallback behind it.

**Approach:** Add `backend/app/modules/coach/explanation/` with `CoachExplanationWriter.write(result) -> ExplanationOut`: build `CoachFacts`, call `CoachLLM.explain` under its own `LLM_TIMEOUT_SECONDS`, check the explanation (`kind="explanation"`) and the observation (`kind="observation"`) separately, and fall back to the `rules.yaml` template for each part on its own. Register it at app startup through `swings.service.register_explanation_writer`, guarded by a new import-linter contract that `swings` never imports `coach`.

## Boundaries & Constraints

**Always:**
- `write(result)` takes only the `AnalysisResult` (plus what the writer got at construction: `CoachLLM`, `RuleTable`, `source`, `timeout_seconds`). No database session, no file access, never raises: any exception (facts build, LLM, grounding, timeout) ends in the template. `asyncio.CancelledError` is re-raised.
- Construction: `CoachExplanationWriter(llm, rules, *, source: Literal["llm","mock"], timeout_seconds: float)`. Registration (`register_coach_explanation_writer(settings, rules)` in `coach/explanation/service.py`): `llm = get_coach_llm(settings, rules)`, `source = "mock" if is_mock_mode(settings) else "llm"`, `timeout_seconds = settings.LLM_TIMEOUT_SECONDS`; never raises because a key or model is missing.
- Template = `TemplateExplanationWriter(rules).render(result).explanation_text` (same text the worker's own fallback uses), `source="template"`.
- Explanation path: reorder the returned feel cues into the verified-fault order of `facts.faults`; check `ExplainOut(body, feel_cues, based_on)` with `grounding_check(kind="explanation", analysis_id=…)`; `explanation_text = "\n\n".join([body, *cue texts])`; it must also hold `count_words(explanation_text) <= facts.rule_table.word_limits.explanation`. Pass → that text with the writer's `source`; else template.
- Observation path (independent of the explanation): `result.observation is None` → `observation_text=None` (even if the model returned one). `source == "mock"` → `template_text` unchanged. Otherwise a non-blank `out.observation_text` that passes `grounding_check(ObservationOut(text=…, based_on=[{type: fact, key: observation}]), kind="observation")` is used, else `template_text` unchanged. On an LLM failure both parts use their templates.
- Logging: per fallback exactly one line `event=explanation_fallback analysis_id=<id|None> part=explanation|observation reason=<code>`; `reason` in `llm_unavailable|llm_timeout|llm_invalid_output|timeout|error|grounding|word_limit|missing|facts`. Never the text, exception message, key or email. (`grounding_check` already logs its codes.)
- `analysis_id` for the log lines: a `ContextVar` in `swings.service` (`current_analysis_id() -> UUID | None`) that the worker sets in `_explain` before calling the writer; the writer passes it to `llm.explain(..., analysis_id=str(id))` and `grounding_check`. It never reaches the model (4.2 rule).
- Worker outer timeout becomes `LLM_TIMEOUT_SECONDS + WRITER_GRACE_SECONDS` (5 s) so the writer's own timeout fires first; the worker's template fallback stays as the last net.
- Coach imports swings only through `app.modules.swings.service` (re-exports `ExplanationOut`, `TemplateExplanationWriter`, `register_explanation_writer`, `current_analysis_id`). New `.importlinter` contract `swings-no-coach` (forbidden: `app.modules.swings` → `app.modules.coach`).
- All tests run in mock mode with no network (D3); fakes stand in for the real model.

**Never:**
- No new table, migration, route, frontend change or `AnalysisResult` schema change; the text is stored by the worker's existing terminal write into `analyses.result`.
- No change to grounding rules, `CoachFacts` fields, `CoachLLM` adapters or `rules.yaml` texts. No retry of `explain`.
- The writer never creates an observation and is never called for a rejection.
- Never print, log, copy or commit `.env` or the key; never edit `.env`, `sprint-status.yaml`, `docs/prd/`, UX docs, `EVAL_DATA_DIR`.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| LLM passes | verified fault, fake model output passing grounding | `explanation_text` = body + "\n\n" + cue(s) in fault order, `source="llm"` | — |
| Mock | `MockCoachLLM`, `source="mock"` | mock body + feel cues, `source="mock"`; `observation_text == template_text` | — |
| Two verified | SM-7 `two_verified`, Mock | exactly one feel cue per verified fault, in fault order | — |
| `CoachLLMError` | fake raises `unavailable`/`timeout`/`invalid_output` | template, `source="template"`; observation = `template_text` | log `reason=llm_<kind>` |
| Other exception | fake raises `RuntimeError` | template | `reason=error` |
| Slow model | fake sleeps past `timeout_seconds` (e.g. 0.05 s) | template | `reason=timeout` |
| Key, no model | `OpenRouterCoachLLM` with key `sk-test-not-real`, `OPENROUTER_MODEL=""` | template, `source="template"` | `reason=llm_unavailable` |
| Grounding fails | no-fault result, fake body names early extension | template no-fault text (names no fault) | `reason=grounding` |
| Too long | body + cues > 150 words, body alone passes | template | `reason=word_limit` |
| Observation fails | explanation passes, observation text with an unknown number | explanation from LLM; `observation_text = template_text` | `part=observation reason=grounding` |
| Observation missing | result has observation, model returns `None` | `template_text` | `part=observation reason=missing` |
| No observation | result without observation, model returns one | `observation_text=None` | — |
| Facts fail | `build_coach_facts` raises | template, observation `template_text` | `reason=facts` |

</intent-contract>

## Code Map

- `backend/app/modules/swings/analysis/explanation.py` -- `ExplanationWriter` Protocol, `TemplateExplanationWriter(rules).render(result)` (template text + observation `template_text`, `source="template"`). Reuse via `swings.service`; do not change.
- `backend/app/modules/swings/service.py:17,47-59` -- imports `ExplanationWriter, TemplateExplanationWriter`; `_explanation_writer`, `register_explanation_writer`, `get_explanation_writer`. Add the `ContextVar` + `current_analysis_id()` and the re-exports (`ExplanationOut`, `TemplateExplanationWriter`) in `__all__`.
- `backend/app/modules/swings/analysis/worker.py:271-288` -- `_explain`: `asyncio.wait_for(writer.write(result.model_copy(deep=True)), LLM_TIMEOUT_SECONDS)`, fallback to template on any exception, `_merge` (`:401-408`) stores `explanation {text, source}` and `observation.text` when `observation_text` is truthy. Set the contextvar here (wait_for's task copies the context) and add the grace to the timeout. Line 191: rejections never call the writer (keep).
- `backend/app/modules/swings/analysis/schemas.py:60-65` -- `ExplanationOut {explanation_text, observation_text, source}`.
- `backend/app/modules/coach/facts.py:141` -- `build_coach_facts(result, rules) -> CoachFacts` (`faults[]` with `key/outcome`, `observation`, `rule_table.word_limits.explanation`).
- `backend/app/modules/coach/grounding.py:104-121,139,350` -- `ExplainOut`, `ObservationOut`, `BasedOnFact`, `count_words`, `grounding_check(output, facts, kind, *, analysis_id=None)`.
- `backend/app/modules/coach/llm.py` -- `CoachLLM` Protocol (`explain(facts, *, analysis_id=None)`), `CoachLLMError.kind`, `MockCoachLLM`, `OpenRouterCoachLLM(settings, rules, *, model=None)` (blank model → `unavailable` before network), `get_coach_llm`.
- `backend/app/core/settings.py` -- `is_mock_mode`, `LLM_TIMEOUT_SECONDS`.
- `backend/app/main.py:42-69` -- lifespan: after `rules = get_rule_table()`, call the coach registration (before the worker starts; also when `start_worker=False`).
- `backend/.importlinter` + `backend/tests/test_architecture.py:82-97,147-201` -- contracts; `"4 kept"` assertion becomes `"5 kept"`; existing AST test `test_swings_never_imports_coach` stays; add a break test on an app copy like `test_core_contract_breaks_when_core_imports_a_slice`.
- `backend/tests/test_analysis_worker.py:63-66,285-345` -- autouse `clean_registrations` sets `_explanation_writer=None` before `api_app`'s lifespan; once the lifespan registers the coach writer, tests that assert the swings template must reset the registration after the app is up (e.g. inside `make_worker`). `stub.fault`, `stub.fault_with_observation`, `stub.no_fault`, `stub.rejection` in `tests/swings_stub_engine.py`.
- `backend/tests/coach/fixtures.py` -- SM-7 builders (`ee_high`, `medium_fault`, `two_verified`, `no_fault_with_observation`, `no_fault_without_observation`), `rules()`. `backend/tests/coach/conftest.py` -- socket guard (autouse).

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/swings/service.py` -- add `ContextVar` `_current_analysis_id` + `current_analysis_id()` + `set_current_analysis_id(id) -> Token` (or equivalent); re-export `ExplanationOut`, `TemplateExplanationWriter` -- the coach slice's only door into swings.
- `backend/app/modules/swings/analysis/worker.py` -- set the contextvar around the writer call; `WRITER_GRACE_SECONDS = 5.0` added to the outer timeout; docstring updated.
- `backend/app/modules/coach/explanation/__init__.py`, `writer.py`, `service.py` -- `CoachExplanationWriter` per Boundaries; `register_coach_explanation_writer(settings, rules)`. Docstrings name the fallback rules.
- `backend/app/main.py` -- call the registration in the lifespan after the rule table loads.
- `backend/.importlinter` -- contract `swings-no-coach`.
- `backend/tests/test_architecture.py` -- contract declared, `5 kept`, break test on a copy where a swings module imports coach.
- `backend/tests/coach/test_explanation_writer.py` -- every I/O matrix row with fakes (a small fake `CoachLLM` returning a given `ExplainOut` / raising / sleeping), caplog for the one `explanation_fallback` line and that it holds no output text; SM-7 Mock run on every fixture (source mock, grounding passes, observation == template_text, one cue per verified fault); no-DB proof (monkeypatch `app.core.db.get_sessionmaker` to raise, `write` still returns); key-without-model case.
- `backend/tests/test_analysis_worker.py` -- keep template-default tests valid after the lifespan registers the coach writer; add: lifespan registers `CoachExplanationWriter` (type assert); mock-mode upload → `run_once` with `stub.fault_with_observation` → `GET /api/analyses/{id}` shows `explanation.source == "mock"`, text passes `grounding_check`, `observation.text == observation.template_text`, `explanation` step `done`, its `step_timings` ms < 1000; a fake model that hangs inside the coach writer with `LLM_TIMEOUT_SECONDS=1` ends `result` with `source="template"`; rejection with the coach writer registered has `explanation is None` and the writer is not called.

**Acceptance Criteria:**
- Given the app starts, when the lifespan runs, then `swings_service.get_explanation_writer()` is a `CoachExplanationWriter`, and `lint-imports` keeps 5 contracts including `swings-no-coach`.
- Given mock mode and a stubbed engine result with an observation, when it runs from upload to result, then `GET /api/analyses/{id}` shows `explanation {text, source: "mock"}` whose text passes grounding, `observation.text == observation.template_text`, and the explanation step adds well under a second.
- Given any model failure, timeout, grounding or word-limit failure, then the analysis ends as `result` with `source: "template"`, the step is `done`, and only the reason code is logged.
- Given the writer, then it runs with no database session and the story adds no table and no migration.

## Spec Change Log

## Review Triage Log

### 2026-12-05 — Review pass
- verdicts: 24 findings — high 0, medium 0, low 17, false 7, maybe-false 0
- findings:
  - `[low]` `[reject]` (blind) one `source` for two parts that fall back independently — `AnalysisResult.explanation {text, source}` has one source by AC; Design Notes fix it to describe the explanation; the observation is always labelled "Unverified"; a per-part source needs a schema change.
  - `[low]` `[reject]` (blind) the observation check uses a hard-coded `based_on` — `ExplainOut` carries no per-observation `based_on`; the observation rules check names and numbers in the text, which is what grounds it.
  - `[false]` `[reject]` (blind) the observation has no word limit — `GROUNDING_RULES["observation"]` includes `_words` (grounding.py:329-332).
  - `[low]` `[reject]` (blind) writer and adapter timeouts are equal, so the reason may be `timeout` instead of `llm_timeout` — the writer's timeout fires first, the fallback line says `reason=timeout` and the adapter logs its cancelled call (4.2 design); only a log label differs, nothing user-visible.
  - `[false]` `[reject]` (blind) the settings cache leaks out of the hanging-model test — the `app_env` fixture clears the caches at teardown (tests/conftest.py `_reset_caches`).
  - `[low]` `[reject]` (blind) the lifespan never unregisters the writer or closes the adapter's client — one process, one registration; the adapter builds its client lazily per pydantic-ai; a later lifespan simply replaces it.
  - `[false]` `[reject]` (blind) "never raises" comment is stronger than the code — the comment is scoped to a missing key or model, which is exactly what is handled and tested.
  - `[low]` `[reject]` (blind) the worker's last-net fallback line has another format — pre-existing Story 3.3 line, kept as the last net; the writer's own lines carry `part`/`reason`.
  - `[low]` `[reject]` (blind) untested paths (non-`ExplainOut`, unknown cue key, mock fallback, contextvar reset after raise) — reset is in `finally`; unknown cue keys fail `feel_cue_count`; adapters return typed `ExplainOut`.
  - `[low]` `[reject]` (blind) setters for the analysis ID are public — only the worker calls them; architecture tests keep coach away from swings internals; narrowing adds churn.
  - `[false]` `[reject]` (blind) word-limit test padding uses `split()` — the test asserts the body alone passes grounding and the logged reason is `word_limit`, so the case is proven either way.
  - `[low]` `[reject]` (intent) `source: "llm"` is tested only on the writer, not through the API — the worker stores any writer's `source` unchanged (existing `test_a_registered_writer_replaces_the_template`), so the API path is the same as for `mock`.
  - `[low]` `[reject]` (intent) key + blank model only tested at the writer — the writer returns the template; the worker storage path is shared with the tested template cases.
  - `[low]` `[reject]` (intent) the passing-observation test uses `template_text + " "` — any text that passes grounding is kept; the grounding rules for rewording are 4.1's tested surface.
  - `[false]` `[reject]` (intent) changes outside the stated slice — the spec authorizes the worker contextvar/grace and the contract.
  - `[low]` `[reject]` (intent) `mock_mode=false` with key and blank model — 4.2 decision: mock mode tied to the key; model choice is Story 6.1.
  - `[low]` `[patch]` (verification-gap) no test of the explanation falling back alone while a passing model observation is kept — added `test_a_failing_explanation_falls_back_alone`.
  - `[low]` `[reject]` (verification-gap, other) mixed `source` — same as the first blind finding.
  - `[false]` `[reject]` (edge) `TemplateExplanationWriter.render` raising — bands are an engine `Literal`, the template placeholders are loader-validated, and render's missing-value path is tested.
  - `[low]` `[reject]` (edge) equal timeouts make `llm_timeout` unreachable — same as the blind timeout finding.
  - `[low]` `[patch]` (edge) a blank model body passes grounding and stores empty/leading-blank text — `_explanation` now falls back with `reason=missing`; parametrized test added.
  - `[low]` `[reject]` (edge) `LLM_TIMEOUT_SECONDS` ≤ 0 — pre-existing setting, default 20; misconfiguration only yields the template.
  - `[false]` `[reject]` (edge, claim) source stays `llm` when only the observation falls back — the AC's source belongs to the explanation (`explanation {text, source}`); Design Notes record it.
  - `[low]` `[reject]` (edge, claim) the outer-timeout line has no `part`/`reason` — same as the blind log-format finding.

## Design Notes

- **Join with a blank line:** `explanation_text` is plain text; `"\n\n"` keeps the body and each feel cue as their own paragraphs for Story 4.7 and does not change `count_words`. [ASSUMPTION accepted, D1]
- **Template keeps no feel cues:** the AC says the fallback is "the template from `rules.yaml` for that main finding"; reusing `TemplateExplanationWriter` keeps the worker's fallback and the writer's identical.
- **Source when only the observation falls back:** `source` describes the explanation; it stays `llm`/`mock`.
- **`analysis_id` via ContextVar:** the writer interface takes only the result (AD-6), yet the log lines need the ID; a context variable set by the worker keeps the interface and adds no ID to `CoachFacts`.
- **Grace timeout:** with equal timeouts the worker's `wait_for` would win the race and the writer's reason code would be lost; 5 s grace lets the writer's own fallback decide.

## Verification

**Commands:**
- `cd backend; uv run pytest tests/coach tests/test_analysis_worker.py tests/test_architecture.py -q` -- expected: all pass, no network.
- `cd backend; uv run pytest -q` -- expected: all pass (pg/models/eval/llm skipped).
- `cd backend; uv run lint-imports` -- expected: 5 kept, 0 broken.
- `cd backend; uv run ruff check . ; uv run ruff format --check .` (if configured) -- expected: clean.

**Browser check (D12, story key `4-3-write-grounded-explanation-observation`):** the result page does not render the explanation yet (Story 4.7), so the check follows the API flow in the browser.
- Start: `docker compose up -d db proxy`, backend `uv run uvicorn app.main:app --host 0.0.0.0 --port 8000` with `LLM_MODE=mock` in the process env, `MODELS_DIR=../eval/spike/.models`, a scratch `DATA_DIR`; `npm run dev`; wait for `http://localhost:8080/api/health` 200.
- `playwright-cli -s=4-3` at 1344×900: sign up `d12-43-…@example.com`; send a tuning clip (read only) on `/swing/new`; wait for the outcome in the thread; open `/api/analyses/{id}` in the same session and confirm `explanation.source` is `"mock"` with a non-empty text and the `explanation` step `done`; if the result has an observation, its `text` equals `template_text`. Console free of app errors. 1–2 screenshots (thread outcome, JSON) to `docs/_bmad-output/implementation-artifacts/screenshots/4-3-write-grounded-explanation-observation/`.
- Clean-up: `playwright-cli -s=4-3 close`, stop uvicorn and `next dev`, `docker compose stop`.

**Manual checks (D2):** remove the `d12-43-…` test account; real-model explanation run stays pending on `OPENROUTER_MODEL` (Story 6.1).

## Verification Result

- `cd backend; uv run pytest -q` -- 1224 passed, 39 skipped (pg/models/eval/llm need env), after the review patches; `tests/coach/test_explanation_writer.py` 32 passed.
- `cd backend; uv run lint-imports` -- 5 kept, 0 broken (new `swings-no-coach`).
- Ruff is not installed in the backend environment, so the lint/format line was not run.
- Browser check (D12) on :8080 (`docker compose up -d db proxy`, uvicorn with `LLM_MODE=mock`, `MODELS_DIR=../eval/spike/.models` and a scratch `DATA_DIR`, `npm run dev`), `playwright-cli -s=4-3` at 1344×900, account `d12-43-a@example.com`, tuning clip `early-extension/IMG_3359.MOV` (read only):
  - the thread reached its outcome ("Early extension", confidence low); `GET /api/analyses/{id}` in the same session: `status: result`, `explanation.source: "mock"`, text = mock body "I found Early extension, but I can't be sure from this clip. I measured 10% of body height [E3]. …" + blank line + the feel cue; `explanation` step `done`, its timing 9.6 ms; `observation: null` for this clip (the observation path is covered by the API test with `stub.fault_with_observation`).
  - backend log: one `event=llm_call … adapter=mock model=mock … cost_usd=0 … outcome=ok` line with the analysis ID, no `explanation_fallback` line.
  - console: 0 errors after sign-up (one expected signed-out `401 /api/me` on the sign-up page).
  - Screenshots: [thread outcome](screenshots/4-3-write-grounded-explanation-observation/desktop-thread-result.png), [API result extract](screenshots/4-3-write-grounded-explanation-observation/api-result-explanation-mock.png).
  - Clean-up: browser session closed, uvicorn and `next dev` stopped, `docker compose stop`.

**Manual checks pending (D2):** real-model explanation run (pending: needs `OPENROUTER_MODEL`, Story 6.1); remove the `d12-43-a@example.com` test account. Both recorded in `manual-checks.md`.

## Auto Run Result

Status: done
Blocking condition: none

- **Summary:** `CoachExplanationWriter` (`backend/app/modules/coach/explanation/`) writes the stored explanation and observation: it builds `CoachFacts`, calls `CoachLLM.explain` under its own `LLM_TIMEOUT_SECONDS`, orders the feel cues by fault, checks the explanation (grounding + 150-word limit on body + cues) and the observation separately, and falls back to the `rules.yaml` template per part with one `event=explanation_fallback analysis_id=… part=… reason=…` line. The app lifespan registers it through `swings.service.register_explanation_writer` (mock source in mock mode). The Story 4.2 gap is closed: a key with a blank `OPENROUTER_MODEL` now yields the template (`reason=llm_unavailable`). The worker sets the analysis ID in a context variable for the log lines and gives the writer 5 s grace before its own last-net timeout. New import-linter contract `swings-no-coach`.
- **Files:**
  - `backend/app/modules/coach/explanation/__init__.py`, `writer.py`, `service.py` -- the writer and its startup registration (new).
  - `backend/app/main.py` -- lifespan registers the coach writer after the rule table loads.
  - `backend/app/modules/swings/service.py` -- `current_analysis_id()` context variable and re-exports for the coach slice.
  - `backend/app/modules/swings/analysis/worker.py` -- sets the analysis ID around the writer call; `WRITER_GRACE_SECONDS`.
  - `backend/.importlinter`, `backend/tests/test_architecture.py` -- `swings-no-coach` contract, 5 kept, break test.
  - `backend/tests/coach/test_explanation_writer.py` -- writer tests for every I/O matrix row (new).
  - `backend/tests/test_analysis_worker.py` -- lifespan registration, mock upload-to-result through the API, hanging model, rejection; template-default tests reset the registration.
  - `backend/tests/swings_stub_engine.py` -- `fault_with_observation_result` now carries the observation's measurement and evidence, as the engine reports it (facts build needs it).
  - `docs/_bmad-output/implementation-artifacts/screenshots/4-3-write-grounded-explanation-observation/` -- browser check evidence.
- **Review:** 24 findings (high 0, medium 0, low 17, false 7). Patched (low 2): a blank model body now falls back with `reason=missing`; a test for the explanation falling back alone while the model's observation is kept. Nothing deferred; every rejected finding has its reason in the triage log.
- **Follow-up review recommended:** false -- no high or medium entry was patched (patched by verdict: low 2).
- **Residual risks:** real-model output is untested against the writer until Story 6.1 picks a model; when only the explanation falls back, the stored `source` is `template` while the observation may be model text (source describes the explanation by design); writer and adapter share `LLM_TIMEOUT_SECONDS`, so a real timeout logs `reason=timeout` and an adapter `llm_call … outcome=error` rather than `llm_timeout`.
