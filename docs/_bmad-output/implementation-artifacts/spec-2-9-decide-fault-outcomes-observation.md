---
title: 'Story 2.9: Decide verified, possible and absent faults and pick the observation'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: '55f12460cf3976ac19c2811f4d4fe75815b14871'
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

**Problem:** After Story 2.8 a successful analysis has four measurements with bands but no verdict: `faults` is empty, `observation` is null, `main_finding` is `None` and the `rules` step is never reported. FR-9/FR-12/FR-13 need the rule table, and only the rule table, to decide each fault's outcome, the main finding and at most one unverified observation, so AIcoach never forces a fit.

**Approach:** Add a pure threshold decision `outcome(value, fault)` next to the loader in `rules.py`, and a new `decide.py` module (the `rules` step) that turns the measurements into `faults`, `main_finding`, `observation` and the extra `film_better` hints. The pipeline runs it as the `rules` step after `measurements` (on_step running → done, timing). `confidence.py` exposes the three component ratings so `film_better` can name the low components without a second band formula.

## Boundaries & Constraints

**Always:**
- **Outcome** (`rules.outcome(value, fault) -> Outcome`): `above`: `value > fault` → `verified`, `value > potential` → `possible`, else `absent`; `below`: `value < fault` → verified, `value < potential` → possible, else absent ("strictly past", `[ASSUMPTION]` accepted, D1). `status: possible_only` caps verified at `possible`. `reserve` faults are never decided or listed. `Outcome` moves to `rules.py`; `result.py` re-exports it (no change to the schema).
- **`faults`**: every `active` and `possible_only` fault in `rules.faults` order, as `FaultItem{key, label (from rules), outcome, band, deciding_measurement = fault.measurement.key, chain=[], drill=None, mobility=None}`. `band` = the deciding measurement's `MeasurementItem.band` for verified and possible; `None` for absent. A band never changes an outcome. Chain/drill/mobility for verified faults are Story 2.10; a possible fault never gets them (FR-9).
- **`main_finding`**: the key of the verified fault with the highest band (high > medium > low), ties broken by `rules.faults` order; no verified fault → `"no_fault"` (possible faults stay listed with outcome `possible`); rejections keep `"cannot_analyse"`. Never `None` in a finished result.
- **`film_better`**: start from the ingest list (`low_fps` for 30–119 fps, Story 2.4). For each **verified** fault whose band is `low`, add `{code, guide_step}` (guide step from `rules.reasons[code]`) for: `low_visibility` if its visibility component rated low, `unclear_events` if its clarity component rated low, `low_fps` if `fps < confidence.high_min`. No duplicates; existing entries first, then new ones in the order low_visibility, unclear_events, low_fps. Possible faults add nothing. A low margin has no film-better code.
- **Components**: `confidence.components(measurement, rule, events, visibility, fps) -> BandComponents(visibility, margin, clarity)` (three `Band`s, same cut-offs); `band()` is built on it and stays the only band producer. `measures.measure_detailed(...)` returns each `MeasurementItem` with its `BandComponents`; `measure()` keeps its signature and returns the items only.
- **Observation** (FR-13): candidates are the `observations` entries whose measurement key is in `measurements` and is **not** the measurement of an `active` or `possible_only` fault (checked in the engine as well as in the loader), and whose value is strictly past the entry's `threshold` in its `direction`. Score = `|value − threshold| / |threshold|` (`[ASSUMPTION]`, D1); a `threshold` of 0 scores `math.inf`. Highest score wins; ties by `observations` order. Result: `ObservationItem{measurement_key, template_text = template, text = template, band: "low"}`; none → `None`. An `observations` key that was not measured is skipped.
- **Pipeline**: after `measurements` done: `rules` running → done (detail `None`), `StepTiming("rules")` appended. Rejections unchanged (`rules` skipped, `faults == []`, `observation None`). `explanation` never reported running/done.

