---
title: 'Story 2.5: Estimate pose behind a port in body-relative units'
type: 'feature'
created: '2026-12-01'
status: 'done'
baseline_revision: '55e5d122dabe98939a55aa7f8d6aa3bff72885bf'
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

**Problem:** `analyse()` reads the clip but never runs a pose model. There is no `PoseEstimator` port, no `PoseSequence`, no model loading from `MODELS_DIR`, and no shared pixel/smoothing/body-unit pipeline, so Stories 2.6–2.10 have no joints to work on and nothing stops measurements from depending on the pose library, camera distance or aspect ratio.

**Approach:** Add the pose port (`pose.py`: `Joint` enum, `PoseSequence`, `PoseEstimator` protocol, lead/trail mapping, `to_px()`, gap interpolation + 6 Hz zero-phase Butterworth, body-height unit), a manifest-checked model loader, a MediaPipe adapter (Tasks `PoseLandmarker`, VIDEO mode) and an RTMPose adapter (rtmlib, lazy import), wire the selected adapter into the `pose` step of `analyse()`, guard licences/imports with tests, and fetch the manifest models when the backend image is built.

## Boundaries & Constraints

**Always:**
- Package path is `backend/engine/src/aicoach_engine/` (src layout, same package as the epics' path).
- `Joint` is a `StrEnum` with exactly 17 members in this order: `nose`, then for `l`, `r` × `shoulder, elbow, wrist, hip, knee, ankle, heel, foot_index` (values `l_shoulder` …). Every `PoseFrame` holds all 17 joints: `x`, `y` normalised to the upright frame (origin top-left), `visibility` in [0, 1]. A joint the model lacks, or a frame with no person, gets `x = y = 0.0`, `visibility = 0.0`.
- `PoseSequence.frame_w/frame_h` are the upright full-resolution clip size (`VideoProbe.width/height`); pose may run on frames scaled down to a 1280 px long side, but normalised coordinates make that invisible.
- MediaPipe: `visibility` = landmark `visibility` clipped to [0, 1]; indices 0 nose, 11/12 shoulders, 13/14 elbows, 15/16 wrists, 23/24 hips, 25/26 knees, 27/28 ankles, 29/30 heels, 31/32 foot index (MediaPipe left = anatomical left). Timestamps passed to `detect_for_video` are strictly increasing integers (`max(round(t_ms), last + 1)`). The adapter imports no `cv2` (BGR→RGB by NumPy slicing).
- RTMPose: COCO-17 keypoints in pixels of the frame it ran on → divide by that frame's width/height; score clipped to [0, 1]; heel and foot index get visibility 0. Largest detected person box is used; no person → all joints visibility 0.
- Model files: each adapter names the manifest entries it needs; the loader reads `MANIFEST.yaml` (default: the committed `backend/models/MANIFEST.yaml`, located as `Path(__file__).resolve().parents[3] / "models" / "MANIFEST.yaml"` from the engine package; overridable by argument for tests), reads the file only from `MODELS_DIR`, checks SHA-256, and raises `ModelFileError` whose message names the file and the manifest path for: missing manifest entry, missing file, checksum mismatch. No network access, no download, no cache dir.
- `POSE_BACKEND` → adapter via one factory `create_estimator(config)`; unknown value already fails in `EngineConfig.from_env()` with `EngineConfigError` before anything runs. `pose_backend` in the result is the config value.
- Lead/trail: one function `lead_trail(part) -> tuple[Joint, Joint]` returning `(l_<part>, r_<part>)` for every clip; no clip/handedness parameter.
- Geometry only on pixel tracks: `to_px(seq)` multiplies x by `frame_w`, y by `frame_h`; `distance_px`/`angle_deg` helpers take pixel points.
- Smoothing on pixel tracks at the clip's own fps: first, runs of frames with visibility < 0.5 that are bounded by good frames on both sides and last ≤ 100 ms (run length × 1000/fps ≤ 100) are linearly interpolated; then a 2nd-order 6 Hz low-pass Butterworth runs forward-backward (`scipy.signal.filtfilt`, zero phase). Frames in longer low-visibility runs (or with no good neighbour) keep their raw values after filtering, so smoothing never invents them; visibilities are never changed. If the sequence is too short for `filtfilt`'s padding, use `padlen = n - 1`; with < 3 frames return unfiltered.
- Body unit: `body_height_px(track, frame_index)` = pixel distance from `nose` to the midpoint of `l_ankle`/`r_ankle` at that frame; raises `PoseError` if nose or both ankles have visibility < 0.5 or the height is ≤ 0 (never guess). `to_body_ratio(px, height_px)` gives unit `body_height_ratio`.
- In `analyse()`, the `pose` step (after ingest passes) creates the estimator, decodes frames once (scaled to 1280 px long side), runs pose on every frame, builds `PoseSequence`, then `to_px` + `smooth`. The step detail stays "Read N frames at F fps". Rejected clips never load a model.

**Never:**
- No `mediapipe`/`rtmlib` import outside `aicoach_engine.adapters.*` (import-linter contract). No `rtmlib`/`onnxruntime` dependency added (RTMPose failed NFR-1 in the spike; the adapter imports `rtmlib` lazily and raises `PoseBackendError` "rtmlib is not installed" if missing). No RTMPose entries in `MANIFEST.yaml`.
- No event detection, swing window, measurements, rule evaluation, evidence or key frames (Stories 2.6–2.10). No new result fields.
- No runtime download; no writes outside `out_dir`; no reading `.env`; never open evaluation-split clips; `EVAL_DATA_DIR` read-only.
- No edits to `config/rules.yaml`, `eval/labels.yaml`, PRD/UX/architecture docs.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| MediaPipe fixture | 33 landmarks (x, y, vis incl. 1.2 and -0.1) | 17 joints, values copied, vis clipped to [0,1] | — |
| RTMPose fixture | 17 kpts in px on a 640×360 frame, scores incl. 1.7 | x/640, y/360, vis clipped; heels/foot index vis 0 | — |
| No person | model returns nothing | 17 joints at (0, 0), vis 0 | — |
| Unknown backend | `POSE_BACKEND=openpose` | `analyse()` raises before reading the clip | `EngineConfigError` naming allowed values |
| Missing model | `MODELS_DIR` empty | — | `ModelFileError` naming `pose_landmarker_full.task` and the manifest path |
| Bad checksum | file bytes differ | — | `ModelFileError` naming file, manifest, "SHA-256" |
| Aspect ratio | segment with px Δ (100, 100) in 1080×1920 and 1920×1080 | `angle_deg` 45 in both | — |
| Smoothing | 2 Hz sine + 20 Hz jitter at 120 fps | 20 Hz amplitude ≤ 10 % of input; 2 Hz amplitude ≥ 90 % kept (interior) | — |
| Short gap | 10 frames vis 0.1 at 120 fps (83 ms) between good frames | linearly interpolated before filtering | — |
| Long gap | 30 frames vis 0.1 (250 ms) | raw values kept | — |
| Scale | same synthetic swing at 0.5× | identical body ratios (≤ 1e-9) | — |
| Body height unreadable | nose vis 0.2 at address | — | `PoseError` |

</intent-contract>

## Code Map

- `backend/engine/src/aicoach_engine/config.py` -- `EngineConfig` (`pose_backend`, `models_dir`, `event_detector`) and `EngineConfigError`; reuse, no change needed.
- `backend/engine/src/aicoach_engine/pipeline.py` -- `analyse()`; pose step today = `ingest()` only. Add estimator creation + frame loop after `outcome.rejected` is false; keep `report("pose","done", f"Read {probe.frame_count} frames at …")`; pose timing must include pose inference. Keep the PoseSequence/track in a local for Story 2.6.
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` -- `VideoReader.frames(start, stop)` yields upright BGR `Frame`; add an optional `long_side: int | None = None` that resizes after rotation with `cv2.resize(..., INTER_AREA)` keeping aspect (only this module imports `cv2`). `ingest()` constructs its own reader; the pipeline opens a second `VideoReader(video_path)` for frames.
- `backend/engine/src/aicoach_engine/adapters/__init__.py` -- docstring already says only adapters import `cv2`/`mediapipe`/`rtmlib`.
- `backend/engine/pyproject.toml` -- add `mediapipe>=1.2.3` (it pulls `opencv-contrib-python`, already excluded in `backend/pyproject.toml` `[tool.uv] exclude-dependencies`, so headless cv2 stays the only OpenCV). Then `uv lock`/`uv sync` in `backend/`.
- `backend/pyproject.toml` -- `[tool.importlinter]` exists with the AD-1 forbidden contract; add a second forbidden contract (source `aicoach_engine`, forbidden `mediapipe`, `rtmlib`, `ignore_imports` for `aicoach_engine.adapters.** -> mediapipe` / `-> rtmlib`). Add pytest marker `models: runs the real pose models (needs MODELS_DIR with the files)`; `tests/conftest.py::pytest_collection_modifyitems` shows how `pg` is gated — gate `models` the same way (skip unless the model file is present in `MODELS_DIR`).
- `backend/models/MANIFEST.yaml` -- one entry `pose_landmarker_full` (file, url, sha256, licence Apache-2.0). Unchanged.
- `backend/Dockerfile` -- comment says models are fetched "once the week-1 spike fills it": add a build step that downloads every manifest entry into `/app/models` and verifies SHA-256 (a small `backend/scripts/fetch_models.py`, stdlib + `yaml` from the venv; build fails on mismatch). `.dockerignore` already excludes `models/*` except the manifest.
- `backend/tests/engine/test_analyse.py`, `test_cli.py` -- existing passing-clip tests run `analyse()` on synthetic ffmpeg clips with no models; give them a fake estimator via an autouse fixture in `backend/tests/engine/conftest.py` that monkeypatches `aicoach_engine.pipeline.create_estimator` (tests that need the real factory opt out). `test_cli.py::test_installed_script_prints_utf8_json` runs the installed script in a subprocess on a 60 fps passing clip — it cannot be monkeypatched: switch it to a 24 fps rejection clip with an em dash-free assertion on UTF-8 JSON (rejections load no model), or set `MODELS_DIR` and mark `models`.
- `backend/tests/test_engine_isolation.py` -- `test_import_linter_contract_is_kept` runs `lint-imports` with `encoding="utf-8"`; reuse its subprocess pattern.
- `eval/spike/spike.py` (read only) -- `MediaPipeRunner` (lines ~318–345) and `RTMPoseRunner` (~347–379) show the working mediapipe/rtmlib calls; `eval/spike/.models/` (git-ignored) holds `pose_landmarker_full.task` with the manifest SHA-256, usable as `MODELS_DIR` for local `-m models` runs.

## Tasks & Acceptance

**Execution:**
- `backend/engine/src/aicoach_engine/pose.py` -- new: `Joint`, `JOINTS` (tuple in enum order), `JointPoint {x, y, visibility}` (frozen dataclass), `PoseFrame {frame_index, t_ms, joints: Mapping[Joint, JointPoint]}`, `PoseSequence {frame_w, frame_h, frames}`, `PoseEstimator` Protocol (`name`, `estimate(rgb, t_ms) -> dict[Joint, JointPoint]`, `close()`), `missing_joints()` helper, `PoseError`, `PoseBackendError`, `create_estimator(config)`, `run_pose(estimator, frames, frame_w, frame_h) -> PoseSequence`, `lead_trail(part)`, `PixelTrack` (NumPy `xy` (n, 17, 2), `visibility` (n, 17), `frame_index`, `t_ms`, `fps`), `to_px(seq, fps)`, `distance_px`, `angle_deg`, `smooth(track, cutoff_hz=6.0, max_gap_ms=100.0, min_visibility=0.5)`, `body_height_px(track, frame_index)`, `to_body_ratio(px, height_px)`.
- `backend/engine/src/aicoach_engine/models.py` -- new: `ModelFileError`, `DEFAULT_MANIFEST`, `load_model_bytes(name, models_dir, manifest=DEFAULT_MANIFEST) -> bytes` and `model_path(...)` (same checks, returns the verified path).
- `backend/engine/src/aicoach_engine/adapters/mediapipe_pose.py` -- new: `map_landmarks(landmarks) -> dict[Joint, JointPoint]` (pure, fixture-testable) and `MediaPipePoseEstimator(models_dir, manifest=...)` (VIDEO mode, `num_poses=1`, model from bytes).
- `backend/engine/src/aicoach_engine/adapters/rtmpose.py` -- new: `map_keypoints(keypoints, scores, width, height)` (pure) and `RTMPoseEstimator(models_dir, manifest=...)` with lazy `rtmlib` import, manifest names `rtmpose_m`, `yolox_m_humanart` (`.onnx` files).
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` -- `frames(..., long_side=None)` resize.
- `backend/engine/src/aicoach_engine/pipeline.py` -- run pose in the `pose` step as in Boundaries; `close()` the estimator in `finally`.
- `backend/engine/pyproject.toml`, `backend/pyproject.toml`, `backend/uv.lock` -- mediapipe dependency, import-linter contract, `models` marker.
- `backend/scripts/fetch_models.py`, `backend/Dockerfile` -- build-time fetch + SHA-256 check of manifest models into `/app/models`.
- `backend/tests/engine/conftest.py`, `test_analyse.py`, `test_cli.py` -- fake estimator fixture; analyse tests assert the factory receives the config backend and that rejections never create an estimator; real-factory test for a missing model file (`MODELS_DIR=tmp`) raising `ModelFileError`.
- `backend/tests/engine/test_pose.py` -- new: Joint enum exact, lead/trail fixed for every part, `to_px` 45° in both frames, filter attenuation 20 Hz vs 2 Hz, short/long gap handling, scale-invariance of ratios at 0.5×, body height `PoseError`.
- `backend/tests/engine/test_pose_adapters.py` -- new: shared contract test parametrised over both adapters' mapping functions with fixture outputs (17 joints, normalised, vis in [0,1], missing → 0); loader tests (missing entry/file, bad SHA, messages name file + manifest) with network sockets blocked (monkeypatch `socket.socket.connect`/`create_connection` to raise); `@pytest.mark.models` test running `MediaPipePoseEstimator` on a decoded tuning frame (`EVAL_DATA_DIR/tuning/ren/IMG_3373.MOV` if present, else a synthetic frame) with sockets blocked, asserting 17 joints with valid ranges.
- `backend/tests/test_engine_isolation.py` -- assert the new contract exists and is kept; negative test: copy the engine source to `tmp_path`, add a non-adapter module importing `mediapipe`, run `lint-imports` with a temp config holding only that contract, expect failure.
- `backend/tests/test_licences.py` -- new: fail if `uv.lock` has a package named `ultralytics*` or `yolo*`, or a manifest licence matching AGPL or non-commercial (`NC`, `non-commercial`, `noncommercial`), each checked against injected bad samples too.

**Acceptance Criteria:**
- Given the backend, when `uv run pytest` runs in `backend/`, then all tests pass (only env-gated `pg`/`models` tests skip).
- Given `MODELS_DIR` pointing at a folder holding `pose_landmarker_full.task`, when `uv run pytest -m models` runs, then the real-model test passes with network sockets blocked.
- Given a tuning clip (read only), when `MODELS_DIR=<models folder> uv run aicoach-engine analyse "$EVAL_DATA_DIR/tuning/ren/IMG_3373.MOV" --rules ../config/rules.yaml` runs, then it exits 0 and stdout is `AnalysisResult` JSON with `pose_backend: "mediapipe"` and `clip.fps` 120; with `MODELS_DIR` empty it exits 1 with a message naming the model file and the manifest.
- Given the backend image, when `docker compose build backend` runs, then it fetches and SHA-checks the manifest models, and `aicoach-engine analyse` on a mounted tuning clip inside the container exits 0 with `pose_backend: "mediapipe"`.

## Spec Change Log

## Review Triage Log

### 2026-12-01 — Review pass
- verdicts: 37 findings — high 0, medium 4, low 23, false 10, maybe-false 0
- findings:
  - `[low]` `reject` (blind) `smooth()` uses the nominal fps on VFR clips — AD-15 defines the clip's fps as the median-interval rate and the spec says "at the clip's own fps"; iPhone VFR is a short 60 fps head before the swing, so the effect on the swing window is negligible; resampling adds a new code path.
  - `[low]` `reject` (blind) adapters do not clip/guard x/y — out-of-range normalised coordinates are valid (a joint outside the frame; Story 2.7 may use them); NaN output from MediaPipe was never observed; a guard adds branches for undemonstrated input.
  - `[false]` `reject` (blind) a clip with no person is not rejected — `body_out_of_frame` is Story 2.7's rejection; 2.5 only delivers the joints with visibility 0.
  - `[false]` `reject` (blind) no closing step event when pose raises — an exception from `analyse()` is the worker's `failed` state (AD-6), same contract as Story 2.4.
  - `[low]` `reject` (blind) no per-frame progress; detail uses the probe frame count — no AC asks for per-frame progress; frame-loop shortfall is the Story 2.4 reader behaviour (already triaged there).
  - `[medium]` `patch` (blind) `fetch_models.py` untested — grouped with the verification-gap row below; `backend/tests/test_fetch_models.py` added.
  - `[low]` `reject` (blind) manifest `file`/`url`/`sha256` not validated — the manifest is a committed, reviewed file; a traversal needs a malicious commit.
  - `[false]` `reject` (blind) licence guard only checks names; bans the YOLOX name — the AC asks exactly for "ultralytics or another YOLO package" in the lock and AGPL/non-commercial in the manifest; rtmlib/YOLOX are not installed.
  - `[false]` `reject` (blind) mediapipe's sounddevice/matplotlib may break the slim image — the built image ran `aicoach-engine analyse` with MediaPipe inference on a tuning clip, exit 0.
  - `[low]` `patch` (blind) UTF-8 installed-script test now sees only ASCII — grouped with the verification-gap row below.
  - `[low]` `reject` (blind) real-model test weak without the tuning clip; native network not blocked — env-gated by design; it ran with the tuning clip in this story's verification.
  - `[medium]` `patch` (blind) `RTMPoseEstimator.estimate` untested — grouped with the adapter-estimate row below.
  - `[low]` `reject` (blind) model filename duplicated in tests/conftest — a manifest rename is a deliberate change that would also touch the adapter constant; unlikely.
  - `[low]` `reject` (blind) double colour flip for RTMPose — RTMPose is not the selected backend; perf only.
  - `[low]` `reject` (blind) download test uses substring matching — works as a static guard; the import-linter suggestion adds a contract for an unseen risk.
  - `[low]` `reject` (edge) frames() ending early gives a shorter track with the probe count in the detail — Story 2.4 reader behaviour; no clip shows it; guard undemonstrated.
  - `[low]` `reject` (edge) NaN landmark propagates — same as blind x/y row.
  - `[low]` `reject` (edge) non-finite xy spreads through filtfilt — same root cause as the NaN row.
  - `[low]` `reject` (edge) `long_side <= 0` — only caller passes 1280.
  - `[low]` `reject` (edge) malformed manifest entry gives a traceback — the build still fails (non-zero exit), which is the required outcome.
  - `[low]` `reject` (edge) manifest file in a subdirectory — no such entry; unlikely.
  - `[false]` `reject` (edge) stale SHA in `MODELS_DIR` fails rather than skips the models test — a wrong model file is a real failure the test should report.
  - `[low]` `patch` (edge) UTF-8 assertion deleted — grouped with the verification-gap row below.
  - `[low]` `reject` (edge) models test checks [0,1] only for hips — out-of-range coordinates are valid (see x/y row).
  - `[false]` `reject` (intent) contract test runs mapping functions, not `estimate()` — the AC asks for a contract test "against fixture outputs", which the mapping functions are; the estimate paths are now also tested (patch row below).
  - `[false]` `reject` (intent) `-m models` runs MediaPipe only — the AC's `[ASSUMPTION]` runs real models "when MODELS_DIR holds the files"; RTMPose files are not in the manifest (Design Notes).
  - `[low]` `reject` (intent) `POSE_BACKEND` test uses the fake estimator — the real factory is tested for both backends' failure paths and MediaPipe in the models test.
  - `[low]` `reject` (intent) socket blocking is Python-level only — MediaPipe loads from bytes passed by the adapter; the model test runs offline.
  - `[low]` `reject` (intent) "only after to_px" is a convention — helpers are documented for pixel points; enforcing types adds surface no consumer needs yet.
  - `[low]` `reject` (intent) VFR smoothing uses the probe fps — same as blind row.
  - `[false]` `reject` (intent) body height read at frame 0, not address — `body_height_px(track, frame_index)` takes the address frame; address exists from Story 2.6.
  - `[false]` `reject` (intent) YOLOX banned by the broad reading — same as blind licence row.
  - `[false]` `reject` (intent) CLI now needs models; passing-clip subprocess check removed — pose must run for a readable clip (AC); in-process CLI tests still cover passing clips.
  - `[medium]` `patch` (verification-gap) MediaPipe `estimate()` (timestamp clamp, `pose_landmarks[0]`) only covered by a skipped test — stub-based tests for both adapters' `estimate()` added to `test_pose_adapters.py`.
  - `[low]` `patch` (verification-gap) pipeline scale-down never observed — `test_analyse.py` test with `POSE_LONG_SIDE` patched to 32 asserts (24, 32, 3) frames.
  - `[medium]` `patch` (verification-gap) `fetch_models.py` SHA/exit code untested — `tests/test_fetch_models.py` with `file://` URLs (mismatch → exit 1, no target/.part; match → written; existing kept).
  - `[low]` `patch` (verification-gap) installed-script UTF-8 test lost its non-ASCII check — temp rules copy with an em dash in the `fps_below_30` label, asserted in UTF-8 stdout.

## Design Notes

- **Pose on every frame (for now):** there is no swing window until Story 2.6, so 2.5 runs pose on every decoded frame once. NFR-1 note for 2.6: replace this with the coarse pass + full-rate window (AR-2) and reuse one decode pass.
- **RTMPose without models or rtmlib:** the spike measured RTMPose-m at 225 s for a 10 s clip (fails NFR-1) and `MANIFEST.yaml` lists only the chosen backend. The adapter is real code with a fixture-tested mapping, but selecting it without rtmlib installed or without `rtmpose_m`/`yolox_m_humanart` manifest entries stops with `PoseBackendError`/`ModelFileError` naming what is missing. Its `-m models` run is therefore skipped.
- **Manifest location:** the committed manifest is the SHA source of truth; it is found relative to the engine package (`/app/models/MANIFEST.yaml` in the image, `backend/models/MANIFEST.yaml` in dev), while the files come from `MODELS_DIR`. The engine config stays the three variables the AC names.
- **Filter order:** "2nd-order Butterworth, filtfilt" = 4th-order zero-lag effective response, the usual biomechanics choice; −3 dB stays near 6 Hz after the double pass for this purpose.
- **No-person frames** use (0, 0) with visibility 0 so every frame has every joint; Story 2.7 (body out of frame) reads visibility.
- `mediapipe` pulls non-headless OpenCV, which the workspace excludes; the adapter stays `cv2`-free, so the image needs no `libgl1`.
- Engine-only story: no browser check (D12).

## Verification

**Commands:**
- `cd backend && uv sync` -- expected: mediapipe installed, no `opencv-contrib-python` (non-headless) in the venv.
- `cd backend && uv run pytest` -- expected: green.
- `cd backend && MODELS_DIR="../eval/spike/.models" uv run pytest -m models` -- expected: green.
- `cd backend && uv run lint-imports` -- expected: both contracts kept.
- `cd backend && MODELS_DIR="../eval/spike/.models" uv run aicoach-engine analyse "D:/IBE160 Prog m KI/AIcoach-eval-data/tuning/ren/IMG_3373.MOV" --rules ../config/rules.yaml` -- expected: exit 0, `pose_backend` mediapipe.
- `docker compose build backend` then `docker run --rm --platform linux/amd64 -v "<repo>/config:/app/config:ro" -v "<EVAL_DATA_DIR>/tuning/ren:/clips:ro" <backend image> aicoach-engine analyse /clips/IMG_3373.MOV --rules /app/config/rules.yaml` (no `.env`, image default `MODELS_DIR=/app/models`) -- expected: exit 0, `pose_backend` mediapipe.

## Auto Run Result

Status: done

**Summary:** Added the pose port (`pose.py`: 17-joint `Joint` enum, `PoseSequence`, `PoseEstimator`, fixed lead = left / trail = right, `to_px`, short-gap interpolation + 6 Hz zero-phase Butterworth, nose-to-mid-ankle body unit), a manifest-checked model loader (`models.py`, never downloads), MediaPipe (Tasks `PoseLandmarker`, VIDEO mode) and RTMPose (lazy `rtmlib`) adapters, and wired the selected adapter into the `pose` step of `analyse()` (every frame, scaled to 1280 px, then `to_px` + `smooth`; rejected clips load no model). The backend image now fetches and SHA-checks the manifest models at build time.

**Files changed:**
- `backend/engine/src/aicoach_engine/pose.py` — the port, pixel tracks, smoothing, body unit.
- `backend/engine/src/aicoach_engine/models.py` — `MODELS_DIR` + `MANIFEST.yaml` SHA-256 loader, `ModelFileError`.
- `backend/engine/src/aicoach_engine/adapters/mediapipe_pose.py`, `adapters/rtmpose.py` — the two adapters with pure mapping functions.
- `backend/engine/src/aicoach_engine/adapters/video_cv.py` — `frames(long_side=…)` scale-down after rotation.
- `backend/engine/src/aicoach_engine/pipeline.py` — pose step runs the estimator; closes it in `finally`.
- `backend/engine/pyproject.toml`, `backend/uv.lock` — `mediapipe>=1.2.3` (headless OpenCV stays the only OpenCV).
- `backend/pyproject.toml` — import-linter contract for `mediapipe`/`rtmlib`, `models` pytest marker.
- `backend/scripts/fetch_models.py`, `backend/Dockerfile` — build-time model fetch with SHA-256 check.
- Tests: `tests/engine/test_pose.py`, `test_pose_adapters.py`, `tests/test_licences.py`, `tests/test_fetch_models.py` (new); `tests/conftest.py`, `tests/engine/conftest.py` (fake estimator, `models` gate), `test_analyse.py`, `test_cli.py`, `test_video.py`, `test_rules.py`, `tests/test_engine_isolation.py`.

**Review findings:** 37 findings (high 0, medium 4, low 23, false 10). Patched 4 entries (2 medium: adapter `estimate()` tests, `fetch_models.py` tests; 2 low: pipeline scale-down test, UTF-8 installed-script test) — all test-only. Deferred: none. Rejected: 33, each with its reason in the Review Triage Log above.

**Follow-up review recommendation:** false — the patches added tests only (no production code changed), so no unverified risk remains from them. Patched counts: high 0, medium 2, low 2.

**Verification:**
- `uv sync` — mediapipe 1.2.3 and `opencv-contrib-python-headless` only.
- `uv run pytest` — 303 passed, 4 skipped (`pg`, `models`, two `EVAL_DATA_DIR` label tests).
- `MODELS_DIR=../eval/spike/.models uv run pytest -m models` — 1 passed (real MediaPipe on tuning frames, sockets blocked).
- `uv run lint-imports` — 2 kept, 0 broken.
- CLI on `tuning/ren/IMG_3373.MOV` with `MODELS_DIR=../eval/spike/.models` — exit 0, `pose_backend` mediapipe, fps 120, 2160×3840; with an empty `MODELS_DIR` — exit 1, message names `pose_landmarker_full.task` and the manifest path.
- `docker compose build backend` then `docker run` of the image on the mounted tuning clip (no `.env`) — exit 0, `pose_backend` mediapipe.
- Browser check: skipped — engine-only story (D12).

**Residual risks:**
- Speed (NFR-1): pose on every 4K frame costs about 195 ms/frame (≈ 40 s for the 1.7 s clip, locally and in the container), mostly OpenCV's 4K `retrieve()` colour conversion in the Story 2.4 reader. A full-frame 10 s clip would miss 120 s. Story 2.6 must replace the every-frame pass with the coarse pass + swing window (AR-2) and should cut the reader cost; Story 2.11 `bench` measures it.
- RTMPose has never run end to end (no `rtmlib`, no manifest entries); only its mapping and a stubbed `estimate()` are tested.
- MediaPipe writes harmless INFO/WARNING lines to stderr; stdout JSON is clean.

**Manual checks pending:** none new for this story.
