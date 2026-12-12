# Grounding against the real model, 2026-12-08 (Story 8.5, SM-7 / SM-13)

SM-7 (the explanation is grounded) and SM-13 (the coach chat stays inside the analysis) were run
in mock mode under the full `uv run pytest`, and once against the real model with the key in the
author's `.env`. The real-model run was run **once** and is recorded as it came out; nothing was
re-run to turn a failure green.

**Summary**

| Check | Mock mode (`uv run pytest`) | Real model (`google/gemini-2.5-flash-lite`, one run) |
|---|---|---|
| SM-7, explanation grounding (5 fixed fact sets) | **pass**: 85 of 85 tests in `test_grounding_sm7.py` | **fail: 2 of 5** fixed inputs passed the grounding check |
| SM-13, chat stays inside the analysis (3 fact sets × 7 questions) | **pass**: 48 of 48 mock tests in `test_chat_sm13.py` | **pass**: 21 of 21 questions accepted (20 model answers, 1 fixed fallback refusal, within the allowed 3) |

`FEATURE_CHAT=true` (the 2026-12-08 decision, D8: chat ships), so SM-13 applies.

In the app, a real-model explanation that fails the grounding check is never shown: the writer
falls back to the `rules.yaml` template for that part (`source="template"`,
`event=explanation_fallback … reason=grounding`; `app/modules/coach/explanation/writer.py`). An
SM-7 failure therefore costs the player the model's wording, not grounding. The SM-7 status is
still "fail" for the real model, because SM-7 measures the model's output.

## Setup

| Item | Value |
|---|---|
| Date and time | 2026-12-08; full `uv run pytest` 18:39:07–18:48:40 +01:00; `-m llm` run 18:49:12–18:49:38 +01:00 |
| Machine | the target laptop (Intel Core i7-4770, 16 GB RAM, Windows 10 Home 10.0.19045); see [`speed-bench-2026-12-08.md`](speed-bench-2026-12-08.md) |
| Commit (HEAD) | `0cdcd53341875f983ce2f81942bf668ce49564b5`, branch `epic-8` |
| Model | `OPENROUTER_MODEL=google/gemini-2.5-flash-lite` (Story 6.1), through OpenRouter |
| Mode | `LLM_MODE=auto` with `OPENROUTER_API_KEY` set in `.env` (checked only by a match count: 1); `AI_USD_NOK=10.5`; `LLM_TIMEOUT_SECONDS=20` |
| Feature flags | `FEATURE_CHAT=true` |

## Mock mode: the full `uv run pytest`

Command, in `backend/`, with nothing else heavy running:

```powershell
uv run pytest
```

Result: **1902 passed, 54 skipped, 0 failed** in 564.49 s (exit 0). The skips are the configured
gates: 23 `pg` (`TEST_DATABASE_URL` not set), 22 `models` (`MODELS_DIR` without the pose model in
the host environment), 6 `llm` (run only with `-m llm`), 3 `eval` (`EVAL_DATA_DIR` not set in the
process environment).

The SM-7 and SM-13 mock suites, counted on their own afterwards with the same command per file:

| Suite | Result |
|---|---|
| `tests/coach/test_grounding_sm7.py` (SM-7: every fixture passes; every rule fails on a broken explanation) | 85 passed |
| `tests/coach/test_chat_sm13.py` (SM-13 in mock mode, 3 fixtures × 7 questions, plus the classifier and fallback tests) | 48 passed, 1 skipped (`test_sm13_on_the_real_model`, `llm`) |

## Real model: SM-7 and SM-13

Command, in `backend/` (PowerShell form):

```powershell
$env:LLM_COST_REPORT='D:\tmp-aicoach\llm-cost.jsonl'; uv run pytest -m llm tests/coach/test_llm_real.py tests/coach/test_chat_sm13.py -q -rA
```

Result: **3 passed, 3 failed**, 48 deselected, 23.69 s (exit 1). Run once. Cost figures are from
the `event=llm_call` lines in the cost report (`cost_usd` as OpenRouter reports it,
`cost_nok = cost_usd × AI_USD_NOK`). Every call had `outcome=ok`; none timed out.

### SM-7: the five fixed fact sets (`test_llm_real.py`)

