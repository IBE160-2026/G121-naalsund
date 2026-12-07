# Decision: language model and cost (OQ2)

- **Status:** decided 2026-12-07 (Story 6.1). Resolves the Deferred row "Language model and cost (OQ2)" in [ARCHITECTURE-SPINE.md](ARCHITECTURE-SPINE.md).
- **Chosen model:** Google Gemini 2.5 Flash Lite through OpenRouter, ID `google/gemini-2.5-flash-lite`, set as `OPENROUTER_MODEL` in `.env.example`.
- **Default stays mock:** with `OPENROUTER_API_KEY` blank (the `.env.example` value) or `LLM_MODE=mock`, the app runs the Mock adapter: no network, no cost, `GET /api/config` gives `mock_mode: true`. Setting the model never makes a missing key an error.

## Why

- **Price:** USD 0.10 input / 0.40 output per million tokens, among the cheapest models that do what we need. One analysis or chat question costs a fraction of an øre (below).
- **Structured output and tools:** OpenRouter lists `tools` and `structured_outputs` for it. pydantic-ai returns `ExplainOut` (and later the chat answer) through a tool call, so tool support is required.
- **No hidden reasoning by default:** it answers without reasoning tokens unless reasoning is asked for (we never ask). Reasoning models add latency and output tokens against the 20 s `LLM_TIMEOUT_SECONDS`.

## Candidates compared

OpenRouter public model list (`GET https://openrouter.ai/api/v1/models`, no key), read 2026-12-07. USD per million tokens.

| Model ID | Input | Output | Tools / structured output | Note |
| --- | --- | --- | --- | --- |
| `google/gemini-2.5-flash-lite` | 0.10 | 0.40 | yes / yes | **Chosen.** OpenRouter lists optional reasoning; off unless requested. |
| `openai/gpt-4.1-nano` | 0.10 | 0.40 | yes / yes | Same list prices; no reasoning flag. |
| `mistralai/mistral-small-3.2-24b-instruct` | 0.075 | 0.20 | yes / yes | Lower input and output prices; no reasoning flag. |
| `openai/gpt-5-nano` | 0.05 | 0.40 | yes / yes | Cheaper input price, same output price; a reasoning model (extra latency and output tokens). |
| `openai/gpt-4o-mini` | 0.15 | 0.60 | yes / yes | Higher input and output prices; no reasoning flag. |

## Estimated cost

Estimates, not measurements: tokens are characters ÷ 4 of the instructions, the output schema and the `CoachFacts` JSON of the SM-7 fixtures. NOK at `AI_USD_NOK=10.5`.

| Call | Input tokens | Output tokens | USD | NOK |
| --- | --- | --- | --- | --- |
| Per analysis (`explain`, SM-7 median) | ≈1,630 | ≈250 | ≈0.00026 | ≈0.0028 |
| Per chat question (`answer`) | ≈1,400 | ≈150 | ≈0.00020 | ≈0.0021 |

So 1,000 analyses cost about USD 0.26 (NOK 2.8).

## Price table and cost log

`backend/app/modules/coach/llm.py` logs one `event=llm_call` line per call (AD-18) with `kind` (`explanation | observation | chat`), tokens, `cost_usd` and `cost_nok = cost_usd × AI_USD_NOK`. `cost_usd` is the cost OpenRouter reports for the response. When a response carries none, it is tokens × the list price from `MODEL_PRICES_USD_PER_MTOK`:

| Model ID | Input USD / M tokens | Output USD / M tokens |
| --- | --- | --- |
| `google/gemini-2.5-flash-lite` | 0.10 | 0.40 |

A model not in the table logs `cost_usd=null`. If the model or its price changes, update this table and the constant together.

## Pending

**Measured values pending: real-model SM-7 run and latency in Story 6.3 (D3).** No real call was made in Story 6.1. Story 6.3 runs `pytest -m llm` with the key in `.env` and replaces the estimates above with the measured median cost per analysis and per chat question and the latency. Tracked in `implementation-artifacts/manual-checks.md`.
