"""Story 2.8: `confidence.band()`, the only band producer (FR-7, AR-8)."""

from __future__ import annotations

from typing import NamedTuple

import pytest
from aicoach_engine.confidence import BandComponents, FaultRule, band, components, lowest, margin, rate
from aicoach_engine.events import DetectedEvent
from aicoach_engine.rules import RuleTable, load_rules

from .conftest import PINNED_RULES_PATH


@pytest.fixture(scope="module")
def rules() -> RuleTable:
    return load_rules(PINNED_RULES_PATH)


class M(NamedTuple):
    key: str
    value: float


def _events(address: float = 1.0, top: float = 1.0, impact: float = 1.0) -> list[DetectedEvent]:
    return [
        DetectedEvent("address", 10, 83.3, address),
        DetectedEvent("top", 100, 833.3, top),
        DetectedEvent("impact", 140, 1166.7, impact),
    ]


# values far from both thresholds: margin well above its high cut-off
FAR = {
    "early_extension": M("hip_toward_ball", 0.3),
    "loss_of_posture": M("posture_angle_change", 30.0),
    "over_the_top": M("hand_path_over_top", 0.2),
    "sway": M("trail_hip_sway", -10.0),
}


def _band(rules: RuleTable, fault: str, m: M | None = None, vis: float = 1.0, fps: float = 240,
          events: list[DetectedEvent] | None = None) -> str:  # fmt: skip
    return band(m or FAR[fault], FaultRule.from_table(rules, fault), events or _events(), vis, fps)


@pytest.mark.parametrize("component", ["visibility", "margin", "clarity"])
def test_rate_cutoffs_at_just_below_and_above(rules: RuleTable, component: str) -> None:
    cut = getattr(rules.confidence.cutoffs, component)
    assert rate(cut.high, cut) == "high"
    assert rate(cut.high + 1e-9, cut) == "high"
    assert rate(cut.high - 1e-9, cut) == "medium"
    assert rate(cut.medium, cut) == "medium"
    assert rate(cut.medium + 1e-9, cut) == "medium"
    assert rate(cut.medium - 1e-9, cut) == "low"
    assert rate(0.0, cut) == "low"


@pytest.mark.parametrize(("vis", "expected"), [(0.8, "high"), (0.79, "medium"), (0.5, "medium"), (0.49, "low")])
def test_visibility_component(rules: RuleTable, vis: float, expected: str) -> None:
    assert _band(rules, "early_extension", vis=vis) == expected


@pytest.mark.parametrize(("clarity", "expected"), [(0.7, "high"), (0.69, "medium"), (0.4, "medium"), (0.39, "low")])
def test_clarity_component(rules: RuleTable, clarity: float, expected: str) -> None:
    assert _band(rules, "early_extension", events=_events(impact=clarity)) == expected


@pytest.mark.parametrize(("m", "expected"), [(0.5, "high"), (0.49, "medium"), (0.2, "medium"), (0.19, "low")])
def test_margin_component(rules: RuleTable, m: float, expected: str) -> None:
    fault = rules.faults["loss_of_posture"]  # potential 5, fault 10: margin m is 5 * m degrees past the fault
    value = fault.thresholds.fault + m * (fault.thresholds.fault - fault.thresholds.potential)
    assert margin(value, fault) == pytest.approx(m)
    assert _band(rules, "loss_of_posture", M("posture_angle_change", value)) == expected


def test_lowest_of_three(rules: RuleTable) -> None:
    fault = rules.faults["early_extension"]
    gap = fault.thresholds.fault - fault.thresholds.potential
    value = fault.thresholds.potential - 0.3 * gap  # margin 0.3
    got = _band(rules, "early_extension", M("hip_toward_ball", value), vis=0.9, events=_events(0.9, 0.9, 0.9))
    assert got == "medium"
    assert lowest("high", "low", "medium") == "low"
    assert lowest("high", "high") == "high"


def test_fps_cap(rules: RuleTable) -> None:
    assert _band(rules, "early_extension", fps=119.9) == "medium"
    assert _band(rules, "early_extension", fps=120) == "high"
    assert _band(rules, "early_extension", fps=60, vis=0.3) == "low"  # the cap never raises a band


def test_over_the_top_is_capped_at_medium(rules: RuleTable) -> None:
    assert _band(rules, "over_the_top", fps=240) == "medium"


def test_reserve_sway_is_always_low(rules: RuleTable) -> None:
    assert rules.faults["sway"].status == "reserve"
    assert _band(rules, "sway", fps=240) == "low"