**Never:**
- No change to `config/rules.yaml`, `eval/labels.yaml`, `AnalysisResult` fields or `schema_version`, PRD/UX/architecture docs, `.env`, `sprint-status.yaml`.
- No threshold tuning, even though the clean tuning clip `tuning/ren/IMG_3373.MOV` measures `posture_angle_change` 18.3° (high), past the 10° fault limit (Story 2.8 note): it will be reported as a verified loss of posture. Tuning is Story 2.12, on the tuning split only. Record it; do not tune.
- No chain, evidence IDs, key frames, overlays, drill or mobility content (Story 2.10). No opening of evaluation-split clips; `EVAL_DATA_DIR` read-only.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Above fault, thresholds 0.044/0.087 | value 0.0439 / 0.044 / 0.0441 / 0.0869 / 0.087 / 0.0871 | absent / absent / possible / possible / possible / verified | — |
| Below fault, thresholds 0/−3 | value 0.01 / 0 / −0.01 / −2.99 / −3 / −3.01 | absent / absent / possible / possible / possible / verified | — |
| possible_only | value past `fault` | `possible` | — |
| Reserve fault | sway −10° | not in `faults`; can only feed the observation | — |
| Verified, band low | early extension 0.2, band low | stays `verified`, `main_finding` early_extension | — |
| All short of potential | four values short | every fault absent, band null, `no_fault`, no chain/drill/mobility anywhere | — |
| Possible only | hip 0.07, others short | early_extension `possible` (band = measurement band), `no_fault` | — |
| Two verified | early extension medium, posture high | `main_finding` loss_of_posture; equal bands → early_extension (rules order) | — |
| Low-band film better | verified, visibility low, clarity low, 60 fps | `film_better` = low_fps (ingest), low_visibility, unclear_events; no duplicate low_fps | — |
| Observation | sway −4.5 (threshold −3, below) | `{trail_hip_sway, template, template, low}`; appears with a verified fault and with no_fault | — |
| No observation | sway −2 | `observation` null | — |
| Two candidates | scores 0.5 and 1.2 | the 1.2 one; equal → first in `observations` order | — |
| Observation owned by an active fault | table built in-memory bypassing the loader | not a candidate | — |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/rules.py` -- loader; add `Outcome` literal and `outcome(value, fault)` (pure, no `result` import: `result.py` imports from `rules`, so the reverse would be circular). `Fault.thresholds/direction/status`, `Observation{threshold,direction,template}`, `RuleTable.observations`, `reasons[code].guide_step`.
- `backend/engine/src/aicoach_engine/decide.py` -- **new**, the `rules` step: `decide(measurements, components, rules, fps, film_better) -> Decision(faults, main_finding, observation, film_better)` (names flexible); helpers `fault_items`, `main_finding`, `pick_observation`, `film_better_for`.
- `backend/engine/src/aicoach_engine/confidence.py` -- `band()` at ~line 74; add `BandComponents` + `components()`, rebuild `band()` on it (same results; existing `test_confidence.py` must stay green).
- `backend/engine/src/aicoach_engine/measures.py` -- `measure()` at ~line 320 calls `band(...)`; add `measure_detailed` returning items + components; `measure()` wraps it.
- `backend/engine/src/aicoach_engine/pipeline.py` -- `analyse()`: after `report("measurements", "done")` add the rules step; `main_finding` comment "set by Story 2.9"; `AnalysisResult(... faults=[], observation=None, film_better=outcome.film_better ...)` at the end; update module docstring (on_step sequence, `rules` no longer pending).
- `backend/engine/src/aicoach_engine/result.py` -- `FaultItem` (band `Band | None`), `ObservationItem` (band `Literal["low"]`), `FilmBetter`; `Outcome` defined here today (line ~65) → import from `rules`; docstring ("Story 2.9 fills faults, observation, main_finding, film_better hints").
- `backend/tests/engine/conftest.py` -- `FakeEstimator.hip_shift` (body heights toward the ball); the default golfer measures ~0 everywhere (all absent, sway ~0 → no observation).
- `backend/tests/engine/test_analyse.py` -- success tests assert `main_finding is None` (lines ~116, 202, 289, 459, 477), timings `["pose","events","measurements"]` (~123) and on_step lists; `_assert_empty_later_sections` (~79) asserts `faults == []`/`observation is None` (keep for rejections). Update for `no_fault` and the `rules` step.
- `backend/tests/engine/test_cli.py` -- ~44/47 assert `main_finding is None` on success → `"no_fault"`.
- `backend/tests/engine/test_measures_models.py` -- `models`-gated tuning-clip pattern (only `split: tuning`).
- `config/rules.yaml` (read only) -- active: early_extension (0.044/0.087 above), loss_of_posture (5/10 above), over_the_top (0.022/0.044 above); reserve: sway; observation `trail_hip_sway` threshold −3 below.

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/rules.py` -- `Outcome`, `outcome()` per Boundaries -- the threshold decision lives with the rule table (slice).
- `backend/engine/src/aicoach_engine/confidence.py` -- `BandComponents`, `components()`, `band()` on top -- film_better needs the low components.
- `backend/engine/src/aicoach_engine/measures.py` -- `measure_detailed`; `measure()` wrapper.
- `backend/engine/src/aicoach_engine/decide.py` -- new, per Boundaries; module docstring.
- `backend/engine/src/aicoach_engine/pipeline.py` -- rules step, timing, fill `faults`/`main_finding`/`observation`/`film_better`; docstring.
- `backend/engine/src/aicoach_engine/result.py` -- import `Outcome` from rules; docstring.
- `backend/tests/engine/test_decide.py` -- new, no video: every I/O-matrix row; below/at/above each threshold for an `above` and a `below` fault (via `outcome`); possible_only cap; reserve never listed; band of verified/possible = measurement band, absent null; verified low stays verified; main_finding ordering and ties; film_better rules and dedupe; observation with a verified fault and with no_fault, no drill/mobility field on `ObservationItem`, template names only its own measurement (no other fault's label or measurement label in it); in-memory table with an observation owned by an active fault (`model_construct`/copy) is ignored; threshold-0 observation.
- `backend/tests/engine/test_confidence.py` -- `components()` ratings; `band()` unchanged.
- `backend/tests/engine/test_analyse.py` / `test_cli.py` -- success: `main_finding == "no_fault"`, three absent faults in rules order with band null, chain `[]`, drill/mobility `None`, observation null, timings `["pose","events","measurements","rules"]`, on_step `rules` running then done after measurements; `hip_shift` 0.07 → early_extension `possible`, `no_fault`; `hip_shift` 0.12 → `verified`, `main_finding` early_extension; rejections unchanged.
- `backend/tests/engine/test_measures_models.py` -- tuning clips also get three listed faults and a non-null `main_finding` (no expected verdicts: scoring is Story 2.11).

**Acceptance Criteria:**
- Given the backend, when `uv run pytest` runs in `backend/`, then all tests pass (only env-gated tests skip) and `uv run lint-imports` keeps both contracts.
- Given `MODELS_DIR=../eval/spike/.models` and `EVAL_DATA_DIR`, when `uv run pytest -m models` runs, then it passes on the tuning clips only.
- Given `tuning/ren/IMG_3373.MOV`, when `aicoach-engine analyse` runs, then it exits 0 with three faults, a non-null `main_finding`, `step_timings` including `rules`; the outcome (expected: loss_of_posture verified from 18.3°) is recorded in the Auto Run Result as a known Story 2.12 tuning item.

## Spec Change Log

- 2026-12-01 (implementation): the test fixture `FakeEstimator.hip_shift` (conftest.py) moved only the hips, which also bent the trail hip angle (nose - r_hip - r_knee) by ~16° at 0.07, so loss_of_posture came out verified and the Tasks' expectations (`hip_shift` 0.07 -> early_extension possible, `no_fault`; 0.12 -> `main_finding` early_extension) could not hold. The fixture now slides the whole body except the wrists with the hips, so only `hip_toward_ball` moves (posture ~0°, hand path 0, sway ~0). Test-only change; the Story 2.8 hip value/band assertions are unchanged (0.07, medium). No engine behaviour changed for it.

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 20 findings — high 0, medium 0, low 17, false 3, maybe-false 0
- findings:
  - `[false]` `reject` (intent) the IMG_3373 posture verdict is not recorded durably — it is recorded in this spec's Auto Run Result and Residual risks, committed with the story; the intent asked only to record it, and pinning the wrong verdict in a test would lock in an untuned value.
  - `[low]` `patch` (intent) observation, low-band film_better and wiring never go through `analyse()` — same root cause as the verification-gap rows; patched (see below).
  - `[low]` `reject` (intent) the `hip_shift` fixture changed meaning — recorded in the Spec Change Log; test-only; now also asserted (patch below).
  - `[low]` `reject` (intent) "possible does not count as reported" has no explicit concept — `main_finding` ignores possible faults (tested) and a possible fault has no chain/drill/mobility; the chain/drill side for verified faults is Story 2.10.
  - `[low]` `reject` (intent) evaluation split into `decide.py` instead of `rules.py` — recorded in Design Notes (circular import `result` → `rules`); `outcome()` is in `rules.py`.
  - `[false]` `reject` (blind) `low_fps` is added when only the margin made the band low — at the result surface this cannot differ: ingest already adds `low_fps` for every clip under `confidence.high_min` (same threshold), and the rule dedupes.
  - `[low]` `reject` (blind) `measure_detailed` computes the components twice (inside `band()` and again) — a few float compares per fault; the new agreement test pins that they match.
  - `[low]` `reject` (blind) `components()` takes an unused `fps` — the spec fixed the five-argument shape to mirror `band()`; no named harm.
  - `[low]` `reject` (blind) bare `KeyError` in `film_better_for` for a missing component — unreachable: the pipeline builds the map from the same `measure_detailed` list that yields every measurement.
  - `[low]` `reject` (blind) a band made low only by a cap gives no hint — unreachable with the table (the only cap is `medium`; reserve faults are not listed); a cap is not a filming problem.
  - `[low]` `reject` (blind) `decide` raising leaves `rules` `running` — only on a broken in-memory table; same reasoning as the Story 2.8 `MeasurementError` row (an engine error is not a rejection; Epic 3 maps exceptions to `failed`).
  - `[low]` `patch` (blind) the end-to-end tests skip observation and low-band hints — same root cause as the verification-gap rows; patched.
  - `[low]` `patch` (blind) the `hip_shift` fixture claim is unasserted — `test_hip_shift_is_measured_toward_the_ball` now asserts posture and sway within 0.5° and hand path within 0.005 of 0.
  - `[low]` `reject` (blind) `main_finding` typed as `str`, `Decision` holds lists — the schema field is `str` (fault keys are an open set); no caller mutates `Decision`.
  - `[low]` `reject` (blind) test cosmetics (blank line, `rules` name shadowing, `_item` units, hard-coded 3 faults) — cosmetic; the 3 mirrors today's table like the other count assertions.
  - `[low]` `reject` (edge) bare `KeyError` for missing components — same as the blind row.
  - `[low]` `reject` (edge) cap-only low band gives no hint — same as the blind row.
  - `[false]` `reject` (edge) duplicate codes in the ingest list pass through — ingest emits at most one hint (`low_fps`, ingest.py ~190).
  - `[low]` `patch` (verification-gap) the 60 fps success test never asserts `film_better` — now asserts `[low_fps → frame-rate]`.
  - `[low]` `patch` (verification-gap) the `decide` wiring (components map, observation, low-band hints) is untested through `analyse()` — new `test_rules_step_wires_components_observation_and_film_better` (monkeypatched `measure_detailed`) and `test_measure_detailed_components_agree_with_confidence`.

## Design Notes

- **Module split:** the story slice names `rules.py` (evaluation). The threshold decision `outcome()` lives there; building `FaultItem`/`ObservationItem` needs `result.py`, which already imports `rules.py`, so that half is `decide.py` to avoid a circular import.
- **film_better and low_fps:** `low_fps` is already added by ingest for every 30–119 fps clip (Story 2.4 test). The low-band rule adds the visibility and clarity hints; `low_fps` from it is deduplicated. A low margin has no film-better code in `reasons`, so it adds nothing (conservative: filming better cannot fix a value near a threshold).
- **Observation threshold 0:** the relative score divides by `|threshold|`; a 0 threshold scores infinite (any value past 0 is "furthest"), ties by order. Not reachable with today's table (−3).
- Engine-only story: no browser check (D12).

## Verification

**Commands:**
- `cd backend && uv run pytest` -- expected: green.
- `cd backend && uv run lint-imports` -- expected: contracts kept.
- `cd backend && MODELS_DIR="../eval/spike/.models" EVAL_DATA_DIR="D:/IBE160 Prog m KI/AIcoach-eval-data" uv run pytest -m models` -- expected: green.
- `cd backend && MODELS_DIR="../eval/spike/.models" uv run aicoach-engine analyse "D:/IBE160 Prog m KI/AIcoach-eval-data/tuning/ren/IMG_3373.MOV" --rules ../config/rules.yaml` -- expected: exit 0, three faults, `main_finding` set, `rules` in step_timings.

## Auto Run Result

Implemented 2026-12-01 on the Windows dev laptop (i7-4770).

**Summary:** The engine now runs a `rules` step after `measurements`. `rules.outcome()` decides each fault from its thresholds only (strictly past `fault` → verified, past `potential` → possible, else absent; `possible_only` capped at possible). The new `decide.py` lists every active and possible_only fault in rule order with its outcome and band (the measurement's band; null when absent), sets `main_finding` (highest-band verified fault, ties by rule order, else `no_fault`), picks at most one low-band observation (furthest past its threshold, relative score) and adds the film-better hints for low-band verified faults. `confidence.components()` exposes the three ratings so the hints reuse the band's own inputs; `band()` stays the only band producer.

**Files changed:**
- `backend/engine/src/aicoach_engine/rules.py` — `Outcome`, `outcome()`.
- `backend/engine/src/aicoach_engine/decide.py` (new) — the `rules` step.
- `backend/engine/src/aicoach_engine/confidence.py` — `BandComponents`, `components()`; `band()` built on it.
- `backend/engine/src/aicoach_engine/measures.py` — `measure_detailed()`; `measure()` wraps it.
- `backend/engine/src/aicoach_engine/pipeline.py` — `rules` step (on_step, timing, result fields); docstring.
- `backend/engine/src/aicoach_engine/result.py` — `Outcome` re-exported from `rules`; docstring.
- Tests: `test_decide.py` (new), `test_confidence.py`, `test_measures.py`, `test_analyse.py`, `test_cli.py`, `test_measures_models.py`, `conftest.py` (`hip_shift` slides the whole body except the hands).

**Review findings:** 20 (high 0, medium 0, low 17, false 3). Patched 4 entries (all low, tests only: 60 fps `film_better` assertion, end-to-end wiring test for observation and low-band hints, `measure_detailed`/`components` agreement test, `hip_shift` side-effect assertions). Deferred 0. Rejected the rest, each with its reason in the Review Triage Log.

**Follow-up review recommendation:** false — patched counts: high 0, medium 0, low 4.

**Verification:**
- After the review patches: `uv run pytest` (backend) 510 passed, 22 skipped; `uv run lint-imports` 2 kept. Before them: `uv run pytest` (backend): 503 passed, 22 skipped (env-gated). New: `tests/engine/test_decide.py` (37 tests, no video), `components()` tests in `test_confidence.py`; `test_analyse.py`/`test_cli.py` updated for `no_fault`, the three listed faults and the `rules` step.
- `uv run lint-imports`: 2 contracts kept.
- `MODELS_DIR=../eval/spike/.models EVAL_DATA_DIR=... uv run pytest -m models`: 19 passed (tuning clips only; each gets three faults and a non-null `main_finding`).
- `aicoach-engine analyse tuning/ren/IMG_3373.MOV`: exit 0; `step_timings` pose, events, measurements, rules; faults early_extension absent (0.0427, just short of 0.044), loss_of_posture **verified, high** (18.26°), over_the_top **possible, low** (0.0248 > 0.022); `main_finding` loss_of_posture; observation null (sway −0.43°); `film_better` []. **Known Story 2.12 tuning item:** a clean tuning clip is reported as a verified loss of posture (and a possible over the top). Not tuned here (tuning split only, Story 2.12).
- Models run (19 passed) was on the final engine code; the review patches changed tests only.
- Browser check: skipped — engine-only story (D12).

**Residual risks:**
- **Clean tuning clip IMG_3373 is reported as verified loss of posture** (18.26°, high band, fault limit 10°) and possible over the top (0.0248 vs 0.022). As noted after Story 2.8, threshold or angle-definition tuning belongs to Story 2.12, on the tuning split only; not tuned here. Until then SM-2 (no_fault on clean clips) is at risk.
- Observation scoring with a 0 threshold is infinite (not reachable with today's table).
- An exception in the `rules` step leaves it reported `running`; Epic 3's worker turns exceptions into `failed`.

**Manual checks pending:** none for this story.
