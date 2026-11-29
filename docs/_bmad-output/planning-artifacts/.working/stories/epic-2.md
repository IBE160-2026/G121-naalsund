## Epic 2: The analysis engine gives an honest verdict from the command line

The author (and the examiner) can run `aicoach-engine analyse <clip>` and get a complete `AnalysisResult`: swing events, measurements with confidence bands, verified / possible / absent faults with fault chains, drill and mobility exercise, at most one unverified observation, or a rejection with reasons. The engine is a pure package (AD-1). It runs with no database, web app, network or language model, and it leaves `explanation` empty for the app to fill. The epic starts with the week-1 spike. It also covers filming and labelling the test set, the eval and bench harness, and the 2026-12-01 over-the-top vs sway checkpoint on the tuning set.

### Story 2.1: Run the week-1 spike and record the pose backend decision

As the author,
I want a timeboxed spike that times and compares the pose backends on my own clips and checks the capture and runtime assumptions,
So that `POSE_BACKEND`, the model manifest and the video assumptions are settled before the pose and upload stories build on them.

**Slice:** `eval/spike/` (throwaway timing script and notes), `backend/models/MANIFEST.yaml`, `.env.example` (`POSE_BACKEND` line only), architecture `.memlog.md` (and `ARCHITECTURE-SPINE.md` AD-15 only if the slow-motion check fails)
**Requirements:** AR-2, NFR-7, FR-6 (speed basis for NFR-1), AD-13, AD-15

**Acceptance Criteria:**

**Given** 3–5 DTL clips filmed at 120 or 240 fps, at hand height, about 3 m behind the hands line (setup-guide §8.1)
**When** the spike script times MediaPipe Pose Full and Heavy (mediapipe 1.2.3, Tasks `PoseLandmarker`) and RTMPose-m (rtmlib 0.0.16 + onnxruntime 1.32) on the target laptop, on the trimmed ~2 s swing window only (addendum §A)
**Then** the notes record ms per frame and seconds per clip for each model, and the projected engine time for a 10 s and a 15 s clip against NFR-1 (under 2 and 3 minutes) (AR-2)
**And** they record how stable the hip, shoulder and wrist landmarks are at address, top and impact for each model, as visibility at those frames and jitter over a still address window `[ASSUMPTION: jitter = standard deviation of frame-to-frame displacement in px]`

**Given** an iPhone slow-motion clip exported through the phone's file picker
**When** `ffprobe` reads the stream's `avg_frame_rate` and the container duration
**Then** the notes record both values and whether they match the capture fps and the real-time length (AR-2, AD-15 `[ASSUMPTION]`)
**And** if the clip reads as a slowed 30 fps file or runs longer than 15 s, AD-15 in `ARCHITECTURE-SPINE.md` is amended with the chosen fix and logged in the memlog before any Epic 3 upload story starts

**Given** the chosen backend
**When** it is installed in a plain `python:3.14-slim` linux/amd64 container with `apt-get install ffmpeg libegl1 libgles2`
**Then** one pose inference on a sample frame succeeds inside that container (AR-2, AR-3)
**And** the notes record whether its wheels exist for linux/arm64; if they don't, the memlog records either "README states amd64 only" or a switch of the default to rtmlib (spine Deferred)

**Given** the chosen backend's model files
**When** `backend/models/MANIFEST.yaml` is filled in
**Then** each entry has URL, SHA-256 and licence, every licence permits later commercial use, and no YOLO-pose (AGPL) or non-commercial model is listed (NFR-7, AD-13)

**Given** the one-working-day timebox
**When** the spike ends
**Then** the architecture memlog has a dated decision entry with the measured numbers and the chosen `POSE_BACKEND` (`mediapipe` or `rtmpose`), and `.env.example` sets `POSE_BACKEND` to that value (AR-2, AR-4)
**And** `[ASSUMPTION]` if there is no clear winner when the timebox runs out, the faster backend that meets NFR-1 is chosen and the open point is logged

### Story 2.2: Define the rule table in rules.yaml with one loader

As the author,
I want every threshold, fault mapping and piece of coaching copy in one validated `config/rules.yaml`,
So that I can tune and swap faults by editing configuration, never code, and a broken file stops the engine instead of producing wrong verdicts.

**Slice:** `config/rules.yaml`, `backend/engine/aicoach_engine/rules.py`, `backend/tests/engine/`
**Requirements:** AR-7, FR-9 (configurable thresholds, sway reserve), FR-11 (mapping), FR-13 (closed list), FR-8 (reason → guide step), NFR-6

**Acceptance Criteria:**

**Given** `config/rules.yaml`
**When** `aicoach_engine.load_rules(path) -> RuleTable` parses it
**Then** the file has exactly the sections `faults`, `observations`, `confidence`, `coach`, `guide_steps` and `reasons`, and every Pydantic model sets `extra="forbid"`, so an unknown or misspelt key at any depth raises `RulesError` naming the file and the key path (AR-7, AD-11)
**And** a pytest asserts that no other module in `aicoach_engine` opens or YAML-parses the rules file

**Given** the `faults` section
**When** it is loaded
**Then** it holds, in this order, `early_extension`, `loss_of_posture` and `over_the_top` with `status: active`, and `sway` with `status: reserve`. `status` accepts only `active | possible_only | reserve` (FR-9, AD-11)
**And** each fault has `label`, `measurement {key, label}`, `thresholds {potential, fault}`, `direction` (`above` | `below`), `key_frames` (swing events), chain labels `cause` and `mechanism`, `feel_cue`, `drill` and `mobility`. `drill` and `mobility` each have `name`, `dose` and two or three lines of `instructions`, per the PRD §4.4 table: Wall drill (3 × 10) · 90/90 hip rotation (2 × 8); Alignment-stick head drill · Hip-hinge / hamstring mobility; Pump drill · Open books; Alignment stick at the trail hip ("turn without bumping it") · Trail-hip internal rotation (FR-11)
**And** the early-extension feel cue is "It may feel like you stay down, but at impact your hips have moved toward the ball." `[ASSUMPTION: the author writes the other three feel cues and the drill instructions]`

