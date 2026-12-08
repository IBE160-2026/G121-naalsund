---
title: 'Story 8.5: Measure speed on the target laptop and check grounding against the real model'
type: 'chore'
created: '2026-12-08'
status: 'done'
baseline_revision: '0cdcd53341875f983ce2f81942bf668ce49564b5'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-8-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      samples/README.md lists speed-15s.mp4 as over the top with a low band; the app upload in this story showed over the top with "confidence: medium".
    evidence: |-
      Recorded in docs/evaluation/speed-bench-2026-12-08.md (Notes) and the 8-5 screenshot 02; samples/README.md L30 says low. Pre-existing sample documentation from Stories 8.1/8.4, not changed by this story; settle by running aicoach-engine analyse on samples/speed-15s.mp4 and comparing the band.
    location: >-
      samples/README.md:30
    severity: low
---

<intent-contract>

## Intent

**Problem:** The course report has no measured NFR-1 speed on the target laptop and no record of SM-7 / SM-13 grounding against the real model, so SM-8, SM-7 and SM-13 have no evidence for the Story 8.6 results table.

**Approach:** On this laptop (the target laptop, 16 GB RAM, Windows 10), run the engine bench (5 runs) in the backend container on `samples/speed-10s.mp4` and `samples/speed-15s.mp4`, cross-check with one upload of each through the running app in mock mode, run the mock grounding suites in the full `uv run pytest`, run the opt-in `pytest -m llm` SM-7 + SM-13 suites against `google/gemini-2.5-flash-lite`, and write two records under `docs/evaluation/`. No product code changes are expected.

## Boundaries & Constraints

**Always:**
- Bench with nothing else heavy running: stop the dev stack first; memory-heavy jobs strictly one at a time (bench → app upload → full pytest → llm suites).
- Record the numbers verbatim (bench stdout saved as-is) with CPU, RAM, OS, `pose_backend` and the full commit hash of `HEAD` at measurement time; a miss is recorded as "not met" with the numbers.
- The app cross-check runs with `LLM_MODE=mock` via a compose override file outside the repo (`D:\tmp-aicoach\override-mock.yml`, `services.backend.environment.LLM_MODE: mock`); `.env` is not edited.
- D3: `OPENROUTER_API_KEY` is only read by `Settings` from `.env`; never printed, logged, copied or written anywhere. Check "is set" only by a match count. After the run `git status` shows no `.env` and `git grep -E "sk-or-v1-[0-9a-f]{64}"` finds nothing (print only the count).
- All scratch files under `D:\tmp-aicoach` (deleted at the end). `EVAL_DATA_DIR` untouched (D5).
- Docker: `docker compose stop` only, `run --rm` for one-off bench containers; never `down -v`, never delete images/volumes/containers (D8).
- If the compose backend's startup catch-up marks the older dev analyses `failed`, set exactly those rows back to their previous status (`pending`/`queued` as before) — snapshot `id,status` of `analyses` before starting the compose backend.

