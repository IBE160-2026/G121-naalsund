---
title: 'Story 2.1: Run the week-1 spike and record the pose backend decision'
type: 'chore'
created: '2026-11-30'
status: 'done'
baseline_revision: '0245c39954f4feb3d2ebc77cafa697cba0779854'
review_loop_iteration: 0
followup_review_recommended: false
context:
  - '{project-root}/G121-naalsund/docs/_bmad-output/planning-artifacts/autonomous-build-decisions.md'
  - '{project-root}/G121-naalsund/docs/_bmad-output/implementation-artifacts/epic-2-context.md'
warnings: ['oversized']
deferred:
  - summary: >-
      backend/Dockerfile does not fetch the manifest's model file yet, and its comment says it will once the spike fills the manifest.
    evidence: |-
      MANIFEST.yaml now lists pose_landmarker_full.task with a SHA-256, but no build step downloads or checks it, so MODELS_DIR in the image holds only the manifest. Nothing loads a model yet. The spec forbade changing the Dockerfile in this story; the fetch belongs to Story 2.5 (pose adapter, AD-13).
    location: >-
      backend/Dockerfile:26-27
    severity: medium
  - summary: >-
      mediapipe 1.2.3 pulls non-headless opencv-contrib-python, which needs libGL/libglib to import cv2 in the slim backend image.
    evidence: |-
      container_check.py passed only because it never imports cv2. The finding is recorded in eval/spike/notes.md and the memlog open point. Story 2.5 must keep the adapter cv2-free or add libgl1 libglib2.0-0 (or force the headless wheel) and verify it in the image.
    location: >-
      backend/Dockerfile (Story 2.5)
    severity: medium
---

<intent-contract>

## Intent

**Problem:** `POSE_BACKEND` is empty, `backend/models/MANIFEST.yaml` lists no models, and the AD-15 fps rule and the container runtime have not been checked on real clips. Story 2.5 (pose adapter) and the Epic 3 upload stories cannot start until these are settled.

**Approach:** Write a throwaway timing script under `eval/spike/`. It times MediaPipe Pose Full and Heavy and RTMPose-m on the trimmed swing window of 5 tuning clips on this machine. It measures landmark stability at the labelled address, top and impact frames, and probes fps, duration and rotation of the tuning clips and the pro-reference clip. Then it runs one inference of the chosen backend in a `python:3.14-slim` amd64 container. The results go into the notes, the decision into the memlog, the model files into `MANIFEST.yaml`, and the chosen value into `.env.example`.

## Boundaries & Constraints

**Always:**
- Use only tuning clips (`EVAL_DATA_DIR/tuning/...`) and `ekstra/pro-referanse/pro-referanse.MP4`. Read `EVAL_DATA_DIR` only and never write to it (D5).
- Read `EVAL_DATA_DIR` from the environment, or from `.env` without printing it or any other `.env` value.
- Pinned versions: mediapipe 1.2.3 (Tasks `PoseLandmarker`), rtmlib 0.0.16, onnxruntime 1.32.x.
- Run the spike's Python dependencies in an isolated environment (`uv run --no-project --with ...` or a scratch venv). Do not add them to `backend/pyproject.toml`, `uv.lock` or the Dockerfile. Story 2.5 adds them.
- Model files are downloaded into a git-ignored folder (`eval/spike/.models/`) and are never committed. The SHA-256 values in the manifest are computed from the downloaded bytes.
- Every licence in `MANIFEST.yaml` permits commercial use. YOLO-pose / ultralytics (AGPL) and non-commercial models are never listed.

**Never:**
- No clip, frame image or model file in Git. Results are plain numbers in JSON/markdown.
- No engine code (`backend/engine/...`), no tests in `backend/tests`, and no browser check (this is a spike/docs story; D12 skips it).
- Do not touch `docs/prd/`, the UX folder, the brief or the research. Edit `ARCHITECTURE-SPINE.md` AD-15 only if the pro-reference clip shows a concrete failure of the median-interval rule (D4).
- Never use the evaluation split.

## I/O & Edge-Case Matrix

