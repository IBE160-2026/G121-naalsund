"""Story 2.9: fault outcomes, main finding, observation and film-better hints (FR-9, FR-12, FR-13).

No video, no pose: measurements are built directly. In-memory rule tables are
copies of the real one (`model_copy`), so they bypass the loader's cross-checks.
"""

from __future__ import annotations


import pytest
from aicoach_engine.confidence import BandComponents
from aicoach_engine.decide import (
    NO_FAULT,
    decide,
    fault_items,
    describe_film_better,
    film_better_for,
    main_finding,
    pick_observation,
)
from aicoach_engine.result import (
    FaultItem,
    FilmBetter,
    MeasurementItem,
    MeasurementThresholds,
    ObservationItem,
    ThresholdValue,
)
from aicoach_engine.rules import Band, Fault, Observation, RuleTable, load_rules, outcome

from .conftest import PINNED_RULES_PATH

FAULT_KEYS = ["early_extension", "loss_of_posture", "over_the_top"]
SHORT = {"hip_toward_ball": 0.0, "posture_angle_change": 0.0, "hand_path_over_top": 0.0, "trail_hip_sway": 0.0}
HIGH = BandComponents("high", "high", "high")
LOW_FPS_HINT = FilmBetter(code="low_fps", guide_step="frame-rate")


@pytest.fixture(scope="module")
def rules() -> RuleTable:
    return load_rules(PINNED_RULES_PATH)


def _item(key: str, value: float, band: Band = "medium") -> MeasurementItem:
    t = ThresholdValue(value=0.0, display="0")
    return MeasurementItem(
        key=key,  # type: ignore[arg-type]
        label=key,
        value=value,
        unit="deg",
        display=str(value),
        band=band,
        thresholds=MeasurementThresholds(potential=t, fault=t),
    )


def _measurements(bands: dict[str, Band] | None = None, **values: float) -> list[MeasurementItem]:
    merged = {**SHORT, **values}
    bands = bands or {}
    return [_item(k, v, bands.get(k, "medium")) for k, v in merged.items()]


def _components(**parts: BandComponents) -> dict[str, BandComponents]:
    return {k: parts.get(k, HIGH) for k in SHORT}


def _with_fault(table: RuleTable, key: str, **update: object) -> RuleTable:
    faults = dict(table.faults)
    faults[key] = faults[key].model_copy(update=update)
    return table.model_copy(update={"faults": faults})


# --------------------------------------------------------------------------- outcome()


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0.0439, "absent"),
        (0.044, "absent"),  # on potential: not strictly past
        (0.0441, "possible"),
        (0.0869, "possible"),
        (0.087, "possible"),  # on fault: not strictly past
        (0.0871, "verified"),
    ],
)
def test_outcome_above(rules: RuleTable, value: float, expected: str) -> None:
    fault = rules.faults["early_extension"]
    assert (fault.direction, fault.thresholds.potential, fault.thresholds.fault) == ("above", 0.044, 0.087)
    assert outcome(value, fault) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0.01, "absent"), (0.0, "absent"), (-0.01, "possible"), (-2.99, "possible"), (-3.0, "possible"),
     (-3.01, "verified")],
)  # fmt: skip
def test_outcome_below(rules: RuleTable, value: float, expected: str) -> None:
    fault = rules.faults["sway"]
    assert (fault.direction, fault.thresholds.potential, fault.thresholds.fault) == ("below", 0, -3)
    assert outcome(value, fault) == expected


def test_possible_only_caps_at_possible(rules: RuleTable) -> None:
    fault: Fault = rules.faults["loss_of_posture"].model_copy(update={"status": "possible_only"})
    assert outcome(30.0, fault) == "possible"
    assert outcome(7.0, fault) == "possible"
    assert outcome(1.0, fault) == "absent"


def test_outcome_moved_to_rules_and_result_reexports_it() -> None:
    from aicoach_engine import result, rules

    assert result.Outcome is rules.Outcome


# --------------------------------------------------------------------------- faults