**Never:**
- Change any threshold, rule status, the bench limits or evaluation results to make a number pass.
- Edit `docs/prd/`, UX docs, brief or research; edit `.env` (no appends needed).
- Re-run the evaluation split.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Bench within limit | median ≤ 120 s (10 s clip) / ≤ 180 s (15 s clip) | "pass" with median, per-run times and step timings | — |
| Bench miss | median above limit | record "not met" with the numbers | no threshold change |
| Real model run | key set (count = 1), `OPENROUTER_MODEL` set | pass/fail per fixed input, model, tokens, USD and NOK per call | a failing fixture is recorded as fail, not retried away |
| No key | count = 0 | "pending: needs OPENROUTER_API_KEY" / "mock mode only; real model not run" | not a failure (D2/D3) |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/evaluation.py` -- `bench` (~L807), `bench_verdict` (L790: ≤10 s → 120 s, ≤15 s → 180 s), `render_bench` (L832), `BENCH_NOTE` (L78: bench excludes the mock explanation). Read only.
- `backend/engine/src/aicoach_engine/cli.py` -- `aicoach-engine bench <clip> --runs N`; prints no `pose_backend`. `backend/engine/src/aicoach_engine/config.py` L34: `POSE_BACKEND` empty → `mediapipe` (`.env` has `POSE_BACKEND=` empty).
- `docker-compose.yml` -- backend `env_file: .env`, mounts `./samples:/app/samples:ro`; `APP_ENV=demo`; `LLM_MODE` comes only from `.env` (`auto`, key set → real mode), hence the override file for mock.
- `backend/app/modules/swings/analysis/worker.py` L343–L372, L428 -- `finished_at`, `total_ms`, the `explanation` step timing appended to `step_timings`. `backend/app/modules/swings/analysis/schemas.py` L48–49 -- `started_at` / `finished_at` in the analysis API response.
- `backend/tests/coach/test_grounding_sm7.py`, `test_chat_sm13.py` (mock parts) -- SM-7/SM-13 in a plain `uv run pytest`.
- `backend/tests/coach/test_llm_real.py`, `test_chat_sm13.py` (`llm` marker) + `backend/tests/coach/conftest.py` (`LLM_COST_REPORT` JSON-lines per `event=llm_call`) -- the real-model suites; gated in `backend/tests/conftest.py` L48–L91.
- `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/decision-oq2-language-model.md` -- Story 6.3 measured cost (reference values; 4 of 5 SM-7 fixtures passed then; the no-fault fixture flakes).
- `samples/README.md` L29–30 -- speed-10s 10.00 s (`no_fault`), speed-15s 14.51 s (OTT verified low).
- `docs/evaluation/` -- existing 8.4 records (format reference: `eval-evaluation-2026-12-08.run.md`).

## Tasks & Acceptance

**Execution:**
1. Preflight: `docker compose stop`; `docker compose build backend frontend` (cached); record `git rev-parse HEAD`, CPU (`Get-CimInstance Win32_Processor`), RAM, OS (`Get-CimInstance Win32_OperatingSystem`), Docker Desktop memory (`docker info`).
2. Bench (alone): `docker compose run --rm backend aicoach-engine bench /app/samples/speed-10s.mp4 --runs 5`, then the same for `speed-15s.mp4`; save stdout to `D:\tmp-aicoach\bench-*.txt` (Git Bash, UTF-8). Then `docker compose stop`.
3. App cross-check (D12 browser check): snapshot `analyses (id,status)`; `docker compose -f docker-compose.yml -f D:\tmp-aicoach\override-mock.yml up -d`; with `playwright-cli -s=8-5` at `http://localhost:8080`: sign up (consent ticked), New swing, upload `samples/speed-10s.mp4`, wait for the result, confirm "Mock mode"; again for `speed-15s.mp4`; read `started_at`/`finished_at`/`step_timings` from `GET /api/analyses/{id}` (or the DB); 1–3 screenshots to `docs/_bmad-output/implementation-artifacts/screenshots/8-5/`; delete the test account (`DELETE /api/me`); restore any dev rows flipped to `failed`; `docker compose stop`.
4. `cd backend; uv run pytest` in the background (~20 min, nothing else heavy); record pass counts and that the SM-7/SM-13 mock tests passed.
5. Real model: key count check; `cd backend; $env:LLM_COST_REPORT='D:\tmp-aicoach\llm-cost.jsonl'; uv run pytest -m llm tests/coach/test_llm_real.py tests/coach/test_chat_sm13.py -q -rA` once; aggregate per-call tokens, `cost_usd`, `cost_nok` from the JSONL (never the key).
6. `docs/evaluation/speed-bench-2026-12-08.md` -- machine, commit, `pose_backend`, command, verbatim bench output for both clips, median vs limit (pass / not met), app span `finished_at − started_at` + step timings next to the medians, and a note on the difference (explanation step, scheduling).
7. `docs/evaluation/grounding-sm7-sm13-2026-12-08.md` -- mock results (SM-7, SM-13 under `uv run pytest`), real-model results per fixed input (pass/fail), model, tokens, USD/NOK per call and totals, `FEATURE_CHAT=true` so SM-13 applies, the post-run hygiene checks.
8. `docs/evaluation/` -- no README index exists; none added. `implementation-artifacts/manual-checks.md` -- add a line only if something stayed manual.

