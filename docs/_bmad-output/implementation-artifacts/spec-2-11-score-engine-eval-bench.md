---
title: 'Story 2.11: Score the engine with eval and bench'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: '6f7d19efda9c138a534c6fbae31bcd7a5e78ef92'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: [oversized]
deferred:
  - summary: >-
      No automated check pins MODELS_DIR=/app/models on the backend service in docker-compose.yml.
    evidence: |-
      Story 2.11 added the pin because the author's dev .env (env_file) set a host MODELS_DIR that broke the container eval run; only the manual container run in the ACs verifies it, and no test parses the compose file.
    location: >-
      docker-compose.yml:32
    severity: low
---

<intent-contract>

## Intent

**Problem:** The engine can analyse one clip, but nothing scores it against the labelled set (SM-1 to SM-6, FR-6 event tolerances) or measures its speed (NFR-1). Without a fixed harness the numbers would be measured differently every time, and not in the demo container (AD-24).

**Approach:** A pure `evaluation.py` module loads `eval/labels.yaml` (strict schema), runs `analyse()` on every clip of one split, scores the results into a typed report (pure function of labels + results, testable without clips) and renders it as text (and JSON on request). The CLI gains `eval --split tuning|evaluation [--json PATH] [--labels PATH] [--rules PATH]` and `bench <clip> --runs N [--rules PATH]`.

## Boundaries & Constraints

