"""Story 2.5: pose adapters behind one contract, and the manifest-checked model loader.

Mapping and loader tests use fixtures only (no models). The `models` test runs the
real MediaPipe model from `MODELS_DIR` and is skipped unless the file is there.
"""

from __future__ import annotations

import hashlib
import os
import socket
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from aicoach_engine import pose
from aicoach_engine.adapters.mediapipe_pose import (
    MEDIAPIPE_INDEX,
    MediaPipePoseEstimator,
    map_landmarks,
)
from aicoach_engine.adapters.rtmpose import (
    COCO17_INDEX,
    RTMPoseEstimator,
    map_keypoints,
)
from aicoach_engine.config import EngineConfig
from aicoach_engine.models import (
    DEFAULT_MANIFEST,
    ModelFileError,
    load_model_bytes,
    model_path,
)
from aicoach_engine.pose import JOINTS, Joint, JointPoint, PoseBackendError

BACKEND_DIR = Path(__file__).parents[2]


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """Any attempt to open a network connection fails the test."""

    def blocked(*_: object, **__: object) -> None:
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)


# --------------------------------------------------------------------------- fixtures of model output


def _mediapipe_fixture() -> tuple[list[SimpleNamespace], dict[Joint, JointPoint]]:
    lms = [SimpleNamespace(x=i / 40, y=1 - i / 40, visibility=0.5) for i in range(33)]
    lms[0].visibility = 1.2  # clipped to 1
    lms[15].visibility = -0.1  # clipped to 0
    lms[16].visibility = None  # missing -> 0
    expected = {
        j: JointPoint(i / 40, 1 - i / 40, {0: 1.0, 15: 0.0, 16: 0.0}.get(i, 0.5)) for j, i in MEDIAPIPE_INDEX.items()
    }
    return lms, expected


def _rtmpose_fixture() -> tuple[tuple[np.ndarray, np.ndarray, int, int], dict[Joint, JointPoint]]:
    kpts = np.array([[10.0 * i, 5.0 * i] for i in range(17)])  # pixels of a 640 x 360 frame
    scores = np.full(17, 0.6)
    scores[0] = 1.7  # SimCC score, not a probability: clipped
    scores[9] = -0.3
    expected = pose.missing_joints()  # heel and foot index stay at visibility 0
    for j, i in COCO17_INDEX.items():
        expected[j] = JointPoint(10.0 * i / 640, 5.0 * i / 360, {0: 1.0, 9: 0.0}.get(i, 0.6))
    return (kpts, scores, 640, 360), expected


ADAPTERS: dict[str, tuple[Callable[[], dict[Joint, JointPoint]], Callable[[], dict[Joint, JointPoint]], dict]] = {
    "mediapipe": (
        lambda: map_landmarks(_mediapipe_fixture()[0]),
        lambda: map_landmarks([]),
        _mediapipe_fixture()[1],
    ),
    "rtmpose": (
        lambda: map_keypoints(*_rtmpose_fixture()[0]),
        lambda: map_keypoints(np.zeros((0, 2)), np.zeros(0), 640, 360),
        _rtmpose_fixture()[1],
    ),
}


@pytest.mark.parametrize("backend", list(ADAPTERS))
def test_adapter_contract(backend: str) -> None:
    mapped, _, expected = ADAPTERS[backend]
    joints = mapped()
    assert list(joints) == list(JOINTS)  # all 17, in enum order
    for joint, point in joints.items():
        assert 0.0 <= point.visibility <= 1.0, joint
        assert 0.0 <= point.x <= 1.0 and 0.0 <= point.y <= 1.0, joint  # normalised
    assert joints == expected


@pytest.mark.parametrize("backend", list(ADAPTERS))
def test_adapter_no_person_gives_every_joint_at_zero(backend: str) -> None:
    _, empty, _ = ADAPTERS[backend]
    assert empty() == {j: JointPoint(0.0, 0.0, 0.0) for j in JOINTS}


def test_mediapipe_left_is_anatomical_left() -> None:
    assert MEDIAPIPE_INDEX[Joint.nose] == 0
    pairs = [("shoulder", 11), ("elbow", 13), ("wrist", 15), ("hip", 23), ("knee", 25), ("ankle", 27),
             ("heel", 29), ("foot_index", 31)]  # fmt: skip
    for part, left in pairs:
        assert MEDIAPIPE_INDEX[Joint(f"l_{part}")] == left
        assert MEDIAPIPE_INDEX[Joint(f"r_{part}")] == left + 1


def test_rtmpose_has_no_feet_landmarks() -> None:
    assert set(JOINTS) - set(COCO17_INDEX) == {Joint.l_heel, Joint.r_heel, Joint.l_foot_index, Joint.r_foot_index}