**Acceptance Criteria:**
- Given the target laptop with images built and no other load, when the bench runs 5 times per speed clip, then `speed-bench-2026-12-08.md` holds each median with CPU, RAM, OS, `pose_backend` and the full commit hash, and the 10 s / 15 s verdicts against 120 s / 180 s (a miss recorded as "not met").
- Given one mock-mode upload of each speed clip through the app, when the record is written, then `finished_at − started_at` and the step timings appear next to the bench median.
- Given mock mode, when `uv run pytest` runs in `backend/`, then the SM-7 and SM-13 mock tests pass and the counts are recorded.
- Given the key in `.env` and `LLM_MODE=auto`, when the `llm` suites run, then pass/fail per fixed input, `OPENROUTER_MODEL`, tokens and cost per call (USD and NOK via `AI_USD_NOK`) are recorded; and afterwards `git status` shows no `.env` and the key regex matches no tracked file.

## Spec Change Log

- 2026-12-08: the mock override file also sets `services.proxy.environment.BACKEND_UPSTREAM: backend:8000` and `FRONTEND_UPSTREAM: frontend:3000`. The author's `.env` points the proxy at the host dev servers (`host.docker.internal:8000/3000`), which Compose interpolates into the proxy; without the override the app check on :8080 would not reach the Compose services. Still outside the repo; `.env` not edited.

## Review Triage Log

### 2026-12-08 — Review pass
- verdicts: 32 findings — high 0, medium 1, low 15, false 16, maybe-false 0
- findings:
  - `[false]` `[reject]` (verification-gap) spec status in-review contradicts the session log's "done" — the in-review status is the workflow's review state; finalize sets `done`, so log and spec agree after this pass.
  - `[low]` `[patch]` (verification-gap) budget percentages (26 % / 20 %) use the app span, not the bench median the verdict uses — speed record now gives 23 % / 19 % by bench median and the app-span figures in brackets.
  - `[false]` `[reject]` (intent) NFR-1 verdict taken from the bench, not the app span — the AC names the bench median as the recorded verdict and the app span as the cross-check.
  - `[false]` `[reject]` (intent) override file also re-pointed the proxy upstreams — it restores Compose's own defaults (`backend:8000`, `frontend:3000`), i.e. the shipped examiner configuration; disclosed in the change log and record.
  - `[false]` `[reject]` (intent) SM-7 scored on model output, not on what the player sees — SM-7/PRD measure the model's output against the check; the record explains the template fallback.
  - `[low]` `[patch]` (intent) SM-13 "pass" means the suite's tolerance rules, not every expected outcome — grouped with the Blind Hunter SM-13 row; record now breaks it down 18 / 2 / 1.
  - `[false]` `[reject]` (intent) key hygiene checks the key format, not the literal key — D8 prescribes exactly that regex; comparing the literal value would require handling the key (D3).
  - `[false]` `[reject]` (intent) tokens/cost from the test harness, not the app log — the harness records the app's own `event=llm_call` lines from `app/modules/coach/llm.py`.
  - `[false]` `[reject]` (intent) no tests added — the slice says no code changes expected; existing suites are the measurement.
  - `[false]` `[reject]` (intent) session logs and `issues.md` outside the slice — required by the repo's CLAUDE.md; the closed 6.1 item asked for the 6.3 measurement, which 6.3 did.
  - `[false]` `[reject]` (intent) spec status vs log inconsistency — duplicate of the first row; resolved by finalize.
  - `[low]` `[defer]` (intent) speed-15s band medium in the app vs low in `samples/README.md` — pre-existing sample documentation; deferred with what would settle it.
  - `[false]` `[reject]` (edge-case) log says done, spec says in-review — same as the first row.
  - `[low]` `[patch]` (edge-case) SM-13 USD total 0.0033021 vs rows summing to 0.0033023 — footnote: totals from the unrounded cost report.
  - `[low]` `[reject]` (edge-case) the fallback row merges 2 calls, no per-call split — the row states 2 calls; splitting needs the deleted scratch cost report (re-run), not worth it for a 2-call row.
  - `[low]` `[patch]` (edge-case) "same machine as Stories 8.4 and 8.6" while 8.6 has not run — now "the machine used for Story 8.4".
  - `[low]` `[patch]` (edge-case) "touches only the chat API files" understates (`models.py`, `repo.py`) — reworded to "only chat files (API, models.py, repo.py)".
  - `[low]` `[patch]` (edge-case) `LLM_TIMEOUT_SECONDS` value not recorded — now `LLM_TIMEOUT_SECONDS=20` (not secret).
  - `[false]` `[reject]` (blind) spec status contradicts the session log — same as the first row.
  - `[false]` `[reject]` (blind) `deferred: []` empty despite open points — this triage fills it (band mismatch); the SM-7 2/5 is a recorded result, tracked in issues.md for the author, not a defect of this change.
  - `[false]` `[reject]` (blind) "D8" used for two different things — `autonomous-build-decisions.md` D8 holds both the Docker no-delete rule and the `FEATURE_CHAT` 2026-12-08 decision.
  - `[medium]` `[patch]` (blind) SM-7 fixtures hand the model verified EE/LOP that the app no longer produces after 8.4, unmentioned — record now says so and what the fixtures still test.
  - `[low]` `[patch]` (blind) one run cannot support "run-to-run variation"; SM-7 status for the report unstated — record now says the cause is unconfirmed (provider not recorded) and SM-7 real model is "fail" for the course report.
  - `[low]` `[patch]` (blind) SM-13 summary hides one failed-check fallback and two accepted deviations — summary now 18 expected / 2 accepted deviations / 1 fallback.
  - `[low]` `[patch]` (blind) chat rows with similar tokens differ ~3× in cost, unexplained — footnote: cost is OpenRouter-reported; likely provider-side caching, not confirmed.
  - `[low]` `[patch]` (blind) total does not match the rows — duplicate of the edge-case total row; same footnote.
  - `[low]` `[reject]` (blind) raw bench/pytest/cost files deleted — the spec requires deleting scratch; bench stdout is in the record verbatim and the cost rows are tabulated; re-creating needs a re-run.
  - `[false]` `[reject]` (blind) 6.1 item closed without updating the decision note — 6.3 updated `decision-oq2-language-model.md` with its measurement, which is what the item asked; its 4/5 remains true for 6.3.
  - `[low]` `[patch]` (blind) i7-4770 is a desktop CPU, "target laptop" doubtful — record now states the machine is the one designated as target laptop by the decisions file and that the CPU is desktop-class.
  - `[false]` `[reject]` (blind) percentages wrong for the measure — duplicate of the verification-gap row (patched there); no separate harm.
  - `[false]` `[reject]` (blind) suite took 564 s vs ~20 min estimate; mock counts run separately — the estimate is not a claim of the record; the per-file counts are labelled as a separate run; no harm named.
  - `[low]` `[reject]` (blind) app span overhead (~3 s) not itemised — the record already says one upload cannot split it finer than "a few seconds"; itemising needs new instrumentation.