| Scenario | Input / State | Expected Output / Behavior | Error Handling |
|----------|--------------|---------------------------|----------------|
| Timing | 5 tuning clips + labels | ms/frame and s/clip per model, projected 10 s / 15 s engine time vs 120 s / 180 s | A model that fails to load or run is recorded as failed with the error in the notes, and the others continue |
| Stability | labelled address/top/impact | visibility of hips, shoulders and wrists at each event; jitter (std of frame-to-frame displacement in px) over a still address window | address < 10 frames: the window is `[0, address]` and its length is noted |
| fps probe, 4K120 | tuning clips | median-interval fps = 120 (avg_frame_rate 101–119), rotation, duration | not 120 → recorded as a finding; AD-15 is still amended only per D4 |
| fps probe, slow-mo | pro-referanse.MP4 | fps/duration recorded; noted as a ~60 fps screen recording, not a file-picker export | > 15 s or a concrete median-rule failure → AD-15 amended + memlog entry |
| Container | chosen backend in python:3.14-slim amd64 | one inference on a sample frame succeeds | failure → try the other backend and record it |

</intent-contract>

## Code Map

- `eval/spike/` -- new: `spike.py` (timing, stability, probe), `container_check.py` (one inference inside Docker), `results.json` (numbers), `notes.md` (human-readable results and the decision)
- `eval/labels.yaml` -- read-only source of the event frames (address/top/impact, 0-based into the full stream) for the tuning clips
- `backend/models/MANIFEST.yaml` -- currently `models: []`; fill in entries `{name, file, url, sha256, licence}`
- `.env.example` line `POSE_BACKEND=` (with the comment "empty until the week-1 spike sets it") -- set the value and update the comment
- `docs/_bmad-output/planning-artifacts/architecture/architecture-AIcoach-2026-11-25/.memlog.md` -- append `(decision)` lines in the existing `- (kind) text` format
- `.../ARCHITECTURE-SPINE.md` AD-15 (around line 292) -- edit only on a D4 failure
- `backend/Dockerfile` -- reference only: python:3.14-slim, amd64, `ffmpeg libegl1 libgles2`. Do not change it.
- `.gitignore` -- add `eval/spike/.models/` (plus any scratch output folder)
- Environment checked during planning: Windows 10, Intel i7-4770 (8 threads), Docker 29 (linux/amd64), ffprobe 9.1, uv 0.13. `mediapipe==1.2.3` and `rtmlib==0.0.16` resolve for cp314 on win and on manylinux x86_64/aarch64 (uv dry-run).

## Tasks & Acceptance

**Execution:**
- `.gitignore` -- ignore `eval/spike/.models/` and `eval/spike/.out/` -- keep model files and frames out of Git
- `eval/spike/spike.py` -- decode with PyAV or OpenCV, applying rotation. For each clip: ffprobe (median interval fps, avg_frame_rate, rotation, duration). Use the trimmed window `[max(0, impact-200), impact+40]` (~2 s at 120 fps). Time decode and each model per frame on the window. Compute visibility per joint at the labelled events and jitter over the still address window. Write `results.json` -- produces the AC numbers
- `eval/spike/container_check.py` + a documented `docker run --platform linux/amd64 python:3.14-slim` command -- install apt deps and the chosen backend, then run one inference on a sample frame (frame from the scratch folder, mounted, not committed) -- AR-2/AR-3 container check
- `eval/spike/test_spike.py` -- pytest for the pure helpers in `spike.py`: median-interval fps (synthetic 60->120 fps timestamps give 120 while avg is <120), trimmed window and address window clamping (address < 10), jitter = std of frame-to-frame displacement, projection formula, a model runner that raises is recorded as failed and the others continue, and the AD-15 failure check (duration > 15 s or fps mismatch flags an amendment) -- covers the I/O matrix logic without clips or models
- `eval/spike/notes.md` -- tables with the results, the projection method, the slow-motion caveat (D4), the arm64 wheel result, the container result and the decision -- the spike record
- `backend/models/MANIFEST.yaml` -- list the chosen backend's model file(s) with URL, SHA-256 and licence -- AD-13/NFR-7
- `.env.example` -- set `POSE_BACKEND=<choice>` -- AR-4
- `.memlog.md` -- dated `(decision)` entry with the numbers and the choice, plus the arm64 and slow-motion findings -- AR-2

