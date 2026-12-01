---
title: 'Story 2.8: Measure the four faults with a confidence band on each'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: 'bc6ad2b67e887f408bee171bd7f2944982bc3a0a'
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

**Problem:** After Story 2.7 the engine finds the swing and its events but stops there: `measurements` is always empty, nothing produces a confidence band, and the `measurements` step is never reported. Stories 2.9–2.10 (outcomes, chains, evidence) need four body-relative measurements, each with one honest band from one function (FR-6, FR-7, FR-9, AR-8, AR-11).

**Approach:** Add `measures.py` (four pure measurement functions on the smoothed full-rate window `PixelTrack` + detected events, body unit = nose-to-mid-ankle height at the address frame) and `confidence.py` (`band()`, the only band producer). The pipeline runs a `measurements` step after `events` and fills `AnalysisResult.measurements` in `rules.yaml` fault order with key, label, value, unit, display, band and thresholds. Following the Story 2.1 spike note, the hands are always the visibility-weighted mean of both wrists (`events.hand_points`) and the hand visibility is the larger wrist visibility, never the lead wrist alone; the trail side is used for the posture and sway chains.

## Boundaries & Constraints

**Always:**
- **Inputs:** the smoothed window `PixelTrack` (pixels, upright full frame) and the detector's `DetectedEvent` list (address, top, impact; `frame_index` into the full stream → `track.row(frame_index)`). Lead = left, trail = right (`lead_trail`).
- **Body unit:** `pose.body_height_px(track, address_frame)` (nose → mid-ankle at address, visibility ≥ 0.5); any `PoseError` becomes `MeasurementError`.
- **Usable joint:** visibility ≥ `MIN_JOINT_VISIBILITY = 0.3` (module constant, comment "tuned on the tuning split only"). The hand point = `events.hand_points` (weighted mean of both wrists), its visibility = max of the two wrists.
- **Ball direction** `s ∈ {+1, −1}`: sign of the x component of the visibility-weighted mean of both feet's heel → foot_index vectors at address (a foot counts only if its heel and foot_index are usable). No usable foot, or |mean dx| < 1 px → `MeasurementError`.
- **Measurements** (`rules.yaml` measurement keys; value is a plain finite Python `float`):
  - `hip_toward_ball` = `s · (midhip_x(impact) − midhip_x(address)) / body_px` (mid-hip = mean of both hips; both hips usable at address and impact). Unit `body_height_ratio`.
  - `posture_angle_change` = max over frames top…impact (inclusive) of `max(|θ_hip(f) − θ_hip(address)|, |θ_knee(f) − θ_knee(address)|)`, where θ_hip = interior angle at `r_hip` of nose–r_hip–r_knee and θ_knee = interior angle at `r_knee` of r_hip–r_knee–r_ankle, in degrees [0, 180]. Address, top and impact must be usable (all four joints); interior frames with an unusable joint are skipped. Unit deg.
  - `hand_path_over_top`: backswing path = hand points of rows address…top with usable hands. Downswing window = rows top…end, where end is the first row after top whose hand y ≥ the `r_shoulder` y in that row (hands at or below trail-shoulder height), or impact if none comes first. For each usable downswing sample, find the backswing x at the same hand y by linear interpolation on the **last** (latest in time) backswing segment whose y-range contains it; offset = `s · (x_down − x_back)`; samples with no crossing are skipped. Value = max offset / body_px (the top sample gives 0, so the value is ≥ 0). Top hands unusable → `MeasurementError`. Unit `body_height_ratio`.
  - `trail_hip_sway` = `φ(top) − φ(address)`, φ = signed angle (deg) of the line r_ankle → r_hip from image vertical, `φ = degrees(atan2(s · (hip_x − ankle_x), ankle_y − hip_y))`, positive toward the ball; both joints usable at address and top. Negative = hip moved away from the ball side (the 2-D proxy for "away from the target", see Design Notes). Unit deg.