**Always:**
- **eval input:** `EVAL_DATA_DIR` from the process environment (never `.env`); unset or blank → stderr message naming `EVAL_DATA_DIR`, exit 2. Labels: `--labels`, else `eval/labels.yaml` relative to the working directory (container: `/app/eval/labels.yaml`). Rules: `--rules` → `RULES_PATH` → `config/rules.yaml` (same as `analyse`). Invalid rules/labels → exit 2. Only clips with `split == --split` are opened; the other split's files are never touched. Each clip runs `analyse()` into a fresh temp out-dir that is removed afterwards.
- **Missing clip / engine error:** a missing clip file is listed under "Missing" and a clip whose `analyse()` raises is listed under "Errors" (message only); the run continues and exits 1 at the end. Otherwise exit 0 whether or not targets are met.
- **Report header:** split, date (ISO, local), `rules_hash`, `pose_backend`, `EVENT_DETECTOR` (from `EngineConfig.from_env()`), `schema_version`, clip count (labelled clips of the split).
- **Per clip:** clip file, labelled faults (`clean` / `rejection`), outcome and band of each decided fault (active + possible_only, rule order), `main_finding`, event errors in frames (detected − labelled, signed) for address, top, impact.
- **Events (FR-6):** share of clips with |impact error| ≤ 1 and |top error| ≤ 2, as `x of n`, n = clips with labelled events that produced events; address error described only (median and max absolute error), leaving out clips labelled `address: 0` (takeaway before clip start).
- **SM-1:** per decided fault: `verified / labelled` (clips labelled with that fault, rejection results count as not detected); `possible` never counts (FR-9); target met when labelled ≥ 3 and verified × 3 ≥ labelled × 2; labelled < 3 → flagged "fewer than 3 clips" and not met.
- **SM-2:** clean clips (`faults: []`, no `expect`): `main_finding == "no_fault"` count; met when n ≥ 3 and hits × 3 ≥ n × 2.
- **SM-3:** outside-fault clips = labelled faults non-empty, no `expect`, and none of the decided faults among them (today: `short_backswing`, `under_plane` and `sway` clips). Met when n ≥ 2, no decided fault is verified on any of them and any observation's band is `low`; per clip the offending faults are named.
- **SM-4:** per `early_extension` clip: present/absent for fault verified, measurement `hip_toward_ball`, fault band, chain (3 links), key frames (the fault's `key_frames` events all in `key_frames`), drill, mobility; met when at least one clip is complete. The report notes that `explanation` is filled by the app (Epic 4), not the engine.
- **SM-5:** every verified decided fault across the split is correct if the clip is labelled with it; report correct/total for `high`, `medium`, `low`; tested only when high and low each have ≥ 3 → "pass" if high rate > low rate else "fail"; otherwise "counts only" (FR-7).
- **SM-6:** each `expect: rejection` clip: `main_finding == "cannot_analyse"`, ≥ 1 reason, every reason has a non-empty `guide_step`, no fault with outcome other than `absent`; met when n ≥ 1 and all pass.
- An SM with n = 0 prints "no clips" and is not met; every figure is printed as counts `x of n`.
- **`--json PATH`:** writes the same report (Pydantic model dump) to PATH; refused (exit 2) if PATH resolves to the rules or labels file.
- **bench:** `--runs` < 1 refused by argparse (exit 2). Runs `analyse()` N times, each into a fresh temp out-dir (removed afterwards), prints per run the wall time (s) and each `step_timings` entry, then the median wall time. Verdict from `clip.duration_ms`: ≤ 10 000 → limit 120 s, ≤ 15 000 → 180 s, longer → "no NFR-1 limit (clip longer than 15 s)"; a rejection (no `clip`) or undecodable clip → "no verdict (rejected)". Pass when median ≤ limit. Always prints: "Note: the app's measure adds the mock explanation step; this bench times analyse() only." Exit 0, 1 on engine error, 2 on bad rules.
- `evaluation.py` stays pure (import-linter contracts unchanged); text output goes through the CLI's UTF-8 writer.

**Never:**
- Never write `config/rules.yaml`, `eval/labels.yaml` or anything in `EVAL_DATA_DIR`; never change thresholds, labels, PRD/UX/architecture docs, `.env`, `sprint-status.yaml`.
- Never run `eval --split evaluation` during this story (no tuning, no peeking; Epic 8 runs it). Tests and verification use the tuning split or synthetic data only.
- No `tune` command (Story 2.12).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Happy eval | synthetic labels + results | header, per clip rows, Events, SM-1…SM-6 sections | exit 0 |
| No EVAL_DATA_DIR | env unset / blank | message naming `EVAL_DATA_DIR` | exit 2 |
| Missing clip | labelled file absent | listed under Missing, others scored | exit 1 |
| Engine error | `analyse()` raises on one clip | listed under Errors, others scored | exit 1 |
| Possible only | EE clip with outcome possible | not detected in SM-1 | — |
| < 3 clips | 2 labelled with a fault | "fewer than 3 clips", not met | — |
| SM-5 small | high 2, low 1 | "counts only" | — |
| SM-5 tested | high 3/3, low 1/3 | pass | — |
| Rejection clip | face-on rejected with reasons | SM-6 pass; with a fault → fail | — |
| Other split | tuning run | evaluation clips never opened | — |
| bench runs 0 | `--runs 0` | refused | exit 2 |
| bench 12 s clip | duration 12 000 ms | limit 180 s, pass/fail by median | — |
| --json onto labels | PATH = labels file | refused, file unchanged | exit 2 |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/cli.py` -- `_parser()` subcommands, `main()` (rules precedence + exit codes), `_write_stdout` UTF-8 writer; add `eval` and `bench`.
- `backend/engine/src/aicoach_engine/evaluation.py` -- **new**: `LabelClip`/`Labels` strict Pydantic schema (mirror of `tests/engine/test_labels.py` `Clip`/`Labels`: `extra="forbid"`, `events` required unless `expect: rejection`), `load_labels(path)` (raises `LabelsError`), `run_eval(split, labels, rules, data_dir) -> Report`, `score(split, entries, rules, header) -> Report` (pure), `render(report) -> str`; `bench(clip, rules, runs) -> BenchReport`, `render_bench`.
- `backend/engine/src/aicoach_engine/pipeline.py` -- `analyse(video_path, rules, out_dir, on_step=None)` (~line 146); reused as is.
- `backend/engine/src/aicoach_engine/config.py` -- `EngineConfig.from_env()` → `pose_backend`, `event_detector`.
- `backend/engine/src/aicoach_engine/result.py` -- `AnalysisResult`, `SCHEMA_VERSION`, `FaultItem.outcome/band/chain/drill/mobility`, `KeyFrame.event`, `ClipInfo.duration_ms`, `StepTiming`.
- `backend/engine/src/aicoach_engine/rules.py` -- `RuleTable.faults` (ordered; `.status` active/possible_only/reserve, `.key_frames`), `rules_hash`, `DEFAULT_RULES_PATH`, `RulesError`.
- `eval/labels.yaml` (read only) -- 9 tuning, 18 evaluation clips; `address: 0` = takeaway before clip start.
- `backend/tests/engine/conftest.py` -- `make_clip`, autouse `FakeEstimator`, `REPO_ROOT`, `RULES_PATH`.
- `backend/tests/engine/test_cli.py` -- `_isolated` fixture pattern, `_main` helper.
- `backend/tests/engine/test_measures_models.py` -- pattern for EVAL_DATA_DIR-gated real-model tests (`monkeypatch.setattr(pipeline, "create_estimator", pose.create_estimator)`).
- `backend/tests/conftest.py` -- `pytest_collection_modifyitems` marker gates; add the `eval` gate.
- `backend/pyproject.toml` -- pytest `markers`; add `eval`.
- `docs/_bmad-output/planning-artifacts/architecture/.../setup-guide.md` §7 -- the commands (read only).

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/evaluation.py` -- new module per Boundaries, module docstring.
- `backend/engine/src/aicoach_engine/cli.py` -- `eval` and `bench` subcommands, docstring with exit codes.
- `backend/pyproject.toml` -- marker `eval: runs the tuning split (needs EVAL_DATA_DIR and MODELS_DIR)`.
- `backend/tests/conftest.py` -- skip `eval` items unless EVAL_DATA_DIR is set and the model file is present.
- `backend/tests/engine/test_evaluation.py` -- new, no clips: labels schema, every SM rule and the matrix rows with synthetic `AnalysisResult`s (built via a helper) and synthetic labels; render contains header fields and sections; JSON round-trip.
- `backend/tests/engine/test_cli.py` (or new `test_cli_eval.py`) -- eval: unset/blank EVAL_DATA_DIR exit 2; synthetic EVAL_DATA_DIR with `make_clip` clips + tmp labels: only the chosen split's clips analysed (monkeypatched `analyse` records paths), missing clip → exit 1, `--json` written and refused onto labels/rules, rules/labels bytes unchanged; bench: `--runs 0` exit 2, `--runs 3` with a synthetic clip prints 3 runs, median, verdict and the note; limits per duration (unit test on the verdict function).
- `backend/tests/engine/test_eval_models.py` -- `@pytest.mark.eval`: runs `run_eval("tuning", …)` with the real model on `EVAL_DATA_DIR`; asserts header, 9 clips, no missing/errors, no evaluation clip opened.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest` runs in `backend/`, then all tests pass (only env-gated tests skip) and `uv run lint-imports` keeps both contracts.
- Given `EVAL_DATA_DIR` and `MODELS_DIR`, when `uv run pytest -m eval` runs, then the tuning split runs and passes; without them it skips.
- Given `EVAL_DATA_DIR` and the model, when `aicoach-engine eval --split tuning --json <scratch>/r.json` runs on the host, then it prints the full report for 9 clips, writes the JSON and exits 0, and `git status` shows `config/rules.yaml` and `eval/labels.yaml` unchanged.
- Given the backend image, when `docker compose run --rm -v "<EVAL_DATA_DIR>:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split tuning` runs, then the report is produced inside the container (recorded in the Auto Run Result).
- Given a tuning clip, when `aicoach-engine bench <clip> --runs 5` runs, then it prints five runs, the median and a pass/fail verdict against the clip's limit.

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 30 findings — high 0, medium 0, low 25, false 5, maybe-false 0
- findings:
  - `[low]` `reject` (blind) unhashable YAML key raises TypeError, not LabelsError — needs a hand-written `? [a, b]` key in the committed labels file; the fix adds a guard branch; nobody meets this in everyday use.
  - `[low]` `patch` (blind) drive-qualified `clip_file` (`C:/x.mov`) escapes EVAL_DATA_DIR on Windows — `_clip_file` now rejects any `:`; two test cases added.
  - `[low]` `patch` (blind) events figure leaves failed clips out of n while the docstring said they count as not passed — the spec defines n as clips with detected events; docstring reworded and the line now reads "x of n clips with detected events".
  - `[low]` `reject` (blind) `Report.complete` is not in the JSON — `missing` and `errors` are in the JSON, so a reader can derive it; adds public surface.
  - `[low]` `reject` (blind) bench maps EngineConfigError to exit 1, eval to 2 — bench follows `analyse` (engine error = 1) as the spec says; eval reads the config up front for its header.
  - `[low]` `reject` (blind) EVAL_DATA_DIR that is not a folder — every clip is listed under Missing and the run exits 1, which already signals the mistake clearly; the guard adds a branch.
  - `[low]` `reject` (blind) `--json` could land inside EVAL_DATA_DIR — needs the user to point it there, and the container mount is read-only; the guard adds complexity.
  - `[false]` `reject` (blind) bench has no warm-up run — `analyse()` creates its estimator on every call, as the app's worker does per analysis, so a cold model load is part of what NFR-1 measures.
  - `[low]` `reject` (blind) SM-4 silently incomplete if `early_extension` were missing from the rule table — the active rule table always holds it (D6, Story 2.2); unreachable in practice.
  - `[low]` `reject` (blind) labels schema duplicated in `test_labels.py` — a recorded design decision (Design Notes); the Story 2.3 test stays unchanged.
  - `[low]` `patch` (blind) no tests for the `--json` write failure and invalid engine config exits — same root as the two verification-gap rows; tests added.
  - `[low]` `patch` (blind) tautological hash needle in `test_render_has_header_and_sections` — now asserts `rules.rules_hash in text`.
  - `[low]` `patch` (blind) `test_eval_models.py` hard-codes 9 clips — uses `len(tuning)` now.
  - `[false]` `reject` (blind) compose gives the container no access to the eval inputs — `./eval:/app/eval:ro` is already mounted and the AC command adds the clip volume; the container run produced the report.
  - `[low]` `reject` (blind) `on_clip` announces missing clips as "analysing"; `clip_count` passed separately to `score` — cosmetic progress text on stderr; `run_eval` builds both from the same split.
  - `[low]` `patch` (edge) drive-prefixed `clip_file` — same as the blind row.
  - `[low]` `reject` (edge) unhashable key — same as the blind row.
  - `[low]` `patch` (edge) empty `loc` gives "labels.yaml: : ..." — now `<root>`; test added.
  - `[low]` `patch` (edge) event-tolerance denominator — same as the blind row.
  - `[low]` `reject` (edge) missing model / pose backend error shows as per-clip errors with exit 1, not 2 — each error names the cause in plain words (seen in the first container run); exit 1 = incomplete run, as specified.
  - `[low]` `reject` (edge) `--json ""` writes nothing and exits 0 — an empty path is not a realistic call; the guard adds a branch.
  - `[low]` `reject` (edge) a host EVAL_DATA_DIR from `.env` could reach the container without `-e` — the documented command always passes `-e EVAL_DATA_DIR=/eval-data`; without it every clip is listed missing (exit 1), not silently wrong.
  - `[low]` `patch` (edge) `test_eval_models.py` does not strip EVAL_DATA_DIR — now `.strip()`.
  - `[false]` `reject` (edge, claim) bench gives no verdict for tuning clips over 15 s — every tuning clip is under 15 s (IMG_3373: 1.70 s; verdict printed).
  - `[low]` `patch` (verification-gap) eval with an invalid engine environment untested — `test_eval_bad_engine_env_exits_2` added.
  - `[low]` `patch` (verification-gap) failed `--json` write untested — `test_eval_json_write_failure_exits_1` added.
  - `[low]` `patch` (verification-gap) overall `SM1.met` never shown True — `test_sm1_all_faults_met` added.
  - `[low]` `defer` (verification-gap) the compose `MODELS_DIR` pin has no automated check — recorded in `deferred`; the manual container run verifies it.
  - `[false]` `reject` (verification-gap, other) SM-3's non-low observation check is dead code — the spec asks for it; no bad outcome.
  - `[false]` `reject` (intent-alignment) the container run (AC3) is configured but not exercised — it was run in this story's verification (report produced in the container, results below); the audit is otherwise descriptive and its open readings match the spec's recorded choices.

## Design Notes

- **SM-3 set (gap, conservative reading):** "outside the three" is read as any labelled fault that is not one of the decided faults, so sway clips are included alongside `short_backswing`/`under_plane`. This is the stricter test: a sway swing must not be reported as one of the three either.
- **SM-1 denominator:** a rejected labelled-fault clip counts as not detected (it gets no verdict), so rejections cannot inflate detection.
- **Labels schema in the engine:** the CLI needs strict label parsing at runtime; `test_labels.py` keeps its own validator (Story 2.3) and is not changed.
- **Exit code:** targets not met is still exit 0 — the report is the product; exit 1 only signals an incomplete run.
- Engine/eval-only story: no browser check (D12).
- **Missing / errored clips in the SMs (gap, conservative reading):** a clip with no result counts as not detected (SM-1), not `no_fault` (SM-2), failed with "no result" (SM-3, SM-6) and incomplete (SM-4); it is left out of the event figures and SM-5. Such a run exits 1 anyway, so the figures are never read as final.
- **bench "rejected" (gap):** any result with `main_finding == "cannot_analyse"` (not only a missing `clip`) gets "no verdict (rejected)": timing a rejected clip says nothing about NFR-1.
- **Small additions:** `EngineConfigError` (bad `POSE_BACKEND`/`EVENT_DETECTOR`) is exit 2 like other bad configuration; a failed `--json` write is exit 1 (the report was still printed); the labels loader also refuses duplicate keys and a `clip_file` listed twice (it would be scored twice). `test_rules.py::test_no_other_engine_module_reads_the_rule_file` now exempts `evaluation.py` from the `yaml` needles (it parses the labels file), as it already did for `models.py`; `rules.yaml` stays forbidden there.

## Verification

**Commands:**
- `cd backend && uv run pytest` -- expected: green.
- `cd backend && uv run lint-imports` -- expected: 2 contracts kept.
- `cd backend && MODELS_DIR="../eval/spike/.models" EVAL_DATA_DIR="D:/IBE160 Prog m KI/AIcoach-eval-data" uv run pytest -m eval` -- expected: green (tuning split).
- `cd backend && MODELS_DIR="../eval/spike/.models" EVAL_DATA_DIR="D:/IBE160 Prog m KI/AIcoach-eval-data" uv run aicoach-engine eval --split tuning --rules ../config/rules.yaml --labels ../eval/labels.yaml --json <scratch>/tuning.json` -- expected: exit 0, 9 clips.
- `cd backend && MODELS_DIR="../eval/spike/.models" uv run aicoach-engine bench "D:/IBE160 Prog m KI/AIcoach-eval-data/tuning/ren/IMG_3373.MOV" --runs 5 --rules ../config/rules.yaml` -- expected: 5 runs, median, verdict.
- `docker compose build backend` then the container eval command from the ACs -- expected: report printed inside the container.

## Auto Run Result

Implemented on 2026-12-01 on the Windows dev laptop (i7-4770, 16 GB). The implementation subagent ran out of memory once, because it started the real-model eval, the bench and the Docker build at the same time. Those checks were then run here one at a time.

**Summary:**

`aicoach-engine eval --split tuning|evaluation [--json PATH] [--labels PATH] [--rules PATH]`:
- Loads `eval/labels.yaml` with a strict schema and runs `analyse()` on every clip of the chosen split only, each in a fresh temp folder.
- Prints a report with:
  - a header: split, date, rules_hash, pose_backend, EVENT_DETECTOR, schema_version and clip count;
  - one row per clip;
  - lists of missing clips and engine errors;
  - the FR-6 event tolerances;
  - SM-1 to SM-6, as `x of n` counts.
- A missing clip or an engine error is listed and the run goes on; the run then exits 1.
- It exits 2 when EVAL_DATA_DIR is unset, or when the rules, labels or engine environment are invalid.
- `--json` is refused if it points at the rule or labels file.

`aicoach-engine bench <clip> --runs N` (N >= 1):
- Prints each run's wall time and step timings, then the median.
- Gives the NFR-1 verdict: limit 120 s for a clip up to 10 s, 180 s up to 15 s.
- Prints the note that the app's measure adds the mock explanation step.

Scoring is a pure function, tested with synthetic results. `pytest -m eval` runs the tuning split when EVAL_DATA_DIR and the model are present, and skips otherwise.

**Files changed:**
- `backend/engine/src/aicoach_engine/evaluation.py` (new): labels schema and loader, `run_eval`, `score`, `render`, `bench`, `bench_verdict`, `render_bench`.
- `backend/engine/src/aicoach_engine/cli.py`: the `eval` and `bench` subcommands and their exit codes.
- `backend/pyproject.toml`: the `eval` marker.
- `backend/tests/conftest.py`: the gate for the `eval` marker.
- `docker-compose.yml`: `MODELS_DIR: /app/models` pinned on the backend service. The author's dev `.env` (loaded through `env_file`) set a host path that made every clip fail in the container.
- Tests:
  - `test_evaluation.py`, `test_cli_eval.py`, `test_eval_models.py` (new);
  - `test_rules.py`: exempts `evaluation.py` from the yaml needle.

**Review findings:** 30 rows: high 0, medium 0, low 25, false 5.
- Patched 13 rows, grouped into 9 entries, all low:
  - drive-letter `clip_file`;
  - the events-denominator wording;
  - the `<root>` error location;
  - a tautological assertion;
  - robustness of the eval-models test;
  - three new tests (bad engine environment, failed `--json` write, SM-1 met overall).
- Deferred 1: the compose MODELS_DIR pin has no automated check.
- Rejected 16, each with its reason in the Review Triage Log.

**Follow-up review recommendation:** false. Patched counts: high 0, medium 0, low 9 entries.

**Verification:**

Unit and real-model checks:
- `uv run pytest` (backend), after the patches: 602 passed, 23 skipped (env-gated).
- `uv run lint-imports`: 2 contracts kept.
- `pytest -m eval` (MODELS_DIR=../eval/spike/.models, EVAL_DATA_DIR set): 1 passed in 271 s on the tuning split. This ran before the review patches, which changed only label validation, report wording and tests.

Host eval: `aicoach-engine eval --split tuning --json <scratch>/tuning.json` exits 0 with 9 clips and writes the JSON. `config/rules.yaml` and `eval/labels.yaml` are unchanged. Tuning-set numbers (rules_hash 587cfa8e…, mediapipe, wrist):
- **Events:** impact within ±1 and top within ±2 on 0 of 9 clips.
  - Impact is detected 1–4 frames early on every clip.
  - Top is within ±2 on 7 of 9.
  - Address: median |error| 15 frames, max 26.
- **SM-1:** early_extension 1 of 2, loss_of_posture 2 of 2, over_the_top 2 of 2. All three are flagged "fewer than 3 clips", because the tuning set has 2 per fault.
- **SM-2:** 0 of 1. The clean clip IMG_3373 is reported as verified loss_of_posture.
- **SM-3:** 0 of 2. Both sway clips are reported as verified loss_of_posture.
- **SM-4:** 1 of 2 complete, met. IMG_3359 is complete; on IMG_3362 early_extension is only possible.
- **SM-5:** high 0 of 5 correct, medium 3 of 3, low 2 of 4 → "fail".
- **SM-6:** the tuning split has no rejection clips.

Bench: `aicoach-engine bench tuning/ren/IMG_3373.MOV --runs 5`:
- Runs: 26.86, 27.71, 26.33, 31.45 and 25.59 s (pose about 21–27 s, events about 5 s).
- Median 26.86 s for a 1.70 s clip → pass against 120 s.
- The note is printed.

Container: `docker compose build backend` passes. Then `docker compose run --rm -v "<EVAL_DATA_DIR>:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split tuning` was run twice:
- **First run:** all 9 clips failed, because a host MODELS_DIR from `.env` was used. This led to the compose fix.
- **Second run:** the report was produced inside the container. It exits 1 because the engine raised on IMG_3365 (`body unit: body height unreadable at frame 32: l_ankle visibility 0.49 < 0.5`).
- **Container numbers** (the ones that count, AD-24):
  - Events: 0 of 8.
  - SM-1: early_extension 1 of 2, loss_of_posture 1 of 2, over_the_top 2 of 2.
  - SM-2: 0 of 1.
  - SM-3: 0 of 2.
  - SM-4: 1 of 2, met.
  - SM-5: high 0 of 5, medium 2 of 2, low 2 of 4 → fail.
  - SM-6: no clips.
- The db service the run started was stopped afterwards with `docker compose stop`.

Other checks:
- The evaluation split was never run; that is Epic 8. EVAL_DATA_DIR was only read.
- Matrix audit: every row is covered by a test that ran and passed (`test_evaluation.py`, `test_cli_eval.py`).
- Browser check: skipped. This is an engine/eval-only story (D12).

**Residual risks (inputs for Story 2.12, tuning split only):**
- Impact is detected 1–4 frames before the labelled impact on every tuning clip, so the FR-6 event targets are not met.
- loss_of_posture is reported as verified on the clean clip and on both sway clips. Its "high" band is wrong on 5 of 5.
- MediaPipe output differs slightly between linux/amd64 and Windows: IMG_3365 fails the 0.5 ankle-visibility cut-off in the container only.
- The compose MODELS_DIR pin has no automated check (deferred).

**Manual checks pending:** none for this story.