def test_reserve_fault_is_never_listed(rules: RuleTable) -> None:
    items = fault_items(_measurements(trail_hip_sway=-10.0), rules)
    assert [f.key for f in items] == FAULT_KEYS
    assert "sway" not in [f.key for f in items]
    d = decide(_measurements(trail_hip_sway=-10.0), _components(), rules, 120, [])
    assert d.main_finding == "no_fault"
    assert d.observation is not None and d.observation.measurement_key == "trail_hip_sway"


def test_possible_only_fault_is_listed_as_possible(rules: RuleTable) -> None:
    table = _with_fault(rules, "loss_of_posture", status="possible_only")
    items = fault_items(_measurements(posture_angle_change=30.0), table)
    assert [(f.key, f.outcome) for f in items] == [
        ("early_extension", "absent"),
        ("loss_of_posture", "possible"),
        ("over_the_top", "absent"),
    ]


def test_all_short_of_potential_is_no_fault(rules: RuleTable) -> None:
    d = decide(_measurements(), _components(), rules, 120, [])
    assert [(f.key, f.outcome, f.band) for f in d.faults] == [(k, "absent", None) for k in FAULT_KEYS]
    assert all(f.chain == [] and f.drill is None and f.mobility is None for f in d.faults)
    assert d.main_finding == NO_FAULT == "no_fault"
    assert d.observation is None
    assert d.film_better == []


def test_fault_items_carry_label_measurement_and_band(rules: RuleTable) -> None:
    items = fault_items(
        _measurements({"hip_toward_ball": "high", "posture_angle_change": "low"}, hip_toward_ball=0.2,
                      posture_angle_change=7.0),
        rules,
    )  # fmt: skip
    early, posture, ott = items
    assert (early.label, early.outcome, early.band, early.deciding_measurement) == (
        "Early extension",
        "verified",
        "high",
        "hip_toward_ball",
    )
    assert (posture.outcome, posture.band) == ("possible", "low")  # band = the measurement's band
    assert (ott.outcome, ott.band) == ("absent", None)
    for f in items:
        assert f.label == rules.faults[f.key].label
        assert f.lead == rules.faults[f.key].lead  # Story 4.7: every item, whatever its outcome
        assert f.feel_cue == rules.faults[f.key].feel_cue
        assert f.chain == [] and f.drill is None and f.mobility is None


def test_possible_only_is_not_a_main_finding(rules: RuleTable) -> None:
    d = decide(_measurements(hip_toward_ball=0.07), _components(), rules, 120, [])
    assert [(f.key, f.outcome, f.band) for f in d.faults] == [
        ("early_extension", "possible", "medium"),
        ("loss_of_posture", "absent", None),
        ("over_the_top", "absent", None),
    ]
    assert d.faults[0].drill is None and d.faults[0].mobility is None and d.faults[0].chain == []
    assert d.main_finding == "no_fault"


def test_verified_low_band_stays_verified(rules: RuleTable) -> None:
    d = decide(_measurements({"hip_toward_ball": "low"}, hip_toward_ball=0.2), _components(), rules, 120, [])
    assert (d.faults[0].outcome, d.faults[0].band) == ("verified", "low")
    assert d.main_finding == "early_extension"


def test_missing_measurement_raises(rules: RuleTable) -> None:
    with pytest.raises(ValueError, match="hip_toward_ball"):
        fault_items([_item("posture_angle_change", 0.0)], rules)


# --------------------------------------------------------------------------- main finding


def _fault(key: str, outcome_: str, band: Band | None) -> FaultItem:
    return FaultItem(
        key=key,
        label=key,
        outcome=outcome_,  # type: ignore[arg-type]
        band=band,
        deciding_measurement="hip_toward_ball",
        chain=[],
        drill=None,
        mobility=None,
    )


def test_main_finding_is_the_highest_band(rules: RuleTable) -> None:
    d = decide(
        _measurements({"hip_toward_ball": "medium", "posture_angle_change": "high"}, hip_toward_ball=0.2,
                      posture_angle_change=30.0),
        _components(), rules, 120, [],
    )  # fmt: skip
    assert d.main_finding == "loss_of_posture"


