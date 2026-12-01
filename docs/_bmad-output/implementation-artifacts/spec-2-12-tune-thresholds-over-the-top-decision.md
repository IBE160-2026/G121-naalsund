---
title: 'Story 2.12: Tune thresholds and decide over the top vs sway by 2026-12-01'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: '2276590f0725a900ea348eb978cda37e4636bda0'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: [oversized]
deferred: []
---

<intent-contract>

## Intent

**Problem:** The thresholds are still the patent starting values. On the tuning split (Story 2.11, container) loss of posture fires on the clean clip IMG_3373 (18.3° vs 10°) and on both sway clips, every high-band verdict is wrong (SM-5 high 0/5), SM-2 is 0/1 and SM-3 0/2; impact is detected 1–4 frames early on every clip (0/9 events in tolerance); and the container cannot measure IMG_3365 (body unit: l_ankle visibility 0.49 < 0.5). There is no `tune` tool, and the over the top checkpoint (OQ4) is not recorded.

**Approach:** (1) Add `aicoach-engine tune --split tuning [--fault KEY]` with a pose cache outside the repo, and make the rule tests independent of the tuned values. (2) Fix the two engine defects the tuning set shows (impact timing, body-unit visibility), tuned on the tuning split only. (3) Run tune in the backend container, change thresholds only in `config/rules.yaml` by the fixed selection rule below, and record the decision (report + memlog). Over the top stays `active`, sway stays `reserve` (D6).

## Boundaries & Constraints

