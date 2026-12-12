"""MediaPipe Pose Landmarker adapter (Tasks API, VIDEO mode, one person).

The model (`pose_landmarker_full`, AD-13) is read from `MODELS_DIR`, SHA-256
checked against the manifest and handed to MediaPipe as bytes. No OpenCV here:
the port already passes RGB frames.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from aicoach_engine.models import DEFAULT_MANIFEST, load_model_bytes
from aicoach_engine.pose import Joint, JointPoint, missing_joints

__all__ = ["MEDIAPIPE_INDEX", "MODEL_NAME", "MediaPipePoseEstimator", "map_landmarks"]

MODEL_NAME = "pose_landmarker_full"

# MediaPipe's left is the person's anatomical left.
MEDIAPIPE_INDEX: dict[Joint, int] = {
    Joint.nose: 0,
    Joint.l_shoulder: 11,
    Joint.r_shoulder: 12,
    Joint.l_elbow: 13,
    Joint.r_elbow: 14,
    Joint.l_wrist: 15,
    Joint.r_wrist: 16,
    Joint.l_hip: 23,
    Joint.r_hip: 24,
    Joint.l_knee: 25,
    Joint.r_knee: 26,
    Joint.l_ankle: 27,
    Joint.r_ankle: 28,
    Joint.l_heel: 29,
    Joint.r_heel: 30,
    Joint.l_foot_index: 31,
    Joint.r_foot_index: 32,
}


def _clip01(value: float | None) -> float:
    if value is None or not np.isfinite(value):
        return 0.0
    return float(min(1.0, max(0.0, value)))


def map_landmarks(landmarks: Sequence[Any] | None) -> dict[Joint, JointPoint]:
    """33 MediaPipe landmarks (normalised x, y, visibility) -> the 17 port joints."""
    if not landmarks:
        return missing_joints()
    out = missing_joints()
    for joint, index in MEDIAPIPE_INDEX.items():
        if index >= len(landmarks):
            continue
        lm = landmarks[index]
        out[joint] = JointPoint(x=float(lm.x), y=float(lm.y), visibility=_clip01(getattr(lm, "visibility", None)))
    return out


class MediaPipePoseEstimator:
    name = "mediapipe"

    def __init__(self, models_dir: str | Path, manifest: str | Path = DEFAULT_MANIFEST) -> None:
        model = load_model_bytes(MODEL_NAME, models_dir, manifest)
        import mediapipe as mp
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python.vision import (
            PoseLandmarker,
            PoseLandmarkerOptions,
            RunningMode,
        )

        self._mp = mp
        options = PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=model),
            running_mode=RunningMode.VIDEO,
            num_poses=1,
        )
        self._landmarker = PoseLandmarker.create_from_options(options)
        self._last_ts = -1

    def estimate(self, rgb: npt.NDArray[np.uint8], t_ms: float) -> dict[Joint, JointPoint]:
        ts = max(round(t_ms), self._last_ts + 1)  # strictly increasing for VIDEO mode
        self._last_ts = ts
        image = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        result = self._landmarker.detect_for_video(image, ts)
        if not result.pose_landmarks:
            return missing_joints()
        return map_landmarks(result.pose_landmarks[0])

    def close(self) -> None:
        self._landmarker.close()
