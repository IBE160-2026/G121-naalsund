# Epic 2 Context: The analysis engine gives an honest verdict from the command line

<!-- Generated from planning artifacts. Regenerate with compile-epic-context if planning docs change. -->

## Goal

Build the pure analysis engine (`aicoach-engine`) so that `aicoach-engine analyse <clip>` returns a complete, versioned `AnalysisResult` with no database, web app, network or language model. The result holds swing events, body-relative measurements each with a confidence band, verified / possible / absent faults with cause → mechanism → fault chains, drill and mobility exercise, at most one unverified observation, or a rejection with reasons linked to filming-guide steps. The epic also settles the pose backend (week-1 spike), defines the rule table as configuration, validates the already-labelled test set, adds the eval/bench harness, and records the over-the-top checkpoint on the tuning set. It is the honesty core every later epic consumes: Epic 3 runs `analyse()` in the worker; Epic 4 fills `explanation`.

## Stories

- Story 2.1: Run the week-1 spike and record the pose backend decision
- Story 2.2: Define the rule table in rules.yaml with one loader
- Story 2.3: Film and label the tuning and evaluation sets
- Story 2.4: Read a clip and print a versioned AnalysisResult from the CLI
- Story 2.5: Estimate pose behind a port in body-relative units
- Story 2.6: Find the swing and detect address, top and impact
- Story 2.7: Reject clips the engine cannot read honestly
- Story 2.8: Measure the four faults with a confidence band on each
- Story 2.9: Decide verified, possible and absent faults and pick the observation
- Story 2.10: Build the fault chain, evidence IDs, key frames and overlays
- Story 2.11: Score the engine with eval and bench
- Story 2.12: Tune thresholds and decide over the top vs sway by 2026-12-01

## Requirements & Constraints

**Authoritative build-run decisions (override everything else):**
- **Story 2.1 slow-motion check:** no iPhone file-picker slow-motion export exists; `EVAL_DATA_DIR/ekstra/pro-referanse/pro-referanse.MP4` (a slowed ~60 fps social-media screen recording) stands in, so the AD-15 slow-motion question is only partly answered. Amend AD-15 only on a concrete failure of the median-interval rule (outcome: no failure, not amended).
- **Story 2.3:** clips are already filmed, split (`EVAL_DATA_DIR/fordeling.md`) and labelled (`eval/labels.yaml`, author-reviewed 2026-11-30). Only add what is missing (e.g. `backend/tests/engine/test_labels.py`). Never re-label, re-split or move clips. `EVAL_DATA_DIR` is **read-only** for every story.
- **Story 2.12:** over the top stays a verified fault (`active`); sway stays `reserve`, no swap. If the hand-path measurement detects over the top on 0 of 2 tuning clips, rework the measurement on the tuning set only. **Never tune on, or run tuning tools against, the evaluation split.**
- `[ASSUMPTION]` tags in the stories are accepted as decisions. Manual-only checks go to `implementation-artifacts/manual-checks.md` and never block. Engine stories skip the browser check. Never read, print or commit `.env` (only append new variables if a story needs them).
- All Epic 2 stories go on branch `epic-2` (stacked on `epic-1-scaffold`), built right after Story 1.1 and before 1.2–1.8. Never push to `main`, force-push or merge. A blocked story is resolved via `implementation-artifacts/blocked-issues.md` (max two attempts), never by weakening tests, tuning on the evaluation split or writing to `EVAL_DATA_DIR`.

**Functional:**
- Events: address (last still frame before takeaway), top (highest wrist), impact (lowest wrist after top). Targets on the evaluation set: impact within ±1 frame, top within ±2 frames, at the clip's native fps.
- Rejections ("Cannot analyse") carry every applicable reason, each with a guide step: `undecodable` (the only short-circuit), `fps_below_30`, `not_dtl`, `body_out_of_frame`, `club_out_of_frame`, `no_swing`, `multiple_swings`, `too_dark_or_blurred`. 30–119 fps clips are analysed with an fps warning. Clips are treated as right-handed only.
- Outcomes come from thresholds only: strictly past `fault` → verified, past `potential` → possible, else absent; `possible_only` caps at possible; `reserve` never reported. Possible faults get no chain/drill/mobility and don't count as reported. No verified fault → `main_finding: no_fault`.
- Every measurement and verified fault has a band (high/medium/low); never null. Under 120 fps never high; over the top at most medium; the observation is always low.
- At most one unverified observation: an extra measurement past its threshold that is not an active/possible_only fault; furthest past wins.
- Thresholds start from the patent values (converted at 175 cm reference height) and are tuned only on the tuning split.
- Success measures the harness reports: SM-1 (≥2 of 3 per verified fault), SM-2 (no_fault on ≥2 of ≥3 clean), SM-3 (no forced fit), SM-4 (complete early-extension result), SM-5 (high correct more often than low, if ≥3 per band), SM-6 (face-on/out-of-frame rejected).

