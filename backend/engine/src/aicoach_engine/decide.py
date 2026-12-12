"""The `rules` step: outcomes, main finding, observation and film-better hints (FR-9, FR-12, FR-13).

Only the rule table decides. Inputs are the `measurements` step's items (each
with its band) and their band components (`confidence.components`).

- `faults`: every `active` and `possible_only` fault, in `rules.faults` order,
  with its outcome from `rules.outcome` (thresholds only). The band is the
  deciding measurement's band for verified and possible faults and `None` for
  absent ones; a band never changes an outcome. `reserve` faults are never
  listed. Chain, drill and mobility stay empty here: the pipeline fills them
  for verified faults afterwards with `evidence.with_practice` (Story 2.10); a
  possible or absent fault never gets them.
- `main_finding`: the verified fault with the highest band (high > medium >
  low), ties by rule order; no verified fault -> `"no_fault"`.
- `observation` (FR-13): at most one. A candidate is an `observations` entry
  whose measurement was measured, is not the measurement of an `active` or
  `possible_only` fault (the loader checks this too) and is strictly past the
  entry's threshold in its direction. The furthest past wins, scored as
  `|value - threshold| / |threshold|` (a 0 threshold scores infinity); ties by
  `observations` order. Its band is always low and its text is the template.
- `film_better`: the ingest hints first, then for each verified fault whose
  band is low: `low_visibility` (visibility component low), `unclear_events`
  (clarity component low), `low_fps` (fps under `confidence.high_min`), in that
  order, without duplicates. A low margin has no hint (filming better cannot
  move a value away from a threshold); possible faults add nothing.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from aicoach_engine.confidence import BAND_ORDER, BandComponents
from aicoach_engine.result import FaultItem, FilmBetter, MeasurementItem, ObservationItem
from aicoach_engine.rules import MeasurementKey, ReasonCode, RuleTable, outcome

__all__ = [
    "NO_FAULT",
    "Decision",
    "decide",
    "describe_film_better",
    "fault_items",
    "film_better_for",
    "main_finding",
    "pick_observation",
]

NO_FAULT = "no_fault"
DECIDED_STATUSES = ("active", "possible_only")
LOW_BAND_HINTS: tuple[ReasonCode, ...] = ("low_visibility", "unclear_events", "low_fps")


@dataclass(frozen=True)
class Decision:
    faults: list[FaultItem]
    main_finding: str
    observation: ObservationItem | None
    film_better: list[FilmBetter]


def _by_key(measurements: Sequence[MeasurementItem]) -> dict[str, MeasurementItem]:
    return {m.key: m for m in measurements}


def fault_items(measurements: Sequence[MeasurementItem], rules: RuleTable) -> list[FaultItem]:
    """Every active and possible_only fault, in rule order, with its outcome and band."""
    measured = _by_key(measurements)
    items: list[FaultItem] = []
    for key, fault in rules.faults.items():
        if fault.status not in DECIDED_STATUSES:
            continue
        mkey = fault.measurement.key
        if mkey not in measured:
            raise ValueError(f"fault {key}: measurement {mkey} was not measured")
        m = measured[mkey]
        decided = outcome(m.value, fault)
        items.append(
            FaultItem(
                key=key,
                label=fault.label,
                outcome=decided,
                band=None if decided == "absent" else m.band,
                deciding_measurement=mkey,
                chain=[],
                drill=None,
                mobility=None,
                lead=fault.lead,
                feel_cue=fault.feel_cue,
            )
        )
    return items


def main_finding(faults: Sequence[FaultItem]) -> str:
    """The verified fault with the highest band, ties by list (rule) order; else `"no_fault"`."""
    best: tuple[int, str] | None = None
    for f in faults:
        if f.outcome != "verified" or f.band is None:
            continue
        rank = BAND_ORDER.index(f.band)
        if best is None or rank > best[0]:
            best = (rank, f.key)
    return best[1] if best is not None else NO_FAULT


def pick_observation(measurements: Sequence[MeasurementItem], rules: RuleTable) -> ObservationItem | None:
    """At most one unverified observation: the candidate furthest past its threshold (FR-13)."""
    measured = _by_key(measurements)
    owned = {f.measurement.key for f in rules.faults.values() if f.status in DECIDED_STATUSES}
    best: tuple[float, MeasurementKey] | None = None
    for mkey, obs in rules.observations.items():
        if mkey in owned or mkey not in measured:
            continue
        value, threshold = measured[mkey].value, obs.threshold
        past = value < threshold if obs.direction == "below" else value > threshold
        if not past:
            continue
        score = math.inf if threshold == 0 else abs(value - threshold) / abs(threshold)
        if best is None or score > best[0]:
            best = (score, mkey)
    if best is None:
        return None
    mkey = best[1]
    template = rules.observations[mkey].template
    return ObservationItem(measurement_key=mkey, template_text=template, text=template, band="low")


def film_better_for(
    faults: Sequence[FaultItem],
    components: Mapping[str, BandComponents],
    rules: RuleTable,
    fps: float,
    film_better: Sequence[FilmBetter],
) -> list[FilmBetter]:
    """The ingest hints, then the low-band hints of verified faults (no duplicates)."""
    wanted: set[ReasonCode] = set()
    for f in faults:
        if f.outcome != "verified" or f.band != "low":
            continue
        parts = components[f.deciding_measurement]
        if parts.visibility == "low":
            wanted.add("low_visibility")
        if parts.clarity == "low":
            wanted.add("unclear_events")
        if fps < rules.confidence.high_min:
            wanted.add("low_fps")
    result = list(film_better)
    have = {h.code for h in result}
    for code in LOW_BAND_HINTS:
        if code in wanted and code not in have:
            result.append(FilmBetter(code=code, guide_step=rules.reasons[code].guide_step))
            have.add(code)
    return describe_film_better(result, rules)


def describe_film_better(hints: Sequence[FilmBetter], rules: RuleTable) -> list[FilmBetter]:
    """The hints with their reason's `label` and `detail` from `rules.reasons` (Story 4.7).

    Hints are built with `code` and `guide_step` only (ingest, the low-band hints); this is the one
    function that adds their copy. `film_better_for` and the pipeline's final result (which also
    covers ingest hints on a rejected clip) both run their list through it; it is idempotent.
    """
    described: list[FilmBetter] = []
    for hint in hints:
        reason = rules.reasons[hint.code]
        described.append(hint.model_copy(update={"label": reason.label, "detail": reason.detail}))
    return described


def decide(
    measurements: Sequence[MeasurementItem],
    components: Mapping[str, BandComponents],
    rules: RuleTable,
    fps: float,
    film_better: Sequence[FilmBetter],
) -> Decision:
    """The `rules` step: `components` maps each measurement key to its band components."""
    faults = fault_items(measurements, rules)
    return Decision(
        faults=faults,
        main_finding=main_finding(faults),
        observation=pick_observation(measurements, rules),
        film_better=film_better_for(faults, components, rules, fps, film_better),
    )
