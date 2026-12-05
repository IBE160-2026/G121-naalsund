"""Story 2.4: the one display formatter."""

from __future__ import annotations

import math

import pytest
from aicoach_engine import format_display
from aicoach_engine.formatting import format_short, fps_number, unit_line


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [
        # the examples from the epic and the spine
        (0.07, "body_height_ratio", "7% of body height"),
        (12, "deg", "12°"),
        (2070, "ms", "2.07 s"),
        (3, "frames", "3 frames"),
        (120, "fps", "120 fps"),
        # whole percents and degrees, half-up
        (0.044, "body_height_ratio", "4% of body height"),
        (0.075, "body_height_ratio", "8% of body height"),
        (0.125, "body_height_ratio", "13% of body height"),
        (0.0, "body_height_ratio", "0% of body height"),
        (12.5, "deg", "13°"),
        (12.49, "deg", "12°"),
        (-3, "deg", "-3°"),
        (-2.5, "deg", "-3°"),
        # seconds with two decimals
        (2075, "ms", "2.08 s"),
        (8.333, "ms", "0.01 s"),
        (0, "ms", "0.00 s"),
        (1000, "ms", "1.00 s"),
        # frames: singular and plural
        (1, "frames", "1 frame"),
        (0, "frames", "0 frames"),
        (2, "frames", "2 frames"),
        (-1, "frames", "-1 frame"),
        # fps: whole number
        (119.6, "fps", "120 fps"),
        (59.94, "fps", "60 fps"),
        (24, "fps", "24 fps"),
    ],
)
def test_format_display(value: float, unit: str, expected: str) -> None:
    assert format_display(value, unit) == expected  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [
        (-0.004, "body_height_ratio", "0% of body height"),
        (-0.4, "deg", "0°"),
        (-4, "ms", "0.00 s"),
        (-0.2, "frames", "0 frames"),
    ],
)
def test_no_negative_zero(value: float, unit: str, expected: str) -> None:
    assert format_display(value, unit) == expected  # type: ignore[arg-type]


def test_fps_number() -> None:
    assert fps_number(120) == "120"
    assert fps_number(59.5) == "60"
    assert fps_number(24.0) == "24"


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_non_finite_is_refused(bad: float) -> None:
    with pytest.raises(ValueError, match="finite"):
        format_display(bad, "deg")


def test_non_numbers_are_refused() -> None:
    with pytest.raises(TypeError):
        format_display(True, "frames")
    with pytest.raises(TypeError):
        format_display("3", "frames")  # type: ignore[arg-type]


def test_unknown_unit_is_refused() -> None:
    with pytest.raises(ValueError, match="unknown display unit"):
        format_display(1, "degrees")  # type: ignore[arg-type]


def test_numpy_scalars_are_formatted_like_python_numbers() -> None:
    import numpy as np

    assert format_display(np.float64(0.07), "body_height_ratio") == "7% of body height"
    assert format_display(np.float32(12.4), "deg") == "12°"
    assert format_display(np.int64(3), "frames") == "3 frames"
    assert format_display(np.int32(120), "fps") == "120 fps"
    with pytest.raises(TypeError):
        format_display(np.bool_(True), "frames")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("key", "variant", "expected"),
    [
        ("view", "pass", "Down the line view"),
        ("view", "fail", "Face-on view"),
        ("view", "warn", "View not checked"),
        ("framing", "pass", "Whole body and hands in frame"),
        ("framing", "body", "Body out of frame"),
        ("framing", "hands", "Hands out of frame"),
        ("framing", "body_and_hands", "Body and hands out of frame"),
        ("light", "pass", "Good light, sharp frames"),
        ("light", "fail", "Too dark or blurred"),
        ("light", "warn", "Light not checked"),
        ("swing", "pass", "One swing found"),
        ("swing", "none", "No swing found"),
        ("swing", "many", "More than one swing"),
        ("swing", "warn", "Swing not checked"),
    ],
)
def test_clip_check_displays(key: str, variant: str, expected: str) -> None:
    from aicoach_engine.formatting import format_check

    assert format_check(key, variant) == expected


def test_unknown_clip_check_display_is_refused() -> None:
    from aicoach_engine.formatting import format_check

    with pytest.raises(ValueError, match="no display"):
        format_check("fps", "pass")  # fps keeps format_display(fps, "fps")


# --------------------------------------------------------------------------- Story 4.5: short display and unit line


@pytest.mark.parametrize(
    ("value", "unit", "expected"),
    [
        (0.07, "body_height_ratio", "7%"),
        (0.094, "body_height_ratio", "9%"),
        (0.1, "body_height_ratio", "10%"),
        (-0.004, "body_height_ratio", "0%"),
        (12.4, "deg", "12°"),
        (-10, "deg", "-10°"),
        (2070, "ms", "2.07 s"),
        (3, "frames", "3 frames"),
    ],
)
def test_format_short(value: float, unit: str, expected: str) -> None:
    assert format_short(value, unit) == expected  # type: ignore[arg-type]


@pytest.mark.parametrize("unit", ["body_height_ratio", "deg", "ms", "frames", "fps"])
@pytest.mark.parametrize("value", [0.0, 0.07, -3.0, 12.5, 2070.0])
def test_display_is_short_plus_unit_line(unit: str, value: float) -> None:
    line = unit_line(unit)  # type: ignore[arg-type]
    short = format_short(value, unit)  # type: ignore[arg-type]
    full = format_display(value, unit)  # type: ignore[arg-type]
    assert full == (f"{short} {line}" if line is not None else short)


def test_unit_line() -> None:
    assert unit_line("body_height_ratio") == "of body height"
    assert unit_line("deg") is None
    with pytest.raises(ValueError):
        unit_line("inches")  # type: ignore[arg-type]
