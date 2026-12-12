# Week-1 pose spike — results and decision (Story 2.1)

Run 2026-11-30. Raw numbers: [`results.json`](results.json). Scripts: [`spike.py`](spike.py) (timing, stability, probe), [`container_check.py`](container_check.py) (one inference in Docker), [`test_spike.py`](test_spike.py) (helpers).

**Decision: `POSE_BACKEND=mediapipe`, model MediaPipe Pose Landmarker Full** (`pose_landmarker_full.task`, float16 v1, Apache-2.0). Listed in `backend/models/MANIFEST.yaml`, set in `.env.example`, recorded in the architecture memlog.

## Setup

| | |
|---|---|
| Machine | Intel Core i7-4770 (Haswell, 4 cores / 8 threads), CPU only, Windows 10 Home 19045 |
| Python / libs | Python 3.14.10, mediapipe 1.2.3 (Tasks `PoseLandmarker`), rtmlib 0.0.16, onnxruntime 1.32.0, PyAV 19.0.2 — isolated `uv run --no-project --with …`, not in `backend/pyproject.toml` |
| Clips | 5 tuning clips, one per series: IMG_3359 (early extension), IMG_3365 (loss of posture), IMG_3353 (over the top), IMG_3373 (clean), IMG_3371 (sway). Plus `ekstra/pro-referanse/pro-referanse.MP4` for the probe only. No evaluation clip was read. |
| Window | `[max(0, impact-200), impact+40]`, clamped to the clip. The tuning clips are only 1.7–2.5 s long, so the window is frame 0 to impact+40 (173–194 frames). |
| Decode | PyAV, every frame from 0 to the window end, scaled to 1280 px long side by swscale, then rotated upright (rotation −90 → 90° clockwise). The resize and rotation count as decode time. The upright frame was checked visually on the sample frame. |
| MediaPipe | `RunningMode.VIDEO`, `num_poses=1`, CPU (XNNPACK). Full and Heavy run as separate landmarkers on the same frames. |
| RTMPose-m | rtmlib `YOLOX` (yolox_m humanart, 640×640) on **every** frame, then `RTMPose` (rtmpose-m body7, 256×192) on the largest person box, onnxruntime CPU |
| Visibility | MediaPipe: landmark `visibility`. RTMPose: SimCC score clipped to 0..1. **The scales differ**: compare within a model, not across models. |
| Jitter | Population std of the frame-to-frame displacement (px in the upright full-resolution frame, 2160×3840) over the still address window `[address-10, address]` (11 frames on all 5 clips; no clip had address < 10). Mean over l/r shoulder, hip and wrist. |

## Timing

ms/frame = pose call only (mean over the window frames). s/clip = pose + decode over the window.
Decode: **30.5 ms/frame** mean over the 5 clips (26–37 ms).

| Model | ms/frame | s/clip (window) | Projected 10 s clip | Projected 15 s clip | NFR-1 |
|---|---:|---:|---:|---:|---|
| MediaPipe Full | **35.7** | **12.1** | **50.5 s** / 120 s | **71.4 s** / 180 s | meets (≈ 2.4× margin) |
| MediaPipe Heavy | 81.4 | 20.5 | 68.3 s / 120 s | 92.7 s / 180 s | meets (≈ 1.8× margin) |
| RTMPose-m (+YOLOX-m every frame) | 483.5 | 94.0 | 225.1 s / 120 s | 279.7 s / 180 s | **fails** |