**Given** the starting thresholds
**When** they are read
**Then** they come from addendum §B, with a comment in the file naming that source: loss of posture potential 5°, fault 10° (above); early extension 3 in / 6 in; over the top fault 3 in; sway potential 0°, fault −3° (below) (FR-9)
**And** `[ASSUMPTION]` inches are converted to `body_height_ratio` as `in × 2.54 / 175` (175 cm reference height), which gives early extension 0.044 / 0.087 and over the top fault 0.044. Over the top has no potential value in the source, so its potential starts at half the fault value (0.022). All of these are tuned only on the tuning set (OQ3)

**Given** the `observations` section
**When** it is loaded
**Then** it lists the extra measurements, initially only sway's measurement, with its own `threshold` (`[ASSUMPTION]` −3°), `direction` and `template` "Your hips appear to move away from the target in the backswing." (FR-13)
**And** an observation whose measurement key belongs to a fault with status `active` or `possible_only` raises `RulesError` (AD-11)
**And** a pytest edits a copy of the file to swap the statuses (`over_the_top: reserve`, `sway: active`): with sway still under `observations` the load is refused, and with sway removed it loads. This proves the swap is a configuration edit with no code change (FR-9)

**Given** the `confidence` section
**When** it is loaded
**Then** it holds the fps floors `reject_below: 30` and `high_min: 120`, the cap `over_the_top: medium`, and `[ASSUMPTION]` the high/medium cut-offs for the three band components (visibility, margin, event clarity), so they can be re-tuned per pose backend without code changes (AR-7, AR-8, AD-13)

**Given** the `coach` section
**When** it is loaded
**Then** it holds:
- word limits: explanation 150, chat 80
- a jargon blocklist containing at least "kinematic sequence", "pelvic thrust" and "degrees of spine tilt"
- the medical notice "Generic guidance, not medical advice — see a physiotherapist if you feel pain."
- refusal texts for `not_measured`, `other_swings`, `pain`, `competition` and `off_topic`, plus the outside-rule-table line "I have no drill I can stand behind. A coach can check it in person." (EXPERIENCE.md → AI Coach Chat)
- template explanations for a verified-fault result and for a no-fault result
- mock answers for the suggested prompts "How do I know the drill is working?", "What does 'likely cause' mean?", "Can I do this drill in a net?" and "What did you check in my swing?"
- the copy "No verified fault found", "Cannot analyse", "Unverified — confirm with a coach", "No drill: this is not in my rule table." and the no-observation line "None of my three rules fired, and nothing else stood out that I can measure. That's a real answer."
- the band phrases "and I'm sure of it" / "I'm fairly sure" / "but I can't be sure from this clip"
- the fps warning "Filmed at {fps} fps — nothing can be rated 'high'."

(AR-7, NFR-6)
**And** a pytest asserts that every one of these texts is present and non-empty, and that each template uses only the placeholders the schema allows. Running them through the grounding check is Epic 4's test (AR-27); this story does not depend on it

**Given** the `guide_steps` and `reasons` sections
**When** they are loaded
**Then** `guide_steps` is the ordered list `view`, `position`, `distance`, `frame-rate`, `framing`, `one-swing-light`. `[ASSUMPTION]` The slug names are mine; the order matches the six UX guide steps and Epic 3's step assignments
**And** `reasons` maps each code to `{guide_step, label, detail}` `[ASSUMPTION: detail = the one-line explanation on the UX-DR34 reason row]`:

| Code | Guide step | Label · detail |
|---|---|---|
| `not_dtl` | `view` | "Face-on view detected" · "I read only down the line, from behind." |
| `body_out_of_frame` | `framing` | — |
| `club_out_of_frame` | `framing` | — |
| `fps_below_30` | `frame-rate` | "Filmed at {fps} fps" · "Impact blurs between frames." |
| `undecodable` | `frame-rate` `[ASSUMPTION]` | — |
| `no_swing` | `one-swing-light` | — |
| `multiple_swings` | `one-swing-light` | — |
| `too_dark_or_blurred` | `one-swing-light` | — |
| `low_visibility` (film-better hint) | `framing` | — |
| `unclear_events` (film-better hint) | `frame-rate` | — |
| `low_fps` (film-better hint) | `frame-rate` | — |

(FR-8, AD-11)
**And** a `guide_step` that is not in `guide_steps` raises `RulesError`

**Given** any byte of the file is changed
**When** it is reloaded
**Then** `RuleTable.rules_hash` (SHA-256 of the file bytes) changes, so every result can record which table decided it (AR-11)

### Story 2.3: Film and label the tuning and evaluation sets

As the author,
I want separate, labelled tuning and evaluation sets of my own swings,
So that thresholds are tuned on one set only, and SM-1 to SM-6 and the event tolerances are measured honestly on the other.

**Slice:** `eval/labels.yaml`, `backend/tests/engine/test_labels.py`, `EVAL_DATA_DIR` (outside Git)
**Requirements:** AR-34, AR-33, NFR-3, NFR-8, FR-6 (event labels)

**Acceptance Criteria:**

**Given** the filming rules (FR-4)
**When** the author films the clips
**Then** every clip is DTL at 120 or 240 fps, with the phone at hand height, on the hands line, 2.4–3.7 m away, one swing per clip, and shows only the author (AR-34, NFR-8)
**And** the clip files live in `EVAL_DATA_DIR` outside the repository, and `git ls-files "*.mp4" "*.mov"` lists none of them (NFR-8, AD-24)

