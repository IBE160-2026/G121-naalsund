"""The one number formatter (AD-9, AR-29).

Every `display` string in an `AnalysisResult` is built here, and nowhere else:
the app, the explanation and the chat show these strings as they are.

- `body_height_ratio` 0.07 -> "7% of body height" (whole percent)
- `deg` 12.4 -> "12°" (whole degrees)
- `ms` 2070 -> "2.07 s" (seconds, two decimals)
- `frames` 3 -> "3 frames", 1 -> "1 frame"
- `fps` 119.6 -> "120 fps" (whole number)

`format_short` is the same number without the unit line (Story 4.5's threshold
ruler: "7%" next to "of body height"); `unit_line` is that line, or None, so
`format_display == format_short + " " + unit_line` whenever there is a unit line.

Clip checks (Story 2.7) get fixed English copy from `format_check(key, variant)`;
the fps check keeps `format_display(fps, "fps")`.

Rounding is half-up (half away from zero), done in decimal so 0.075 stays 0.075,
and a value that rounds to zero never shows as "-0".
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from math import isfinite
from numbers import Integral, Real
from typing import Literal, get_args

__all__ = [
    "CHECK_DISPLAYS",
    "DisplayUnit",
    "format_check",
    "format_display",
    "format_short",
    "fps_number",
    "unit_line",
]

DisplayUnit = Literal["body_height_ratio", "deg", "ms", "frames", "fps"]


def _round(value: Decimal, places: int) -> Decimal:
    quantum = Decimal(1).scaleb(-places)
    rounded = value.quantize(quantum, rounding=ROUND_HALF_UP)
    if rounded.is_zero():
        rounded = abs(rounded)  # no "-0"
    return rounded


def _decimal(value: float) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"display value must be a number, got {type(value).__name__}")
    # NumPy scalars (np.float32, np.int64) register as `numbers.Real`; use plain Python numbers.
    value = int(value) if isinstance(value, Integral) else float(value)
    if not isfinite(value):
        raise ValueError(f"display value must be finite, got {value!r}")
    # str() gives the shortest repr, so 0.07 is 0.07 and not 0.0700000000000000066...
    return Decimal(str(value))


_UNIT_LINES: dict[str, str] = {"body_height_ratio": "of body height"}


def unit_line(unit: DisplayUnit) -> str | None:
    """The words after a short display ("of body height"), or None when the short display is the whole display."""
    if unit not in get_args(DisplayUnit):
        raise ValueError(f"unknown display unit: {unit!r}")
    return _UNIT_LINES.get(unit)


def format_short(value: float, unit: DisplayUnit) -> str:
    """Format `value` in `unit` without its unit line: 0.07 ratio -> "7%", 12 deg -> "12°"."""
    if unit == "body_height_ratio":
        return f"{_round(_decimal(value) * 100, 0)}%"
    return format_display(value, unit)


def format_display(value: float, unit: DisplayUnit) -> str:
    """Format `value` in `unit` for display."""
    d = _decimal(value)
    if unit == "body_height_ratio":
        return f"{format_short(value, unit)} {_UNIT_LINES[unit]}"
    if unit == "deg":
        return f"{_round(d, 0)}°"
    if unit == "ms":
        return f"{_round(d / 1000, 2)} s"
    if unit == "frames":
        n = _round(d, 0)
        return f"{n} frame" if abs(n) == 1 else f"{n} frames"
    if unit == "fps":
        return f"{_round(d, 0)} fps"
    raise ValueError(f"unknown display unit: {unit!r}")


def fps_number(fps: float) -> str:
    """The fps as a whole number, for the `{fps}` placeholder in the rule table's copy."""
    return str(_round(_decimal(fps), 0))


# (check key, variant) -> display; the variant is the outcome or, for a fail, its kind.
CHECK_DISPLAYS: dict[tuple[str, str], str] = {
    ("view", "pass"): "Down the line view",
    ("view", "fail"): "Face-on view",
    ("view", "warn"): "View not checked",
    ("framing", "pass"): "Whole body and hands in frame",
    ("framing", "body"): "Body out of frame",
    ("framing", "hands"): "Hands out of frame",
    ("framing", "body_and_hands"): "Body and hands out of frame",
    ("light", "pass"): "Good light, sharp frames",
    ("light", "fail"): "Too dark or blurred",
    ("light", "warn"): "Light not checked",
    ("swing", "pass"): "One swing found",
    ("swing", "none"): "No swing found",
    ("swing", "many"): "More than one swing",
    ("swing", "warn"): "Swing not checked",
}


def format_check(key: str, variant: str) -> str:
    """The display of a clip check (`view`, `framing`, `light`, `swing`) for one variant.

    view: pass | fail | warn; framing: pass | body | hands | body_and_hands;
    light: pass | fail | warn; swing: pass | none | many | warn.
    """
    try:
        return CHECK_DISPLAYS[(key, variant)]
    except KeyError:
        raise ValueError(f"no display for clip check {key!r} variant {variant!r}") from None
