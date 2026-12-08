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
deferred: []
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