**Given** `eval/labels.yaml`
**When** a clip is labelled
**Then** its entry is `{clip_file, split: tuning|evaluation, faults: [...], events: {address, top, impact}}`. Each event is a 0-based `frame_index` into the full decoded stream at the clip's own fps (AD-14), read frame by frame `[ASSUMPTION: from ffmpeg frame-numbered extraction]`. Address is the last still frame before takeaway (FR-6) (AR-33)
**And** `faults` uses the rule-table keys for rule-table faults, `[]` for a clean swing, and `[ASSUMPTION]` a free key such as `reverse_pivot` for a fault outside the rule table
**And** `[ASSUMPTION: extends the AR-33 schema for SM-6]` a clip that should be rejected carries `expect: rejection` and may leave out `events`

**Given** the evaluation split
**When** it is counted
**Then** it has at least 4 clips per verified fault (`early_extension`, `loss_of_posture`, `over_the_top`), at least 3 clean clips, at least 3 clips whose main fault is outside the three, and at least 1 face-on and 1 out-of-frame clip (SM-1, SM-2, SM-3, SM-6, AR-34)
**And** `[ASSUMPTION]` it also has at least 4 sway clips, in case the 2026-12-01 swap happens

**Given** the tuning split
**When** it is counted
**Then** none of its clips appear in the evaluation split, and `[ASSUMPTION]` it has at least 4 clips per fault including sway, plus at least 2 clean clips
**And** `[ASSUMPTION]` it is filmed and labelled by 2026-11-28, so the 2026-12-01 checkpoint can run on it

**Given** `eval/labels.yaml` is committed
**When** `pytest backend/tests/engine/test_labels.py` runs
**Then** it validates:
- the schema
- unique `clip_file` values and disjoint splits
- the minimum counts above
- that every rule-table fault key exists in `rules.yaml` (`load_rules`)
- `address < top < impact` for every labelled clip

(AR-33, NFR-3)
**And** with `EVAL_DATA_DIR` set, it also checks that every `clip_file` exists there; without it, that check is skipped

**Given** the set is complete
**When** the author backs it up
**Then** `EVAL_DATA_DIR` is copied off the laptop (USB drive or private cloud folder), and the date and place of the backup are noted in a comment at the top of `eval/labels.yaml` (AR-34, setup-guide §7)

### Story 2.4: Read a clip and print a versioned AnalysisResult from the CLI

As a developer,
I want `aicoach-engine analyse <clip>` to decode the clip upright, check that it is readable at a usable frame rate, and print a versioned `AnalysisResult` as JSON,
So that the engine's contract with the app exists end to end, with no database, web app or network.

**Slice:** `backend/engine/aicoach_engine/` (`__init__.py`, `result.py`, `formatting.py`, `ingest.py`, `cli.py`), `backend/engine/aicoach_engine/adapters/video_cv.py`, `backend/tests/engine/`
**Requirements:** AR-6, AR-11, FR-6 (CLI), FR-8 (decodability, fps), NFR-3, AD-5, AD-6, AD-15

**Acceptance Criteria:**

**Given** the engine package
**When** `AnalysisResult` is defined in `result.py`
**Then** it is a Pydantic model with every AD-9 field:
- `schema_version` (int, starting at 1)
- `clip {fps, duration_ms, width, height, rotation}`
- `clip_checks [{key, outcome: pass|warn|fail, display}]` and `fps_warning`
- `events`, `measurements`, `faults`, `observation`
- `film_better [{code, guide_step}]` and `reasons [{code, guide_step, label, detail}]`
- `evidence`, `explanation`, `main_finding`, `step_timings`, `rules_hash`, `pose_backend`
- key-frame overlay geometry

It uses the spine's enums and no `dict`/`Any`, so the app can reference it in OpenAPI (AR-11, AD-21)
**And** `explanation` is `null` in every engine output. The engine never writes an explanation; the app's `ExplanationWriter` fills `{text, source}` in the `explanation` step (AD-6, AD-9)
**And** a pytest round-trips a fully populated sample through JSON without loss

**Given** a value to display
**When** any `display` string is built
**Then** it comes from the one formatter in `formatting.py`: `body_height_ratio` 0.07 → "7% of body height", `deg` → "12°", `ms` 2070 → "2.07 s", `frames` → "3 frames", fps → "120 fps" `[ASSUMPTION: whole percents and whole degrees]` (AR-11, AR-29)
**And** a pytest asserts that every `display` in a sample result equals the formatter's output for its value and unit

**Given** a clip
**When** the VideoReader opens it
**Then** fps is the stream's `avg_frame_rate` from `ffprobe` (or the rule recorded by Story 2.1 if AD-15 was amended), and the result records it in `clip` (AD-15)
**And** rotation metadata is applied once, at decode, so every frame is upright, full and uncropped (AD-13)
**And** frames carry a 0-based `frame_index` into the full stream and `t_ms = frame_index × 1000 / fps` (AD-14)
**And** a pytest with a synthetic portrait clip, written in the test with 90° rotation metadata, gets upright frames with swapped width and height
**And** the engine never re-checks the extension or the duration (AD-15)

**Given** a clip OpenCV cannot decode
**When** it is analysed
**Then** the result is a rejection with reason `undecodable` (FR-8, AD-6)

**Given** fps below 30
**When** it is analysed
**Then** the result is a rejection with reason `fps_below_30`, label "Filmed at 24 fps" (for a 24 fps clip) and guide step `frame-rate` (FR-8)

**Given** fps of at least 30 and below 120
**When** it is analysed
**Then** the clip is analysed, its `fps` clip check is `warn`, and `fps_warning` is "Filmed at 60 fps — nothing can be rated 'high'." (for a 60 fps clip) (FR-8)

**Given** fps of 120 or more
**When** it is analysed
**Then** the `fps` check is `pass` and `fps_warning` is `null`