def test_main_finding_tie_goes_to_rule_order(rules: RuleTable) -> None:
    d = decide(
        _measurements({"hip_toward_ball": "medium", "posture_angle_change": "medium"}, hip_toward_ball=0.2,
                      posture_angle_change=30.0),
        _components(), rules, 120, [],
    )  # fmt: skip
    assert d.main_finding == "early_extension"


def test_main_finding_ignores_possible_faults() -> None:
    faults = [_fault("a", "possible", "high"), _fault("b", "verified", "low"), _fault("c", "absent", None)]
    assert main_finding(faults) == "b"
    assert main_finding([_fault("a", "possible", "high")]) == "no_fault"
    assert main_finding([]) == "no_fault"


# --------------------------------------------------------------------------- film better


def test_low_band_film_better_hints(rules: RuleTable) -> None:
    low = BandComponents(visibility="low", margin="high", clarity="low")
    d = decide(
        _measurements({"hip_toward_ball": "low"}, hip_toward_ball=0.2),
        _components(hip_toward_ball=low),
        rules,
        60,
        [LOW_FPS_HINT],  # ingest's hint for a 30-119 fps clip
    )
    assert [(h.code, h.guide_step) for h in d.film_better] == [
        ("low_fps", "frame-rate"),
        ("low_visibility", "framing"),
        ("unclear_events", "frame-rate"),
    ]
    for h in d.film_better:
        assert h.guide_step == rules.reasons[h.code].guide_step
        assert (h.label, h.detail) == (rules.reasons[h.code].label, rules.reasons[h.code].detail)  # Story 4.7


def test_low_band_hints_order_without_ingest_hint(rules: RuleTable) -> None:
    low = BandComponents(visibility="low", margin="high", clarity="low")
    hints = film_better_for(
        [_fault("early_extension", "verified", "low")], {"hip_toward_ball": low}, rules, 60, []
    )
    assert [h.code for h in hints] == ["low_visibility", "unclear_events", "low_fps"]


def test_film_better_only_for_low_band_verified(rules: RuleTable) -> None:
    low = BandComponents(visibility="low", margin="low", clarity="low")
    comps = {"hip_toward_ball": low}
    assert film_better_for([_fault("e", "verified", "medium")], comps, rules, 60, []) == []
    assert film_better_for([_fault("e", "possible", "low")], comps, rules, 60, []) == []
    assert film_better_for([_fault("e", "absent", None)], comps, rules, 60, []) == []


def test_low_margin_alone_adds_no_hint(rules: RuleTable) -> None:
    comps = {"hip_toward_ball": BandComponents(visibility="high", margin="low", clarity="high")}
    assert film_better_for([_fault("e", "verified", "low")], comps, rules, 120, []) == []


def test_film_better_no_duplicates_across_faults(rules: RuleTable) -> None:
    low = BandComponents(visibility="low", margin="high", clarity="high")
    faults = [_fault("a", "verified", "low"), _fault("b", "verified", "low")]
    hints = film_better_for(faults, {"hip_toward_ball": low}, rules, 120, [])
    assert [h.code for h in hints] == ["low_visibility"]


# --------------------------------------------------------------------------- observation


def test_observation_with_no_fault(rules: RuleTable) -> None:
    d = decide(_measurements(trail_hip_sway=-4.5), _components(), rules, 120, [])
    template = rules.observations["trail_hip_sway"].template
    assert d.observation == ObservationItem(
        measurement_key="trail_hip_sway", template_text=template, text=template, band="low"
    )
    assert d.main_finding == "no_fault"


def test_observation_with_a_verified_fault(rules: RuleTable) -> None:
    d = decide(_measurements(trail_hip_sway=-4.5, hip_toward_ball=0.2), _components(), rules, 120, [])
    assert d.main_finding == "early_extension"
    assert d.observation is not None and d.observation.measurement_key == "trail_hip_sway"


def test_no_observation_short_of_threshold(rules: RuleTable) -> None:
    assert pick_observation(_measurements(trail_hip_sway=-2.0), rules) is None
    assert pick_observation(_measurements(trail_hip_sway=-3.0), rules) is None  # on the threshold