## Design Notes

- **Mock for the app check without touching `.env`.** Compose takes `LLM_MODE` from `.env` (`auto` + key = real). An override file outside the repo sets `LLM_MODE: mock` for the backend only; nothing in the tree changes.
- **Bench vs NFR-1 span.** The bench times `analyse()` only (no explanation, no DB); the app span adds the mock explanation step and worker bookkeeping. Both are recorded; the bench median is the NFR-1 verdict per the AC, the app span is the cross-check.
- **Real-model flake.** Story 6.3 saw one SM-7 no-fault fixture fail now and then. Run once and record what happened; a fail is a recorded result, not a reason to retry until green.

## Verification

**Commands:**
- `git -C G121-naalsund status --short` -- expected: only the new records/screenshots/spec before commit; no `.env`.
- `git grep -cE "sk-or-v1-[0-9a-f]{64}"` -- expected: no match (exit 1).
- `cd backend; uv run pytest` -- expected: all pass (models/eval/llm/pg-marked skips as configured).

**Browser check (D12):** compose stack with the mock override on `http://localhost:8080`; sign up, New swing, upload each speed clip, result shows "Mock mode" and the main finding; screenshots in `screenshots/8-5/`; `playwright-cli -s=8-5 close`.

**Verification result (2026-12-08):**
- Bench (5 runs each, `pose_backend` mediapipe, HEAD `0cdcd53341875f983ce2f81942bf668ce49564b5`): speed-10s median 27.16 s (limit 120 s, pass); speed-15s median 33.56 s (limit 180 s, pass). App span (mock): 31.54 s / 35.89 s. Record: `docs/evaluation/speed-bench-2026-12-08.md`.
- Full `uv run pytest`: 1902 passed, 54 skipped, 0 failed; SM-7 mock 85 passed, SM-13 mock 48 passed.
- Real model (`google/gemini-2.5-flash-lite`, one run): SM-7 2 of 5 fixed inputs pass (medium_fault, two_verified, no_fault_without_observation fail; recorded, not retried); SM-13 pass, 21 of 21 accepted with 1 fallback. Total USD 0.0043243 (NOK 0.045). Record: `docs/evaluation/grounding-sm7-sm13-2026-12-08.md`.
- Browser check (D12): both uploads reached "5 of 5" with "Mock mode"; speed-10s "No verified fault found", speed-15s over the top, "confidence: medium". Screenshots: [`01-speed-10s-result-mock.png`](screenshots/8-5/01-speed-10s-result-mock.png), [`02-speed-15s-result-mock.png`](screenshots/8-5/02-speed-15s-result-mock.png). Console: only the expected anonymous 401 on `/api/me` before sign-up. Test account deleted (204); the 47 dev `analyses` rows kept their status (none flipped to `failed`). `playwright-cli -s=8-5 close`, `docker compose stop`.
- Hygiene: `git status` shows no `.env`; `git grep -cE "sk-or-v1-[0-9a-f]{64}"` no match (exit 1); key prefix found 0 times in the pytest output and the cost report.
- Open point (not changed, no product change in this story): `samples/README.md` lists speed-15s as over the top, low band; the app showed medium band.