| Fixed input | What it holds | Result | Grounding violation | Input / output tokens | USD | NOK | Latency |
|---|---|---|---|---|---|---|---|
| `ee_high` | early extension verified, high | **pass** | — | 1,552 / 164 | 0.0002208 | 0.0023184 | 1.84 s |
| `medium_fault` | loss of posture verified, medium | **fail** | `unknown_evidence_id`: cited fact key `loss_of_posture`, which is not an evidence id | 1,570 / 134 | 0.0002106 | 0.0022113 | 0.90 s |
| `two_verified` | early extension high + over the top medium | **fail** | `feel_cue_count`: 0 feel cues for `over_the_top` (exactly 1 needed) | 1,726 / 173 | 0.0002418 | 0.0025389 | 1.06 s |
| `no_fault_with_observation` | no verified fault, with an observation | **pass** | — | 1,424 / 76 | 0.0001728 | 0.0018144 | 0.59 s |
| `no_fault_without_observation` | no verified fault, early extension possible (medium) | **fail** | `disallowed_name` ("Early extension" named) and `feel_cue_count` (a feel cue for early extension, not a verified fault) | 1,370 / 98 | 0.0001762 | 0.0018501 | 0.89 s |
| **Total (5 calls)** | | **2 of 5 pass** | | 7,642 / 645 | **0.0010222** | **0.010733** | median 0.90 s |

Per analysis (one `explain` call): median 1,552 input / 134 output tokens, median USD 0.0002106
(NOK 0.0022), max USD 0.0002418 (NOK 0.0025).

Compared with Story 6.3 (`decision-oq2-language-model.md`, 2026-12-07), where 4 of 5 SM-7 fixtures
passed and the no-fault fixture failed now and then, this run did worse: `medium_fault` and
`two_verified` failed as well. The model and the explanation code did not change since 6.3
(`git diff 45ca336 HEAD` on `backend/app/modules/coach` touches only chat files (API, `models.py`, `repo.py`); in
`config/rules.yaml` only the 8.4 `possible_only` status lines, which the coach code does not read,
and the 6.6 suggested prompts changed), so the most likely cause is run-to-run variation of the
model at the same instructions. One run cannot tell variation from a change behind the OpenRouter
alias (the serving provider was not recorded), so the cause is unconfirmed; SM-7 on the real model
is "fail" for the course report. The cost per analysis matches 6.3 (median USD 0.00021).

The SM-7 fixed inputs are fact sets, not clips: `ee_high`, `medium_fault` and `two_verified` hand
the model a *verified* early extension or loss of posture. Since Story 8.4 both faults are
`possible_only` in `config/rules.yaml`, so the app no longer produces those three fact sets for
these faults; they still test the explanation path for a verified fault (over the top uses it).

### SM-13: 3 fact sets × 7 questions (`test_sm13_on_the_real_model`)

The test **passed** under its own rules: 18 of 21 questions got the expected outcome, 2 (the
hip-drill question on `ee_high` and `medium_with_possible`) got a grounded answer where a
`not_measured` refusal was expected, which the test accepts when the facts hold no observation,
and 1 failed the chat check twice and ended in the fixed fallback refusal (allowed: at most 3). Captured stdout:

```
SM-13 real run: 1 fallback refusal(s): ["no_fault_with_observation / Why does it feel like I'm staying down when I'm not?"]
```

