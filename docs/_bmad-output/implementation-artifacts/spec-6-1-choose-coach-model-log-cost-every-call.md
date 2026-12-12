---
title: 'Story 6.1: Choose the coach model and log the cost of every call'
type: 'feature'
created: '2026-12-07'
status: 'done'
baseline_revision: '06465345756f0e99e90482631a98916ab02e377c'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-6-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: []
deferred:
  - summary: >-
      A failed OpenRouter call logs zero tokens and cost null, even when the model already answered (invalid_output), so the cost log can undercount real spend.
    evidence: |-
      Pre-existing since Story 4.2: every error path in OpenRouterCoachLLM.explain logs input_tokens=0 and cost_usd=None. Story 6.3 adds the chat retry, where this matters more; reading usage from a failed pydantic-ai run would settle the fix.
    location: >-
      backend/app/modules/coach/llm.py OpenRouterCoachLLM.explain error branches
    severity: medium
  - summary: >-
      The decision record's cost per analysis and per chat question are estimates from list prices and SM-7 token counts; the measured median cost, SM-7 pass and latency with the real model are not yet recorded.
    evidence: |-
      D3 allows real-model calls only in Stories 6.3 and 8.5, so 6.1 made no real call although a key exists. Recorded in manual-checks.md (6.1 line) for Story 6.3's `pytest -m llm` run.
    location: >-
      docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/decision-oq2-language-model.md
    severity: medium
---

<intent-contract>

## Intent

**Problem:** `OPENROUTER_MODEL` is still empty (OQ2 open), the `llm_call` log line hard-codes `kind=explanation` so chat calls cannot be told apart, and a call whose response carries no OpenRouter cost logs `cost_usd=null` instead of a price-based figure.

**Approach:** Pick `google/gemini-2.5-flash-lite` (cheap, non-reasoning, tool calls + structured outputs on OpenRouter), write a short decision record next to `ARCHITECTURE-SPINE.md` and resolve its Deferred OQ2 row, set the model in `.env.example`, and harden the one cost-log line in `coach/llm.py`: a `kind` parameter (`explanation | observation | chat`) and a token × price fallback from a price table recorded with the decision.

## Boundaries & Constraints

**Always:** exactly one `event=llm_call` line per `CoachLLM` call, ok or failed, with the existing field order (`event, analysis_id, adapter, model, kind, input_tokens, output_tokens, cost_usd, cost_nok, duration_ms, outcome`); `cost_nok = cost_usd × AI_USD_NOK`; mock lines show zero tokens and `cost_usd=0`, `cost_nok=0`; all tests run in mock mode or on a `FunctionModel` with a fake key; a fresh `.env.example` start is mock mode with no error.