**Manual checks pending.** None added.

## Auto Run Result

- **Summary:** measured NFR-1 / SM-8 on the target laptop (bench, 5 runs each, `mediapipe`, HEAD `0cdcd53341875f983ce2f81942bf668ce49564b5`): speed-10s median 27.16 s (limit 120 s, pass), speed-15s median 33.56 s (limit 180 s, pass); app cross-check in mock mode 31.54 s / 35.89 s. Grounding: mock SM-7 (85) and SM-13 (48) pass inside the full `uv run pytest` (1902 passed, 54 skipped, 0 failed); real model `google/gemini-2.5-flash-lite`, one run: SM-7 **fail, 2 of 5** fixed inputs; SM-13 pass (21 of 21 accepted, 1 fallback); 27 calls, USD 0.0043 (NOK 0.045). No product code changed.
- **Files:**
  - `docs/evaluation/speed-bench-2026-12-08.md` -- bench record: machine, commit, `pose_backend`, verbatim bench output, app cross-check.
  - `docs/evaluation/grounding-sm7-sm13-2026-12-08.md` -- mock and real-model grounding record with tokens and cost per call.
  - `docs/_bmad-output/implementation-artifacts/screenshots/8-5/` -- 2 screenshots of the mock-mode results.
  - `.logs/christian-naalsund/…story-8-5…md`, `.logs/christian-naalsund/issues.md` -- session log (CLAUDE.md).
- **Review:** 32 findings; 12 patched in the two records (1 medium: SM-7 fixtures vs the 8.4 demotion; 11 low incl. duplicates), 1 deferred (speed-15s band low vs medium), 16 rejected as false and 3 low rejected (reasons in the triage log). Patches applied by the orchestrating run (docs only), not the implementation subagent.
- **Follow-up review recommended:** false (no high patched; one medium patched; docs-only wording).
- **Verification:** bench and app upload run alone; full `uv run pytest` green; `pytest -m llm` run once; browser check (D12) with `playwright-cli -s=8-5`: both uploads reached "5 of 5" with "Mock mode", console only the expected pre-sign-up 401; test account deleted; 47 dev analyses unchanged; `git grep -cE "sk-or-v1-[0-9a-f]{64}"` no match; `.env` not in `git status`; stack stopped with `docker compose stop`; `D:\tmp-aicoach` removed.
- **Residual risks:** SM-7 against the real model is a fail (2 of 5) for the 8.6 results table; the cause (model variation vs alias change) is unconfirmed from one run. The speed-15s band mismatch is deferred. The machine's CPU is desktop-class although it is the designated target laptop.