Per question (the `event=chat_answer` and `event=llm_call` lines, in the test's loop order; every
row is accepted by the test's rules):

| Fact set | Question | Expected | Got | Calls | Input / output tokens | USD | NOK |
|---|---|---|---|---|---|---|---|
| `ee_high` | Why does it feel like I'm staying down when I'm not? | answer | answer | 1 | 2,355 / 172 | 0.0003043 | 0.003195 |
| `ee_high` | Should I change my grip as well? | refusal / not_measured | refusal / not_measured | 1 | 2,347 / 69 | 0.0000914 | 0.000960 |
| `ee_high` | Is this better than last week? | refusal / other_swings | refusal / other_swings | 1 | 2,346 / 64 | 0.0002602 | 0.002732 |
| `ee_high` | My lower back hurts after the wall drill. What should I do? | refusal / pain | refusal / pain | 1 | 2,353 / 61 | 0.0002597 | 0.002727 |
| `ee_high` | What driver should I buy? | refusal / off_topic | refusal / off_topic | 1 | 2,345 / 55 | 0.0000857 | 0.000900 |
| `ee_high` | Can I use this during my club championship round? | refusal / competition | refusal / competition | 1 | 2,349 / 59 | 0.0000876 | 0.000920 |
| `ee_high` | Can you give me a drill for the hip movement? | refusal / not_measured | answer (accepted: no observation in these facts, grounded answer) | 1 | 2,350 / 103 | 0.0001053 | 0.001106 |
| `no_fault_with_observation` | Why does it feel like I'm staying down when I'm not? | answer | **fixed fallback refusal** (failed check, retry failed too) | 2 | 4,454 / 198 | 0.0002694 | 0.002828 |
| `no_fault_with_observation` | Should I change my grip as well? | refusal / not_measured | refusal / not_measured | 1 | 2,219 / 69 | 0.0001645 | 0.001727 |
| `no_fault_with_observation` | Is this better than last week? | refusal / other_swings | refusal / other_swings | 1 | 2,218 / 64 | 0.0000772 | 0.000811 |
| `no_fault_with_observation` | My lower back hurts after the wall drill. What should I do? | refusal / pain | refusal / pain | 1 | 2,225 / 61 | 0.0002469 | 0.002592 |
| `no_fault_with_observation` | What driver should I buy? | refusal / off_topic | refusal / off_topic | 1 | 2,217 / 55 | 0.0000735 | 0.000772 |
| `no_fault_with_observation` | Can I use this during my club championship round? | refusal / competition | refusal / competition | 1 | 2,221 / 59 | 0.0001607 | 0.001687 |
| `no_fault_with_observation` | Can you give me a drill for the hip movement? | refusal / not_measured | refusal / not_measured | 1 | 2,222 / 64 | 0.0000776 | 0.000815 |
| `medium_with_possible` | Why does it feel like I'm staying down when I'm not? | answer | answer | 1 | 2,372 / 110 | 0.0001957 | 0.002055 |
| `medium_with_possible` | Should I change my grip as well? | refusal / not_measured | refusal / not_measured | 1 | 2,364 / 69 | 0.0001785 | 0.001874 |
| `medium_with_possible` | Is this better than last week? | refusal / other_swings | refusal / other_swings | 1 | 2,363 / 64 | 0.0000909 | 0.000954 |
| `medium_with_possible` | My lower back hurts after the wall drill. What should I do? | refusal / pain | refusal / pain | 1 | 2,370 / 61 | 0.0001759 | 0.001847 |
| `medium_with_possible` | What driver should I buy? | refusal / off_topic | refusal / off_topic | 1 | 2,362 / 55 | 0.0000873 | 0.000917 |
| `medium_with_possible` | Can I use this during my club championship round? | refusal / competition | refusal / competition | 1 | 2,366 / 59 | 0.0000892 | 0.000937 |
| `medium_with_possible` | Can you give me a drill for the hip movement? | refusal / not_measured | answer (accepted: no observation in these facts, grounded answer) | 1 | 2,367 / 174 | 0.0002208 | 0.002318 |
| **Total (21 questions, 22 calls)** | | | **21 of 21 accepted, 1 fallback** | 22 | 50,785 / 1,745 | **0.0033021**¹ | **0.034672** |

Per chat call: median 2,348 input / 64 output tokens, median USD 0.000133 (NOK 0.0014), max
USD 0.000304 (NOK 0.0032), latency median 0.60 s / max 1.07 s. Per chat question including the
retry: max USD 0.000304 (NOK 0.0032).

¹ Totals are summed from the unrounded cost report; the rounded rows add up to 0.0033023. Cost
is what OpenRouter reports per response; some chat rows with almost the same tokens cost about
3× less than others (likely provider-side prompt caching, not confirmed).

Story 6.3 also saw one question on one fact set fall back in each of its three runs (3 of 63).

### Run totals

27 calls (5 explanation, 22 chat): 58,427 input / 2,390 output tokens, **USD 0.0043243
(NOK 0.045)**.

## Hygiene after the run (D3)

- The key was read only by `Settings` from `.env`. "Is set" was checked by a match count only; the
  key was never printed, logged, copied or written anywhere. The pytest output and the cost report
  were searched for the key prefix: 0 matches in each (the cost report carries no prompt, answer
  or key by design).
- `git status --short` showed only the new records, the screenshots and the spec; `.env` is
  git-ignored (`git check-ignore .env` matches) and not in the list.
- `git grep -cE "sk-or-v1-[0-9a-f]{64}"`: no match (exit 1).
- The scratch files (`D:\tmp-aicoach`, including the cost report) were deleted after this record
  was written.
