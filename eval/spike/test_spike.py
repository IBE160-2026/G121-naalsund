"""Tests for the pure helpers in spike.py (no clips, no models).

uv run --no-project --with pytest --with numpy python -m pytest eval/spike/test_spike.py -q
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import spike  # noqa: E402


def _iphone_4k120_pts(n60: int = 30, n120: int = 200) -> list[float]:
    """Synthetic iPhone 4K120 timestamps: a 60 fps start, then 120 fps."""
    ts, t = [], 0.0
    for _ in range(n60):
        ts.append(t)
        t += 1 / 60
    for _ in range(n120):
        ts.append(t)
        t += 1 / 120
    return ts


def test_median_interval_fps_ignores_the_60fps_start():
    pts = _iphone_4k120_pts()
    assert spike.median_interval_fps(pts) == 120
    assert spike.average_fps(pts) < 120
    assert 101 <= spike.average_fps(pts) <= 119


def test_median_interval_fps_is_order_independent_and_needs_two_timestamps():
    pts = _iphone_4k120_pts()
    assert spike.median_interval_fps(list(reversed(pts))) == 120
    with pytest.raises(ValueError):
        spike.median_interval_fps([0.0])


def test_trimmed_window_clamps_to_the_clip():
    assert spike.trimmed_window(impact=145, n_frames=231) == (0, 185)
    assert spike.trimmed_window(impact=300, n_frames=320) == (100, 319)
    assert spike.trimmed_window(impact=250, n_frames=1000) == (50, 290)


def test_address_window_normal_and_short():
    assert spike.address_window(23) == (13, 23, 11)
    # address < 10: the window is [0, address] and its length is reported
    assert spike.address_window(6) == (0, 6, 7)
    assert spike.address_window(0) == (0, 0, 1)


def test_jitter_is_std_of_frame_to_frame_displacement():
    still = [(100.0, 200.0)] * 5
    assert spike.jitter_px(still) == 0.0
    # displacements 1, 3, 1, 3 -> population std 1.0
    pts = [(0.0, 0.0), (1.0, 0.0), (4.0, 0.0), (5.0, 0.0), (8.0, 0.0)]
    assert spike.jitter_px(pts) == pytest.approx(1.0)
    # constant drift has no jitter
    assert spike.jitter_px([(i * 2.0, 0.0) for i in range(6)]) == pytest.approx(0.0)
    assert spike.jitter_px([(0.0, 0.0), (1.0, 1.0)]) is None


def test_projection_formula():
    # decode 10 ms x 120 fps x 10 s = 12 s; pose 50 ms x 240 = 12 s; 50 ms x 15 x 10 = 7.5 s
    assert spike.projected_engine_s(10.0, 50.0, 10.0) == pytest.approx(31.5)
    assert spike.projected_engine_s(10.0, 50.0, 15.0) == pytest.approx(18 + 12 + 11.25)
    assert spike.projected_engine_s(0.0, 0.0, 10.0) == 0.0


def test_a_failing_runner_is_recorded_and_the_others_continue():
    calls = []

    def ok_a():
        calls.append("a")
        return 1

    def boom():
        raise RuntimeError("model file missing")

    def ok_b():
        calls.append("b")
        return 2

    out = spike.run_guarded({"a": ok_a, "broken": boom, "b": ok_b})
    assert out["a"] == {"status": "ok", "value": 1}
    assert out["b"] == {"status": "ok", "value": 2}
    assert out["broken"]["status"] == "failed"
    assert "RuntimeError: model file missing" in out["broken"]["error"]
    assert calls == ["a", "b"]


def test_ad15_findings_flag_an_amendment():
    assert spike.ad15_findings(1.7, 120, expected_fps=120) == []
    assert spike.ad15_findings(11.4, 60, expected_fps=None, dominant_share=0.9) == []
    assert any("duration" in r for r in spike.ad15_findings(15.5, 120, expected_fps=120))
    assert any("expected 120" in r for r in spike.ad15_findings(1.7, 60, expected_fps=120))
    assert any("dominant" in r for r in spike.ad15_findings(5.0, 60, dominant_share=0.3))
    assert spike.ad15_findings(15.0, 120, expected_fps=120) == []  # 15.0 s is allowed
    assert any("expected 120" in r for r in spike.ad15_findings(1.7, 119, expected_fps=120))  # exact match required


def test_clockwise_degrees_from_ffprobe_rotation():
    assert spike.clockwise_degrees(-90) == 90
    assert spike.clockwise_degrees(90) == 270
    assert spike.clockwise_degrees(180) == 180
    assert spike.clockwise_degrees(0) == 0


def test_dominant_interval_share():
    assert spike.dominant_interval_share(_iphone_4k120_pts(30, 200)) == pytest.approx(199 / 229)