def test_observation_has_no_drill_or_mobility_and_names_only_its_measurement(rules: RuleTable) -> None:
    obs = pick_observation(_measurements(trail_hip_sway=-4.5), rules)
    assert obs is not None
    assert set(ObservationItem.model_fields) == {"measurement_key", "template_text", "text", "band"}
    text = obs.text.lower()
    for key, fault in rules.faults.items():
        if fault.measurement.key == obs.measurement_key:
            continue
        assert fault.label.lower() not in text, key
        assert fault.measurement.label.lower() not in text, key


def test_unmeasured_observation_key_is_skipped(rules: RuleTable) -> None:
    measurements = [m for m in _measurements() if m.key != "trail_hip_sway"]
    assert pick_observation(measurements, rules) is None


def _with_observations(table: RuleTable, observations: dict[str, Observation]) -> RuleTable:
    return table.model_copy(update={"observations": observations})


def test_two_candidates_furthest_wins(rules: RuleTable) -> None:
    # make over the top a reserve fault so its measurement can be an observation
    table = _with_fault(rules, "over_the_top", status="reserve")
    sway = Observation(threshold=-2.0, direction="below", template="Sway text.")
    hands = Observation(threshold=0.5, direction="above", template="Hands text.")
    table = _with_observations(table, {"trail_hip_sway": sway, "hand_path_over_top": hands})
    # sway -3 -> score 0.5; hands 1.1 -> score 1.2
    obs = pick_observation(_measurements(trail_hip_sway=-3.0, hand_path_over_top=1.1), table)
    assert obs is not None and obs.measurement_key == "hand_path_over_top"
    # sway -5 -> 1.5, hands 1.25 -> 1.5 (exact in binary): equal -> the first in observations order
    obs = pick_observation(_measurements(trail_hip_sway=-5.0, hand_path_over_top=1.25), table)
    assert obs is not None and obs.measurement_key == "trail_hip_sway"
    # reversed order: the other one wins the tie
    table = _with_observations(table, {"hand_path_over_top": hands, "trail_hip_sway": sway})
    obs = pick_observation(_measurements(trail_hip_sway=-5.0, hand_path_over_top=1.25), table)
    assert obs is not None and obs.measurement_key == "hand_path_over_top"


def test_observation_owned_by_an_active_fault_is_ignored(rules: RuleTable) -> None:
    # bypasses the loader's cross-check: hand_path_over_top belongs to the active over_the_top fault
    table = _with_observations(
        rules, {"hand_path_over_top": Observation(threshold=0.01, direction="above", template="Hands text.")}
    )
    assert pick_observation(_measurements(hand_path_over_top=0.5), table) is None
    possible_only = _with_fault(table, "over_the_top", status="possible_only")
    assert pick_observation(_measurements(hand_path_over_top=0.5), possible_only) is None


def test_threshold_zero_scores_infinite(rules: RuleTable) -> None:
    table = _with_fault(rules, "over_the_top", status="reserve")
    zero = Observation(threshold=0.0, direction="above", template="Hands text.")
    sway = Observation(threshold=-3.0, direction="below", template="Sway text.")
    table = _with_observations(table, {"trail_hip_sway": sway, "hand_path_over_top": zero})
    obs = pick_observation(_measurements(trail_hip_sway=-300.0, hand_path_over_top=1e-6), table)
    assert obs is not None and obs.measurement_key == "hand_path_over_top"
    assert pick_observation(_measurements(hand_path_over_top=0.0), table) is None  # not strictly past


def test_describe_film_better_adds_the_reason_copy_and_is_idempotent(rules: RuleTable) -> None:
    hints = [LOW_FPS_HINT, FilmBetter(code="low_visibility", guide_step="framing")]
    described = describe_film_better(hints, rules)
    assert [(h.code, h.guide_step, h.label, h.detail) for h in described] == [
        (h.code, h.guide_step, rules.reasons[h.code].label, rules.reasons[h.code].detail) for h in hints
    ]
    assert describe_film_better(described, rules) == described
    assert hints[0].label is None  # the input is not changed