- **Measurement visibility** (the `visibility` passed to `band`): mean over the fault's `key_frames` (from `rules.yaml`) of the visibilities of its joints: hip → `l_hip`, `r_hip`, and "feet" (the larger of the two feet's mean(heel, foot_index)); posture → nose, `r_hip`, `r_knee`, `r_ankle`; hand path → "hands" (max wrist) and `r_shoulder`; sway → `r_ankle`, `r_hip`.
- **`confidence.band(measurement, rule, events, visibility, fps) -> Band`** is the only band producer (no other code assigns a band literal to a measurement). `measurement` has `key` and `value`; `rule` is `FaultRule(key, fault, confidence)` built from the `RuleTable` (fault key, the `Fault`, the `Confidence` section). Components rated with `rules.yaml` `confidence.cutoffs` (`x ≥ high` → high, `x ≥ medium` → medium, else low):
  - visibility: the given mean visibility;
  - margin: `min(|v − potential|, |v − fault|) / |fault − potential|` (equals the distance to the nearest boundary of the interval the value falls in);
  - clarity: the lowest `clarity` among the events named in `fault.key_frames`.
  Band = lowest of the three; then caps: `fps < confidence.high_min` → at most medium; `confidence.caps[key]` → at most that; `fault.status == "reserve"` → `low` (an extra measurement never disagrees with its observation).
- **`MeasurementItem`:** in `rules.faults` order (all four, reserve included); `label` = `fault.measurement.label`; unit `degrees` in `rules.yaml` → `deg` in the result; `display` and each threshold's `display` from `format_display`; `thresholds.potential/fault.value` from `rules.yaml`.
- **Pipeline:** after `events` done: `measurements` running → done (detail `None`), `StepTiming("measurements")` appended. Rejections keep `measurements == []`. `rules`/`explanation` stay unreported on success; `main_finding` stays `None` on success (Story 2.9).
- A `MeasurementError` (new, in `measures.py`, subclass of `RuntimeError`) propagates out of `analyse()` (CLI exit 1); it is never replaced by a guessed value.

