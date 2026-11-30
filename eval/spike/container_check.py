"""Week-1 spike container check (Story 2.1, AR-2/AR-3): one pose inference on a sample frame
inside python:3.14-slim linux/amd64 with the backend image's apt packages
(ffmpeg libegl1 libgles2). Throwaway; not engine code.

The sample frame (eval/spike/.out/sample.jpg, written by `spike.py run`) and the model files
(eval/spike/.models/) are mounted, never committed. Run from the repository root (Git Bash):

    MSYS_NO_PATHCONV=1 docker run --rm --platform linux/amd64 \
      -v "$(pwd -W)/eval/spike:/spike" python:3.14-slim bash -c "\
        apt-get update -qq && apt-get install -y -qq --no-install-recommends ffmpeg libegl1 libgles2 >/dev/null && \
        pip install -q --root-user-action=ignore uv && \
        uv run -q --no-project --with mediapipe==1.2.3 python /spike/container_check.py mediapipe"

    (rtmpose: --with rtmlib==0.0.16 --with "onnxruntime==1.32.*" ... container_check.py rtmpose)

Exit 0 and "landmarks: N" on success.
"""

from __future__ import annotations

import platform
import sys
import time
from pathlib import Path

SPIKE = Path(__file__).resolve().parent
FRAME = SPIKE / ".out" / "sample.jpg"
MODELS = SPIKE / ".models"


def check_mediapipe() -> int:
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode

    opts = PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(MODELS / "pose_landmarker_full.task")),
        running_mode=RunningMode.IMAGE,
        num_poses=1,
    )
    with PoseLandmarker.create_from_options(opts) as lm:
        image = mp.Image.create_from_file(str(FRAME))
        t0 = time.perf_counter()
        res = lm.detect(image)
        ms = (time.perf_counter() - t0) * 1000
    n = len(res.pose_landmarks[0]) if res.pose_landmarks else 0
    print(f"mediapipe {mp.__version__}: {ms:.0f} ms")
    return n


def check_rtmpose() -> int:
    import cv2
    from rtmlib import YOLOX, RTMPose

    det = YOLOX(str(next((MODELS / "yolox_m_8xb8-300e_humanart-c2c7a14a").rglob("*.onnx"))), model_input_size=(640, 640), backend="onnxruntime")
    pose = RTMPose(str(next((MODELS / "rtmpose-m_simcc-body7_pt-body7_420e-256x192-e48f03d0_20230504").rglob("*.onnx"))), model_input_size=(192, 256), backend="onnxruntime")
    img = cv2.imread(str(FRAME))
    boxes = det(img)
    if len(boxes) == 0:
        return 0
    box = max(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))  # largest person, as in spike.py
    kpts, _ = pose(img, bboxes=[box])
    return len(kpts[0])


def main() -> None:
    backend = sys.argv[1] if len(sys.argv) > 1 else "mediapipe"
    if backend not in ("mediapipe", "rtmpose"):
        sys.exit(f"unknown backend {backend!r}; use mediapipe or rtmpose")
    print(f"python {platform.python_version()} on {platform.machine()} ({platform.system()})")
    if not FRAME.exists():
        sys.exit(f"missing sample frame {FRAME}; run spike.py run first")
    n = check_mediapipe() if backend == "mediapipe" else check_rtmpose()
    print(f"landmarks: {n}")
    sys.exit(0 if n > 0 else 1)


if __name__ == "__main__":
    main()