**Given** a rejection
**When** the result is built
**Then** `main_finding` is `cannot_analyse` and `faults` is empty
**And** `reasons` entries are `{code, guide_step, label, detail}`, copied from `rules.yaml` (AR-17)
**And** `explanation` is `null`

**Given** `analyse(video_path, rules, out_dir, on_step=None)`
**When** it runs
**Then** it calls `on_step(step_id, state, detail, partial_evidence)` with step IDs from one constant `STEP_IDS = ("pose", "events", "measurements", "rules", "explanation")` and states from `pending | running | done | skipped | stopped` (AD-5)
**And** the engine reports `pose` as `running`, then `done` with a detail that contains the fps display, or `stopped` on a rejection. On a rejection, every later step, `explanation` included, is reported `skipped`
**And** the engine never reports `explanation` as `running` or `done`; that step belongs to the worker (AD-6)
**And** `on_step=None` works
**And** `step_timings` holds ms for each engine step that ran
**And** `rules_hash` and `pose_backend` are recorded (AR-11)
**And** a pytest asserts that nothing is written outside `out_dir` (AD-1)

**Given** the CLI
**When** `aicoach-engine analyse <clip> [--rules PATH] [--out DIR]` runs
**Then** it prints the `AnalysisResult` JSON to stdout
**And** rules come from `--rules`, else `RULES_PATH`, else `config/rules.yaml`. Without `--out`, a new temp folder is used and its path is printed to stderr
**And** the exit code is 0 for a result and for a rejection, 2 with the `RulesError` message for an invalid rules file, and non-zero for any other error `[ASSUMPTION: exit codes]` (AR-6, FR-6)
**And** for a clip that passes the ingest checks, the sections this story doesn't compute are emitted empty (`events: []`, `measurements: []`, `faults: []`, `observation: null`, `evidence: []`) and `main_finding` is `null`
**And** the AD-1 import-linter contract from Epic 1 passes in pytest

### Story 2.5: Estimate pose behind a port in body-relative units

As a developer,
I want a `PoseEstimator` port with MediaPipe and RTMPose adapters that deliver the same joints, visibility scale and upright coordinates, followed by one shared smoothing and unit pipeline,
So that measurements don't depend on the pose library, the camera distance or the clip's aspect ratio.

**Slice:** `backend/engine/aicoach_engine/pose.py`, `backend/engine/aicoach_engine/adapters/mediapipe_pose.py`, `backend/engine/aicoach_engine/adapters/rtmpose.py`, import-linter contract (engine section of the backend config), `backend/tests/engine/`
**Requirements:** AR-9, FR-6 (body-relative distances), NFR-7, AD-13

**Acceptance Criteria:**

**Given** the port
**When** a backend runs on decoded frames
**Then** it returns a `PoseSequence {frame_w, frame_h, frames: [{frame_index, t_ms, joints}]}` (AR-9)
**And** joints use the `Joint` enum exactly: `nose`, and `l_`/`r_` × `shoulder`, `elbow`, `wrist`, `hip`, `knee`, `ankle`, `heel`, `foot_index`
**And** each joint has `x/frame_w`, `y/frame_h` (origin top-left) and a visibility from 0 to 1

**Given** an adapter
**When** it maps its model's output
**Then** MediaPipe (Tasks `PoseLandmarker`, VIDEO mode) uses its visibility score, and RTMPose (rtmlib) maps its keypoint score to 0–1 `[ASSUMPTION: clipped to the range]`. A joint the model lacks gets visibility 0 (AR-9)
**And** a shared contract test runs both adapters against fixture outputs
**And** `[ASSUMPTION]` a `-m models` test runs the real models when `MODELS_DIR` holds the files

**Given** `POSE_BACKEND` (`mediapipe` | `rtmpose`)
**When** `analyse()` starts
**Then** it picks that adapter and records its name in `pose_backend`. An unknown value stops with a clear error (AR-9)
**And** `[ASSUMPTION]` `analyse()` reads `POSE_BACKEND`, `MODELS_DIR` and `EVENT_DETECTOR` from the environment through one small engine config, because AD-1 fixes its signature

**Given** the model files
**When** an adapter loads them
**Then** they are read only from `MODELS_DIR` and checked against the SHA-256 in `backend/models/MANIFEST.yaml`
**And** a missing or mismatched file stops with an error that names the file and the manifest
**And** a pytest with network sockets blocked proves nothing is downloaded at runtime (AD-13)

**Given** the engine source
**When** import-linter runs in pytest
**Then** a contract fails if any module other than `aicoach_engine.adapters.*` imports `mediapipe` or `rtmlib` (AR-9)

**Given** one function that maps anatomical sides to lead and trail
**When** it is called
**Then** lead = left (`l_*`) and trail = right (`r_*`) for every clip. There is no handedness detection, and a pytest asserts the mapping is fixed (AR-9, AD-13)

**Given** normalised joints
**When** distances or angles are computed
**Then** that happens only after `to_px()`, which scales x by `frame_w` and y by `frame_h` (AR-9)
**And** a pytest shows a 45° segment stays 45° in a 1080×1920 and a 1920×1080 frame

**Given** pixel coordinates
**When** they are smoothed
**Then** a 6 Hz low-pass zero-phase Butterworth filter runs at the clip's own fps (addendum §A)
**And** `[ASSUMPTION]` gaps of low visibility (< 0.5) up to 100 ms are interpolated first
**And** a pytest shows 20 Hz synthetic jitter attenuated while 2 Hz motion is kept

**Given** a body unit
**When** distances are converted
**Then** they are divided by the body height at address, giving unit `body_height_ratio` `[ASSUMPTION: body height = px distance from nose to mid-ankle at address]` (FR-6, AR-9)
**And** a pytest shows the same synthetic swing at 0.5× scale gives identical ratios, so results don't depend on camera distance

