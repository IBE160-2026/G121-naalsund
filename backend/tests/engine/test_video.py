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


# --------------------------------------------------------------------------- Story 2.6: pose_frames


def _same_frames(ours: list, theirs: list, max_mean_diff: float) -> None:
    assert [f.frame_index for f in ours] == [f.frame_index for f in theirs]
    assert [f.t_ms for f in ours] == pytest.approx([f.t_ms for f in theirs])
    assert [f.image.shape for f in ours] == [f.image.shape for f in theirs]
    for a, b in zip(ours, theirs, strict=True):
        assert a.image.dtype == np.uint8
        assert np.abs(a.image.astype(int) - b.image.astype(int)).mean() <= max_mean_diff


@pytest.mark.parametrize("long_side", [32, 20, 1280])
@pytest.mark.parametrize(("display_rotation", "expected_rotation"), [(-90, 90), (90, 270), (180, 180)])
def test_pose_frames_match_frames_on_a_rotated_clip(
    make_clip: MakeClip, long_side: int, display_rotation: int, expected_rotation: int
) -> None:
    clip = make_clip("rot.mp4", fps=30, frames=6, rotation=display_rotation, marker=True)
    reader = VideoReader(clip)
    assert reader.probe().rotation == expected_rotation
    ours = list(reader.pose_frames(long_side))
    _same_frames(ours, list(reader.frames(long_side=long_side)), 3)
    h, w = ours[0].image.shape[:2]
    assert (h > w) is (expected_rotation in (90, 270))  # upright portrait after a quarter turn


def test_pose_frames_match_frames_on_a_vfr_clip(make_clip: MakeClip) -> None:
    # testsrc's sharp edges are area-scaled slightly differently by swscale and OpenCV,
    # so pixels are compared unscaled; the colour conversion is the same
    clip = make_clip("vfr.mp4", fps=120, frames=40, slow_head=10)
    reader = VideoReader(clip)
    _same_frames(list(reader.pose_frames(1280)), list(reader.frames(long_side=1280)), 3)
    scaled = list(reader.pose_frames(32))
    assert [f.image.shape for f in scaled] == [(24, 32, 3)] * 40
    assert [f.t_ms for f in scaled] == pytest.approx(list(reader.probe().timestamps_ms))


def test_pose_frames_select_start_stop_and_step(make_clip: MakeClip) -> None:
    clip = make_clip("sel.mp4", fps=60, frames=30, slow_head=5)
    reader = VideoReader(clip)
    probe = reader.probe()
    every = list(reader.frames(long_side=1280))
    picked = list(reader.pose_frames(1280, start=3, stop=20, step=4))
    assert [f.frame_index for f in picked] == [3, 7, 11, 15, 19]
    assert [f.t_ms for f in picked] == [probe.timestamps_ms[i] for i in (3, 7, 11, 15, 19)]
    _same_frames(picked, [every[i] for i in (3, 7, 11, 15, 19)], 0.5)
    assert [f.frame_index for f in reader.pose_frames(1280, step=7)] == [0, 7, 14, 21, 28]
    assert [f.frame_index for f in reader.pose_frames(1280, start=25, stop=99)] == [25, 26, 27, 28, 29]  # clamped
    assert list(reader.pose_frames(1280, start=30)) == []
    with pytest.raises(ValueError):
        next(reader.pose_frames(1280, start=-1))
    with pytest.raises(ValueError):
        next(reader.pose_frames(1280, step=0))


def test_pose_frames_scale_down_size(make_clip: MakeClip) -> None:
    landscape = VideoReader(make_clip("l.mp4", fps=30, frames=2, size=(100, 60)))
    assert [f.image.shape for f in landscape.pose_frames(50)] == [(30, 50, 3)] * 2
    assert [f.image.shape for f in landscape.pose_frames(64)] == [(38, 64, 3)] * 2  # 60 * 0.64 = 38.4
    assert [f.image.shape for f in landscape.pose_frames(64)] == [f.image.shape for f in landscape.frames(long_side=64)]
    portrait = VideoReader(make_clip("p.mp4", fps=30, frames=2, size=(100, 60), rotation=-90))
    assert [f.image.shape for f in portrait.pose_frames(50)] == [(50, 30, 3)] * 2


def test_pose_frames_fall_back_to_opencv_without_ffmpeg(make_clip: MakeClip, monkeypatch: pytest.MonkeyPatch) -> None:
    from aicoach_engine.adapters import video_cv

    clip = make_clip("fb.mp4", fps=30, frames=12, rotation=-90, marker=True)
    reader = VideoReader(clip)
    with_ffmpeg = list(reader.pose_frames(32, start=1, stop=11, step=3))
    monkeypatch.setattr(video_cv.shutil, "which", lambda name: None)

    def no_subprocess(*_: object, **__: object) -> None:
        raise AssertionError("ffmpeg must not run")

    monkeypatch.setattr(video_cv.subprocess, "Popen", no_subprocess)
    fallback = list(reader.pose_frames(32, start=1, stop=11, step=3))
    assert [f.frame_index for f in fallback] == [1, 4, 7, 10]
    _same_frames(fallback, with_ffmpeg, 3)


def test_given_probe_is_not_re_probed(make_clip: MakeClip, monkeypatch: pytest.MonkeyPatch) -> None:
    clip = make_clip("gp.mp4", fps=30, frames=5)
    probe = VideoReader(clip).probe()

    def boom(self: VideoReader) -> None:
        raise AssertionError("probed again")

    monkeypatch.setattr(VideoReader, "probe", boom)
    frames = list(VideoReader(clip, probe=probe).pose_frames(1280))
    assert [f.frame_index for f in frames] == [0, 1, 2, 3, 4]


def test_pose_frames_raise_undecodable_when_ffmpeg_reads_nothing(make_clip: MakeClip, tmp_path: Path) -> None:
    probe = VideoReader(make_clip("ok.mp4", fps=30, frames=5)).probe()
    junk = tmp_path / "junk.mp4"
    junk.write_bytes(os.urandom(4096))
    with pytest.raises(UndecodableError, match="ffmpeg"):
        list(VideoReader(junk, probe=probe).pose_frames(1280))


def test_frame_light_of_black_flat_and_testsrc_frames(make_clip: MakeClip) -> None:
    from aicoach_engine.adapters.video_cv import frame_light

    black = frame_light(np.zeros((48, 64, 3), dtype=np.uint8))
    assert (black.luma, black.sharpness) == (0.0, 0.0)
    grey = frame_light(np.full((48, 64, 3), 128, dtype=np.uint8))
    assert grey.luma == pytest.approx(128.0)
    assert grey.sharpness == 0.0  # flat: nothing sharp
    frame = next(VideoReader(make_clip("light.mp4", fps=30, frames=2)).pose_frames(1280))
    test = frame_light(frame.image)  # testsrc: mid luma, sharp edges
    assert 80 < test.luma < 180
    assert test.sharpness > 1000
