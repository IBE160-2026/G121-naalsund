"""Story 2.4: the OpenCV VideoReader (AD-15)."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path

import aicoach_engine
import numpy as np
import pytest
from aicoach_engine.adapters.video_cv import UndecodableError, VideoReader

from .conftest import MakeClip

ENGINE_PKG = Path(aicoach_engine.__file__).parent


def test_vfr_start_reads_nominal_fps_and_pts_times(make_clip: MakeClip) -> None:
    clip = make_clip("vfr.mp4", fps=120, frames=60, slow_head=15)
    probe = VideoReader(clip).probe()
    assert probe.fps == 120
    assert probe.frame_count == 60
    ts = np.array(probe.timestamps_ms)
    assert ts[0] == 0
    # 15 frames at 60 fps, then 120 fps; times follow PTS, not frame_index / fps
    np.testing.assert_allclose(np.diff(ts[:15]), 1000 / 60, atol=0.05)
    np.testing.assert_allclose(np.diff(ts[15:]), 1000 / 120, atol=0.05)
    assert ts[20] == pytest.approx(15 * 1000 / 60 + 5 * 1000 / 120, abs=0.05)
    assert probe.duration_ms == pytest.approx(ts[-1] + 1000 / 120, abs=0.05)
    assert (probe.width, probe.height, probe.rotation) == (64, 48, 0)

    frames = list(VideoReader(clip).frames())
    assert [f.frame_index for f in frames] == list(range(60))
    np.testing.assert_allclose([f.t_ms for f in frames], ts, atol=1e-6)
    assert frames[0].image.shape == (48, 64, 3)


@pytest.mark.parametrize("fps", [24, 30, 60, 240])
def test_constant_rate(make_clip: MakeClip, fps: int) -> None:
    probe = VideoReader(make_clip(f"c{fps}.mp4", fps=fps, frames=12)).probe()
    assert probe.fps == fps
    assert probe.duration_ms == pytest.approx(12 * 1000 / fps, abs=0.05)


def test_frames_window_keeps_stream_indices(make_clip: MakeClip) -> None:
    clip = make_clip("w.mp4", fps=60, frames=20)
    probe = VideoReader(clip).probe()
    window = list(VideoReader(clip).frames(start=5, stop=9))
    assert [f.frame_index for f in window] == [5, 6, 7, 8]
    assert [f.t_ms for f in window] == pytest.approx(list(probe.timestamps_ms[5:9]))
    with pytest.raises(ValueError):
        next(VideoReader(clip).frames(start=-1))


def _ffmpeg_autorotated_first_frame(clip: Path) -> np.ndarray:
    """The first frame as ffmpeg itself rotates it (its default autorotate), as grey."""
    pgm = subprocess.run(
        ["ffmpeg", "-v", "error", "-nostdin", "-i", str(clip), "-frames:v", "1", "-f", "image2pipe", "-c:v", "pgm",
         "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    header = re.match(rb"P5\s+(\d+)\s+(\d+)\s+255\s", pgm)
    assert header is not None
    w, h = int(header[1]), int(header[2])
    return np.frombuffer(pgm[header.end() :], dtype=np.uint8).reshape(h, w)


def _marker_centre(grey: np.ndarray) -> np.ndarray:
    return np.argwhere(grey > 128).mean(axis=0)


@pytest.mark.parametrize(("display_rotation", "expected_rotation"), [(90, 270), (-90, 90), (180, 180)])
def test_rotation_is_applied_once(make_clip: MakeClip, display_rotation: int, expected_rotation: int) -> None:
    clip = make_clip(f"rot{display_rotation}.mp4", fps=30, frames=4, rotation=display_rotation, marker=True)
    reader = VideoReader(clip)
    probe = reader.probe()
    assert probe.rotation == expected_rotation
    upright = (48, 64) if expected_rotation in (90, 270) else (64, 48)
    assert (probe.width, probe.height) == upright

    frame = next(reader.frames())
    assert frame.image.shape == (upright[1], upright[0], 3)
    ours = frame.image.mean(axis=2)
    theirs = _ffmpeg_autorotated_first_frame(clip)
    assert ours.shape == theirs.shape
    np.testing.assert_allclose(_marker_centre(ours), _marker_centre(theirs), atol=1.0)


def test_portrait_marker_lands_where_ffmpeg_puts_it(make_clip: MakeClip) -> None:
    # coded 64x48 with the marker top-left, 90° display rotation: upright 48x64
    clip = make_clip("portrait.mp4", fps=30, frames=4, rotation=90, marker=True)
    frame = next(VideoReader(clip).frames())
    h, w = frame.image.shape[:2]
    assert (w, h) == (48, 64)
    y, x = _marker_centre(frame.image.mean(axis=2))
    # ffmpeg's display_rotation 90 is anticlockwise: the coded top-left corner ends bottom-left
    assert x < w / 2 < h / 2 < y


def test_random_bytes_are_undecodable(tmp_path: Path) -> None:
    junk = tmp_path / "junk.mp4"
    junk.write_bytes(os.urandom(4096))
    with pytest.raises(UndecodableError):
        VideoReader(junk).probe()


def test_single_frame_is_undecodable(make_clip: MakeClip) -> None:
    with pytest.raises(UndecodableError):
        VideoReader(make_clip("one.mp4", fps=30, frames=1)).probe()


def test_missing_file_is_an_error_not_a_rejection(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        VideoReader(tmp_path / "nope.mp4")


def test_only_the_video_adapter_imports_cv2() -> None:
    pattern = re.compile(r"^\s*(import cv2|from cv2\b)", re.MULTILINE)
    importers = sorted(
        str(p.relative_to(ENGINE_PKG)).replace("\\", "/")
        for p in ENGINE_PKG.rglob("*.py")
        if pattern.search(p.read_text(encoding="utf-8"))
    )
    assert importers == ["adapters/video_cv.py"]


def test_video_adapter_disables_opencv_autorotation() -> None:
    source = (ENGINE_PKG / "adapters" / "video_cv.py").read_text(encoding="utf-8")
    assert "cv2.CAP_FFMPEG" in source
    assert "cv2.CAP_PROP_ORIENTATION_AUTO, 0" in source
    assert "CAP_PROP_ORIENTATION_META" in source


def test_engine_has_no_extension_duration_or_ffprobe_checks() -> None:
    for path in ENGINE_PKG.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "ffprobe" not in source, path
        assert not re.search(r"\.suffix|endswith\(\s*['\"]\.(mp4|mov)", source, re.IGNORECASE), path


def test_frames_can_be_scaled_to_a_long_side(make_clip: MakeClip) -> None:
    landscape = VideoReader(make_clip("l.mp4", fps=120, frames=3, size=(64, 48)))
    assert [f.image.shape for f in landscape.frames(long_side=32)] == [(24, 32, 3)] * 3
    assert [f.image.shape for f in landscape.frames(long_side=1280)] == [(48, 64, 3)] * 3  # never scaled up
    # scaled after rotation: the upright portrait frame keeps its aspect
    portrait = VideoReader(make_clip("p.mp4", fps=120, frames=3, size=(64, 48), rotation=-90))
    frames = list(portrait.frames(long_side=32))
    assert [f.image.shape for f in frames] == [(32, 24, 3)] * 3
    assert [f.frame_index for f in frames] == [0, 1, 2]