def test_margin_formula_above(rules: RuleTable) -> None:
    fault = rules.faults["early_extension"]  # above: potential 0.044, fault 0.087
    p, f = fault.thresholds.potential, fault.thresholds.fault
    gap = f - p
    assert margin(0.1, fault) == pytest.approx((0.1 - f) / gap)  # beyond the fault
    assert margin(0.06, fault) == pytest.approx((0.06 - p) / gap)  # between, nearer potential
    assert margin(0.08, fault) == pytest.approx((f - 0.08) / gap)  # between, nearer fault
    assert margin(0.0, fault) == pytest.approx(p / gap)  # short of potential
    assert margin(p, fault) == 0.0
    assert margin(f, fault) == 0.0


def test_margin_formula_below(rules: RuleTable) -> None:
    fault = rules.faults["sway"]  # below: potential 0, fault -3
    assert margin(-5.0, fault) == pytest.approx(2 / 3)  # beyond the fault
    assert margin(-1.0, fault) == pytest.approx(1 / 3)  # between
    assert margin(2.0, fault) == pytest.approx(2 / 3)  # short of potential
    assert margin(0.0, fault) == 0.0
    assert margin(-3.0, fault) == 0.0


def test_value_on_a_boundary_is_low(rules: RuleTable) -> None:
    p = rules.faults["early_extension"].thresholds.potential
    assert _band(rules, "early_extension", M("hip_toward_ball", p)) == "low"


def test_clarity_uses_only_the_key_frame_events(rules: RuleTable) -> None:
    # early extension: key frames address, impact; a vague top does not count
    assert rules.faults["early_extension"].key_frames == ["address", "impact"]
    assert _band(rules, "early_extension", events=_events(top=0.0)) == "high"
    assert _band(rules, "early_extension", events=_events(address=0.0)) == "low"
    # loss of posture is [address, impact] too; sway [address, top]: over the top [top, impact]
    assert _band(rules, "over_the_top", events=_events(address=0.0)) == "medium"
    assert _band(rules, "over_the_top", events=_events(top=0.0)) == "low"


def _components(rules: RuleTable, fault: str, m: M | None = None, vis: float = 1.0, fps: float = 240,
                events: list[DetectedEvent] | None = None) -> BandComponents:  # fmt: skip
    return components(m or FAR[fault], FaultRule.from_table(rules, fault), events or _events(), vis, fps)


def test_components_rate_each_part(rules: RuleTable) -> None:
    assert _components(rules, "early_extension") == BandComponents("high", "high", "high")
    assert _components(rules, "early_extension", vis=0.6).visibility == "medium"
    assert _components(rules, "early_extension", vis=0.3).visibility == "low"
    assert _components(rules, "early_extension", events=_events(impact=0.5)).clarity == "medium"
    assert _components(rules, "early_extension", events=_events(address=0.1)).clarity == "low"
    p = rules.faults["early_extension"].thresholds.potential
    assert _components(rules, "early_extension", M("hip_toward_ball", p)).margin == "low"


def test_components_carry_no_caps(rules: RuleTable) -> None:
    # the caps (fps, over the top, reserve) apply only in band(), never to the components
    assert _components(rules, "early_extension", fps=60) == BandComponents("high", "high", "high")
    assert _components(rules, "over_the_top") == BandComponents("high", "high", "high")
    assert _components(rules, "sway") == BandComponents("high", "high", "high")
    assert _band(rules, "early_extension", fps=60) == "medium"
    assert _band(rules, "over_the_top") == "medium"
    assert _band(rules, "sway") == "low"


@pytest.mark.parametrize("vis", [0.3, 0.6, 0.9])
@pytest.mark.parametrize("clarity", [0.2, 0.5, 0.9])
@pytest.mark.parametrize("fps", [60, 240])
def test_band_is_the_lowest_component_then_caps(rules: RuleTable, vis: float, clarity: float, fps: float) -> None:
    parts = _components(rules, "early_extension", vis=vis, fps=fps, events=_events(impact=clarity))
    expected = lowest(parts.visibility, parts.margin, parts.clarity)
    if fps < rules.confidence.high_min:
        expected = lowest(expected, "medium")
    assert _band(rules, "early_extension", vis=vis, fps=fps, events=_events(impact=clarity)) == expected


def test_components_need_the_key_frame_events(rules: RuleTable) -> None:
    with pytest.raises(ValueError, match="no event for key frames"):
        components(FAR["early_extension"], FaultRule.from_table(rules, "early_extension"), _events()[1:], 1.0, 240)