**Given** the dependency lock and the manifest
**When** pytest runs
**Then** it fails if `uv.lock` contains `ultralytics` or another YOLO package, or if a `MANIFEST.yaml` licence is AGPL or non-commercial (NFR-7)

### Story 2.6: Find the swing and detect address, top and impact

As the author,
I want the engine to find the one swing in the clip, run full-rate pose only on that window, and detect address, top and impact with a clarity score,
So that analysis stays inside the NFR-1 budget and the events line up with my labels frame for frame.

**Slice:** `backend/engine/aicoach_engine/events.py`, `backend/engine/aicoach_engine/adapters/wrist_events.py`, `backend/engine/aicoach_engine/ingest.py` (swing count), `backend/tests/engine/`
**Requirements:** AR-10, FR-6, FR-8 (no swing, more than one swing), NFR-1, NFR-7, AD-14

**Acceptance Criteria:**

**Given** a decoded clip
**When** the `pose` step runs
**Then** a coarse pose pass over the whole clip, at about 30 samples per second `[ASSUMPTION]`, gives a smoothed wrist-height track and the swing candidates in it (takeaway, highest wrist point, lowest point after it) (AR-10)
**And** no candidate gives a rejection `no_swing`, and more than one gives `multiple_swings`, both with guide step `one-swing-light`, inside the `pose` step (FR-8, AD-6)

**Given** exactly one swing
**When** full-rate pose runs
**Then** it covers only the swing window from takeaway − 0.5 s to impact + 0.5 s `[ASSUMPTION: margins]`, about 2 s (addendum §A)
**And** a pytest on a 10 s synthetic clip counts the adapter calls and asserts that only window frames go through full-rate pose (NFR-1)

**Given** the windowed `PoseSequence`
**When** the `EventDetector` port runs with the default wrist-height heuristic (Yamamoto, after the 6 Hz filter)
**Then** it returns `address`, `top` and `impact`, each `{frame_index, t_ms, clarity 0–1}` (AR-10, AD-14)
**And** top is the highest wrist point, impact is the lowest wrist point after top, and address is the last still frame before takeaway (wrist speed below the still threshold) (FR-6)
**And** `[ASSUMPTION]` the still threshold and the clarity formula (peak prominence × wrist visibility) are named module constants, adjusted only on the tuning set

**Given** a synthetic swing placed 6.0 s into a 240 fps clip
**When** events are detected
**Then** every `frame_index` is 0-based in the full stream at native fps, with the trimming offset removed inside the engine, and `t_ms = frame_index × 1000 / fps` (AD-14)

**Given** a detector result that can't be ordered as `address < top < impact`
**When** events are checked
**Then** `[ASSUMPTION]` the clip is rejected with `no_swing` instead of guessing events

**Given** `EVENT_DETECTOR`
**When** it is unset or `wrist`
**Then** the wrist heuristic runs (AR-10)
**And** any other value stops with a clear error
**And** no SwingNet adapter is built in this epic. If one is ever added, it must be off by default and listed for removal before a paid launch (NFR-7, AD-14)

**Given** successful detection
**When** the result is built
**Then** `events` lists address, top and impact with `frame_index`, `t_ms` and `clarity`
**And** `on_step` reports `events` as `running`, then `done`
**And** `step_timings` includes `events`
**And** the tests use synthetic `PoseSequence` fixtures, so no video or model is needed

### Story 2.7: Reject clips the engine cannot read honestly

As the author,
I want the engine to reject face-on, out-of-frame, dark or blurred clips with every reason that applies and the guide step that fixes it,
So that AIcoach never guesses a fault from a clip that can't support one.

**Slice:** `backend/engine/aicoach_engine/ingest.py`, `backend/tests/engine/`
**Requirements:** FR-8 (engine checks), AR-11 (`clip_checks`, `reasons`), AD-6, SM-6

**Acceptance Criteria:**

**Given** the address pose
**When** the view check runs
**Then** a shoulder width that is wide relative to torso length (shoulders not overlapping as they do from DTL) gives reason `not_dtl` with guide step `view` `[ASSUMPTION: heuristic and cut-off]` (FR-8)

**Given** the swing window
**When** the framing check runs
**Then** body joints (nose, shoulders, hips, knees, ankles, heels, foot_index) that leave the frame or fall below a visibility cut-off in a share of window frames give `body_out_of_frame` (FR-8)
**And** hands that leave the frame, or come within a margin of its edge at top, give `club_out_of_frame` `[ASSUMPTION: the hands are the proxy, since the club is not tracked]`
**And** both reasons link to guide step `framing`

**Given** the window frames
**When** the light check runs
**Then** a mean luma below a cut-off, or a variance of the Laplacian below a cut-off, gives `too_dark_or_blurred` with its `rules.yaml` guide step (FR-8)
**And** `[ASSUMPTION]` these ingest cut-offs are named engine constants, adjusted only on the tuning set

**Given** a 24 fps face-on clip with the feet cut off
**When** it is analysed
**Then** one rejection carries all three reasons, `fps_below_30`, `not_dtl` and `body_out_of_frame`, because `fps_below_30` no longer stops the remaining checks (UX Flow 2, FR-8)
**And** only `undecodable` short-circuits

**Given** any analysed clip
**When** the result is built
**Then** `clip_checks` holds `view`, `framing`, `fps`, `light` and `swing` `[ASSUMPTION: keys]`, each `pass | warn | fail` with a formatter-made `display` (AR-11)

**Given** a rejection
**When** the result is built
**Then** the `pose` step is reported `stopped` and every later step `skipped`
**And** `events`, `measurements` and `faults` are empty and `main_finding` is `cannot_analyse`
**And** `reasons` are listed in check order, each with a `guide_step` from `guide_steps` (AD-6, AR-17)