RTMPose-m breakdown: detector 440.7 ms + pose 35.9 ms per frame. With the detector only every 10th frame (box tracking, as rtmlib's `PoseTracker` does) it would be about 36 + 44 = 80 ms/frame, roughly Heavy's speed (≈ 68 s for a 10 s clip). This is derived from the split and was not measured.

Per clip (ms/frame Full / Heavy / RTMPose-m): IMG_3359 31.1 / 74.7 / 431.6 · IMG_3365 35.6 / 82.5 / 491.2 · IMG_3353 38.0 / 84.5 / 498.6 · IMG_3373 37.6 / 83.6 / 497.8 · IMG_3371 36.1 / 81.9 / 498.3. A second full run agreed within ±10 % (not stored: only the last run is in `results.json`). Every model found a person on every window frame, and no model failed to load or run.

**Projection method** (the most conservative reading of AR-2 + NFR-1): engine time = decode of every frame (decode ms × 120 fps × duration) + pose on a 240-frame swing window at full rate + a coarse pose pass at 15 fps over the whole clip to find the window. The real engine decodes once and reuses frames, so this over-estimates decode and pose. It leaves out model load, ingest checks, filtering, key-frame writes and container overhead, and it was measured on this desktop, so it is an estimate with margin, not proof of NFR-1. (The measured window is 241 frames inclusive; the projection uses 240, a negligible difference.) Decode is the largest term for MediaPipe Full (36.6 s of the 50.5 s for a 10 s clip). Story 2.5/2.11 should scale in the decoder, not after it, as done here.

## Stability

Visibility, mean over the 5 clips (lead = left, trail = right, right-handed):

| Model | Event | l_shoulder | r_shoulder | l_hip | r_hip | l_wrist (lead) | r_wrist (trail) |
|---|---|---:|---:|---:|---:|---:|---:|
| MediaPipe Full | address | 0.994 | 1.000 | 0.992 | 0.998 | **0.041** | 0.860 |
| | top | 0.998 | 1.000 | 0.999 | 1.000 | 0.938 | 0.978 |
| | impact | 0.999 | 1.000 | 0.997 | 0.999 | **0.384** | 0.944 |
| MediaPipe Heavy | address | 1.000 | 1.000 | 1.000 | 1.000 | 0.407 | 0.972 |
| | top | 1.000 | 1.000 | 1.000 | 1.000 | 0.550 | 0.923 |
| | impact | 1.000 | 1.000 | 1.000 | 1.000 | 0.453 | 0.929 |
| RTMPose-m (score) | address | 0.807 | 0.857 | 0.740 | 0.791 | 0.759 | 0.911 |
| | top | 0.824 | 0.842 | 0.823 | 0.830 | 0.921 | 0.984 |
| | impact | 0.795 | 0.833 | 0.704 | 0.776 | 0.552 | 0.851 |

Address-window jitter (px, upright 2160×3840 frame, mean of the 6 joints):

| Model | IMG_3359 | IMG_3365 | IMG_3353 | IMG_3373 | IMG_3371 | Mean |
|---|---:|---:|---:|---:|---:|---:|
| MediaPipe Full | 0.54 | 0.32 | 3.27 | 0.37 | 1.61 | **1.22** |
| MediaPipe Heavy | 13.10* | 0.27 | 1.16 | 0.55 | 1.58 | 3.33 |
| RTMPose-m | 3.29 | 2.92 | 4.37 | 2.09 | 3.83 | 3.30 |

\* Heavy's trail wrist jumped on IMG_3359 (73.8 px std); without it Heavy's mean is ≈ 0.9 px.

Reading: hips and shoulders are tracked near-perfectly by both MediaPipe models. The lead wrist is hidden behind the trail arm and the body at address and impact in the down-the-line view, and MediaPipe reports that as low visibility (Full lower than Heavy). RTMPose's score stays higher there, but its scale is different and its jitter is about 3× Full's.

## fps, rotation and duration probe (AD-15)

| Clip | median-interval fps | avg_frame_rate | r_frame_rate | rotation | duration | frames | off-rate frames at start | intervals at the median rate |
|---|---:|---|---|---:|---:|---:|---:|---:|
| tuning IMG_3359 | **120** | 212800/1873 (113.6) | 120/1 | −90 | 2.08 s | 266 | 15 | 94 % |
| tuning IMG_3365 | **120** | 132000/1201 (109.9) | 120/1 | −90 | 2.48 s | 330 | 31 | 91 % |
| tuning IMG_3353 | **120** | 693600/6853 (101.2) | 120/1 | −90 | 1.94 s | 289 | 54 | 81 % |
| tuning IMG_3373 | **120** | 3465/32 (108.3) | 120/1 | −90 | 1.70 s | 231 | 25 | 89 % |
| tuning IMG_3371 | **120** | 573600/4969 (115.4) | 120/1 | −90 | 1.90 s | 239 | 10 | 96 % |
| ekstra/pro-referanse.MP4 | 60 | 421200/7201 (58.5) | 60/1 | 0 | 11.43 s | 702 | 15 | 98 % |

- **4K120 confirmed:** all 5 tuning clips give 120 fps from the median interval, while `avg_frame_rate` is 101–116. That is the AD-15 (amended 2026-11-29) rule working as intended. Rotation −90 on every clip (portrait), HEVC 3840×2160 coded.
- **Slow-motion caveat (D4):** there is no iPhone slow-motion export through the file picker. The only slow clip is `pro-referanse.MP4`, a slowed screen recording from social media at about 60 fps (HEVC 1206×2622, no rotation). The median rule reads it as a clean 60 fps (98 % of intervals at the median, 11.43 s ≤ 15 s), so it is analysed with the 30–119 fps warning. That is the correct reading of the file as delivered. **The AD-15 slow-motion question is only partly answered**: a real iPhone slow-motion export (240 fps captured, 30 fps timeline, or 240 fps with a slow-motion edit list) was not tested. The pro clip shows no concrete failure of the median-interval rule, so **AD-15 is not amended**.

## Container (AR-2 / AR-3)

`python:3.14-slim`, `linux/amd64`, `apt-get install ffmpeg libegl1 libgles2` (the backend Dockerfile's packages), `uv run --no-project --with mediapipe==1.2.3`: one `PoseLandmarker` (Full, IMAGE mode) inference on the sample frame (impact frame of IMG_3359, scaled upright, in git-ignored `eval/spike/.out/`) **succeeded: 33 landmarks, exit 0** (first inference 94 ms under Docker Desktop).

```bash
# from the repository root, Git Bash; run `spike.py download` and `spike.py run` first
MSYS_NO_PATHCONV=1 docker run --rm --platform linux/amd64 \
  -v "$(pwd -W)/eval/spike:/spike" python:3.14-slim bash -c "\
    apt-get update -qq && apt-get install -y -qq --no-install-recommends ffmpeg libegl1 libgles2 >/dev/null && \
    pip install -q --root-user-action=ignore uv && \
    uv run -q --no-project --with mediapipe==1.2.3 python /spike/container_check.py mediapipe"
```

The check imports only `mediapipe`, never `cv2`. mediapipe 1.2.3 pulls `opencv-contrib-python` (not headless), which needs `libGL.so.1`/`libglib2.0` to import. Those packages are not in the image. Story 2.5: either keep the adapter free of `cv2` or add `libgl1 libglib2.0-0` (or use the headless OpenCV wheel). Decide and verify there.

**linux/arm64 (best effort, AD-25):** binary-only resolution (`uv pip compile --only-binary :all: --python-platform aarch64-manylinux_2_28 --python-version 3.14`) finds cp314 aarch64 wheels for mediapipe 1.2.3, onnxruntime 1.32.0 and opencv 5.1.0.95, so arm64 wheels exist and no rtmlib switch is needed. The same container command with `--platform linux/arm64` (qemu emulation under Docker Desktop) also **succeeded: aarch64, 33 landmarks, exit 0**. The 9.8 s inference time is emulation and says nothing about native arm64 speed. Native arm64 hardware (Apple Silicon) was not available, so a native run stays best effort.

## Decision

| Criterion | MediaPipe Full | MediaPipe Heavy | RTMPose-m |
|---|---|---|---|
| NFR-1 (10 s / 15 s) | 50.5 / 71.4 s — meets, ≈ 2.4× margin | 68.3 / 92.7 s — meets | 225 / 280 s — fails (detector every frame) |
| Address jitter | 1.22 px (lowest mean) | 3.33 px mean; ≈ 0.9 px without one trail-wrist jump (lower than Full) | 3.30 px |
| Hip / shoulder visibility | ≥ 0.99 | 1.00 | 0.70–0.86 (score) |
| Lead wrist at address / impact | 0.04 / 0.38 | **0.41 / 0.45** (≈ 10× Full at address) | 0.76 / 0.55 (score) |
| Joints | 33, incl. heel and foot index (the full AD-13 `Joint` enum) | 33 | COCO-17: no heel / foot index (would need the Halpe-26 model) |
| Model size / licence | 9.4 MB, Apache-2.0 | 30.7 MB, Apache-2.0 | 50.8 MB + 94.2 MB YOLOX, Apache-2.0 |

**Chosen: MediaPipe Pose Landmarker Full (`POSE_BACKEND=mediapipe`).** The choice rests on speed and the NFR-1 margin plus the full `Joint` set: Full is the fastest (2.3× faster than Heavy), has the widest NFR-1 margin, gives every joint in the `Joint` enum, and works in the amd64 container. RTMPose-m fails NFR-1 on this machine as measured. Stability does not clearly favour Full: it has the lowest mean address jitter, but Heavy is lower once its one IMG_3359 trail-wrist jump is left out, and Heavy's lead-wrist visibility is clearly better (about 10× Full's at address). Hips and shoulders are equal.

**Open point (logged in the memlog):** the lead (left) wrist has low MediaPipe visibility at address (0.04) and impact (0.38) in the down-the-line view because the body hides it. The hand-path measurement (`hand_path_over_top`, Story 2.8), Story 2.6 event detection (top and impact from the wrist height) and the visibility component of the confidence band should rely on the trail wrist, or on the better-visible wrist, and not on the lead wrist alone. If Story 2.8/2.12 finds the hand path unreliable for this reason, Heavy is the fallback (same adapter, model file swap, still within NFR-1). Swapping would re-tune the confidence thresholds (AD-13).

**Target laptop (D2):** these numbers are from the author's desktop (i7-4770). If the hand-in laptop differs, re-time with `aicoach-engine bench` (Story 2.11). This is a manual check.

## Reproduce

```bash
uv run --no-project --python 3.14 --with mediapipe==1.2.3 --with rtmlib==0.0.16 --with onnxruntime==1.32.0 --with av==19.0.2 --with pyyaml==6.0.4 python eval/spike/spike.py download
uv run --no-project --python 3.14 --with mediapipe==1.2.3 --with rtmlib==0.0.16 --with onnxruntime==1.32.0 --with av==19.0.2 --with pyyaml==6.0.4 python eval/spike/spike.py run   # ~15 min
uv run --no-project --python 3.14 --with pytest==9.2.0 --with numpy==2.5.5 python -m pytest eval/spike/test_spike.py -q
```