**Non-functional:**
- Speed: 10 s clip under 2 min, 15 s clip under 3 min on the target laptop (median of 5); achieved by running full-rate pose only on the ~2 s swing window.
- Testable in isolation; engine tests use synthetic `PoseSequence` fixtures and synthetic clips, needing no real clips or models.
- Licensing: all models/libraries allow commercial use; YOLO-pose/`ultralytics` (AGPL) banned; no SwingNet adapter in this epic.
- Clips never enter Git; English copy only.

## Technical Decisions

**Pose backend (decided in the Story 2.1 spike, 2026-11-30; notes in `eval/spike/notes.md`):**
- `POSE_BACKEND=mediapipe`, MediaPipe Pose Landmarker **Full** (float16 v1, Apache-2.0), listed in `backend/models/MANIFEST.yaml` with SHA-256. On the target i7-4770 CPU at 1280 px frames: decode ~30.5 ms/frame, Full ~35.7 ms/frame (Heavy 81.4, RTMPose-m 483.5); projected 10 s / 15 s clip ~50 / ~71 s, well inside NFR-1. RTMPose-m fails NFR-1 and is not used.
- Full is steadiest at address (jitter 1.22 px), hip/shoulder visibility >= 0.99, but the **lead (left) wrist is hidden in the DTL view** (visibility ~0.04 at address, ~0.38 at impact). Event detection (2.6), the hand-path measurement (2.8) and the confidence band must not rely on the lead wrist alone. Fallback if 2.8/2.12 finds the hand path unreliable: swap to Heavy (same adapter, re-tune confidence).
- mediapipe 1.2.3 pulls non-headless `opencv-contrib-python`, which needs libGL to import cv2: keep the adapter cv2-free or add `libgl1 libglib2.0-0` to the image. `python:3.14-slim` + `ffmpeg libegl1 libgles2` runs inference on linux/amd64; cp314 aarch64 wheels exist (arm64 best effort, no rtmlib switch).
- fps: all tuning clips read 120 fps by the median-interval rule (avg_frame_rate 101–116, rotation -90); the stand-in slow-motion clip reads 60 fps (fps warning). AD-15 unchanged.

**Engine design:**

