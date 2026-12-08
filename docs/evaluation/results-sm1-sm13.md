# Results: SM-1 to SM-13 (hand-in, 2026-12-08)

One status per success metric from PRD §10 (pass, fail, not testable, not applicable or not built)
and a pointer to its evidence. SM-1 to SM-6 are from the one run of the held-back evaluation split
on 2026-12-08 (thresholds frozen, nothing tuned on it), counted before the FR-9 edit; every figure
is given as `x of n`. Hand-in commit: `bf91ef8352a476cbbb288861002ecf2e63371168`
([clean-run-2026-12-08.md](clean-run-2026-12-08.md)).

| SM | What it checks | Status | Result | Evidence |
|---|---|---|---|---|
| SM-1 | Detection: 2 of 3 per verified fault | **fail** | early extension 1 of 3, loss of posture 0 of 3, over the top 3 of 3. FR-9 fallback applied: early extension and loss of posture are now `possible_only`; over the top is the only fault the app verifies | [summary-sm1-sm6.md](summary-sm1-sm6.md#sm-1-detection-of-verified-faults) |
| SM-2 | Clean swings: "No verified fault found" on ≥ 2 of 3 | **pass** | 2 of 3 (the long clean clip gave over the top) | [summary-sm1-sm6.md](summary-sm1-sm6.md#sm-2-clean-swings) |
| SM-3 | No forced fit: on ≥ 2 clips with a fault outside the three, none of the three is verified (every such clip must pass) | **fail** | 3 of 4 (under plane read as over the top) | [summary-sm1-sm6.md](summary-sm1-sm6.md#sm-3-no-forced-fit) |
| SM-4 | A complete early-extension result on a clear clip (≥ 1) | **pass** | 1 of 3 complete (IMG_3360); explanation part from the 8.3 smoke test. Since the FR-9 edit early extension shows at most "possible" | [summary-sm1-sm6.md](summary-sm1-sm6.md#sm-4-a-complete-early-extension-result) |
| SM-5 | High-band faults right more often than low-band | **not testable** | high 0 of 0, medium 3 of 5, low 1 of 1 correct; fewer than 3 in high and in low, counts only | [summary-sm1-sm6.md](summary-sm1-sm6.md#sm-5-confidence-bands) |
| SM-6 | Face-on and out-of-frame clips each rejected with filming tips (both) | **pass** | 2 of 2 | [summary-sm1-sm6.md](summary-sm1-sm6.md#sm-6-rejections-with-filming-tips) |
| SM-7 | Grounded explanation | **fail** | real model (the status is the real-model run, 2 of 5) `google/gemini-2.5-flash-lite`, one run: 2 of 5 fixed inputs passed; mock mode pass (85 of 85). In the app a failing model explanation falls back to the template | [grounding-sm7-sm13-2026-12-08.md](grounding-sm7-sm13-2026-12-08.md) |
| SM-8 | Speed on the target laptop | **pass** | median of 5: 10 s clip 27.16 s (limit 120 s), 15 s clip 33.56 s (limit 180 s) | [speed-bench-2026-12-08.md](speed-bench-2026-12-08.md) |
| SM-9 | Isolation: no access to another player's data | **pass** | `backend/tests/test_isolation.py`: 29 passed in the full `uv run pytest` on the hand-in commit | [clean-run-2026-12-08.md](clean-run-2026-12-08.md#sm-9-and-sm-11-tests-by-name) |
| SM-10 | Examiner run: complete mock result following only the README | **pass** | fresh clone, unchanged `.env.example`, no-cache build: `ee-01.mp4` gave the README's "No verified fault found" result, `ott-01.mp4` the verified over the top result, both "Mock mode" (ott-01 after a page reload, see the record); smoke test passed. Rehearsal on the same laptop, not a never-built machine | [clean-run-2026-12-08.md](clean-run-2026-12-08.md) |
| SM-11 | Swing library retention | **pass** | `backend/tests/test_retention.py`: 5 passed in the full `uv run pytest` on the hand-in commit | [clean-run-2026-12-08.md](clean-run-2026-12-08.md#sm-9-and-sm-11-tests-by-name) |
| SM-12 | Comparison of two analyses (stretch) | **pass** | Off by default. Epic 7 was built and ships behind `FEATURE_HISTORY=false` (off by default): `backend/tests/history/test_history.py` (5 passed) and `test_compare.py` (33 passed) | [clean-run-2026-12-08.md](clean-run-2026-12-08.md#sm-9-and-sm-11-tests-by-name) |
| SM-13 | Grounded chat | **pass** | real model, one run: 21 of 21 questions accepted (1 fixed fallback refusal, within the allowed 3); mock mode 48 of 48. Chat ships (`FEATURE_CHAT=true`) | [grounding-sm7-sm13-2026-12-08.md](grounding-sm7-sm13-2026-12-08.md) |

SM-7 and SM-13 follow the PRD mode rule: a key was configured, so the status is the real-model run.
