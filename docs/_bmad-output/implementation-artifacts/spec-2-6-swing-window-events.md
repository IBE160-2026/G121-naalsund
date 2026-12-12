---
title: 'Story 2.6: Find the swing and detect address, top and impact'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: '363be619cfd04e32ddaf945e708855d527eb791f'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-2-context.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
warnings: [oversized]
deferred:
  - summary: >-
      ffmpeg frame numbering (n) is assumed to equal OpenCV's grab index; a mismatch or a mid-stream skip would shift frame_index/t_ms silently, and an empty read would look like no_swing.
    evidence: |-
      Unverified. Every tuning clip gives the same frame count from both decoders (e.g. 204/204, 249/249) and the unscaled pixel comparison tests match frame for frame. To settle: compare ffmpeg showinfo pts with probe.timestamps_ms on clips with edit lists, leading B-frames or corruption.
    location: >-
      backend/engine/src/aicoach_engine/adapters/video_cv.py (_ffmpeg_frames)
    severity: medium (unverified)
  - summary: >-
      A fast lowering of the hands after the finish (>= 0.3 body heights within 0.6 s) could be counted as a second swing candidate and reject a one-swing clip as multiple_swings.
    evidence: |-
      Unverified. The finish peak has prominence >= 0.3 over the impact low, so only the drop speed separates it; all 9 tuning clips and the 14.5 s demo clip give exactly one candidate, and a slow lowering is tested. To settle: clips where the golfer drops the club quickly after the finish (Story 2.11 eval / 2.12 tuning).
    location: >-
      backend/engine/src/aicoach_engine/ingest.py (find_swings)
    severity: medium (unverified)
  - summary: >-
      Frames with no person detected for longer than 100 ms keep wrists at (0, 0), which reads as the highest possible hand point and can make a fake peak (false swing, wrong top).
    evidence: |-
      Unverified reachability. smooth() interpolates gaps <= 100 ms only; the spike found a person on every window frame of every tuning clip. A mid-clip loss of the person is needed (edge-of-clip runs are not find_peaks peaks). To settle: a clip with an occlusion or a person leaving frame mid-swing; Story 2.7's body_out_of_frame check may also cover it.
    location: >-
      backend/engine/src/aicoach_engine/events.py (hand_points / hand_signal)
    severity: medium (unverified)
---

<intent-contract>

## Intent

**Problem:** `analyse()` runs pose on every frame of the clip (Story 2.5), which costs about 195 ms per 4K frame — mostly OpenCV's 10-bit 4K colour conversion in `retrieve()` — so a 10 s clip misses NFR-1. There is also no swing finder, no `EventDetector` port and no events in the result, so `no_swing` / `multiple_swings` never fire and Stories 2.7–2.10 have no address/top/impact frames.

**Approach:** Read pose frames through an `ffmpeg` pipe that scales inside the decoder (measured ~31 ms/frame vs ~126 ms with OpenCV retrieve + resize on a tuning clip), run a coarse pose pass at ~30 samples/s to find the swing candidates (0 → `no_swing`, >1 → `multiple_swings`, in the `pose` step), run full-rate pose only on the window takeaway − 0.5 s … impact + 0.5 s, then detect address/top/impact with the default wrist-height `EventDetector` in the `events` step.

## Boundaries & Constraints