- **Pure package:** `backend/engine/aicoach_engine/` imports nothing from `app`, FastAPI, SQLAlchemy, HTTP clients or LLM libraries (import-linter contract in pytest). `analyse(video_path, rules, out_dir, on_step=None) -> AnalysisResult` writes only into `out_dir`. Env (`POSE_BACKEND`, `MODELS_DIR`, `EVENT_DETECTOR`) is read via one small engine config.
- **Pipeline:** ingest → pose → events → measurements → rules → evidence. `STEP_IDS = ("pose","events","measurements","rules","explanation")`; states `pending|running|done|skipped|stopped`. Ingest checks run in `pose`; a rejection marks `pose` stopped and later steps skipped. The engine never reports `explanation` running/done and always leaves `explanation: null`.
- **Rule table:** `config/rules.yaml` parsed only by `load_rules(path) -> RuleTable` (Pydantic, `extra="forbid"` everywhere, errors → `RulesError` with key path). Sections exactly `faults`, `observations`, `confidence`, `coach`, `guide_steps`, `reasons`. Fault order: `early_extension`, `loss_of_posture`, `over_the_top` (active), `sway` (reserve). `rules_hash` = SHA-256 of file bytes. Labels and coaching text are snapshotted into the result.
- **Guide steps:** `view`, `position`, `distance`, `frame-rate`, `framing`, `one-swing-light`.
- **AnalysisResult:** Pydantic, `schema_version` (starts at 1), no `dict`/`Any` (referenced by the app's OpenAPI). Fields: `clip`, `clip_checks` (`view|framing|fps|light|swing`, pass/warn/fail) + `fps_warning`, `events`, `measurements` (key, label, value, unit, display, band, thresholds with display), `faults`, `observation`, `film_better`, `reasons {code, guide_step, label, detail}`, `evidence`, `explanation`, `main_finding`, `step_timings`, `rules_hash`, `pose_backend`, overlay geometry.
- **One formatter** (`formatting.py`) builds every `display`: 0.07 `body_height_ratio` → "7% of body height", "12°", 2070 ms → "2.07 s", "3 frames", "120 fps".
- **Video:** fps = 1000 / median presentation-timestamp interval, rounded; rotation applied once at decode (upright, full, uncropped); `frame_index` 0-based into the full stream, `t_ms` from timestamps. The engine never re-checks extension or duration.
- **Pose port:** `PoseSequence {frame_w, frame_h, frames[{frame_index, t_ms, joints}]}`; fixed `Joint` enum; normalised x/y, visibility 0–1. Only `adapters/*` may import `mediapipe` (Tasks `PoseLandmarker`) or `rtmlib`. Models are loaded from `MODELS_DIR` and SHA-256-checked against `backend/models/MANIFEST.yaml`, never downloaded. Lead = left, trail = right, fixed. Geometry only after `to_px()`; 6 Hz zero-phase Butterworth; body unit = nose-to-mid-ankle height at address.
- **Events port:** default wrist-height heuristic (`EVENT_DETECTOR` unset or `wrist`); each event has `clarity` 0–1; trimming offset removed inside the engine.
- **Measurement keys:** `hip_toward_ball`, `posture_angle_change`, `hand_path_over_top`, `trail_hip_sway`. If a measurement can't be computed, raise an engine error; never guess a value.
- **Bands:** only `confidence.band(measurement, rule, events, visibility, fps)` produces them. It takes the lowest of visibility / margin / clarity (cut-offs from `rules.yaml`), then applies caps. A band never changes an outcome. Fault band = deciding measurement's band; absent fault band = null.
- **Evidence IDs:** stable `E1` address frame, `E2` impact frame, `E3+` measurements in rules order, top frame after. Never renumbered; `partial_evidence` uses the same IDs.
- **Key frames:** `out_dir/keyframes/{address|top|impact}.jpg`, full upright frame, scaled (≤1280 px), never cropped. Overlay geometry is normalised to the JPEG in [0, 1]; no club geometry.
- **CLI:** `analyse <clip> [--rules] [--out]` (rules: flag → `RULES_PATH` → `config/rules.yaml`; exit 0 for result or rejection, 2 for `RulesError`); `eval --split tuning|evaluation [--json]` (exits 2 without `EVAL_DATA_DIR`); `bench <clip> --runs N` (median vs 120/180 s); `tune --split tuning` (refuses evaluation with exit 2: "Tuning tools never read the evaluation split (AD-24)"). Eval runs that count happen in the backend container.
- **Labels:** `eval/labels.yaml` entries `{clip_file, split, faults, events{address, top, impact}}` as frame indices; `expect: rejection` allowed; tools never write `rules.yaml` or `labels.yaml`.

## Cross-Story Dependencies

- Depends on Story 1.1 (uv workspace scaffold, engine package, import-linter setup, backend container).
- 2.1 is done: `POSE_BACKEND=mediapipe` and the model manifest are in place for 2.5. 2.2 (rules) underpins 2.3–2.12. 2.4 defines `AnalysisResult`/CLI/VideoReader, which 2.5–2.10 fill in. 2.5 → 2.6 → 2.7/2.8 → 2.9 → 2.10 follow the pipeline order. 2.11 needs the full pipeline plus 2.3 labels. 2.12 needs 2.11 and records its decision in `config/rules.yaml`, `eval/reports/` and the architecture memlog only, with no code changes.
- Hand-off: Epic 3 consumes `analyse()`, `load_rules()`, `AnalysisResult`, `STEP_IDS`/`on_step` and `rules.yaml` (guide steps, reasons, templates, mock texts). Epic 4 fills `explanation` and runs coach texts through the grounding check. Epic 8 runs the evaluation split and the final bench.
