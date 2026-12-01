"""The confidence band: `band()` is the only code that rates a measurement (FR-7, AR-8, AD-11).

A band is the lowest of three component ratings, each rated against the
rule table's `confidence.cutoffs` (`x >= high` -> high, `x >= medium` -> medium,
else low):

- visibility: the mean visibility of the measurement's joints over its fault's
  key frames (computed by `measures`);
- margin: `min(|v - potential|, |v - fault|) / |fault - potential|`, the distance
  from the value to the nearest boundary of the interval it falls in, in units of
  the potential -> fault gap (one formula for `above` and `below` faults);
- clarity: the lowest `clarity` among the events named in the fault's `key_frames`.

Then the caps: under `confidence.high_min` fps nothing is high; a fault listed in
`confidence.caps` is at most that band; a `reserve` fault is always `low` (its
measurement can only feed the low-band observation, so they never disagree).
A band never changes an outcome.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from aicoach_engine.rules import Band, Confidence, Cutoffs, Fault, RuleTable

__all__ = ["BAND_ORDER", "FaultRule", "band", "lowest", "margin", "rate"]

BAND_ORDER: tuple[Band, ...] = ("low", "medium", "high")


class MeasurementValue(Protocol):
    @property
    def key(self) -> str: ...

    @property
    def value(self) -> float: ...


class EventClarity(Protocol):
    @property
    def event(self) -> str: ...

    @property
    def clarity(self) -> float: ...


@dataclass(frozen=True)
class FaultRule:
    """What `band()` needs from the rule table for one fault."""

    key: str  # the fault key (for `confidence.caps`)
    fault: Fault
    confidence: Confidence

    @classmethod
    def from_table(cls, table: RuleTable, key: str) -> FaultRule:
        return cls(key=key, fault=table.faults[key], confidence=table.confidence)


def rate(value: float, cutoffs: Cutoffs) -> Band:
    """`value >= high` -> high, `value >= medium` -> medium, else low."""
    if value >= cutoffs.high:
        return "high"
    if value >= cutoffs.medium:
        return "medium"
    return "low"


def lowest(*bands: Band) -> Band:
    return min(bands, key=BAND_ORDER.index)


def margin(value: float, fault: Fault) -> float:
    """Distance to the nearest threshold, as a share of the potential -> fault gap."""
    p, f = fault.thresholds.potential, fault.thresholds.fault
    return min(abs(value - p), abs(value - f)) / abs(f - p)


def band(
    measurement: MeasurementValue,
    rule: FaultRule,
    events: Iterable[EventClarity],
    visibility: float,
    fps: float,
) -> Band:
    """The confidence band of one measurement (see the module docstring)."""
    cut = rule.confidence.cutoffs
    named = [e for e in events if e.event in rule.fault.key_frames]
    missing = sorted(set(rule.fault.key_frames) - {e.event for e in named})
    if missing:
        raise ValueError(f"band for {measurement.key}: no event for key frames {', '.join(missing)}")
    clarities = [e.clarity for e in named]
    result = lowest(
        rate(visibility, cut.visibility),
        rate(margin(measurement.value, rule.fault), cut.margin),
        rate(min(clarities), cut.clarity),
    )
    if fps < rule.confidence.high_min:
        result = lowest(result, "medium")
    cap = rule.confidence.caps.get(rule.key)
    if cap is not None:
        result = lowest(result, cap)
    if rule.fault.status == "reserve":
        result = "low"
    return result
