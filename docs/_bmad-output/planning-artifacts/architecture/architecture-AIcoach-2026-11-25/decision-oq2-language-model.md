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

## Measured cost and latency

Measured 2026-12-07 (Story 6.3) with the real model through OpenRouter, from the `event=llm_call` and `event=chat_answer` lines of `pytest -m llm` (`LLM_COST_REPORT`). `cost_usd` is the cost OpenRouter reports for each response; NOK at `AI_USD_NOK=10.5`.

- Chat: `tests/coach/test_chat_sm13.py`, the SM-13 question set on its three fixtures, three runs with the final chat instructions at temperature 0 (63 questions).
- Analysis: `tests/coach/test_llm_real.py`, the five SM-7 fixtures, three runs (15 calls; the explanation instructions did not change in this story).

| Call | Sample | Median input tokens | Median output tokens | Median USD | Median NOK | Latency median / max |
| --- | --- | --- | --- | --- | --- | --- |
| Per analysis (`explain`) | 15 calls | 1,552 | 144 | 0.00021 | 0.0022 | 0.99 s / 1.5 s |
| Per chat question (`ask`, incl. any retry) | 63 questions, 66 calls | 2,348 | 64 | 0.000091 | 0.00096 | 0.67 s / 1.3 s per call |

- The most expensive chat question cost USD 0.00035 (two calls: a retry). At list price (no provider discount) a chat call is about USD 0.00026; OpenRouter reported less for most calls.
- 60 of 63 questions passed the chat check on the first attempt. The other 3 (the same question on the same fixture in each run) failed the retry too and got the fixed fallback refusal, so the retry has not yet turned a failure into an answer. No call timed out (`LLM_TIMEOUT_SECONDS=20`).
- Earlier runs in this story, before the chat schema and instructions were tightened, fell back on up to 9 of 21 questions.
- So 1,000 analyses cost about USD 0.21 (NOK 2.2) and 1,000 chat questions about USD 0.09 (NOK 1.0).
- The 6.1 estimates (USD 0.00026 per analysis, 0.00020 per chat question) were the right order of magnitude.

## Price table and cost log

`backend/app/modules/coach/llm.py` logs one `event=llm_call` line per call (AD-18) with `kind` (`explanation | observation | chat`), tokens, `cost_usd` and `cost_nok = cost_usd × AI_USD_NOK`. `cost_usd` is the cost OpenRouter reports for the response. When a response carries none, it is tokens × the list price from `MODEL_PRICES_USD_PER_MTOK`:

| Model ID | Input USD / M tokens | Output USD / M tokens |
| --- | --- | --- |
| `google/gemini-2.5-flash-lite` | 0.10 | 0.40 |

A model not in the table logs `cost_usd=null`. If the model or its price changes, update this table and the constant together.

## Measurement status

Measured in Story 6.3 (above). The chat adapter runs at temperature 0 so the chat check gives repeatable results.