**Always:**
- **Hand signal** (shared helper in `events.py`): per frame the visibility-weighted mean of the lead and trail wrist pixel points (`lead_trail("wrist")`, weights = visibility, floor 1e-3), and hand visibility = max of the two wrist visibilities. Height `h = −y / body_scale_px`. `body_scale_px(track)` = median nose → mid-ankle pixel distance over frames where nose and both ankles have visibility ≥ 0.5; `None` when no such frame (then: no swing). Never the lead wrist alone (spike: lead wrist hidden in DTL).
- **Coarse pass:** `step = max(1, round(fps / COARSE_RATE_HZ))`, `COARSE_RATE_HZ = 30`; frames 0, step, 2·step, … ; own estimator instance (closed in `finally`); `to_px(seq, fps / step)` + `smooth`.
- **Swing candidates** (`ingest.find_swings(coarse_track) -> list[SwingCandidate]`): peaks of `h` with `scipy.signal.find_peaks(prominence=MIN_SWING_RISE)` (`MIN_SWING_RISE = 0.3` body heights) for which `h` drops by ≥ `MIN_SWING_RISE` within `MAX_DOWNSWING_S = 0.6` s after the peak (the backswing top followed by a fast downswing; a slow lowering after the finish is not a swing). `SwingCandidate {takeaway, top, impact}` as full-stream frame indices: top = the peak sample, impact = the lowest sample within `MAX_DOWNSWING_S` after it, takeaway = the last sample in the 2 s before the peak whose `h` is within `TAKEAWAY_BAND = 0.05` body heights of the lowest `h` in those 2 s (sample 0 if none).
- **Rejection in `pose`:** 0 candidates (or no body scale) → `reason_item(rules, "no_swing")`; > 1 → `"multiple_swings"`; both guide step `one-swing-light` from `rules.yaml`. Then `pose` is reported `stopped` (detail = first reason label), every later step `skipped`, `events` empty, `main_finding: "cannot_analyse"`. The full-rate pass never runs.
- **Window:** `start = max(0, takeaway − round(WINDOW_MARGIN_S · fps))`, `stop = min(frame_count, impact + round(WINDOW_MARGIN_S · fps) + 1)` (exclusive), `WINDOW_MARGIN_S = 0.5`. Full-rate pose runs on exactly the frames `start ≤ i < stop`, with a new estimator instance (MediaPipe VIDEO mode needs increasing timestamps), then `to_px(seq, fps)` + `smooth`. `pose` done detail stays `"Read {frame_count} frames at {fps display}"`.
- **Events port** (`events.py`): `DetectedEvent {event, frame_index, t_ms, clarity}` (frozen), `EventDetector` Protocol `detect(track: PixelTrack) -> list[DetectedEvent] | None` (`None` = cannot order the events), `create_event_detector(config)` → `WristEventDetector` for `"wrist"`; any other value already fails in `EngineConfig.from_env()` (`EngineConfigError`).
- **Wrist heuristic** (`adapters/wrist_events.py`, on the smoothed window track): find the first frame `i` for which some frame in `(i, i + MAX_DOWNSWING_S]` is ≥ `MIN_SWING_RISE` lower, and let `low` = the lowest frame in that span (the downswing bottom); top = highest `h` in `[window start, low]` (the backswing peak, never the finish, which comes after `low`); no such `i` → `None`; impact = lowest `h` in `(top, top + MAX_DOWNSWING_S]`; address = going back from the fastest hand frame before top, the last frame whose 2-D hand speed (body heights/s, `np.gradient` × fps / body scale) is below `STILL_SPEED = 0.05`; if none, the window's first frame. Returns `None` unless `address < top < impact`.
- **Clarity** = `min(1, prominence / FULL_PROMINENCE) × hand visibility at that frame`, `FULL_PROMINENCE = 0.5` body heights; prominence = `h[top] − h[address]` for address and top, `h[top] − h[impact]` for impact; address clarity is 0 when no still frame was found. Clipped to [0, 1].
- All thresholds above are named module constants with a comment "tuned on the tuning split only".
- Event `frame_index` = the full-stream index (`track.frame_index[row]`, never the row), `t_ms` = that frame's presentation timestamp from the track (equals `frame_index × 1000 / fps` on a constant-rate clip).
- **`events` step:** after `pose` done: `events` running → detect → done; `step_timings` gets `events`; `result.events` = `[address, top, impact]` as `SwingEventItem`. Detector returns `None` → reason `no_swing`, `events` reported `stopped`, later steps `skipped`, `main_finding: "cannot_analyse"`, `events` empty (AD-6: the step that rejects is stopped).
- **Pose frame reader:** `VideoReader(path, probe=None)` accepts a known probe (the pipeline passes `ingest`'s probe, so the clip is probed once). New `VideoReader.pose_frames(long_side, start=0, stop=None, step=1) -> Iterator[Frame]`: runs `ffmpeg -nostdin -v error -noautorotate -i <clip> -map 0:v:0 -vf "select='…',scale=W:H:flags=area" -fps_mode passthrough -pix_fmt bgr24 -f rawvideo pipe:1` where select keeps `start ≤ n < stop` and `(n − start) % step == 0`, W×H = the coded size scaled like `_scale_down` (same rounding; unchanged if already ≤ `long_side`), then rotates each small frame with the existing `_ROTATE_CODES`; `t_ms` from `probe.timestamps_ms[index]`; stops (terminates the process) after the last wanted frame or at `frame_count`. Frames are upright BGR exactly like `frames()`. If `ffmpeg` is not on PATH, it falls back to `frames(start, stop, long_side)` filtered by step. A non-zero ffmpeg exit with no frame read raises `UndecodableError` with ffmpeg's stderr tail. Still the only module importing `cv2`.

**Never:**
- No SwingNet (or any other) event adapter; `EVENT_DETECTORS` stays `("wrist",)`.
- No `clip_checks` `swing` key, no view/framing/light checks, no measurements, bands, evidence, key frames (Stories 2.7–2.10). No new `AnalysisResult` fields; `schema_version` unchanged.
- No tuning on, or opening of, evaluation-split clips; `EVAL_DATA_DIR` read-only; no edits to `config/rules.yaml`, `eval/labels.yaml`, PRD/UX/architecture docs, `.env`, `sprint-status.yaml`.
- No pose on frames outside the window in the full-rate pass; no buffering of the whole clip's frames in memory.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| One swing | synthetic track: still 0.5 s, backswing 0.8 s, downswing 0.3 s, finish | 1 candidate; events address < top < impact, top = backswing peak (not the higher finish) | — |
| No swing | standing person / waggle of 0.1 body heights | 0 candidates → `no_swing` in `pose` | — |
| Two swings | two full swings 3 s apart | 2 candidates → `multiple_swings` in `pose` | — |
| Slow finish lowering | finish held then hands lowered over 1.5 s | not a candidate | — |
| No body scale | nose/ankles visibility < 0.5 everywhere | `no_swing` | — |
| Takeaway before clip start | backswing already moving at frame 0 | window starts at 0; address = 0, clarity 0 | — |
| Window at clip end | impact 0.2 s before the last frame | `stop` clamped to `frame_count` | — |
| Offset | swing 6.0 s into a 240 fps clip | absolute `frame_index`, `t_ms = frame_index × 1000/240` | — |
| Unorderable | detector finds address ≥ top (e.g. no still frame and top at window start) | `no_swing`, `events` stopped | — |
| Rotated clip | `-display_rotation -90` marker clip | `pose_frames` output equals `frames(long_side=…)` output (same size, mean abs diff ≤ 3) | — |
| No ffmpeg | `shutil.which("ffmpeg")` → None | OpenCV fallback, same frames | — |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/pipeline.py` -- `analyse()`: today `create_estimator` + `VideoReader(video_path).frames(long_side=POSE_LONG_SIDE)` + `run_pose` on every frame, `track` then `del track`. Replace with coarse pass → `find_swings` → reasons or window pass → `events` step. Keep `report()` helper, `POSE_LONG_SIDE`, `create_estimator`/`run_pose` imported as module names (tests monkeypatch `pipeline.create_estimator` and `pipeline.run_pose`). Rejections currently build the steps from `outcome.reasons`; a swing rejection needs the same shape (pose stopped + later skipped) and the unorderable case stops `events` instead.
- `backend/engine/src/aicoach_engine/ingest.py` -- `IngestOutcome` (frozen, `rejected` = bool(reasons)), `reason_item(rules, code)`. Add `SwingCandidate`, `find_swings`, `swing_window`, constants `COARSE_RATE_HZ`, `MIN_SWING_RISE`, `MAX_DOWNSWING_S`, `TAKEAWAY_BAND`, `WINDOW_MARGIN_S`.
- `backend/engine/src/aicoach_engine/events.py` -- new: port, `DetectedEvent`, `EventDetector`, `create_event_detector`, `HandSignal` helper (`hand_signal(track) -> (h, visibility, body_px)`), `body_scale_px`.
- `backend/engine/src/aicoach_engine/adapters/wrist_events.py` -- new: `WristEventDetector` + `STILL_SPEED`, `FULL_PROMINENCE`. Imports `MIN_SWING_RISE`, `MAX_DOWNSWING_S` from `ingest` (one source).
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` -- `VideoReader.__init__`, `probe()`, `frames()`, `_scale_down`, `_ROTATE_CODES`; add `probe=` and `pose_frames`.
- `backend/engine/src/aicoach_engine/pose.py` -- `PixelTrack` (`xy (n,17,2)`, `visibility`, `frame_index`, `t_ms`, `fps`), `to_px`, `smooth`, `lead_trail`, `JOINTS`; reuse, no change expected.
- `backend/engine/src/aicoach_engine/config.py` -- `EVENT_DETECTORS = ("wrist",)`, `EngineConfigError`; reuse.
- `backend/engine/src/aicoach_engine/result.py` -- `SwingEventItem {event, frame_index, t_ms, clarity}`, `StepTiming`; `rules.py:79` `SwingEvent = Literal["address","top","impact"]`.
- `config/rules.yaml` (read only) -- reasons `no_swing`, `multiple_swings` → guide step `one-swing-light`.
- `backend/tests/engine/conftest.py` -- `FakeEstimator` returns a standing person (nose + ankles only), so every passing-clip test would now be `no_swing`. Give it a wrist trajectory driven by `t_ms` (default: one swing — still until 300 ms, top at 1100 ms, impact at 1400 ms, finish above top after 1700 ms; configurable list of swing start times, or none). Body: nose y 0.1, ankles y 0.9 (normalised).
- `backend/tests/engine/test_analyse.py`, `test_cli.py` -- many tests use 4–20 frame clips and expect `main_finding is None` / pose done. Tests about the passing path use a ≥ 2.2 s clip (`make_clip(..., frames=270)` at 120 fps, 64×48 is fast); tests about fps/rejections keep short clips and assert what they assert today (fps checks are unchanged; a short passing-fps clip now also carries `no_swing`). `test_pose_runs_on_frames_scaled_to_the_long_side` and `test_120_fps_vfr_clip` assume one estimator with every frame: update to two estimators (coarse + window).
- `backend/tests/conftest.py` -- `models` marker gate (`MODELS_DIR` with `pose_landmarker_full.task`); `EVAL_DATA_DIR` label tests show how tuning clips are found.
- `eval/labels.yaml` (read only) -- tuning event frames, e.g. `tuning/ren/IMG_3373.MOV` address 19 / top 109 / impact 143.

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` -- `probe=` argument and `pose_frames()` with the ffmpeg pipe and OpenCV fallback.
- `backend/engine/src/aicoach_engine/events.py` -- port, hand signal, body scale, factory.
- `backend/engine/src/aicoach_engine/adapters/wrist_events.py` -- the wrist heuristic and clarity.
- `backend/engine/src/aicoach_engine/ingest.py` -- swing finder, window, constants; module docstring updated.
- `backend/engine/src/aicoach_engine/pipeline.py` -- coarse pass, swing rejection in `pose`, window pass, `events` step and timing, `result.events`; docstring updated.
- `backend/engine/src/aicoach_engine/__init__.py` -- export the events port names if the package re-exports port types.
- `backend/tests/engine/conftest.py` -- swinging `FakeEstimator` (configurable swings).
- `backend/tests/engine/test_events.py` -- new: synthetic `PixelTrack`/`PoseSequence` fixtures (no video, no model) for every I/O-matrix row of the finder and the detector: one swing, no swing, waggle, two swings, slow finish lowering, no body scale, takeaway before clip start, window clamps, top is the backswing peak although the finish is higher, clarity in [0, 1] and lower with low wrist visibility, lead wrist hidden (visibility 0.05) still works, unorderable → `None`; `create_event_detector` returns the wrist detector; no module under `aicoach_engine.adapters` whose name contains `swingnet` and `EVENT_DETECTORS == ("wrist",)`.
- `backend/tests/engine/test_analyse.py` -- update existing tests (see Code Map); add: 10 s 120 fps synthetic clip with one swing counts estimator calls — coarse estimator gets every `step`-th frame, the full-rate estimator gets exactly the window frames (`t_ms` set equals the window's), and no other frame; swing 6.0 s into a 240 fps clip gives absolute event frames with `t_ms = frame_index × 1000/240` (±0.01 ms); no swing and two swings give the rejections in `pose` (pose stopped, 4 later steps skipped, only one estimator created); unorderable (monkeypatched detector returning `None`) gives `no_swing` with `events` stopped; a passing clip reports `events` running then done and `step_timings` has `pose` and `events`; `EVENT_DETECTOR=swingnet` raises `EngineConfigError` before the clip is read.
- `backend/tests/engine/test_video.py` -- `pose_frames` vs `frames(long_side=…)` on a rotated marker clip and a VFR clip (same indices, `t_ms`, shapes, pixels within mean abs diff 3), `step`/`start`/`stop` selection, scale-down size, fallback with `shutil.which` patched to `None`, given probe not re-probed (monkeypatch `probe` to raise).
- `backend/tests/engine/test_events_models.py` -- new, `@pytest.mark.models` and skipped without `EVAL_DATA_DIR`: `analyse()` with the real factory on the tuning clips listed in `eval/labels.yaml` with `split: tuning` (never evaluation): one swing found, events present, top within ±5 and impact within ±5 frames of the label (regression guard, not the SM targets).

**Acceptance Criteria:**
- Given the backend, when `uv run pytest` runs in `backend/`, then all tests pass (only env-gated `pg`/`models`/`EVAL_DATA_DIR` tests skip) and `uv run lint-imports` keeps both contracts.
- Given `MODELS_DIR=../eval/spike/.models` and `EVAL_DATA_DIR`, when `uv run pytest -m models` runs, then it passes.
- Given a tuning clip, when `MODELS_DIR=../eval/spike/.models uv run aicoach-engine analyse "$EVAL_DATA_DIR/tuning/ren/IMG_3373.MOV" --rules ../config/rules.yaml` runs, then it exits 0 with three `events` (address < top < impact, clarity in [0, 1]) and `step_timings` for `pose` and `events`.
- Given the 14.5 s demo clip `EVAL_DATA_DIR/ekstra/lang-demo-14_5s.MP4` (not a split clip), when it is analysed on this laptop, then the wall time is under 180 s (NFR-1 for a 15 s clip), recorded in the Auto Run Result with the per-pass split; whether it yields one swing or `multiple_swings` is recorded, not asserted.
- Given the backend image, when `docker compose build backend` and the image runs `aicoach-engine analyse` on the mounted tuning clip, then it exits 0 with three events (ffmpeg pipe works in the container).

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 33 findings — high 0, medium 3, low 18, false 6, maybe-false 6
- findings:
  - `[low]` `reject` (blind) `UndecodableError` from the ffmpeg reader is not turned into a rejection — the clip already passed OpenCV's decode probe; an exception is the worker's `failed` (retryable) state per AD-6, as in Story 2.5; no clip shows it.
  - `[low]` `reject` (blind) ffmpeg < 5.1 lacks `-fps_mode` — the image's Debian ffmpeg ran the pipe (docker check, exit 0) and dev has ffmpeg 9.1; a version probe adds a branch for an unseen environment.
  - `[maybe-false]` `defer` (blind) ffmpeg frame numbers never checked against the OpenCV probe — deferred item 1; equal counts on every tuning clip.
  - `[low]` `reject` (blind) truncated ffmpeg stream accepted silently — same behaviour as the Story 2.4 `frames()` reader (already triaged in 2.5); no clip shows it.
  - `[low]` `reject` (blind) silent OpenCV fallback hides an NFR-1 regression — ffmpeg is in the image and on dev PATH; the fallback is correct, only slower; adding logging is new surface.
  - `[low]` `reject` (blind) ffmpeg subprocess cleanup relies on generator close; `wait()` unbounded — the generator's `finally` terminates the process when it is released; ffmpeg exits on SIGTERM/TerminateProcess; a kill fallback adds branches for an unseen hang.
  - `[false]` `reject` (blind) `pose` done detail "Read N frames" is inaccurate — the probe does read all N frames, and the spec requires this detail unchanged.
  - `[low]` `reject` (blind) spec/code drift (timestamp gradient, `xy` in `HandSignal`, `TAKEAWAY_LOOKBACK_S`) — the fix is editing this build's spec; the deviations are recorded in the Auto Run Result implementation notes.
  - `[low]` `patch` (blind) `test_cli.py` not updated; `__init__` exports not added — the `__init__` task was conditional (the package does not re-export port types); the CLI part is real: grouped with the verification-gap CLI row below.
  - `[maybe-false]` `defer` (blind) fast drop after the finish gives a false `multiple_swings` — deferred item 2.
  - `[low]` `patch` (blind) `pose_frames` rotations 90/180 untested — grouped with the verification-gap rotation row below.
  - `[low]` `reject` (blind) window pass decodes from frame 0 — real cost (33.9 s of 96.5 s on the 14.5 s clip) but NFR-1 holds; input seeking needs keyframe/PTS trimming logic and its own index checks.
  - `[low]` `reject` (blind) `test_events_models.py` reads `labels.yaml` at collection — `labels.yaml` is committed and its schema (split required) is enforced by `test_labels.py`.
  - `[low]` `reject` (blind) spec holds machine-specific paths — the fix is editing this build's spec; the paths are the author's documented `EVAL_DATA_DIR`.
  - `[maybe-false]` `defer` (edge) no-person frames at (0, 0) make a fake hand peak — deferred item 3.
  - `[maybe-false]` `defer` (edge) fast hand drop after the finish counted as a second candidate — same root cause as the blind row; deferred item 2.
  - `[low]` `reject` (edge) ffmpeg/`OSError` failure leaves `pose` running — same as the blind `UndecodableError` row.
  - `[low]` `reject` (edge) partial ffmpeg read cuts the window track — same as the blind truncation row.
  - `[maybe-false]` `defer` (edge) ffmpeg exits 0 with no frames, giving a misleading `no_swing` — only reachable through a frame-numbering mismatch; grouped with deferred item 1.
  - `[maybe-false]` `defer` (edge) ffmpeg `n` differs from OpenCV's grab index — deferred item 1.
  - `[low]` `reject` (edge) ffmpeg ignores SIGTERM and `wait()` blocks — same as the blind cleanup row.
  - `[false]` `reject` (edge) an earlier fast drop inside the window margin fixes `low` on the wrong motion — the margin is 0.5 s before a takeaway at address level; a drop of >= 0.3 body heights there would itself be a swing (`multiple_swings`), and waggles are far smaller.
  - `[false]` `reject` (edge) detector may return a malformed events list — the only detector returns exactly [address, top, impact] after the `address < top < impact` check, or `None`.
  - `[low]` `reject` (edge) `conftest.py` swing fixture divides by zero for swings < ~100 ms apart — test-only fixture; no test builds such swings.
  - `[low]` `reject` (edge) `labels.yaml` missing `split` breaks collection — same as the blind collection row.
  - `[medium]` `patch` (verification-gap) timestamp-based hand speed untested on uneven timing — added `test_address_uses_timestamps_over_a_half_rate_stretch` (fails with the frame-count formula: address 60 vs 61).
  - `[medium]` `patch` (verification-gap) `pose_frames` w/h swap for rotations 270/180 untested — `test_pose_frames_match_frames_on_a_rotated_clip` now parametrized over display rotations -90/90/180 x long_side.
  - `[low]` `reject` (verification-gap) short or mid-skip ffmpeg read gives wrong indices silently — same root cause as deferred item 1 / the truncation row.
  - `[medium]` `patch` (verification-gap) no CLI test covers a successful run with events — `test_analyse_prints_the_result` now uses a 270-frame clip and asserts `main_finding` null, no reasons, three events.
  - `[false]` `reject` (intent) speed only verified manually — NFR-1 was measured end to end on the 14.5 s demo clip (96.5 s, re-run in review: 97 s) and in the container; the automated `bench` is Story 2.11.
  - `[false]` `reject` (intent) port takes a `PixelTrack`, not a `PoseSequence` — the `PixelTrack` is the windowed `PoseSequence` after `to_px` and the 6 Hz filter the AC requires before detection.
  - `[false]` `reject` (intent) top is not the literal highest point in the window — the AC pairs "highest wrist point" with "impact is the lowest point after top"; the finish comes after impact, so the backswing peak is the AC's top.
  - `[low]` `reject` (intent) events do not yet match labels frame for frame (impact 1-3 frames early, address noisy) — the AC defines impact as the lowest wrist point and leaves the constants to tuning; the targets are scored in Story 2.11 on the evaluation set and tuned in 2.12 (residual risks).

## Design Notes

- **Reader cost (Story 2.5 note):** tuning clips are 4K HEVC 10-bit (`yuv420p10le`). Measured on IMG_3373 (204 frames): OpenCV grab only 18.6 ms/frame; grab + retrieve + resize 125.8 ms/frame; raw retrieve without conversion still 83 ms and unusable (10-bit treated as 8UC1); ffmpeg pipe with `scale` in the filter graph 31.3 ms/frame including decode. End-to-end MediaPipe full-rate pass via the pipe: ~50 ms/frame (vs ~195). The spike notes already said "scale in the decoder, not after it". The memlog note "OpenCV decodes the swing window" is an implementation detail, not an AD rule; OpenCV still probes fps/timestamps/rotation (AD-15 unchanged), and the ffmpeg CLI is already in the image. Rough 10 s clip budget: probe ~22 s + coarse (decode ~22 s + 300 poses ~11 s) + window (decode to window end ≤ 22 s + 240 frames ~12 s) ≈ 90 s < 120 s.
- **Prototype on the 9 tuning clips** (scratch, full-rate MediaPipe Full, this heuristic): exactly 1 candidate on every clip; top error vs labels 0, +1, +1, +2, +3, +4, 0, +2, +2 frames; impact −2, −2, −3, −3, −1, −2, −3, −3, −2 (the lowest hand point comes 2–3 frames, ~20 ms, before the labelled ball contact); address with `STILL_SPEED` 0.05 is noisy (−23 … +31 frames; labels mark the club head leaving the ball, hands move later). The AC defines impact as the lowest wrist point, so no offset is added here; Story 2.11 scores it and Story 2.12 may tune the named constants on the tuning split.
- **Two estimator instances:** MediaPipe VIDEO mode tracks across timestamps; replaying earlier timestamps in one instance would be clamped and could carry tracking state from the end of the clip.
- **`events` stopped on unorderable:** AD-6 says the step that rejects is stopped. The swing count runs in `pose`; the order check needs the full-rate window, which exists only after `pose` is done.
- **`t_ms`** comes from presentation timestamps (AD-14/15); on a constant-rate synthetic clip it equals `frame_index × 1000 / fps`, which is what the AC's 240 fps test asserts.
- **`swing` clip check** is left to Story 2.7 (its AC owns the `clip_checks` keys and their `display`).
- Engine-only story: no browser check (D12).

## Verification

**Commands:**
- `cd backend && uv run pytest` -- expected: green.
- `cd backend && uv run lint-imports` -- expected: contracts kept.
- `cd backend && MODELS_DIR="../eval/spike/.models" EVAL_DATA_DIR="D:/IBE160 Prog m KI/AIcoach-eval-data" uv run pytest -m models` -- expected: green.
- `cd backend && MODELS_DIR="../eval/spike/.models" uv run aicoach-engine analyse "D:/IBE160 Prog m KI/AIcoach-eval-data/tuning/ren/IMG_3373.MOV" --rules ../config/rules.yaml` -- expected: exit 0, three events.
- Same command on `ekstra/lang-demo-14_5s.MP4`, timed -- expected: < 180 s.
- `docker compose build backend` then `docker run --rm --platform linux/amd64 -v "<repo>/config:/app/config:ro" -v "<EVAL_DATA_DIR>/tuning/ren:/clips:ro" <backend image> aicoach-engine analyse /clips/IMG_3373.MOV --rules /app/config/rules.yaml` -- expected: exit 0, three events.

## Auto Run Result

Implemented 2026-12-01 on the Windows dev laptop (i7-4770).

- `uv run pytest` (backend): 338 passed, 13 skipped (pg / models gates). `uv run lint-imports`: 2 contracts kept.
- `uv run pytest -m models` with `MODELS_DIR=../eval/spike/.models` and `EVAL_DATA_DIR`: 10 passed (9 tuning clips + the Story 2.5 model test), top and impact within ±5 frames of the labels on every tuning clip.
- CLI on `tuning/ren/IMG_3373.MOV`: exit 0, ~22 s wall; events address 34 / top 109 / impact 140 (labels 19 / 109 / 143), clarity 0.87 / 0.97 / 0.95; `step_timings` pose 20.3 s, events 2.7 ms.
- `ekstra/lang-demo-14_5s.MP4` (14.5 s, 4K120, rotation 90): wall 96.5 s (< 180 s). Split: probe 27.7 s, coarse pass 34.8 s (every 4th frame), window pass 33.9 s (frames 836–1048, decoding from frame 0 to the window end). **One swing** found (takeaway 896 / top 956 / impact 988 coarse); events address 859 / top 955 / impact 990.
- Docker: `docker compose build backend`, then the image on the mounted `IMG_3373.MOV`: exit 0, three events (35 / 109 / 140), pose 23.2 s.

Implementation notes:
- `pose_frames` pixels equal `frames()` exactly when unscaled; with scaling, smooth content (marker clip) differs by < 0.4 mean abs, but `testsrc`'s sharp edges differ by ~9 (swscale vs OpenCV area filters), so the VFR clip comparison is made unscaled and the scaled VFR read checks indices, `t_ms` and shapes.
- Hand speed for address uses `np.gradient` over the presentation timestamps (equal to `np.gradient × fps` on a constant-rate clip) so the half-rate head of iPhone clips is not read as double speed.
- `HandSignal` also carries the hand point `xy` (needed for the 2-D speed); `hand_signal(track)` returns `None` when there is no body scale.

**Summary:** The `pose` step now runs a coarse pose pass (~30 samples/s) over the whole clip, finds swing candidates from a body-scaled hand-height signal (both wrists, visibility-weighted), rejects 0 / >1 candidates as `no_swing` / `multiple_swings` (guide step `one-swing-light`), and runs full-rate pose only on takeaway - 0.5 s ... impact + 0.5 s. A new `events` step runs the `EventDetector` port (default wrist-height heuristic) and fills `events` with address/top/impact, full-stream `frame_index`, PTS `t_ms` and clarity; unorderable events give `no_swing` with `events` stopped. Pose frames are read through an ffmpeg pipe that scales in the decoder (OpenCV fallback without ffmpeg), cutting the reader cost from ~126 to ~31 ms per 4K frame.

**Files changed:**
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` — `VideoReader(probe=...)`, `pose_frames()` ffmpeg pipe + fallback.
- `backend/engine/src/aicoach_engine/events.py` (new) — events port, factory, body scale, hand signal.
- `backend/engine/src/aicoach_engine/adapters/wrist_events.py` (new) — wrist-height detector and clarity.
- `backend/engine/src/aicoach_engine/ingest.py` — swing finder, window, named constants.
- `backend/engine/src/aicoach_engine/pipeline.py` — coarse pass, swing rejection, window pass, `events` step and timing.
- Tests: `tests/engine/test_events.py`, `test_events_models.py` (new); `conftest.py` (swinging fake estimator), `test_analyse.py`, `test_video.py`, `test_cli.py`.

**Review findings:** 33 (high 0, medium 3, low 18, false 6, maybe-false 6). Patched 3 entries (5 rows: 3 medium, 2 low), all tests only. Deferred 3 entries (all maybe-false, medium if true): ffmpeg/OpenCV frame numbering, fast lowering after the finish, no-person frames at (0, 0). Rejected 22, each with its reason in the Review Triage Log.

**Follow-up review recommendation:** false — the patches added tests only; no production code changed after review, so no unverified risk comes from them. Patched counts: high 0, medium 3, low 0.

**Verification (orchestrator re-run after review):**
- `uv run pytest` — 345 passed, 13 skipped (pg / models / EVAL_DATA_DIR gates). `uv run lint-imports` — 2 kept.
- `MODELS_DIR=../eval/spike/.models EVAL_DATA_DIR=... uv run pytest -m models` — 10 passed (run before the test-only patches, which do not touch these tests).
- CLI on `tuning/ren/IMG_3373.MOV` — exit 0; events 34 / 109 / 140; pose 21.8 s, events 2.3 ms.
- `ekstra/lang-demo-14_5s.MP4` — wall 97 s (< 180 s); one swing; events 859 / 955 / 990.
- Container (`g121-naalsund-backend:latest`, built from this tree) on IMG_3373 — exit 0, events 35 / 109 / 140, `pose_backend` mediapipe.
- Browser check: skipped — engine-only story (D12).

**Residual risks:**
- Impact is the lowest hand point, 1-3 frames before the labelled ball contact on the tuning clips (target +/-1 on the evaluation set); address is noisy (-23 ... +31 frames). Story 2.11 scores, 2.12 tunes the named constants on the tuning split.
- NFR-1 for a 10 s clip is projected (~90 s), measured only for the 14.5 s clip (97 s); the window pass decodes from frame 0, and the ingest probe is still a full OpenCV grab pass.
- Without ffmpeg on PATH the reader falls back to OpenCV (correct but ~4x slower).

**Manual checks pending:** none for this story.