**Given** the tests
**When** pytest runs
**Then** synthetic `PoseSequence` fixtures (face-on shape, cropped feet, hands out of frame) and synthetic dark and blurred frames each produce the expected reasons, and a clean fixture produces none (FR-8)
**And** these tests need no real clips

### Story 2.8: Measure the four faults with a confidence band on each

As the author,
I want the engine to compute the early-extension, loss-of-posture, over-the-top and sway measurements in body-relative units or degrees, each with one honest confidence band,
So that every number the coach will cite is measured the same way on every clip and never shown without its band.

**Slice:** `backend/engine/aicoach_engine/measures.py`, `backend/engine/aicoach_engine/confidence.py`, `backend/tests/engine/`
**Requirements:** FR-6, FR-7, FR-9 (sway defined from the start), AR-8 (`band()`), AR-9, AR-11 (measurement fields)

**Acceptance Criteria:**

**Given** smoothed pixel joints, events and the body unit
**When** the `measurements` step runs
**Then** it computes the four measurements below, each using the measurement key defined for its fault in `rules.yaml` `[ASSUMPTION: key names]` (FR-6, FR-9):

| Fault | Key | Definition | Unit |
|---|---|---|---|
| Early extension | `hip_toward_ball` | Horizontal mid-hip displacement from address to impact, toward the ball (the heel → foot_index direction at address), divided by body height | `body_height_ratio` |
| Loss of posture | `posture_angle_change` | Largest absolute change from address, over top → impact, of the trail-side head–hip–knee–ankle chain angles (at the hip: nose–hip–knee; at the knee: hip–knee–ankle). Same definition as the patent (addendum §B, OQ3) | `deg` |
| Over the top (hand-path proxy) | `hand_path_over_top` | Largest offset of the early-downswing hand path, outside (toward the ball) and above the backswing hand path at the same hand height, between top and the hands passing trail-shoulder height `[ASSUMPTION: window]`, divided by body height | `body_height_ratio` |
| Sway | `trail_hip_sway` | Change in the angle of the trail ankle → trail hip line from address to top. Negative means away from the target, as in addendum §B | `deg` |

**And** pytest checks each measurement on synthetic fixtures. For example, hips shifted 0.07 × body height toward the ball give `value` 0.07 and `display` "7% of body height"

**Given** a computed measurement
**When** it is added to the result
**Then** it has `key`, `label` (from `rules.yaml`), `value`, `unit`, `display` (from the formatter), `band`, and `thresholds {potential, fault}`, each threshold with its `display` (AR-11, AR-29)
**And** `[ASSUMPTION]` a measurement whose joints can't be computed raises an engine error, which the app shows as `failed`. It is never replaced by a guessed value; the framing check normally rejects such clips first

**Given** `confidence.band(measurement, rule, events, visibility, fps)`
**When** a band is computed
**Then** this is the only function that produces bands (AR-8, AD-12)
**And** it rates three components high, medium or low with the `rules.yaml` cut-offs:
- visibility: the mean visibility of the measurement's joints in its key frames
- margin: the distance from the value to the nearest boundary of the interval it falls in, as a fraction of |fault − potential| `[ASSUMPTION: normalisation]`
- clarity: the lowest `clarity` among the rule's events

**And** the band is the lowest of the three, then capped: under 120 fps it is never `high`, and over the top is at most `medium` (FR-7)

**Given** the caps
**When** pytest runs
**Then** a 119.9 fps fixture with perfect visibility, margin and clarity gets `medium`, and an over-the-top fixture with perfect inputs at 240 fps gets `medium` (FR-7, AR-8)

**Given** a measurement used only as an extra measurement (sway while it is the reserve)
**When** its band is set
**Then** it is `low`, so the measurement never disagrees with the observation built on it `[ASSUMPTION]` (FR-13, AD-12)

**Given** any finished result
**When** it is checked
**Then** every measurement has a band and none is `null` (FR-7)
**And** `on_step` reports `measurements` as `running`, then `done`, and `step_timings` includes `measurements`

### Story 2.9: Decide verified, possible and absent faults and pick the observation

As the author,
I want the rule table, and only the rule table, to decide each fault's outcome, the main finding and at most one unverified observation,
So that AIcoach reports a fault only past its threshold, says "No verified fault found" when none is, and never forces a fit.

**Slice:** `backend/engine/aicoach_engine/rules.py` (evaluation), `backend/engine/aicoach_engine/result.py`, `backend/tests/engine/`
**Requirements:** FR-9, FR-12, FR-13 (engine part), FR-7 (fault band, film better), AR-8, AR-11 (`main_finding`, `observation`, `film_better`)

**Acceptance Criteria:**

**Given** a measurement and its fault's `thresholds` and `direction`
**When** the `rules` step decides the outcome
**Then** a value past `fault` is `verified`, past `potential` is `possible`, and otherwise `absent`. "Past" means strictly beyond, in the fault's direction `[ASSUMPTION]` (FR-9, AD-12)
**And** `status: possible_only` caps the outcome at `possible`
**And** pytest checks values just below, at and just above each threshold for an `above` fault and a `below` fault

**Given** the outcomes
**When** `faults` is built
**Then** it lists every `active` and `possible_only` fault in `rules.yaml` order, as `{key, label, outcome, band, deciding_measurement}` (AR-11)
**And** a `reserve` fault is never reported as verified or possible (FR-9)
**And** the fault's band is its deciding measurement's band; an absent fault's band is `null` (AD-12)
**And** a pytest shows a verified fault with a `low` band stays verified, because a band never changes an outcome

**Given** a possible fault
**When** it is reported
**Then** it has no chain, drill or mobility exercise and does not count as a reported fault (FR-9)

**Given** a clip where every rule-table measurement is short of its potential threshold
**When** it is analysed
**Then** every fault is `absent`, `main_finding` is `no_fault`, and no chain, drill or mobility exercise appears anywhere in the result (FR-12)
**And** if some faults are possible but none verified, `main_finding` is `no_fault` and the possible faults stay listed with outcome `possible`