**Never:**
- No change to `config/rules.yaml`, `eval/labels.yaml`, `AnalysisResult` fields or `schema_version`, PRD/UX/architecture docs, `.env`, `sprint-status.yaml`.
- No lead-wrist-only signal anywhere (measurement, window or visibility).
- No outcomes, `faults`, `main_finding`, observation, evidence IDs, key frames or overlays (Stories 2.9–2.10). No threshold tuning (Story 2.12).
- No opening of evaluation-split clips; `EVAL_DATA_DIR` read-only.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Hip shift | mid-hip moves 0.07 body heights toward the ball (feet point +x) | `hip_toward_ball` 0.07, display "7% of body height" | — |
| Mirrored clip | same motion with feet pointing −x and hips moving −x | 0.07 again | — |
| Hips move away | mid-hip moves 0.03 away from the ball | −0.03 | — |
| Posture lift | trail hip angle opens 12° between top and impact, knee unchanged | 12, display "12°" | — |
| Over the top | downswing hands 0.05 body heights toward the ball of the backswing path at the same height | 0.05 | — |
| On plane | downswing retraces the backswing | 0.0 | — |
| Sway | trail hip moves away from the ball at top so the line tilts −4° | −4 | — |
| Lead wrist hidden | lead wrist visibility 0.04, trail 0.95 | hand path computed from the weighted mean; hand visibility 0.95 | — |
| Unusable joint | trail knee 0.1 at impact / no usable foot / nose hidden at address | — | `MeasurementError` naming the joint/frame |
| Band 119.9 fps | perfect visibility, margin, clarity | `medium` | — |
| Over the top 240 fps | perfect inputs | `medium` (cap) | — |
| Reserve | sway, perfect inputs, 240 fps | `low` | — |
| Lowest component | visibility 0.9, margin 0.3, clarity 0.9, 240 fps | `medium` | — |
| On a boundary | value equals potential | margin 0 → `low` | — |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/pipeline.py` -- `analyse()`: after `report("events", "done")` the window `track` and `detected` are in scope (`del track` comment "Story 2.8 reads it"). Add the `measurements` step there (report running/done, timing, call `measures.measure(...)`), pass `probe.fps`. Update the module docstring (step list, on_step sequence).
- `backend/engine/src/aicoach_engine/measures.py` -- **new**. `MeasurementError`, `MIN_JOINT_VISIBILITY`, `ball_direction`, the four measurement functions (each returning value + visibility), `measure(track, events, rules, fps) -> list[MeasurementItem]` which calls `confidence.band`.
- `backend/engine/src/aicoach_engine/confidence.py` -- **new**. `FaultRule` (+ `from_table(table, key)`), `rate(value, cutoffs) -> Band`, `band(...)`.
- `backend/engine/src/aicoach_engine/events.py` -- reuse `hand_points(track)` (weighted wrists, max-visibility) and `DetectedEvent`; no change.
- `backend/engine/src/aicoach_engine/pose.py` -- reuse `PixelTrack.row/point/vis`, `body_height_px`, `PoseError`, `Joint`, `lead_trail`, `distance_px`; no change.
- `backend/engine/src/aicoach_engine/result.py` -- `MeasurementItem`, `MeasurementThresholds`, `ThresholdValue`, `MeasurementUnit` (`deg`) exist; docstring update only ("Story 2.8 fills measurements").
- `backend/engine/src/aicoach_engine/rules.py` -- `Fault.measurement{key,label,unit}`, `thresholds`, `direction`, `status`, `key_frames`; `Confidence{high_min, caps, cutoffs}`; `Band`; read only.
- `backend/engine/src/aicoach_engine/formatting.py` -- `format_display(value, "body_height_ratio"|"deg")`; no change.
- `config/rules.yaml` (read only) -- order early_extension, loss_of_posture, over_the_top, sway(reserve); unit `degrees`; caps `over_the_top: medium`; cutoffs visibility .8/.5, margin .5/.2, clarity .7/.4; key_frames hip/posture [address, impact], over_the_top [top, impact], sway [address, top].
- `backend/tests/engine/conftest.py` -- `golfer_joints`: the lead foot points −x (l_heel 0.44 → l_foot_index 0.42) while the trail foot points +x; make both feet point +x (toward the ball, DTL). Hips are static and the hand x path is the same up and down, so the default golfer measures ~0 everywhere. Add `FakeEstimator` class attributes (e.g. `hip_shift: float = 0.0` normalised x shift of both hips toward +x eased over the downswing) for an integration test.
- `backend/tests/engine/test_analyse.py` -- `_assert_empty_later_sections` asserts `measurements == []` (line ~79; keep for rejections, split for success); `test_120_fps_vfr_clip` asserts timings `["pose","events"]` (~116) and the on_step list; ~501 also asserts timings. Update for the new step.
- `backend/tests/engine/test_events_models.py` -- pattern for a `models`-gated tuning-clip test (only `split: tuning`).

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/confidence.py` -- `FaultRule`, `rate`, `band` per Boundaries; module docstring.
- `backend/engine/src/aicoach_engine/measures.py` -- per Boundaries; module docstring states the definitions, units, the both-wrists rule and the sway proxy.
- `backend/engine/src/aicoach_engine/pipeline.py` -- measurements step, timing, result field; docstring.
- `backend/engine/src/aicoach_engine/result.py` -- docstring.
- `backend/tests/engine/conftest.py` -- feet both toward +x; `hip_shift` option.
- `backend/tests/engine/test_confidence.py` -- new: each component's cut-offs at, just below and above; lowest-of-three; 119.9 fps perfect → medium; 120 fps perfect early extension → high; over the top perfect 240 fps → medium; reserve sway → low; margin formula for `above` and `below` faults (incl. value beyond fault, between, short of potential, on a boundary); clarity uses only the rule's key-frame events.
- `backend/tests/engine/test_measures.py` -- new, synthetic `PixelTrack`s (no video, no model): every I/O-matrix row; display strings; `MeasurementItem` fields (label from rules, unit `deg` for degrees, threshold displays e.g. "4% of body height"/"9% of body height", "0°"/"-3°"); order follows `rules.faults`; lead wrist hidden does not change the hand-path value or lower the visibility below the trail wrist's; every band non-null.
- `backend/tests/engine/test_analyse.py` -- success: four measurements in rules order, every band set, `step_timings` `["pose","events","measurements"]`, on_step `measurements` running then done after events; `hip_shift` fixture gives `hip_toward_ball` ≈ the shift (tolerance 0.01); rejections still have no measurements and `measurements` is skipped.
- `backend/tests/engine/test_measures_models.py` -- new `models`-gated test on each `split: tuning` clip: no reasons, four measurements in order with finite values and bands; never opens evaluation clips.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest` runs in `backend/`, then all tests pass (only env-gated tests skip) and `uv run lint-imports` keeps both contracts.
- Given `MODELS_DIR=../eval/spike/.models` and `EVAL_DATA_DIR`, when `uv run pytest -m models` runs, then it passes: every tuning clip gets four measurements, none raises.
- Given the tuning clip `tuning/ren/IMG_3373.MOV`, when `aicoach-engine analyse` runs, then it exits 0 with four measurements, each with value, display, band and threshold displays, and `step_timings` includes `measurements`.

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 34 findings — high 0, medium 0, low 25, false 9, maybe-false 0
- findings:
  - `[low]` `reject` (blind) a `MeasurementError` leaves `measurements` reported `running` with no stopped/skipped — an engine error is not a rejection (AD-6 "stopped" is for rejections; `StepState` has no `failed`); the AC says the app shows the error as `failed`, which Epic 3's worker does from the exception; adding a stop/skip branch would make an error look like a rejection.
  - `[false]` `reject` (blind) `band()` raises `ValueError` on a missing key-frame event — unreachable: `swing_for` raises `MeasurementError` first when any of address/top/impact is missing, and every `key_frames` entry is one of those three.
  - `[false]` `reject` (blind) `margin()` divides by zero when potential == fault — `rules._cross_check` refuses a table whose potential is not strictly below/above fault.
  - `[false]` `reject` (blind) unknown measurement key / unit gives a bare `KeyError` — `MeasurementKey` and `Unit` are closed `Literal`s in the loader, and `MEASURES` / `_UNITS` cover every value.
  - `[low]` `reject` (blind) the band ignores interior frames and the top's clarity for posture — the AC defines visibility as "the measurement's joints in its key frames" and clarity as "the rule's events"; `key_frames` are configuration in `rules.yaml`.
  - `[low]` `reject` (blind) the hand-path window runs to impact when the trail shoulder is never usable — the spec's window rule ("or impact if none comes first"); tuning clips have shoulders at ≥ 0.99.
  - `[low]` `reject` (blind) fixed 1 px sideways-feet cut-off — only guards a degenerate direction; real feet are tens of px long at 1280 px; scaling adds a parameter for an unseen case.
  - `[low]` `reject` (blind) `hand_points` recomputed per visibility lookup — at most a few vectorised calls on a ~300-row track; no measurable cost.
  - `[low]` `reject` (blind) `VisSource = Joint | str` loose typing — a typo fails loudly in tests (`Joint(...)` ValueError); no named harm.
  - `[low]` `patch` (blind) the default golfer checks only two of four measurements — `test_120_fps_vfr_clip` now asserts posture and sway ≈ 0.
  - `[low]` `patch` (blind) tautological tests (`MIN_JOINT_VISIBILITY == 0.3`, `band in (...)`) — boundary test at 0.3 / 0.2999 via `measure`; hip-shift test asserts `medium`.
  - `[false]` `reject` (blind) rejection does not assert `measurements` skipped — the rejection tests assert `(s, "skipped", None) for s in STEP_IDS[1:]`, which includes `measurements` (test_analyse.py:241, 495, 548, 576).
  - `[false]` `reject` (blind) import-linter not covering the new modules — the contracts are package-wide; `lint-imports` ran: 2 kept, 0 broken.
  - `[false]` `reject` (blind) spec document problems (context path, status, hard-coded eval path) — `{project-root}` is the parent folder, so the paths are right, the status moves through the workflow, and the eval path matches the earlier Epic 2 specs; a spec edit is not a review fix.
  - `[low]` `patch` (verification-gap) the latest-segment rule and flat branch of `_backswing_x` are untested — added the latest-crossing and flat-segment tests (mutations removing `reversed` / returning `x0` now fail).
  - `[low]` `patch` (verification-gap) the knee half of `posture_angle_change` is untested — added `knee_bend` + `test_posture_knee_angle_change` (9°).
  - `[low]` `patch` (verification-gap) the window-end loop reads unusable hand rows — now `usable[r] and ...`; test `test_unusable_hand_row_does_not_end_the_downswing_window`.
  - `[low]` `reject` (intent) the hidden-lead-wrist test is a uniform shift, which cancels — the weighting is the Story 2.6 shared hand signal (`events.hand_points`), whose lead weight at visibility 0.04 is ~4 %; the hand-visibility half of the test does discriminate.
  - `[low]` `reject` (intent) with only the lead wrist visible the hand relies on it alone — the trail wrist is the visible one in DTL (Story 2.1); raising an error there would reject clips without a seen case; the band still uses that wrist's visibility.
  - `[low]` `reject` (intent) the window silently runs to impact without a usable shoulder — same as the blind window row.
  - `[low]` `reject` (intent) the sway sign is a 2-D proxy, not "away from the target" — recorded `[ASSUMPTION]` in Design Notes; reserve row feeding only a low-band observation; checked in Story 2.12.
  - `[false]` `reject` (intent) no app-side `failed` mapping — the app does not exist yet (Epic 3 worker); the engine half (raise, never guess) is tested.
  - `[low]` `reject` (intent) the fixture now has both feet toward the ball — that is the DTL geometry; the old lead foot pointing away was a fixture artefact; the tuning-clip models test passes with real feet.
  - `[low]` `reject` (intent) real-clip correctness is only checked as "runs" — scoring against labels is Story 2.11/2.12 (SM-1); tuning values recorded below.
  - `[low]` `patch` (edge) fewer than 2 usable backswing hand points gave a guessed 0.0 — now raises `MeasurementError`; test `test_no_usable_backswing_hand_path_raises`.
  - `[low]` `reject` (edge) hands unusable at address shorten the backswing path — the samples skipped are honestly unmeasurable; still ≥ 2 points or an error.
  - `[low]` `patch` (edge) a junk hand sample ends the window early — same root cause as the verification-gap window row; same fix.
  - `[low]` `reject` (edge) sparse backswing hands do not lower the band — same as the blind key-frame visibility row (AC definition).
  - `[low]` `reject` (edge) a degenerate (coinciding joints) interior frame aborts — float pixel joints of a standing golfer do not coincide; loud failure is acceptable.
  - `[low]` `reject` (edge) no stopped state on `MeasurementError` — same as the blind row.
  - `[false]` `reject` (edge) events out of order give 0.0 — the wrist detector returns `None` unless `address < top < impact` (wrist_events.py), so `measure` never sees them out of order.
  - `[low]` `reject` (edge) `atan2` wraps when the trail hip is below the ankle — impossible for a standing golfer with usable joints.
  - `[false]` `reject` (edge) `possible_only` has no band cap — AD-12 defines no cap for it; `possible_only` caps the outcome (Story 2.9), not the band.
  - `[low]` `reject` (edge) test helper `_band(events=[])` treats an empty list as default — no test passes `[]`; the path is unreachable in production (see the `ValueError` row).

## Design Notes

- **Sway sign in a 2-D DTL frame (conservative reading, `[ASSUMPTION]`):** the target lies along the camera axis, so "away from the target" (toward the camera) cannot be seen directly. With the golfer beside the ball line, a hip moving toward the camera drifts away from the ball side of the image by perspective, so the 2-D proxy is the tilt of the trail ankle → hip line, positive toward the ball. Sway is a reserve row: it only feeds the low-band observation, and its sign is checked on the tuning split in Story 2.12.
- **Hands:** lead wrist visibility is ~0.04 at address in DTL (Story 2.1), so the hand point is `events.hand_points` (both wrists, weighted) and the hand visibility is the larger wrist visibility, for the measurement, the window and the band.
- **Margin:** `min(|v−p|, |v−f|)` is the distance to the nearest boundary of the interval containing v for all three intervals, so one formula serves both directions.
- **`FaultRule`:** `band()` needs the fault key (caps), the fault (thresholds, status, key frames) and the cut-offs; bundling them keeps the AC's five-argument signature.
- Engine-only story: no browser check (D12).

## Verification

**Commands:**
- `cd backend && uv run pytest` -- expected: green.
- `cd backend && uv run lint-imports` -- expected: contracts kept.
- `cd backend && MODELS_DIR="../eval/spike/.models" EVAL_DATA_DIR="D:/IBE160 Prog m KI/AIcoach-eval-data" uv run pytest -m models` -- expected: green.
- `cd backend && MODELS_DIR="../eval/spike/.models" uv run aicoach-engine analyse "D:/IBE160 Prog m KI/AIcoach-eval-data/tuning/ren/IMG_3373.MOV" --rules ../config/rules.yaml` -- expected: exit 0, four measurements with bands.

## Auto Run Result

Implemented 2026-12-01 on the Windows dev laptop (i7-4770).

**Summary:** The engine now runs a `measurements` step after `events`. It computes the four rule-table measurements (`hip_toward_ball`, `posture_angle_change`, `hand_path_over_top`, `trail_hip_sway`) on the smoothed full-rate window track. The body unit is the nose-to-mid-ankle height at address, and the ball direction comes from the feet at address. The hands are always the visibility-weighted mean of both wrists, and the larger wrist visibility counts as the hand visibility, so the hidden lead wrist is never relied on alone. Each measurement gets its band from `confidence.band()`, the only band producer: the lowest of the visibility, margin and clarity ratings, then the caps (under 120 fps never high, over the top at most medium, a reserve fault always low). `AnalysisResult.measurements` lists the four in `rules.yaml` order with label, value, unit, display, band and threshold displays. A value that cannot be computed raises `MeasurementError`; nothing is guessed.

**Files changed:**
- `backend/engine/src/aicoach_engine/confidence.py` (new) — `FaultRule`, `rate`, `lowest`, `margin`, `band`.
- `backend/engine/src/aicoach_engine/measures.py` (new) — `MeasurementError`, `MIN_JOINT_VISIBILITY`, `ball_direction`, the four measurements, `measure()`.
- `backend/engine/src/aicoach_engine/pipeline.py` — the `measurements` step (on_step running/done, timing, result field); docstring.
- `backend/engine/src/aicoach_engine/result.py` — docstring.
- Tests: `tests/engine/test_confidence.py`, `test_measures.py`, `test_measures_models.py` (new); `conftest.py` (both feet toward the ball, `hip_shift` option), `test_analyse.py`.

**Review findings:** 34 (high 0, medium 0, low 25, false 9). Patched 7 (all low: the window end ignores unusable hand rows; fewer than 2 backswing hand points raises; tests for the latest-crossing rule, the flat segment, the knee angle, the 0.3 visibility boundary, the default golfer's four values and the hip-shift band). Deferred 0. Rejected 27, each with its reason in the Review Triage Log.

**Follow-up review recommendation:** false — patched counts: high 0, medium 0, low 7.

**Verification (after the review patches):**
- `uv run pytest` (backend): 444 passed, 22 skipped (pg / models / EVAL_DATA_DIR gates). `uv run lint-imports`: 2 contracts kept.
- `MODELS_DIR=../eval/spike/.models EVAL_DATA_DIR=... uv run pytest -m models`: 19 passed (every tuning clip gets four measurements; no evaluation clip opened).
- CLI on `tuning/ren/IMG_3373.MOV` (clean swing): exit 0, no reasons, timings pose / events / measurements; `hip_toward_ball` 0.043 "4% of body height" low; `posture_angle_change` 18.3 "18°" high; `hand_path_over_top` 0.025 "2% of body height" low; `trail_hip_sway` -0.43 "0°" low; threshold displays 4% / 9%, 5° / 10°, 2% / 4%, 0° / -3°.
- Browser check: skipped — engine-only story (D12).

**Residual risks:**
- **The clean tuning clip measures 18.3° posture change (rated high), past the 10° fault threshold.** Once Story 2.9 decides outcomes, the clean swing would be verified as loss of posture. The threshold or the angle definition must be checked in Story 2.12 tuning, on the tuning split only.
- The sway sign is a 2-D proxy (Design Notes), not yet checked against labels.
- `MIN_JOINT_VISIBILITY = 0.3` and the hand-path window rule are untuned assumptions.
- A `MeasurementError` leaves `measurements` reported as `running`. The app's worker (Epic 3) must turn the exception into `failed`.

**Manual checks pending:** none for this story.