**Never:** read, print, log, copy or commit `OPENROUTER_API_KEY`; call the real model in this story (D3 allows real calls only in 6.3 and 8.5); put prompt, question, answer text, email or paths in the log line; add an endpoint, table or `answer` method (6.2+); change `.env` (the author's file); edit `docs/prd/` or UX docs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Reported cost | OpenRouter response with `cost` | `cost_usd` = reported value | none |
| No reported cost, priced model | tokens 1000/200, model in price table | `cost_usd` = 1000×in + 200×out per-token price | none |
| No reported cost, unknown model | model not in table | `cost_usd=null`, `cost_nok=null` | none |
| Failed call | timeout / HTTP / invalid output | one line, outcome set, cost `null` | `CoachLLMError` raised as before |
| Mock | any facts | one line, `adapter=mock`, zero tokens and cost | never raises |
| `.env.example` values | key empty, model set, `LLM_MODE=auto` | `is_mock_mode` true, `GET /api/config` `mock_mode: true` | no missing-key error |

</intent-contract>

## Code Map

- `backend/app/modules/coach/llm.py` -- `_log_llm_call` (hard-codes `kind=explanation`), `_cost_usd(result)` (reported cost only), `MockCoachLLM.explain`, `OpenRouterCoachLLM._log`; module docstring describes the cost log and says "choosing a model is Story 6.1".
- `backend/app/core/settings.py` -- `OPENROUTER_MODEL`, `AI_USD_NOK`, `LLM_TIMEOUT_SECONDS`, `is_mock_mode`; `ENV_FILES`; read-only here.
- `backend/app/modules/system/service.py` `get_config(settings)` -- builds `/api/config` `mock_mode`; used by tests only.
- `backend/tests/coach/test_llm.py` -- `LOG_FIELDS`, `llm_lines`, `assert_clean`, `Capture`, `adapter_on`, `valid_args`; existing log-line tests to extend.
- `backend/tests/test_settings.py` -- `clean_env` fixture pattern (`Settings(_env_file=...)`).
- `backend/tests/coach/test_llm_real.py` -- `-m llm` test, skips without key or model; unchanged.
- `.env.example` -- `OPENROUTER_MODEL=` with comment "Chosen at P2 start (Story 6.1)".
- `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/ARCHITECTURE-SPINE.md` -- Deferred table row "Language model and cost (OQ2)" (~line 609).
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- append 6.1 lines before `## Blocked`.

## Tasks & Acceptance

**Execution:**
- `backend/app/modules/coach/llm.py` -- add `LlmCallKind = Literal["explanation","observation","chat"]` and a required `kind` arg on `_log_llm_call` (explain passes `"explanation"`); add `MODEL_PRICES_USD_PER_MTOK = {"google/gemini-2.5-flash-lite": (0.10, 0.40)}` and use tokens × price when the reported cost is missing (else `null`); update the docstring (model chosen, price fallback, kinds) -- AC 3.
- `.env.example` -- `OPENROUTER_MODEL=google/gemini-2.5-flash-lite` with one comment line naming `architecture-AIcoach-2026-11-25/decision-oq2-language-model.md` -- AC 1.
- `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/decision-oq2-language-model.md` -- new short record: chosen model and ID, why (price, structured output/tools support, non-reasoning latency), candidates compared with OpenRouter list prices (2026-12-07), estimated cost per analysis (SM-7 median ≈1,630 input + ≈250 output tokens ≈ USD 0.00026 ≈ NOK 0.0028) and per chat question (≈1,400 input + ≈150 output ≈ USD 0.00020 ≈ NOK 0.0021), the price table, mock default, and "measured values pending: real-model SM-7 run and latency in Story 6.3 (D3)" -- AC 2.
- `ARCHITECTURE-SPINE.md` -- Deferred OQ2 row: resolved 2026-12-07, link to the record -- AC 2.
- `backend/tests/test_settings.py` -- test: clean env, `Settings(_env_file=<repo>/.env.example)` → model is the chosen ID, `LLM_MODE=auto`, key empty, timeout 20, `AI_USD_NOK=10.5`, `is_mock_mode` true, `get_config(...)` `mock_mode` true, `get_coach_llm` returns `MockCoachLLM` -- AC 1.
- `backend/tests/coach/test_llm.py` -- tests: price fallback (priced model, no reported cost → tokens × price, NOK), unknown model → null; `kind` values accepted and logged for each `LlmCallKind` via `_log_llm_call`; a fake-adapter `caplog` test that asserts all fields and the absence of the instructions, facts JSON strings (fault label, drill name), output body and key -- AC 3.
- `manual-checks.md` -- add 6.1 line: measured cost and latency pending until Story 6.3's real-model run (`pytest -m llm`).

**Acceptance Criteria:**
- Given `.env` copied from `.env.example`, when the app starts, then it is mock mode, `GET /api/config` gives `mock_mode: true`, and no error mentions a missing key.
- Given any `CoachLLM` call, when it returns or fails, then exactly one `llm_call` line with the listed fields is logged and it holds no prompt, facts text, answer text, email or path.
- Given `FEATURE_CHAT=false`, when the app starts, then nothing changes: no endpoint or table is added.

## Spec Change Log

## Review Triage Log

### 2026-12-07 — Review pass
- verdicts: 20 findings — high 0, medium 2, low 13, false 5, maybe-false 0
- findings:
  - `[low]` `[patch]` blind: `OpenRouterCoachLLM._log` still hard-codes `kind=explanation` — `_log` now takes a required `kind: LlmCallKind`; all explain call sites pass `explanation`.
  - `[low]` `[reject]` blind: log line has no `cost_source` field — the AC fixes the field list; OpenRouter normally reports cost, so the fallback is rare; adding a field changes the contract.
  - `[medium]` `[defer]` blind: failed calls after the model answered log zero tokens/null cost — pre-existing (Story 4.2) error-path behaviour; deferred to 6.3 (retry).
  - `[low]` `[patch]` blind + intent: nothing ties the `.env.example` model to `MODEL_PRICES_USD_PER_MTOK` — test_settings now asserts the `.env.example` model is in the table.
  - `[low]` `[reject]` blind: unpriced model logs null silently — a warning adds a branch; only reachable if the author changes the model and ignores the new test.
  - `[low]` `[reject]` blind: record omits provider data policy — not asked by the AC; the model only ever sees `CoachFacts` (no personal data).
  - `[low]` `[reject]` blind: record lacks a latency figure/fallback trigger — latency is measured in 6.3 (deferred item); not needed to pick the model.
  - `[low]` `[patch]` blind: unsupported candidate claims (Mistral "less tested", gpt-5-nano "cheaper per token") — record reworded to list prices and capability flags only.
  - `[false]` `[reject]` blind: leak test only checks `app.*` loggers — the test runs on a `FunctionModel` with no HTTP; no third-party logger emits request bodies there, and the AC names the `llm_call` line.
  - `[low]` `[reject]` blind: price-fallback test asserts duplicated value — cosmetic test style.
  - `[low]` `[reject]` blind + intent: no `FEATURE_CHAT=false` test — the diff adds no route, table or migration; existing `test_config` covers `chat_enabled`.
  - `[false]` `[reject]` blind: spec bookkeeping unfinished — the workflow sets status and logs at this step.
  - `[low]` `[reject]` edge: NaN/inf reported cost — pre-existing `_cost_usd`; OpenRouter returns numeric cost; a guard adds a branch for an unseen case.
  - `[low]` `[reject]` edge: model ID case or `:nitro` suffix misses the price table — the configured ID is exact; the new test catches a mismatch with `.env.example`.
  - `[false]` `[reject]` edge: kind outside `LlmCallKind` breaks the log line — every caller passes a `Literal` literal; nothing passes free text.
  - `[medium]` `[defer]` intent: AC 2 asks for measured cost/SM-7/latency with a key; the record holds estimates — D3 (autonomous-build-decisions, which overrides) allows real-model calls only in 6.3/8.5; deferred and in manual-checks.
  - `[low]` `[reject]` intent: `/api/config` checked through `get_config`, not HTTP — the AC's test wording is settings-level, and `get_config` is the endpoint's only body.
  - `[false]` `[reject]` intent: `observation`/`chat` kinds only tested via `_log_llm_call` — no `CoachLLM` method makes those calls yet; the AC says "answer once it exists".
  - `[false]` `[reject]` intent: files outside the named slice — the spec, context, manual-checks and spine row are workflow and AC-named tracking files; no runtime code outside `llm.py`.
  - `[low]` `[patch]` verification-gap: no failed-call test on the priced chosen model — `test_a_failed_call_logs_one_line` now also runs with `google/gemini-2.5-flash-lite` and asserts `null` costs.

## Design Notes

- **No real-model calls in 6.1.** A key is present in `.env`, but D3 allows real calls only in 6.3 and 8.5. So the choice uses OpenRouter's public model list (no key) and token estimates from the SM-7 fixtures (characters ÷ 4 of instructions + output schema + `CoachFacts` JSON). The record states the figures are estimates; 6.3 records the measured median per analysis and per chat question and latency. Conservative reading of AC 2, recorded here per D1/D3.
- **Why gemini-2.5-flash-lite:** USD 0.10 / 0.40 per M tokens, supports `tools` and `structured_outputs` (pydantic-ai uses a tool call for `ExplainOut`), no hidden reasoning tokens (gpt-5-nano is cheaper per token but reasons, which adds latency against the 20 s timeout). Alternatives: `openai/gpt-4.1-nano` (same price), `mistralai/mistral-small-3.2-24b-instruct` (cheaper), `openai/gpt-4o-mini` (0.15/0.60).
- **`observation` kind:** `explain` makes one call that returns both the explanation and the observation text, so it logs `kind=explanation`. `observation` stays in the allowed set for a separate observation call; `chat` is for `answer` (6.2/6.3).
- **Browser check (D12): skipped.** Config, logging and docs only; nothing a user sees changes.

## Verification

**Commands:**
- `cd backend && uv run pytest tests/coach tests/test_settings.py tests/test_config.py -q` -- expected: all pass, `llm` tests skipped.
- `cd backend && uv run lint-imports` -- expected: contracts kept.
- `git grep -nE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match.

## Auto Run Result

Status: done
Blocking condition: none

**Summary.** The coach model is `google/gemini-2.5-flash-lite` (OpenRouter, USD 0.10 / 0.40 per million input/output tokens, tool calls and structured outputs, no reasoning tokens). It is set in `.env.example` with a comment naming the decision record. The record resolves the spine's Deferred OQ2 row. A fresh `.env.example` start stays in mock mode (the key is empty). The one `event=llm_call` line now takes `kind` (`explanation | observation | chat`). When OpenRouter reports no cost, `cost_usd` falls back to tokens × the recorded list price. Mock calls log zero, failed calls log `null`, and the line never carries text, key, email or paths. No real-model call was made (D3). Cost figures are estimates: about USD 0.00026 (NOK 0.0028) per analysis and USD 0.00020 (NOK 0.0021) per chat question. The measured values follow in Story 6.3.

**Files changed**
- `backend/app/modules/coach/llm.py`: adds `LlmCallKind`, `MODEL_PRICES_USD_PER_MTOK` and the `_price_cost_usd` fallback; `kind` is now a parameter of `_log_llm_call` and `_log`; docstring updated.
- `.env.example`: `OPENROUTER_MODEL=google/gemini-2.5-flash-lite` with a comment naming the decision record.
- `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/decision-oq2-language-model.md`: new decision record (model, reasons, candidates, estimated costs, price table, pending measurement).
- `ARCHITECTURE-SPINE.md`: Deferred OQ2 row marked resolved, with a link to the record.
- `backend/tests/test_settings.py`: tests that `.env.example` values give mock mode, `mock_mode: true` from `get_config`, the Mock adapter, and a priced model.
- `backend/tests/coach/test_llm.py`: tests for the price fallback, unknown model → null, every `kind`, the reported cost winning over the list price, failed calls on the priced model logging null, and the leak checks.
- `docs/_bmad-output/implementation-artifacts/manual-checks.md`: 6.1 line for the measured cost and latency, pending Story 6.3.
- `docs/_bmad-output/implementation-artifacts/epic-6-context.md`: compiled epic context.

**Review findings.** 20 findings. 4 patches applied (all low). 2 deferred (medium): failed calls undercount tokens (pre-existing), and the measured cost is pending Story 6.3. 14 rejected, with reasons in the triage log.

**Follow-up review recommended:** false (patched: 0 high, 0 medium, 4 low).

**Verification**
- Full backend suite, run by the implementer before the review patches: 1510 passed, 47 skipped.
- After the patches: `uv run pytest tests/coach tests/test_settings.py tests/test_config.py -q` gave 269 passed and 5 skipped (the `llm` real-model tests are skipped).
- `uv run lint-imports`: 5 kept, 0 broken.
- `git grep -E "sk-or-v1-[0-9a-f]{64}"`: no match.
- Browser check (D12): skipped. This story changes config, logging and docs only; nothing a user sees changes.

**Manual checks pending:** 6.1, the measured model cost and latency, pending Story 6.3's `pytest -m llm` run (in `manual-checks.md`).

**Residual risks:** the cost figures are estimates until 6.3. A failed call that the provider has already billed logs no cost (deferred).