**Given** one or more verified faults
**When** `main_finding` is set
**Then** it is the key of the verified fault with the highest band, with ties broken by `rules.yaml` order. With none it is `no_fault`, and for a rejection it is `cannot_analyse`. It is never `null` in a finished result (AR-11, AD-9)

**Given** a verified fault with band `low`
**When** the result is built
**Then** `film_better` lists `{code, guide_step}` for each component that was low (`low_visibility` → `framing`, `unclear_events` → `frame-rate`, `low_fps` → `frame-rate`) (FR-7)

**Given** the `observations` list
**When** the observation is chosen
**Then** a candidate is an extra measurement past its own threshold whose key is not a fault in the active rule table (the engine checks this as well as the schema) (FR-13)
**And** if several pass, the one furthest past its threshold is chosen, measured as |value − threshold| / |threshold| `[ASSUMPTION: to compare across units]`
**And** the observation is `{measurement_key, template_text, text, band: "low"}`, with `text` = `template_text` in engine output `[ASSUMPTION: the app may replace text with ExplanationOut.observation_text]`
**And** with no candidate it is `null`

**Given** observation fixtures
**When** pytest runs
**Then** an observation can appear next to a verified fault and with `no_fault`
**And** it has no drill or mobility field, and its template names only its own measurement (FR-13)

**Given** the `rules` step
**When** it finishes
**Then** `on_step` reports `rules` as `running`, then `done`, and `step_timings` includes `rules`

### Story 2.10: Build the fault chain, evidence IDs, key frames and overlays

As the author,
I want each verified fault to carry its cause → mechanism → fault chain, its drill and mobility exercise, and numbered evidence with key-frame stills and overlay geometry,
So that every claim in the result points to the measurement and the frame it rests on.

**Slice:** `backend/engine/aicoach_engine/evidence.py`, `backend/engine/aicoach_engine/result.py`, `backend/tests/engine/`
**Requirements:** FR-10, FR-11 (snapshot), AR-11, AR-12 (engine part: E-IDs), AR-13, AD-5 (`partial_evidence`)

**Acceptance Criteria:**

**Given** detected events
**When** key frames are written
**Then** `out_dir/keyframes/{address|top|impact}.jpg` are plain JPEGs of the full upright frame, scaled but never cropped, with the frame's aspect ratio `[ASSUMPTION: longest side at most 1280 px]` (AR-13, AD-17)
**And** they exist in `out_dir` before `events` is reported `done`

**Given** a result
**When** evidence IDs are assigned
**Then** each item gets a stable ID `E1…En`, assigned once in a fixed order and never renumbered (AR-12, AD-10):
- `E1` = the address frame
- `E2` = the impact frame
- `E3` onwards = one ID per measurement, in `rules.yaml` order
- the top frame comes after the measurements

`[ASSUMPTION: this keeps the UX pin numbering: 1–2 key frames, 3+ measurements]`
**And** a pytest asserts that the same input gives identical IDs and that sorting the evidence list changes no ID

**Given** a key frame
**When** its overlay geometry is built
**Then** it is stored in `AnalysisResult`, normalised to that JPEG (AR-13, AD-17):
- points (joints with visibility) and body-line segments
- the hip keypoint marked to be ringed
- a dashed vertical address line through the address mid-hip on the address and impact frames
- the address pose as a dashed ghost on the impact frame
- a dimension arrow from the address line to the impact hip, labelled with the measurement's `display` (e.g. "+7%")
- `[ASSUMPTION]` backswing and downswing hand-path polylines on the top frame for over the top
- `[ASSUMPTION]` no club geometry, since the club is not tracked

**And** a pytest asserts every coordinate is in [0, 1] and matches `to_px` divided by the JPEG size

**Given** a verified fault
**When** its chain is built
**Then** it has three links in order:
- `cause`: `likely: true`, labelled from `rules.yaml`, with `evidence_ids` naming the mechanism's measurement and key frames (FR-10)
- `mechanism`: `likely: false`
- `fault`: `likely: false`

**And** every link's `evidence_ids` include the deciding measurement and at least one key frame, and the key frames are exactly the fault's `key_frames` events (early extension: address and impact) (FR-10)

**Given** a verified fault
**When** the practice items are added
**Then** `drill` and `mobility` (`name`, `dose`, `instructions`) are copied from that fault's `rules.yaml` mapping, and `mobility` carries the medical notice text (FR-11)
**And** possible and absent faults carry neither

**Given** a stored result
**When** `rules.yaml` is edited afterwards
**Then** the result's labels, chain text, drill and mobility exercise stay as they were when it ran (snapshot; pytest serialises, edits a copy of the rules, compares) (AR-11)

**Given** `on_step`
**When** `events` and `measurements` finish
**Then** `partial_evidence` holds the key-frame items after `events` and adds the measurement items after `measurements`, with the same IDs as the final `evidence` (AD-5)

**Given** a clear early-extension fixture
**When** it is analysed
**Then** the result holds the fault, the measurement with band, the three-link chain, key frames with overlay, drill and mobility exercise, i.e. SM-4's engine part; the explanation is the app's (Epic 4)

### Story 2.11: Score the engine with eval and bench

As the author and the examiner,
I want `aicoach-engine eval --split tuning|evaluation` to print the SM-1 to SM-6 report, and `aicoach-engine bench <clip> --runs 5` to print the NFR-1 median,
So that detection, honesty and speed are measured the same way every time, in the same container as the demo.

**Slice:** `backend/engine/aicoach_engine/cli.py` (`eval`, `bench`), `backend/engine/aicoach_engine/evaluation.py` `[ASSUMPTION: module name]`, `eval/`, `backend/tests/engine/`
**Requirements:** AR-33, NFR-3, NFR-1, FR-6 (event tolerances), FR-7 (SM-5), FR-9 (possible not counted), AR-6