**Always:**
- **tune CLI:** `tune --split tuning|evaluation [--fault KEY] [--labels PATH] [--rules PATH] [--cache DIR] [--report PATH]`. `--split evaluation` → stderr exactly `Tuning tools never read the evaluation split (AD-24)`, exit 2, before reading labels clips or `EVAL_DATA_DIR`. Every entry the tool is about to open is re-checked: one with `split != "tuning"` → same message, exit 2, no clip opened. `EVAL_DATA_DIR` unset/blank → exit 2 (as `eval`). Bad rules/labels/engine env → exit 2. `--fault` not a key of `rules.faults` → exit 2. `--report` onto the rules or labels file → exit 2. Missing clip / engine error → listed, run continues, exit 1; else 0.
- **Pose cache:** dir = `--cache` → `POSE_CACHE_DIR` → `<tempfile.gettempdir()>/aicoach-pose-cache`. Refused (exit 2) when it resolves inside a Git working tree (any ancestor of the resolved dir holding `.git`). One file per clip; key = SHA-256 of the clip bytes + `pose_backend` + model file SHA-256 (from the manifest) + `sys.platform`/`platform.machine()` + `POSE_LONG_SIDE` + a `CACHE_VERSION` constant. Stored: the ingest outcome needed downstream (fps, probe dims, rejection reason codes) and the **unsmoothed** full-rate window track (numpy `.npz`, no pickle). A hit never runs pose; a corrupt/unreadable entry is recomputed and overwritten.
- **Same code path as `analyse`:** refactor `pipeline` so the ingest + coarse pass + clip checks + full-rate window pose is one function (raw track out) used by both `analyse()` and `tune`; `analyse()` behaviour and its tests stay unchanged. Tune then smooths, runs the event detector, `measure_detailed` and `decide` on each clip.
- **Report (text, UTF-8, also to `--report PATH`):** header (split, date, `rules_hash`, `pose_backend`, `EVENT_DETECTOR`, cache dir, clip count). **Events:** per clip detected / labelled / signed error for address, top, impact, plus the median impact lag (labelled − detected) in ms and frames. **Per fault** (rule order, or only `--fault`; reserve faults marked "reserve: never reported, reference only"): status, direction, potential, fault; per clip: clip file, labels, value (`display`), outcome, band, and the raw band inputs (visibility value, margin value, lowest key-frame clarity); then at the current thresholds `detected x of n` (verified on clips labelled with the fault), `possible x of n`, `FP clean x of n`, `FP outside x of n` (outside = clips labelled with other faults only); then the grid.
- **Grid and selection rule (printed with the grid):** candidates for `fault` = the current value, every midpoint between consecutive distinct measured values, and one value past each extreme by a tenth of the value range; rounded to 3 decimals (`body_height_ratio`) or 0.1 (`deg`). Per candidate: detected, FP clean, FP outside, score = detected − (FP clean + FP outside). **Chosen** = highest score; ties → the current value if tied, else the candidate giving the fewest verified verdicts (highest for `above`, lowest for `below`). Mark `current` and `chosen`.
- **Engine fixes (tuning split only):** `adapters/wrist_events.py` impact = first track row whose `t_ms` ≥ t(lowest hand point) + `IMPACT_DELAY_MS` (clamped to the window's last row); `IMPACT_DELAY_MS` = the median impact lag in ms from the host tune Events section, rounded to a whole ms, comment "tuned on the tuning split only"; clarity stays computed at the lowest point. `measures.swing_for` reads the body unit with `min_visibility=MIN_JOINT_VISIBILITY` (0.3, the threshold every other joint uses).
- **Decision (rules.yaml):** for each `active` fault set `fault` = the chosen value from the **container** tune run and `potential` = half of it (same rounding); a fault whose chosen value is its current one stays unchanged. Over the top: if the chosen value detects ≥ 1 of 2, its tuning stands; if 0 of 2, rework the hand-path measurement on the tuning set only and record each attempt in the report. `confidence.cutoffs` re-checked for mediapipe: kept unless the container tune at the new thresholds shows a wrong verified fault rated high; then raise only the `high` cut-off of the component that rated it, to just above that clip's value, and record it. Keep the header comment (addendum §B, Acushnet, `in × 2.54 / 175`) and add a dated tuning line; per-row comments name the tuned value's source.
- **Commits:** (1) tune tool + pipeline refactor + tests + threshold-independent rule tests; (2) engine fixes + tests; (3) decision = only `config/rules.yaml`, `eval/reports/*`, the architecture `.memlog.md`; (4) spec / manual-checks bookkeeping.

**Never:**
- Never run `eval --split evaluation` or `tune` on evaluation clips; never open `EVAL_DATA_DIR/evaluering`; never write `EVAL_DATA_DIR`, `eval/labels.yaml`, `.env`, `sprint-status.yaml`, PRD/UX/brief/research.
- Tools never write `config/rules.yaml` (the human/agent edits it); no cache inside the repo; no clips or frames in `eval/reports/`.
- No change to measurement definitions (epics.md table) except the over-the-top rework above; no status swap; no `possible_only` fallback (Epic 8).

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Refuse evaluation | `tune --split evaluation` | exact AD-24 message, no clip/labels read (spy) | exit 2 |
| Evaluation entry leaks | patched selection returns an evaluation entry | same message, `analyse`/pose never called | exit 2 |
| No EVAL_DATA_DIR | unset / blank | message naming it | exit 2 |
| Unknown fault | `--fault nope` | message | exit 2 |
| Cache in repo | `--cache` inside a dir with `.git` | refused | exit 2 |
| Cache hit | second run, same clip | pose not called (counter) and same report | exit 0 |
| Corrupt cache | garbage file under the key | recomputed, overwritten | exit 0 |
| Rejected clip | clip checks fail | listed as rejected with reasons, not in grids | exit 0 |
| Missing clip | labelled file absent | listed under Missing | exit 1 |
| Grid | synthetic values | midpoints, extremes, scores, `chosen` by rule incl. tie → current, tie → fewest verdicts, `below` direction | — |
| Report onto rules | `--report` = rules path | refused, file unchanged | exit 2 |
| Impact delay | synthetic track, lowest at row k | impact row = first t ≥ t_k + delay; clamped at end | — |
| Body unit | ankle vis 0.45 at address | measured; 0.2 → MeasurementError | — |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/cli.py` -- `_parser()`, `_eval()` (pattern for EVAL_DATA_DIR / rules / labels / `--json` guard / exit codes), `_write_stdout`; add `tune` and its docstring lines.
- `backend/engine/src/aicoach_engine/pipeline.py` -- `_pose_pass` (smooths; split raw vs smoothed), `analyse()` lines ~146–200 (ingest → coarse → `find_swings` → `clip_checks` → `swing_window` → full-rate pass): extract into one public function returning probe, fps, reasons, checks, raw window track.
- `backend/engine/src/aicoach_engine/evaluation.py` -- `load_labels`, `LabelClip`, `_clip_file` path guard, `make_header`, render conventions (`x of n`); reuse, do not duplicate the labels schema.
- `backend/engine/src/aicoach_engine/tuning.py` -- **new**, pure like `evaluation.py` (no app imports): cache, per-clip measurement, grid, selection rule, render.
- `backend/engine/src/aicoach_engine/pose.py` -- `PixelTrack` (xy, visibility, frame_index, t_ms, fps), `smooth`, `to_px`, `body_height_px(track, frame, min_visibility=0.5)`.
- `backend/engine/src/aicoach_engine/models.py` -- manifest entry SHA-256 for the cache key; `config.py` `EngineConfig.from_env()`.
- `backend/engine/src/aicoach_engine/adapters/wrist_events.py` -- `WristEventDetector.detect`: `impact = j0 + argmin(h[j0:j1])`.
- `backend/engine/src/aicoach_engine/measures.py` -- `swing_for` (`body_height_px(track, frames["address"])`), `MIN_JOINT_VISIBILITY = 0.3`, `measure_detailed`.
- `backend/engine/src/aicoach_engine/confidence.py` -- `components`, `margin`, `rate`; `decide.py` `decide(...)`.
- `config/rules.yaml` -- thresholds (EE 0.044/0.087, LoP 5/10, OTT 0.022/0.044, sway 0/-3), `confidence.cutoffs`; mounted read-only into the container at `/app/config`.
- `backend/tests/engine/test_rules.py:70` (`test_fault_statuses_thresholds_directions_units` pins values), `test_decide.py:79-88`, `test_confidence.py:103`, `test_analyse.py:222`, `test_result.py:63` -- tests that read thresholds from the committed rules; make them use a pinned fixture rule table or invariants (direction-consistent ordering, `potential` = half `fault` for active rows, values > 0 for `above`).
- `backend/tests/engine/test_cli_eval.py`, `conftest.py` (`make_clip`, autouse `FakeEstimator`, `_isolated`) -- patterns for CLI tests with synthetic clips.
- `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/.memlog.md` -- append one `(decision)` line.
- Scratch exploration (host, pre-fix, same pose as the cache): impact lag 1–4 frames (median 2.5); hand_path_over_top OTT 0.069 / 0.092, all others ≤ 0.040; posture_angle_change LoP 11.4 / 15.5 below clean 18.3 and sway 20.5 / 28.3 (the measure does not separate on this set).

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/pipeline.py` -- extract the window-pose function; `analyse()` uses it.
- `backend/engine/src/aicoach_engine/tuning.py` -- new module per Boundaries.
- `backend/engine/src/aicoach_engine/cli.py` -- `tune` subcommand.
- `backend/tests/engine/test_tuning.py`, `test_cli_tune.py` -- new; every matrix row, synthetic clips/tracks only (no real clip, no model).
- `backend/tests/engine/test_rules.py`, `test_decide.py`, `test_confidence.py`, `test_analyse.py`, `test_result.py` -- remove dependence on the tuned values (commit 1).
- `backend/engine/src/aicoach_engine/adapters/wrist_events.py`, `measures.py` + `test_events.py` / `test_measures*.py` -- engine fixes and their tests (commit 2).
- `config/rules.yaml`, `eval/reports/2026-12-01-tune-tuning.txt` (container tune at the final rules, with any OTT rework attempts), `eval/reports/2026-12-01-eval-tuning-before.txt` and `-after.txt` (container eval), memlog line -- the decision (commit 3).
- `docs/_bmad-output/implementation-artifacts/manual-checks.md` -- add any manual check.

**Acceptance Criteria:**
- Given `uv run pytest` and `uv run lint-imports` in `backend/`, then all pass (env-gated skips only), both contracts kept.
- Given the container (`docker compose build backend`, then `docker compose run --rm -v "<EVAL_DATA_DIR>:/eval-data:ro" -v "<cache dir outside repo>:/pose-cache" -e EVAL_DATA_DIR=/eval-data -e POSE_CACHE_DIR=/pose-cache backend aicoach-engine tune --split tuning`), then it prints the report for 9 clips with the grids, and a second run is served from the cache.
- Given the decision, then the memlog entry (dated 2026-12-01) holds the tuning-set numbers before/after (events, SM-1..SM-5), `rules_hash` before and after, `pose_backend: mediapipe`, statuses (EE, LoP, OTT active; sway reserve) and the OTT checkpoint result; `git show --stat` of the decision commit lists only `config/rules.yaml`, `eval/reports/*` and the memlog.
- Given the edited rules, when `aicoach-engine analyse` runs on a tuning clip, then the result's `rules_hash` is the new one and faults follow the new thresholds; the evaluation split was never run.

## Spec Change Log

## Review Triage Log

## Design Notes

- **Scope (gap, recorded):** the story's slice is the tune tool + rules; the orchestrator's baseline adds two engine defects the tuning set exposes. They are fixed in a separate commit before the decision so the decision diff stays rules/report/memlog only (story AC). Both are calibrations of constants already marked "tuned on the tuning split only" or a consistency fix, not new measurements.
- **Loss of posture:** the patent measure is not separable on this tuning set; the selection rule then lands past the largest value (no detections, no false positives). That is the honest outcome under SM-C1/SM-2/SM-3: detection is not bought with false verdicts. The measure's definition is fixed by epics.md; reworking it is not authorized (only OTT is, D6). Record SM-1 LoP as a residual risk for Epic 8 (`possible_only` fallback lives there).
- **Container numbers count (AD-24):** the host run is the dev loop and sets `IMPACT_DELAY_MS`; rules thresholds come from the container run.
- Engine/eval-only story: no browser check (D12).
- Memory: real-model runs, Docker build and pytest -m eval run strictly one at a time (16 GB).

## Verification

**Commands:**
- `cd backend && uv run pytest` -- green; `uv run lint-imports` -- 2 contracts kept.
- `cd backend && MODELS_DIR=../eval/spike/.models EVAL_DATA_DIR="D:/IBE160 Prog m KI/AIcoach-eval-data" POSE_CACHE_DIR=<scratch>/pose-cache uv run aicoach-engine tune --split tuning --rules ../config/rules.yaml --labels ../eval/labels.yaml` -- 9 clips, exit 0; second run fast.
- `uv run aicoach-engine tune --split evaluation` -- exit 2 with the AD-24 message.
- Container `eval --split tuning` before and after, and container `tune --split tuning` (commands above) -- reports saved under `eval/reports/`.
- `git status` -- `eval/labels.yaml` unchanged, clean tree at the end.

## Auto Run Result

Commits on `epic-2`: tune tool + pipeline refactor + pinned-rule tests (29bcd06), engine fixes (9a03522), decision (rules.yaml, eval/reports, memlog), this bookkeeping.

- `uv run pytest`: 656 passed, 23 skipped (env-gated); `uv run lint-imports`: 2 contracts kept.
- `tune --split evaluation` → exactly "Tuning tools never read the evaluation split (AD-24)", exit 2.
- Host tune (dev loop, pre-fix): 9 clips, exit 0, 3 m 45 s; median impact lag 17.1 ms / 2 frames → `IMPACT_DELAY_MS = 17`. Re-run from the cache in 3 s; after the fix the median lag is 0 ms.
- Container: `docker compose build backend`; eval before (old rules, fixed engine) and after, tune at old rules (pose computed, 3 m 39 s) and at the final rules (all 9 cache hits, 9 s, saved as `eval/reports/2026-12-01-tune-tuning.txt`). `--no-deps` was added to `docker compose run` so the db service was not started.
- Decision (container numbers): EE 0.094/0.047, LoP 29.5/14.8, OTT 0.044 unchanged (verified on 2 of 2: checkpoint passed, no rework), sway reserve, cut-offs unchanged (no wrong verified fault rated high). Before → after: SM-1 EE 1/2 → 1/2, LoP 2/2 → 0/2, OTT 2/2 → 2/2; SM-2 0/1 → 1/1; SM-3 0/2 → 2/2; SM-5 fail → counts only; events 7 of 9 both (2.11: 0 of 8). The `rules_hash` d68f31f4… is in the after-eval, which runs `analyse()` on each tuning clip. The evaluation split was never run.
- Design-note deviation: the host's temp folder sits under a Git working tree (`C:/Users/chris/.git`), so the default cache folder is refused there by the AD rule; the runs used `D:/IBE160 Prog m KI/aicoach-pose-cache/{host,container}` (outside the repo). Tests bound the Git check to `tmp_path` (`git_check_within_tmp`).
- Residual risks: SM-1 loss of posture 0 of 2 (the measure does not separate on this set; Epic 8 `possible_only`); every tuning-set figure is on 1–2 clips per class; the EE threshold sits 0.001 below IMG_3359 (band low) and 0.0004 above IMG_3366.
- Browser check: skipped (engine/eval-only story, D12).