**Acceptance Criteria:**
- Given the 5 tuning clips, when `spike.py` runs, then `notes.md` shows ms/frame and s/clip for MediaPipe Full, MediaPipe Heavy and RTMPose-m, and the projected engine time for 10 s and 15 s clips against 120 s / 180 s.
- Given the labelled events, then the notes show the visibility of hips, shoulders and wrists at address/top/impact, and the address-window jitter in px, per model.
- Given the tuning clips and the pro-reference clip, then the notes record the median-interval fps, avg_frame_rate, rotation and duration of each, confirm 120 fps for the 4K120 clips, and carry the D4 caveat.
- Given the chosen backend, when it runs in `python:3.14-slim` linux/amd64 with `ffmpeg libegl1 libgles2`, then one inference succeeds, and the notes record whether linux/arm64 wheels exist (the memlog records "amd64 only" or the rtmlib switch if they don't).
- Given `MANIFEST.yaml`, then every entry has a url, a sha256 that matches the downloaded file, and a commercial-use licence, and no AGPL or NC model is listed.
- Given the spike end, then the memlog has a dated decision entry with the numbers and `POSE_BACKEND`, `.env.example` sets that value, and with no clear winner the faster backend that meets NFR-1 is chosen and the open point is logged.

## Spec Change Log

## Review Triage Log

### 2026-11-30 — Review pass
- verdicts: 41 findings — high 0, medium 5, low 25, false 11, maybe-false 0
- findings:
  - `[medium]` `[defer]` (verification-gap, other) Dockerfile does not fetch the filled manifest; its comment is now stale — the spec forbids Dockerfile changes here; the fetch and SHA check belong to Story 2.5 (deferred).
  - `[false]` `[reject]` (intent) The D4 override enters through the new epic-2-context.md — the authority is planning-artifacts/autonomous-build-decisions.md D4 (committed earlier), not the context file.
  - `[medium]` `[patch]` (intent) Timings come from the i7-4770 desktop, not a confirmed target laptop — recorded under D2 as a manual check in manual-checks.md (grouped with the blind-hunter manual-checks finding).
  - `[false]` `[reject]` (intent) The slow-motion clip is a screen recording, not a file-picker export — mandated by D4, and the caveat is in the notes and memlog.
  - `[false]` `[reject]` (intent) The container check used plain python:3.14-slim, not the backend image — the AC asks exactly for a plain python:3.14-slim container with those apt packages.
  - `[false]` `[reject]` (intent) spike.py reads .env — D3 and the task forbid printing, logging, copying or committing .env, not reading one variable; the spike reads only EVAL_DATA_DIR and never prints it (spec Always rule).
  - `[low]` `[reject]` (intent) No test checks the manifest, the cross-file consistency or the notes against results.json — the SHA check ran in verification, and records of a throwaway spike do not justify a test harness.
  - `[false]` `[reject]` (blind) .env is read against the epic rule — same refutation as above: the epic-context wording overstates D3, and the spec allows reading without printing.
  - `[false]` `[reject]` (blind) The jitter metric misses oscillation — the metric is the accepted AC assumption (D1: jitter = std of frame-to-frame displacement in px); changing it would break the AC.
  - `[low]` `[patch]` (blind) The Full vs Heavy jitter and lead-wrist comparison leaned on one outlier — notes reworded: Full has the lowest mean, Heavy is about 0.9 px without the outlier and has about 10x the lead-wrist visibility; the choice rests on speed, margin and the full Joint set.
  - `[medium]` `[patch]` (blind) The lead-wrist warning also matters for Story 2.6 event detection — Story 2.6 added to the notes open point and the memlog line.
  - `[medium]` `[patch]` (blind) Manual checks are not in manual-checks.md — added three 2.1 lines (target-laptop re-time, real slow-motion export, native arm64).
  - `[low]` `[patch]` (blind) The projection overclaims and uses 240 vs 241 frames — notes softened (estimate with margin, lists the omitted terms, notes 241 vs 240).
  - `[low]` `[reject]` (blind) Missing pose is reported as 0.0 visibility / 0.0 jitter — not reached: every model found a person on every window frame (frames_without_person 0) and all address windows lie inside the posed range; the fix adds guards to throwaway code.
  - `[low]` `[reject]` (blind) Downloads are not checked against pinned hashes — the spec defines the manifest SHA as computed from the downloaded bytes; pinning adds complexity to a one-off script.
  - `[false]` `[reject]` (blind) The evaluation-split guard is weak and late — SPIKE_CLIPS is a hard-coded list of tuning/ paths, so no evaluation clip can be probed.
  - `[low]` `[patch]` (blind) Reproduce commands are not pinned — pinned av 19.0.2, onnxruntime 1.32.0, pyyaml 6.0.4, numpy 2.5.5, pytest 9.2.0.
  - `[low]` `[patch]` (blind) The second-run claim of within 10 % cannot be checked — marked as not stored in the notes.
  - `[low]` `[reject]` (blind) Test gaps (_leading_off_rate, summarise, probe rotation parsing, pts None) — throwaway helpers; the measured outputs were inspected and the core helpers are tested.
  - `[low]` `[patch]` (blind) container_check uses boxes[0] and its docstring command differs — now uses the largest box, and the docstring command matches notes.md.
  - `[low]` `[reject]` (blind) The cv2/libGL issue is only prose — real but outside this story's files; deferred to Story 2.5 in the frontmatter (recorded with the Dockerfile item).
  - `[low]` `[reject]` (edge) A missing pose at an event frame is recorded as 0.0 visibility — not reached on these clips (see above).
  - `[low]` `[reject]` (edge) The address_jitter mean falls back to 0.0 — not reached: every joint had 11 posed frames.
  - `[low]` `[reject]` (edge) Gaps in the address window inflate jitter — not reached: no frame lacked a pose.
  - `[low]` `[reject]` (edge) An address before impact-200 is never posed — not reached: windows start at frame 0 on all 5 clips.
  - `[low]` `[reject]` (edge) frame.pts None raises TypeError — MOV/MP4 HEVC frames carry pts; a loud failure is acceptable in a spike.
  - `[low]` `[reject]` (edge) N/A packet pts vs the decoded frame count — not reached on these clips.
  - `[low]` `[patch]` (edge) _leading_off_rate does not filter non-increasing intervals — added `if b > a`.
  - `[low]` `[reject]` (edge) A rotation that is not a multiple of 90 is left unrotated — iPhone clips use only 0/±90; not reached.
  - `[low]` `[reject]` (edge) A sample JPEG write failure aborts the run — not reached; it is a loud failure in a spike.
  - `[false]` `[reject]` (edge) The split check runs after probing and uses assert — SPIKE_CLIPS is hard-coded to tuning/ paths.
  - `[false]` `[reject]` (edge) A missing label gives a KeyError — a loud failure on input the spike never receives is correct behaviour.
  - `[low]` `[reject]` (edge) A partial download is treated as complete — the SHA was verified against the manifest after the run; adding .part handling is beyond a spike.
  - `[low]` `[reject]` (edge) Partial zip extraction is never retried — not reached; RTMPose loaded on every clip.
  - `[low]` `[reject]` (edge) .env parsing variants (export, comments) — the author's .env uses plain KEY=value; not reached.
  - `[low]` `[patch]` (edge) container_check with an unknown backend silently runs rtmpose — it now exits with an error (verified: exit 1).
  - `[false]` `[reject]` (edge) container_check gives an opaque crash on a missing model or frame — a loud failure is correct behaviour here.
  - `[low]` `[patch]` (edge) container_check uses boxes[0] — grouped with the blind finding; now uses the largest box.
  - `[false]` `[reject]` (edge) A missing .task file gives an opaque MediaPipe error — a loud failure; the reproduce steps say to download first.
  - `[medium]` `[defer]` (edge) The Dockerfile has no fetch while the manifest is filled — grouped with the verification-gap finding; deferred to Story 2.5.
  - `[low]` `[patch]` (edge) ad15_findings tolerates ±1 fps, against the matrix rule that not 120 is a finding — now an exact check; the test is updated (119 is flagged). The stored results are unchanged (all clips read exactly 120).

## Design Notes

- **Projection to a 10 s / 15 s clip** (most conservative reading of AR-2 + NFR-1): engine time = decode of every frame of the clip (measured decode ms/frame × 120 fps × duration) + pose on a 240-frame swing window at full rate + a coarse pose pass at 15 fps over the whole clip to find the window. This over-estimates the final engine, so a backend that passes here passes NFR-1.
- **Decision rule:** prefer the backend that meets NFR-1 with margin and has better stability (higher event visibility, lower jitter). If neither is clearly better, pick the faster one that meets NFR-1 and log the open point (AC assumption).
- **Target laptop:** the spike runs on this machine (i7-4770, CPU only). The notes name the hardware. If the author's target laptop differs, re-timing is a manual check (D2).
- **RTMPose-m via rtmlib** needs a person detector (YOLOX, Apache-2.0, not YOLO-pose). If RTMPose is chosen, the detector is listed in the manifest too.
- The 5 clips are one per tuning series: IMG_3359, IMG_3365, IMG_3353, IMG_3373, IMG_3371.

## Verification

**Commands:**
- `uv run --no-project --with mediapipe==1.2.3 --with rtmlib==0.0.16 --with "onnxruntime==1.32.*" ... python eval/spike/spike.py` -- expected: `eval/spike/results.json` written, with all 3 models (or a recorded failure)
- the documented `docker run --platform linux/amd64 ...` -- expected: exit 0 and the landmark count printed
- `uv run --no-project --with pytest --with numpy python -m pytest eval/spike/test_spike.py -q` -- expected: all pass
- `python -c` SHA-256 check of `eval/spike/.models/*` against `MANIFEST.yaml` -- expected: all match
- `git status --short` -- expected: no clip, jpg or model file staged
- Browser check (D12): skipped, because this is not a user-facing story.

## Auto Run Result

Status: done

**Summary:** The week-1 spike timed MediaPipe Pose Full and Heavy and RTMPose-m (+YOLOX-m) on 5 tuning clips on the i7-4770 desktop (CPU), measured landmark stability at the labelled events, probed fps, rotation and duration, and ran one inference in python:3.14-slim (amd64, and arm64 under emulation). Decision: `POSE_BACKEND=mediapipe` (Pose Landmarker Full): 35.7 ms/frame, projected 50.5 s / 71.4 s for 10 s / 15 s clips against the NFR-1 limits of 120 / 180 s. RTMPose-m fails NFR-1 as measured (225 / 280 s). All tuning clips read 120 fps by the AD-15 median rule. The pro-reference clip reads as a clean 60 fps, 11.43 s clip, so AD-15 is not amended (D4 caveat recorded).

**Files changed:**
- `eval/spike/spike.py` -- throwaway timing, stability and probe script
- `eval/spike/container_check.py` -- one inference inside python:3.14-slim, with the docker command
- `eval/spike/test_spike.py` -- 10 tests of the pure helpers
- `eval/spike/results.json` -- raw numbers (no paths, no clips)
- `eval/spike/notes.md` -- results tables, method, caveats and the decision
- `backend/models/MANIFEST.yaml` -- pose_landmarker_full.task with URL, SHA-256 and the Apache-2.0 licence
- `.env.example` -- `POSE_BACKEND=mediapipe`
- `.gitignore` -- ignores `eval/spike/.models/` and `eval/spike/.out/`
- architecture `.memlog.md` -- 4 dated decision entries (numbers and choice, lead-wrist and cv2 open points, arm64, AD-15)
- `implementation-artifacts/manual-checks.md` -- 3 manual checks for 2.1
- `implementation-artifacts/epic-2-context.md` -- compiled epic context (workflow output)

**Review findings:** 41 findings, 12 patches applied:
- notes wording on Full vs Heavy
- Story 2.6 named in the lead-wrist warning
- projection softened
- versions pinned
- second-run claim marked as not stored
- manual checks recorded
- `_leading_off_rate` filter
- exact fps check
- three container_check fixes

2 items are deferred to Story 2.5: the Dockerfile model fetch, and cv2/libGL in the image. Every rejected finding and its reason is in the Review Triage Log.

**Follow-up review recommended:** false. Patched by verdict: high 0, medium 3, low 9. The medium patches are doc and manual-check records with no unverified code risk.

**Verification:**
- `pytest eval/spike/test_spike.py`: 10 passed, re-run after the patches.
- The manifest SHA-256 matches the downloaded file.
- The amd64 container check succeeded (33 landmarks, exit 0); the arm64 check also succeeded under emulation.
- `git status` shows no clip, frame or model file tracked; `.models/` and `.out/` are ignored.
- `results.json` contains no EVAL_DATA_DIR path.
- Browser check (D12): skipped, because this is not a user-facing story.

**Manual checks pending (D2):** re-time on the hand-in laptop if it differs; a real iPhone slow-motion file-picker export; a native linux/arm64 run.

**Residual risks:**
- The lead wrist has low MediaPipe Full visibility in the down-the-line view. Stories 2.6 and 2.8 must not rely on it alone; Heavy is the fallback.
- The timings come from one desktop.
- `results.json` was not regenerated after the exact-fps patch. Its findings are unchanged, because every clip reads exactly 120 fps.
