"""RTMPose adapter (rtmlib: YOLOX-m person detector + RTMPose-m, COCO-17).

Not the chosen backend: RTMPose-m failed NFR-1 in the week-1 spike, so neither
`rtmlib` nor its models are installed or listed in the manifest. The adapter is
real code; selecting it without them stops with `PoseBackendError` /
`ModelFileError` naming what is missing. `rtmlib` is imported lazily.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt

from aicoach_engine.models import DEFAULT_MANIFEST, model_path
from aicoach_engine.pose import Joint, JointPoint, PoseBackendError, missing_joints

__all__ = ["COCO17_INDEX", "DETECTOR_MODEL", "POSE_MODEL", "RTMPoseEstimator", "map_keypoints"]

POSE_MODEL = "rtmpose_m"
DETECTOR_MODEL = "yolox_m_humanart"

COCO17_INDEX: dict[Joint, int] = {
    Joint.nose: 0,
    Joint.l_shoulder: 5,
    Joint.r_shoulder: 6,
    Joint.l_elbow: 7,
    Joint.r_elbow: 8,
    Joint.l_wrist: 9,
    Joint.r_wrist: 10,
    Joint.l_hip: 11,
    Joint.r_hip: 12,
    Joint.l_knee: 13,
    Joint.r_knee: 14,
    Joint.l_ankle: 15,
    Joint.r_ankle: 16,
}  # COCO-17 has no heel or foot index: they stay at visibility 0


def map_keypoints(keypoints: Any, scores: Any, width: int, height: int) -> dict[Joint, JointPoint]:
    """COCO-17 keypoints in pixels of a `width` x `height` frame -> the 17 port joints."""
    out = missing_joints()
    if keypoints is None or len(keypoints) == 0:
        return out
    kpts = np.asarray(keypoints, dtype=np.float64).reshape(-1, 2)
    sc = np.asarray(scores, dtype=np.float64).reshape(-1)
    for joint, index in COCO17_INDEX.items():
        if index >= len(kpts):
            continue
        s = sc[index] if index < len(sc) else 0.0
        vis = float(min(1.0, max(0.0, s))) if np.isfinite(s) else 0.0
        out[joint] = JointPoint(x=float(kpts[index, 0]) / width, y=float(kpts[index, 1]) / height, visibility=vis)
    return out


class RTMPoseEstimator:
    name = "rtmpose"

    def __init__(self, models_dir: str | Path, manifest: str | Path = DEFAULT_MANIFEST) -> None:
        try:
            from rtmlib import YOLOX, RTMPose  # type: ignore[import-not-found]
        except ImportError as exc:
            raise PoseBackendError("POSE_BACKEND=rtmpose, but rtmlib is not installed") from exc
        pose_file = model_path(POSE_MODEL, models_dir, manifest)
        det_file = model_path(DETECTOR_MODEL, models_dir, manifest)
        self._det = YOLOX(str(det_file), model_input_size=(640, 640), backend="onnxruntime", device="cpu")
        self._pose = RTMPose(str(pose_file), model_input_size=(192, 256), backend="onnxruntime", device="cpu")

    def estimate(self, rgb: npt.NDArray[np.uint8], t_ms: float) -> dict[Joint, JointPoint]:
        bgr = np.ascontiguousarray(rgb[:, :, ::-1])
        h, w = bgr.shape[:2]
        boxes = self._det(bgr)
        if len(boxes) == 0:
            return missing_joints()
        areas = [(b[2] - b[0]) * (b[3] - b[1]) for b in boxes]
        box = boxes[int(np.argmax(areas))]  # largest person
        kpts, scores = self._pose(bgr, bboxes=[box])
        return map_keypoints(kpts[0], scores[0], w, h)

    def close(self) -> None:
        pass