**Acceptance Criteria:**

**Given** `EVAL_DATA_DIR` and `eval/labels.yaml`
**When** `aicoach-engine eval --split tuning|evaluation [--json PATH]` runs
**Then** it analyses every clip of that split only and prints a report headed by split, date, `rules_hash`, `pose_backend`, `EVENT_DETECTOR`, `schema_version` and clip count (AR-33, AD-24)
**And** with `EVAL_DATA_DIR` unset it exits 2 with a clear message
**And** `[ASSUMPTION]` a missing clip file is listed as missing, the run continues, and it exits 1 at the end

**Given** the report
**When** it is printed
**Then** it contains:
- **Per clip:** labelled faults, outcomes, bands, `main_finding` and event errors in frames
- **Events:** the share of clips with impact within ±1 frame and top within ±2 frames, and the address error, described only (FR-6)
- **SM-1:** per fault, verified ÷ labelled, flagged when fewer than 4 clips, against the 75 % target. A possible outcome does not count as detected (FR-9)
- **SM-2:** `no_fault` on clean clips (target at least 2 of at least 3)
- **SM-3:** none of the three verified on outside-fault clips, and any observation's band is `low`
- **SM-4:** for early-extension clips, whether fault, measurement, band, chain, key frame, drill and mobility exercise are present
- **SM-5:** how often `high` vs `low` verified faults are correct, tested only with at least 3 in each band, otherwise counts only (FR-7)
- **SM-6:** every `expect: rejection` clip is rejected with at least one reason and guide step, and never gets a fault

**Given** the backend container (Epic 1)
**When** `docker compose run --rm -v "${EVAL_DATA_DIR}:/eval-data:ro" -e EVAL_DATA_DIR=/eval-data backend aicoach-engine eval --split tuning` runs
**Then** the report is produced inside the container, which is the run whose numbers count (AD-24, setup-guide §7)

**Given** `aicoach-engine bench <clip> --runs 5`
**When** it runs
**Then** it runs `analyse()` 5 times in fresh out-dirs and prints each run's wall time, its `step_timings` and the median (NFR-1, AD-5)
**And** it reports pass or fail against 120 s for a clip of 10 s or less and 180 s for one of 15 s or less, using the clip's `duration_ms`
**And** it notes that the app's measure adds the mock explanation step
**And** `--runs` below 1 is refused

**Given** pytest
**When** the engine suite runs
**Then** the report logic is tested with synthetic results and labels, with no clips needed (NFR-3)
**And** `[ASSUMPTION]` `pytest -m eval` runs the tuning split when `EVAL_DATA_DIR` is set and skips otherwise
**And** neither `eval` nor `bench` writes to `rules.yaml` or `labels.yaml`

### Story 2.12: Tune thresholds and decide over the top vs sway by 2026-12-01

As the author,
I want a tuning tool that reads only the tuning set, and a recorded checkpoint decision on over the top vs sway,
So that thresholds stay honest and the active rule table is settled for P1 without ever looking at the evaluation set.

**Slice:** `backend/engine/aicoach_engine/cli.py` (`tune`), `config/rules.yaml`, `eval/reports/` `[ASSUMPTION: committed reports with numbers only, no clips]`, architecture `.memlog.md`, `backend/tests/engine/`
**Requirements:** AR-35 (OQ3, OQ4, OQ7), AR-33 (tuning tools refuse the evaluation split), FR-9, FR-13, AR-8 (cut-offs per backend)

**Acceptance Criteria:**

**Given** `aicoach-engine tune --split tuning [--fault KEY]`
**When** it runs
**Then** for each fault it prints every tuning clip's measurement value next to its label, plus the detection rate and the false positives on clean and outside-fault clips, at the current thresholds and over a grid of candidate thresholds (OQ3)
**And** `[ASSUMPTION]` pose output is cached outside the repository, so a sweep doesn't re-run pose

**Given** `tune --split evaluation`, or a labels entry with `split: evaluation` reaching the tool
**When** it starts
**Then** it exits 2 with "Tuning tools never read the evaluation split (AD-24)" and reads no clip (AR-33)
**And** a pytest proves this

**Given** the tuning report
**When** the author adjusts the rule table
**Then** thresholds and the body-relative conversion change only in `rules.yaml` (FR-9, OQ3)
**And** the confidence cut-offs are re-tuned for the chosen `POSE_BACKEND` (AD-13)
**And** the report also shows false positives, so detection is not bought by loosening thresholds (SM-C1)

**Given** 2026-12-01
**When** over the top's detection rate on the tuning set is compared with the SM-1 target (75 %)
**Then** if it meets the target, over the top stays active and sway stays reserve (OQ4)
**And** if it doesn't, the `status` fields are edited (`over_the_top: reserve`, `sway: active`), and the OQ7 replacement extra measurement is chosen from the tuning set and added to `observations` with its threshold and template `[ASSUMPTION: the default candidate is over the top's own hand-path measurement]` (OQ7, FR-13)

**Given** the decision
**When** it is recorded
**Then** the memlog has a dated entry with the tuning-set numbers, `rules_hash` before and after, `pose_backend` and the chosen statuses, and the tuning report is saved under `eval/reports/` (AR-35)
**And** the evaluation split has not been run before the decision
**And** the "two faults fail on the evaluation set → possible_only" fallback is left to the final-week evaluation (Epic 8)

**Given** the edited `rules.yaml`
**When** pytest and `aicoach-engine analyse` on a tuning clip run
**Then** the rules tests pass and the faults reflect the new statuses
**And** the git diff for the decision touches only `config/rules.yaml`, the report and the memlog; no code changes (FR-9, AD-11)