def test_mediapipe_adapter_imports_no_cv2() -> None:
    source = (Path(pose.__file__).parent / "adapters" / "mediapipe_pose.py").read_text(encoding="utf-8")
    assert "cv2" not in source


# --------------------------------------------------------------------------- the factory


def test_factory_mediapipe_without_model_names_file_and_manifest(tmp_path: Path, no_network: None) -> None:
    with pytest.raises(ModelFileError) as info:
        pose.create_estimator(EngineConfig("mediapipe", tmp_path, "wrist"))
    assert "pose_landmarker_full.task" in str(info.value)
    assert str(DEFAULT_MANIFEST) in str(info.value)


def test_factory_rtmpose_without_rtmlib(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import builtins

    real_import = builtins.__import__

    def fake_import(name: str, *args: object, **kwargs: object) -> object:
        if name == "rtmlib" or name.startswith("rtmlib."):
            raise ImportError("No module named 'rtmlib'")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    with pytest.raises(PoseBackendError, match="rtmlib is not installed"):
        pose.create_estimator(EngineConfig("rtmpose", tmp_path, "wrist"))
    with pytest.raises(PoseBackendError):
        RTMPoseEstimator(tmp_path)


# --------------------------------------------------------------------------- the model loader


def _manifest(tmp_path: Path, sha: str, name: str = "pose_landmarker_full", file: str = "model.task") -> Path:
    path = tmp_path / "MANIFEST.yaml"
    path.write_text(
        f"models:\n  - name: {name}\n    file: {file}\n    url: https://example.invalid/{file}\n"
        f"    sha256: {sha}\n    licence: Apache-2.0\n",
        encoding="utf-8",
    )
    return path


def test_loader_reads_and_checks_the_file(tmp_path: Path, no_network: None) -> None:
    data = b"model bytes"
    models = tmp_path / "models"
    models.mkdir()
    (models / "model.task").write_bytes(data)
    manifest = _manifest(tmp_path, hashlib.sha256(data).hexdigest().upper())
    assert load_model_bytes("pose_landmarker_full", models, manifest) == data
    assert model_path("pose_landmarker_full", models, manifest) == models / "model.task"


def test_loader_missing_entry(tmp_path: Path, no_network: None) -> None:
    manifest = _manifest(tmp_path, "ab" * 32, name="other")
    with pytest.raises(ModelFileError) as info:
        load_model_bytes("pose_landmarker_full", tmp_path, manifest)
    assert "pose_landmarker_full" in str(info.value)
    assert str(manifest) in str(info.value)


def test_loader_missing_file(tmp_path: Path, no_network: None) -> None:
    manifest = _manifest(tmp_path, "ab" * 32)
    with pytest.raises(ModelFileError) as info:
        model_path("pose_landmarker_full", tmp_path / "empty", manifest)
    assert "model.task" in str(info.value)
    assert str(manifest) in str(info.value)
    assert not (tmp_path / "empty").exists()  # nothing created, nothing downloaded


def test_loader_bad_checksum(tmp_path: Path, no_network: None) -> None:
    (tmp_path / "model.task").write_bytes(b"tampered")
    manifest = _manifest(tmp_path, hashlib.sha256(b"original").hexdigest())
    for load in (load_model_bytes, model_path):
        with pytest.raises(ModelFileError) as info:
            load("pose_landmarker_full", tmp_path, manifest)
        message = str(info.value)
        assert "model.task" in message
        assert str(manifest) in message
        assert "SHA-256" in message


def test_default_manifest_is_the_committed_one() -> None:
    assert DEFAULT_MANIFEST == BACKEND_DIR / "models" / "MANIFEST.yaml"
    assert DEFAULT_MANIFEST.is_file()


def test_engine_never_downloads() -> None:
    engine = Path(pose.__file__).parent
    for path in engine.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        for needle in ("urllib", "urlopen", "requests", "http.client", "socket"):
            assert needle not in source, f"{path.name}: {needle}"


# --------------------------------------------------------------------------- estimate() with stubbed models


class _FakeLandmarker:
    def __init__(self, results: list[object]) -> None:
        self.results = results
        self.timestamps: list[object] = []
        self.images: list[object] = []

    def detect_for_video(self, image: object, ts: object) -> object:
        self.images.append(image)
        self.timestamps.append(ts)
        return self.results.pop(0)


def _fake_mp() -> SimpleNamespace:
    return SimpleNamespace(
        Image=lambda image_format, data: SimpleNamespace(image_format=image_format, data=data),
        ImageFormat=SimpleNamespace(SRGB="srgb"),
    )


def test_mediapipe_estimate_with_a_stubbed_landmarker() -> None:
    lms, expected = _mediapipe_fixture()
    other = [SimpleNamespace(x=0.9, y=0.9, visibility=0.9) for _ in range(33)]
    person = SimpleNamespace(pose_landmarks=[lms, other])
    nobody = SimpleNamespace(pose_landmarks=[])
    landmarker = _FakeLandmarker([person, person, person, nobody])
    est = object.__new__(MediaPipePoseEstimator)
    est._mp = _fake_mp()
    est._landmarker = landmarker
    est._last_ts = -1
    rgb = np.zeros((4, 6, 3), dtype=np.uint8)
    results = [est.estimate(rgb, t) for t in (10.4, 10.4, 3.0, 12.6)]
    # repeated / decreasing t_ms reach MediaPipe as strictly increasing ints
    assert landmarker.timestamps == [10, 11, 12, 13]
    assert all(type(ts) is int for ts in landmarker.timestamps)
    assert all(img.image_format == "srgb" for img in landmarker.images)
    assert results[0] == expected  # mapped from pose_landmarks[0], not the second pose
    assert results[3] == {j: JointPoint(0.0, 0.0, 0.0) for j in JOINTS}


class _FakeDetector:
    def __init__(self, boxes: list[list[float]]) -> None:
        self.boxes = boxes

    def __call__(self, bgr: np.ndarray) -> np.ndarray:
        return np.array(self.boxes, dtype=np.float64).reshape(-1, 4)


class _FakePose:
    def __init__(self) -> None:
        self.calls: list[tuple[np.ndarray, list]] = []

    def __call__(self, bgr: np.ndarray, bboxes: list) -> tuple[np.ndarray, np.ndarray]:
        self.calls.append((bgr, bboxes))
        kpts = np.array([[[10.0 * i, 5.0 * i] for i in range(17)]])
        return kpts, np.full((1, 17), 0.8)


def test_rtmpose_estimate_with_stubbed_models() -> None:
    est = object.__new__(RTMPoseEstimator)
    est._det = _FakeDetector([[0, 0, 10, 10], [5, 5, 105, 205], [0, 0, 50, 50]])
    est._pose = _FakePose()
    rgb = np.zeros((360, 640, 3), dtype=np.uint8)
    rgb[..., 0] = 200  # red in RGB
    joints = est.estimate(rgb, 0.0)
    [(image, boxes)] = est._pose.calls
    assert np.array_equal(boxes[0], [5, 5, 105, 205])  # the largest person box
    assert image[0, 0].tolist() == [0, 0, 200]  # BGR: red last
    assert joints[Joint.r_ankle] == JointPoint(160 / 640, 80 / 360, 0.8)  # normalised by this frame's size
    assert joints[Joint.l_heel] == JointPoint(0.0, 0.0, 0.0)
    est._det = _FakeDetector([])
    assert est.estimate(rgb, 8.0) == {j: JointPoint(0.0, 0.0, 0.0) for j in JOINTS}
    assert len(est._pose.calls) == 1  # no person: the pose model is not run


# --------------------------------------------------------------------------- the real model


def _tuning_frames(stop: int) -> tuple[list, int, int, str]:
    from aicoach_engine.adapters.video_cv import VideoReader

    eval_dir = os.environ.get("EVAL_DATA_DIR")
    clip = Path(eval_dir) / "tuning" / "ren" / "IMG_3373.MOV" if eval_dir else None
    if clip is not None and clip.is_file():
        reader = VideoReader(clip)  # tuning split only, read only
        probe = reader.probe()
        return list(reader.frames(stop=stop, long_side=1280)), probe.width, probe.height, "tuning"
    from aicoach_engine.adapters.video_cv import Frame

    image = np.full((720, 1280, 3), 90, dtype=np.uint8)
    frames = [Frame(frame_index=i, t_ms=i * 1000 / 120, image=image) for i in range(stop)]
    return frames, 1280, 720, "synthetic"


@pytest.mark.models
def test_mediapipe_runs_on_a_real_frame_offline(no_network: None) -> None:
    models_dir = Path(os.environ["MODELS_DIR"])
    frames, w, h, source = _tuning_frames(stop=8)
    estimator = MediaPipePoseEstimator(models_dir)
    try:
        seq = pose.run_pose(estimator, frames, w, h)
    finally:
        estimator.close()
    assert (seq.frame_w, seq.frame_h) == (w, h)
    assert len(seq.frames) == 8
    for frame in seq.frames:
        assert list(frame.joints) == list(JOINTS)
        for p in frame.joints.values():
            assert 0.0 <= p.visibility <= 1.0
            assert np.isfinite(p.x) and np.isfinite(p.y)
    if source == "tuning":  # a golfer at address: hips and trail shoulder are clear in the DTL view
        last = seq.frames[-1].joints
        assert last[Joint.l_hip].visibility > 0.5
        assert last[Joint.r_shoulder].visibility > 0.5
        assert all(0.0 <= last[j].x <= 1.0 and 0.0 <= last[j].y <= 1.0 for j in (Joint.l_hip, Joint.r_hip))
