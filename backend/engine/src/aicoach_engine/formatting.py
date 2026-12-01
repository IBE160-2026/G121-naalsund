"""The one number formatter (AD-9, AR-29).

Every `display` string in an `AnalysisResult` is built here, and nowhere else:
the app, the explanation and the chat show these strings as they are.

- `body_height_ratio` 0.07 -> "7% of body height" (whole percent)
- `deg` 12.4 -> "12°" (whole degrees)
- `ms` 2070 -> "2.07 s" (seconds, two decimals)
- `frames` 3 -> "3 frames", 1 -> "1 frame"
- `fps` 119.6 -> "120 fps" (whole number)

Rounding is half-up (half away from zero), done in decimal so 0.075 stays 0.075,
and a value that rounds to zero never shows as "-0".
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from math import isfinite
from numbers import Integral, Real
from typing import Literal

__all__ = ["DisplayUnit", "format_display", "fps_number"]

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


def format_display(value: float, unit: DisplayUnit) -> str:
    """Format `value` in `unit` for display."""
    d = _decimal(value)
    if unit == "body_height_ratio":
        return f"{_round(d * 100, 0)}% of body height"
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
