"""SM-7 fixed inputs: valid `AnalysisResult`s built from the loaded rule table (Story 4.1).

`build_result` decides each active fault's outcome and band, fills all measurements in rule order
(the reserve sway measurement too, as the engine does), evidence `E1` address, `E2` impact,
`E3...` one per measurement, then the top frame, and the verified faults' chain, drill and mobility.
Key frames carry an image path on purpose: it must never reach `CoachFacts`.

The SM-7 fixtures: `ee_high`, `medium_fault`, `two_verified`, `no_fault_with_observation`,
`no_fault_without_observation`. `displays` overrides measurement displays for exact-number tests.
The SM-13 chat fixtures (Story 6.2, `SM13`): `ee_high`, `no_fault_with_observation`, `medium_with_possible`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import cache
from pathlib import Path
from typing import Any

from aicoach_engine import STEP_IDS, AnalysisResult, RuleTable, format_display, load_rules
from aicoach_engine.result import (
    ChainLink,
    ClipCheck,
    ClipInfo,
    EvidenceItem,
    Exercise,
    FaultItem,
    KeyFrame,
    MeasurementItem,
    MeasurementThresholds,
    ObservationItem,
    StepTiming,
    SwingEventItem,
    ThresholdValue,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
RULES_PATH = REPO_ROOT / "config" / "rules.yaml"
UNITS = {"body_height_ratio": "body_height_ratio", "degrees": "deg"}
KEY_FRAMES = {"address": (1, 10.0), "top": (12, 120.0), "impact": (20, 200.0)}

# fault key -> (outcome, band); faults not named are absent.
Decided = Mapping[str, tuple[str, str]]


@cache
def rules() -> RuleTable:
    return load_rules(RULES_PATH)


def _value(fault: Any, outcome: str) -> float:
    t = fault.thresholds
    above = fault.direction == "above"
    if outcome == "verified":
        return t.fault * 1.5 if above else t.fault - 2
    if outcome == "possible":
        return (t.potential + t.fault) / 2
    return t.potential / 2 if above else t.potential + 1


def _observation_value(table: RuleTable, mkey: str) -> float:
    obs = table.observations[mkey]
    return obs.threshold - 2 if obs.direction == "below" else obs.threshold + 2


def _measurement(fault: Any, value: float, band: str, display: str | None) -> MeasurementItem:
    unit = UNITS[fault.measurement.unit]
    t = fault.thresholds
    return MeasurementItem(
        key=fault.measurement.key,
        label=fault.measurement.label,
        value=value,
        unit=unit,
        display=display or format_display(value, unit),
        band=band,
        thresholds=MeasurementThresholds(
            potential=ThresholdValue(value=t.potential, display=format_display(t.potential, unit)),
            fault=ThresholdValue(value=t.fault, display=format_display(t.fault, unit)),
        ),
    )


def _exercise(exercise: Any, notice: str | None = None) -> Exercise:
    return Exercise(name=exercise.name, dose=exercise.dose, instructions=list(exercise.instructions), notice=notice)


def build_result(
    decided: Decided,
    *,
    observation: str | None = None,
    displays: Mapping[str, str] | None = None,
    table: RuleTable | None = None,
) -> AnalysisResult:
    """A finished analysis: `decided` faults verified/possible, the rest absent, at most one observation."""
    table = table or rules()
    displays = displays or {}
    measurements: list[MeasurementItem] = []
    for key, fault in table.faults.items():
        mkey = fault.measurement.key
        if mkey == observation:
            value, band = _observation_value(table, mkey), "low"
        elif fault.status == "reserve":
            value, band = _value(fault, "absent"), "medium"
        else:
            outcome, band = decided.get(key, ("absent", "high"))
            value = _value(fault, outcome)
        measurements.append(_measurement(fault, value, band, displays.get(mkey)))

    evidence = [
        EvidenceItem(id="E1", kind="key_frame", event="address", label="Address", frame_index=1, t_ms=10.0),
        EvidenceItem(id="E2", kind="key_frame", event="impact", label="Impact", frame_index=20, t_ms=200.0),
    ]
    ids: dict[str, str] = {}
    for m in measurements:
        ids[m.key] = f"E{len(evidence) + 1}"
        evidence.append(
            EvidenceItem(id=ids[m.key], kind="measurement", measurement_key=m.key, label=m.label, display=m.display)
        )
    evidence.append(
        EvidenceItem(id=f"E{len(evidence) + 1}", kind="key_frame", event="top", label="Top", frame_index=12, t_ms=120.0)
    )

    faults: list[FaultItem] = []
    for key, fault in table.faults.items():
        if fault.status == "reserve":
            continue
        outcome, band = decided.get(key, ("absent", None))
        verified = outcome == "verified"
        mkey = fault.measurement.key
        faults.append(
            FaultItem(
                key=key,
                label=fault.label,
                outcome=outcome,
                band=band if outcome != "absent" else None,
                deciding_measurement=mkey,
                chain=(
                    [
                        ChainLink(role="cause", label=fault.cause, likely=True, evidence_ids=[]),
                        ChainLink(role="mechanism", label=fault.mechanism, likely=False, evidence_ids=[ids[mkey]]),
                        ChainLink(role="fault", label=fault.label, likely=False, evidence_ids=["E1", "E2"]),
                    ]
                    if verified
                    else []
                ),
                drill=_exercise(fault.drill) if verified else None,
                mobility=_exercise(fault.mobility, table.coach.medical_notice) if verified else None,
            )
        )

    band_rank = {"high": 2, "medium": 1, "low": 0}
    verified_faults = [f for f in faults if f.outcome == "verified" and f.band is not None]
    main = max(verified_faults, key=lambda f: band_rank[f.band or "low"], default=None)
    obs_item = None
    if observation is not None:
        template = table.observations[observation].template
        obs_item = ObservationItem(measurement_key=observation, template_text=template, text=template, band="low")

    return AnalysisResult(
        clip=ClipInfo(fps=120, duration_ms=1000.0, width=64, height=48, rotation=0),
        clip_checks=[ClipCheck(key="fps", outcome="pass", display=format_display(120, "fps"))],
        fps_warning=None,
        events=[SwingEventItem(event=e, frame_index=i, t_ms=t, clarity=0.9) for e, (i, t) in KEY_FRAMES.items()],
        measurements=measurements,
        faults=faults,
        observation=obs_item,
        film_better=[],
        reasons=[],
        evidence=evidence,
        key_frames=[KeyFrame(event=e, image=f"keyframes/{e}.jpg", width=64, height=48, overlay=[]) for e in KEY_FRAMES],
        explanation=None,
        main_finding=main.key if main is not None else "no_fault",
        step_timings=[StepTiming(step=s, ms=1.0) for s in STEP_IDS[:4]],
        rules_hash=table.rules_hash,
        pose_backend="mediapipe",
    )


# --- SM-7 fixtures -----------------------------------------------------------------------------


def ee_high(displays: Mapping[str, str] | None = None) -> AnalysisResult:
    """Early extension verified high, loss of posture possible (medium), over the top absent."""
    return build_result(
        {"early_extension": ("verified", "high"), "loss_of_posture": ("possible", "medium")}, displays=displays
    )


def medium_fault(displays: Mapping[str, str] | None = None) -> AnalysisResult:
    """Loss of posture verified medium, the others absent."""
    return build_result({"loss_of_posture": ("verified", "medium")}, displays=displays)


def two_verified(displays: Mapping[str, str] | None = None) -> AnalysisResult:
    """Early extension verified high and over the top verified medium."""
    return build_result(
        {"early_extension": ("verified", "high"), "over_the_top": ("verified", "medium")}, displays=displays
    )


def no_fault_with_observation(displays: Mapping[str, str] | None = None) -> AnalysisResult:
    """No verified fault, loss of posture possible (low), the sway observation."""
    return build_result({"loss_of_posture": ("possible", "low")}, observation="trail_hip_sway", displays=displays)


def no_fault_without_observation(displays: Mapping[str, str] | None = None) -> AnalysisResult:
    """No verified fault, early extension possible (medium), no observation."""
    return build_result({"early_extension": ("possible", "medium")}, displays=displays)


SM7: dict[str, Callable[..., AnalysisResult]] = {
    "ee_high": ee_high,
    "medium_fault": medium_fault,
    "two_verified": two_verified,
    "no_fault_with_observation": no_fault_with_observation,
    "no_fault_without_observation": no_fault_without_observation,
}


# --- SM-13 fixtures (Story 6.2) ----------------------------------------------------------------


def medium_with_possible(displays: Mapping[str, str] | None = None) -> AnalysisResult:
    """Loss of posture verified medium, early extension possible (low), over the top absent."""
    return build_result(
        {"loss_of_posture": ("verified", "medium"), "early_extension": ("possible", "low")}, displays=displays
    )


SM13: dict[str, Callable[..., AnalysisResult]] = {
    "ee_high": ee_high,
    "no_fault_with_observation": no_fault_with_observation,
    "medium_with_possible": medium_with_possible,
}
