"""Story 2.2: the rule table in config/rules.yaml and its one loader."""

from __future__ import annotations

import inspect
import re
import string
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import BaseModel

import aicoach_engine
from aicoach_engine import RuleTable, RulesError, load_rules
from aicoach_engine import rules as rules_module

REPO_ROOT = Path(__file__).parents[3]
RULES_PATH = REPO_ROOT / "config" / "rules.yaml"
ENGINE_PKG = Path(aicoach_engine.__file__).parent


@pytest.fixture(scope="module")
def table() -> RuleTable:
    return load_rules(RULES_PATH)


def _raw() -> dict[str, Any]:
    return yaml.safe_load(RULES_PATH.read_bytes())


def _write(tmp_path: Path, data: dict[str, Any]) -> Path:
    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return path


def _mutated(tmp_path: Path, mutate: Callable[[dict[str, Any]], None]) -> Path:
    data = _raw()
    mutate(data)
    return _write(tmp_path, data)


def _refused(path: Path, *fragments: str) -> RulesError:
    with pytest.raises(RulesError) as info:
        load_rules(path)
    message = str(info.value)
    assert str(path) in message
    for fragment in fragments:
        assert fragment in message, message
    return info.value


# --- happy path -------------------------------------------------------------


def test_committed_file_loads(table: RuleTable) -> None:
    assert list(table.faults) == ["early_extension", "loss_of_posture", "over_the_top", "sway"]
    assert len(table.guide_steps) == 6
    assert len(table.reasons) == 11
    assert re.fullmatch(r"[0-9a-f]{64}", table.rules_hash)


def test_safe_dump_round_trip_loads(tmp_path: Path) -> None:
    load_rules(_write(tmp_path, _raw()))


MEASUREMENTS = {
    "early_extension": ("hip_toward_ball", "body_height_ratio", "above"),
    "loss_of_posture": ("posture_angle_change", "degrees", "above"),
    "over_the_top": ("hand_path_over_top", "body_height_ratio", "above"),
    "sway": ("trail_hip_sway", "degrees", "below"),
}
ROUNDING = {"body_height_ratio": 0.001, "degrees": 0.1}  # how tuned values are rounded (Story 2.12)


def test_fault_statuses_directions_units(table: RuleTable) -> None:
    f = table.faults
    # Story 8.4: early extension and loss of posture failed SM-1 on the evaluation set (FR-9 fallback).
    assert [x.status for x in f.values()] == ["possible_only", "possible_only", "active", "reserve"]
    for key, (mkey, unit, direction) in MEASUREMENTS.items():
        assert f[key].measurement.key == mkey
        assert f[key].measurement.unit == unit
        assert f[key].direction == direction


def test_committed_thresholds_are_consistent(table: RuleTable) -> None:
    """Invariants that hold before and after tuning; the values themselves are tuned (Story 2.12)."""
    for key, fault in table.faults.items():
        t, unit = fault.thresholds, fault.measurement.unit
        if fault.direction == "above":
            assert 0 < t.potential < t.fault, key
        else:
            assert t.fault < t.potential, key
        if fault.status in ("active", "possible_only"):  # potential = half the fault value, same rounding
            assert abs(t.potential - t.fault / 2) <= ROUNDING[unit] / 2 + 1e-9, key


def test_pinned_fixture_holds_the_patent_starting_values() -> None:
    """The test fixture keeps the addendum §B starting values, whatever config/rules.yaml is tuned to."""
    from .conftest import PINNED_RULES_PATH

    f = load_rules(PINNED_RULES_PATH).faults
    expected = {
        "early_extension": (0.044, 0.087),
        "loss_of_posture": (5, 10),
        "over_the_top": (0.022, 0.044),
        "sway": (0, -3),
    }
    for key, (potential, fault) in expected.items():
        assert f[key].thresholds.potential == pytest.approx(potential)
        assert f[key].thresholds.fault == pytest.approx(fault)
    pinned = yaml.safe_load(PINNED_RULES_PATH.read_bytes())
    committed = _raw()
    for data in (pinned, committed):  # the fixture differs from the committed file in values only
        for fault in data["faults"].values():
            fault.pop("thresholds")
            fault.pop("status")  # Story 8.4 set two faults to possible_only in config/rules.yaml only
        data["confidence"].pop("cutoffs")
        # Story 4.1 (AD-19) changed the no-fault copy in config/rules.yaml only; the pinned fixture is
        # not edited, so compare that template by presence, not text.
        data["coach"]["templates"]["no_fault"] = bool(data["coach"]["templates"]["no_fault"])
    assert pinned == committed


def test_threshold_source_comment_names_addendum_and_conversion() -> None:
    text = RULES_PATH.read_text(encoding="utf-8")
    assert "addendum §B" in text
    assert "Acushnet" in text
    assert "in × 2.54 / 175" in text


def test_every_fault_is_complete(table: RuleTable) -> None:
    for fault in table.faults.values():
        for text in (fault.label, fault.lead, fault.measurement.label, fault.cause, fault.mechanism, fault.feel_cue):
            assert text.strip()
        assert fault.key_frames
        for exercise in (fault.drill, fault.mobility):
            assert exercise.name.strip() and exercise.dose.strip()
            assert 2 <= len(exercise.instructions) <= 3
            assert all(line.strip() for line in exercise.instructions)


def test_drill_and_mobility_names_follow_prd(table: RuleTable) -> None:
    names = {k: (v.drill.name, v.mobility.name) for k, v in table.faults.items()}
    assert names == {
        "early_extension": ("Wall drill", "90/90 hip rotation"),
        "loss_of_posture": ("Alignment-stick head drill", "Hip-hinge / hamstring mobility"),
        "over_the_top": ("Pump drill", "Open books"),
        "sway": ("Alignment stick at the trail hip", "Trail-hip internal rotation"),
    }
    assert table.faults["early_extension"].drill.dose == "3 × 10"
    assert table.faults["early_extension"].mobility.dose == "2 × 8"
    assert "without bumping" in " ".join(table.faults["sway"].drill.instructions)


def test_early_extension_feel_cue(table: RuleTable) -> None:
    assert table.faults["early_extension"].feel_cue == (
        "It may feel like you stay down, but at impact your hips have moved toward the ball."
    )


def test_lead_lines_name_their_fault_without_band_words(table: RuleTable) -> None:
    """Story 4.7: the UI joins `{lead}, {band phrase}.`, so a lead has no band word and no end punctuation."""
    assert table.faults["early_extension"].lead == (
        "Your hips are moving toward the ball through impact. That's early extension"
    )
    for key, fault in table.faults.items():
        assert fault.lead.endswith(f"That's {fault.label.lower()}"), key
        assert not fault.lead.rstrip().endswith((".", ",", "!", "?")), key
        words = set(fault.lead.lower().replace(".", " ").split())
        assert not words & {"high", "medium", "low", "sure", "confidence"}, key


def test_observations(table: RuleTable) -> None:
    assert list(table.observations) == ["trail_hip_sway"]
    obs = table.observations["trail_hip_sway"]
    assert obs.threshold == -3
    assert obs.direction == "below"
    assert obs.template == "Your hips appear to move away from the target in the backswing."


def test_confidence(table: RuleTable) -> None:
    c = table.confidence
    assert c.reject_below == 30
    assert c.high_min == 120
    assert c.caps == {"over_the_top": "medium"}
    for name in ("visibility", "margin", "clarity"):
        cut = getattr(c.cutoffs, name)
        assert 0 <= cut.medium < cut.high <= 1


COACH_TEXTS = [
    "Generic guidance, not medical advice — see a physiotherapist if you feel pain.",
    "I have no drill I can stand behind. A coach can check it in person.",
    "No verified fault found",
    "Cannot analyse",
    "Unverified — confirm with a coach",
    "No drill: this is not in my rule table.",
    "None of my three rules fired, and nothing else stood out that I can measure. That's a real answer.",
    "and I'm sure of it",
    "I'm fairly sure",
    "but I can't be sure from this clip",
    "Filmed at {fps} fps — nothing can be rated 'high'.",
]
SUGGESTED_PROMPTS = [
    "How do I know the drill is working?",
    "What does 'likely cause' mean?",
    "Can I do this drill in a net?",
    "What did you check in my swing?",
]


def test_coach_section(table: RuleTable) -> None:
    c = table.coach
    assert c.word_limits.explanation == 150
    assert c.word_limits.chat == 80
    for phrase in ("kinematic sequence", "pelvic thrust", "degrees of spine tilt"):
        assert phrase in c.blocklist
    assert c.medical_notice == COACH_TEXTS[0]
    assert c.refusals.outside_rule_table == COACH_TEXTS[1]
    assert c.ui_copy.no_fault_title == "No verified fault found"
    assert c.ui_copy.rejection_title == "Cannot analyse"
    assert c.ui_copy.unverified_label == "Unverified — confirm with a coach"
    assert c.ui_copy.no_drill == "No drill: this is not in my rule table."
    assert c.ui_copy.no_observation == COACH_TEXTS[6]
    assert (c.band_phrases.high, c.band_phrases.medium, c.band_phrases.low) == tuple(COACH_TEXTS[7:10])
    assert c.fps_warning == COACH_TEXTS[10]
    for name in ("not_measured", "other_swings", "pain", "competition", "off_topic", "outside_rule_table"):
        assert getattr(c.refusals, name).strip()
    assert c.refusals.pain == c.medical_notice
    assert c.refusals.competition == "AIcoach is a practice tool, not for use during a round."
    assert c.refusals.off_topic == "I can only talk about this swing."
    assert c.templates.verified_fault.strip() and c.templates.no_fault.strip()
    assert list(c.mock_answers) == SUGGESTED_PROMPTS
    assert all(answer.strip() for answer in c.mock_answers.values())
    assert c.mock_explanations.verified_fault.strip() and c.mock_explanations.no_fault.strip()


def test_every_coach_text_is_in_the_file_verbatim() -> None:
    raw = RULES_PATH.read_text(encoding="utf-8")
    for text in COACH_TEXTS + SUGGESTED_PROMPTS:
        assert text in raw, text


def test_coach_copy_avoids_blocklist(table: RuleTable) -> None:
    dumped = yaml.safe_dump(table.model_dump(exclude={"coach": {"blocklist"}}), allow_unicode=True).lower()
    for phrase in table.coach.blocklist:
        assert phrase.lower() not in dumped


def test_templates_use_only_allowed_placeholders(table: RuleTable) -> None:
    def fields(text: str) -> set[str]:
        return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}

    allowed = rules_module.ALLOWED_PLACEHOLDERS
    assert fields(table.coach.fps_warning) == {"fps"}
    assert fields(table.reasons["fps_below_30"].label) == {"fps"}
    assert fields(table.coach.templates.verified_fault) <= allowed["coach.templates.verified_fault"]
    assert fields(table.coach.templates.no_fault) <= allowed["coach.templates.no_fault"]
    for answer in table.coach.mock_answers.values():
        assert fields(answer) <= allowed["coach.mock_answers.*"]
    # Story 4.2: the mock explanation takes the template's placeholders; the no-fault text none.
    mock = table.coach.mock_explanations
    assert allowed["coach.mock_explanations.verified_fault"] == allowed["coach.templates.verified_fault"]
    assert fields(mock.verified_fault) <= allowed["coach.mock_explanations.verified_fault"]
    assert fields(mock.no_fault) == set()
    assert "coach.mock_explanations.no_fault" not in allowed


def test_guide_steps_and_reasons(table: RuleTable) -> None:
    assert table.guide_steps == ["view", "position", "distance", "frame-rate", "framing", "one-swing-light"]
    expected_steps = {
        "not_dtl": "view",
        "body_out_of_frame": "framing",
        "club_out_of_frame": "framing",
        "fps_below_30": "frame-rate",
        "undecodable": "frame-rate",
        "no_swing": "one-swing-light",
        "multiple_swings": "one-swing-light",
        "too_dark_or_blurred": "one-swing-light",
        "low_visibility": "framing",
        "unclear_events": "frame-rate",
        "low_fps": "frame-rate",
    }
    assert {k: r.guide_step for k, r in table.reasons.items()} == expected_steps
    for reason in table.reasons.values():
        assert reason.label.strip() and reason.detail.strip()
    assert table.reasons["not_dtl"].label == "Face-on view detected"
    assert table.reasons["not_dtl"].detail == "I read only down the line, from behind."
    assert table.reasons["fps_below_30"].label == "Filmed at {fps} fps"
    assert table.reasons["fps_below_30"].detail == "Impact blurs between frames."


# --- structure guarantees ---------------------------------------------------


def test_every_model_forbids_extra_keys() -> None:
    models = [
        obj
        for _, obj in inspect.getmembers(rules_module, inspect.isclass)
        if issubclass(obj, BaseModel) and obj.__module__ == rules_module.__name__
    ]
    assert len(models) >= 15
    for model in models:
        assert model.model_config.get("extra") == "forbid", model.__name__


def test_no_other_engine_module_reads_the_rule_file() -> None:
    offenders = []
    for path in ENGINE_PKG.rglob("*.py"):
        if path.name == "rules.py" and path.parent == ENGINE_PKG:
            continue
        source = path.read_text(encoding="utf-8")
        # models.py parses the model MANIFEST.yaml (Story 2.5) and evaluation.py the labels file
        # (Story 2.11), never the rule file
        parses_other_yaml = path.name in ("models.py", "evaluation.py") and path.parent == ENGINE_PKG
        needles = ("rules.yaml",) if parses_other_yaml else (
            "rules.yaml", "yaml.", "import yaml", "safe_load")  # fmt: skip
        for needle in needles:
            if needle in source:
                offenders.append(f"{path.relative_to(ENGINE_PKG)}: {needle}")
    assert offenders == []


def test_rules_hash_changes_with_one_byte(tmp_path: Path, table: RuleTable) -> None:
    copy = tmp_path / "rules.yaml"
    copy.write_bytes(RULES_PATH.read_bytes() + b" ")
    assert load_rules(copy).rules_hash != table.rules_hash
    copy.write_bytes(RULES_PATH.read_bytes())
    assert load_rules(copy).rules_hash == table.rules_hash


# --- refusals (I/O & edge-case matrix) ---------------------------------------


def test_misspelt_nested_key(tmp_path: Path) -> None:
    def mutate(d: dict[str, Any]) -> None:
        drill = d["faults"]["sway"]["drill"]
        drill["dosee"] = drill.pop("dose")

    err = _refused(_mutated(tmp_path, mutate), "faults.sway.drill.dosee")
    assert err.key_path == "faults.sway.drill.dosee"


def test_unknown_top_level_section(tmp_path: Path) -> None:
    _refused(_mutated(tmp_path, lambda d: d.update(extras={"a": 1})), "extras")


def test_missing_top_level_section(tmp_path: Path) -> None:
    _refused(_mutated(tmp_path, lambda d: d.pop("coach")), "coach")


def test_bad_status(tmp_path: Path) -> None:
    _refused(
        _mutated(tmp_path, lambda d: d["faults"]["over_the_top"].update(status="retired")),
        "faults.over_the_top.status",
    )


def test_observation_on_active_fault_is_refused(tmp_path: Path) -> None:
    _refused(
        _mutated(tmp_path, lambda d: d["faults"]["sway"].update(status="active")),
        "observations.trail_hip_sway",
    )


def test_observation_on_possible_only_fault_is_refused(tmp_path: Path) -> None:
    _refused(
        _mutated(tmp_path, lambda d: d["faults"]["sway"].update(status="possible_only")),
        "observations.trail_hip_sway",
    )


def test_status_swap_is_configuration_only(tmp_path: Path) -> None:
    """FR-9: swapping over the top for sway needs no code change."""

    def swap(d: dict[str, Any]) -> None:
        d["faults"]["over_the_top"]["status"] = "reserve"
        d["faults"]["sway"]["status"] = "active"

    # Sway still listed as an observation: refused.
    _refused(_mutated(tmp_path, swap), "observations.trail_hip_sway")

    # Sway removed from observations: loads.
    def swap_and_drop(d: dict[str, Any]) -> None:
        swap(d)
        d["observations"].pop("trail_hip_sway")

    table = load_rules(_mutated(tmp_path, swap_and_drop))
    assert table.faults["sway"].status == "active"
    assert table.faults["over_the_top"].status == "reserve"
    assert table.observations == {}


def test_unknown_guide_step(tmp_path: Path) -> None:
    _refused(
        _mutated(tmp_path, lambda d: d["reasons"]["too_dark_or_blurred"].update(guide_step="lighting")),
        "reasons.too_dark_or_blurred",
        "lighting",
    )


def test_unknown_reason_code(tmp_path: Path) -> None:
    _refused(
        _mutated(tmp_path, lambda d: d["reasons"].update(glare={"guide_step": "view", "label": "x", "detail": "y"})),
        "reasons.glare",
    )


def test_missing_reason_code(tmp_path: Path) -> None:
    _refused(_mutated(tmp_path, lambda d: d["reasons"].pop("low_fps")), "reasons", "low_fps")


@pytest.mark.parametrize(
    ("mutate", "key_path"),
    [
        (lambda d: d["coach"]["templates"].update(no_fault="Hi {player_name}."), "coach.templates.no_fault"),
        (lambda d: d["coach"].update(fps_warning="{fps} {clip}"), "coach.fps_warning"),
        (lambda d: d["coach"]["ui_copy"].update(no_drill="No drill {fps}"), "coach.ui_copy.no_drill"),
        (lambda d: d["faults"]["sway"].update(feel_cue="Feel {cause}"), "faults.sway.feel_cue"),
        (lambda d: d["reasons"]["not_dtl"].update(label="Bad {"), "reasons.not_dtl.label"),
    ],
)
def test_unknown_placeholder(tmp_path: Path, mutate: Callable[[dict[str, Any]], None], key_path: str) -> None:
    _refused(_mutated(tmp_path, mutate), key_path)


@pytest.mark.parametrize(
    ("mutate", "fragments"),
    [
        (
            lambda d: d["coach"]["mock_explanations"].update(verified_fault="I found {fault_label} for {email}."),
            ("coach.mock_explanations.verified_fault", "{email}"),
        ),
        (
            lambda d: d["coach"]["mock_explanations"].update(no_fault="I checked {checked_faults}."),
            ("coach.mock_explanations.no_fault", "{checked_faults}"),
        ),
        (lambda d: d["coach"]["mock_explanations"].update(no_fault="Bad {"), ("coach.mock_explanations.no_fault",)),
        (lambda d: d["coach"]["mock_explanations"].pop("no_fault"), ("coach.mock_explanations.no_fault",)),
        (lambda d: d["coach"].pop("mock_explanations"), ("coach.mock_explanations",)),
    ],
)
def test_mock_explanations_are_validated(
    tmp_path: Path, mutate: Callable[[dict[str, Any]], None], fragments: tuple[str, ...]
) -> None:
    """Story 4.2: the mock texts are required and may use only whitelisted placeholders."""
    _refused(_mutated(tmp_path, mutate), *fragments)


@pytest.mark.parametrize("fault", ["early_extension", "loss_of_posture", "over_the_top"])
def test_above_threshold_order(tmp_path: Path, fault: str) -> None:
    def mutate(d: dict[str, Any]) -> None:
        t = d["faults"][fault]["thresholds"]
        t["potential"] = t["fault"]

    _refused(_mutated(tmp_path, mutate), f"faults.{fault}.thresholds")


@pytest.mark.parametrize("potential", [-5, -3])
def test_below_threshold_order(tmp_path: Path, potential: float) -> None:
    _refused(
        _mutated(tmp_path, lambda d: d["faults"]["sway"]["thresholds"].update(potential=potential)),
        "faults.sway.thresholds",
    )


@pytest.mark.parametrize(
    ("mutate", "key_path"),
    [
        (
            lambda d: d["faults"]["sway"]["measurement"].update(key="hip_toward_ball"),
            "faults.sway.measurement.key",
        ),
        (lambda d: d["faults"]["sway"].update(key_frames=["address", "address"]), "faults.sway.key_frames"),
        (lambda d: d["confidence"].update(high_min=20), "confidence.high_min"),
        (lambda d: d["guide_steps"].append("view"), "guide_steps"),
    ],
)
def test_cross_checks(tmp_path: Path, mutate: Callable[[dict[str, Any]], None], key_path: str) -> None:
    err = _refused(_mutated(tmp_path, mutate), key_path)
    assert err.key_path == key_path


def test_duplicate_yaml_key_is_refused(tmp_path: Path) -> None:
    from .conftest import PINNED_RULES_PATH

    text = PINNED_RULES_PATH.read_text(encoding="utf-8").replace(
        "      potential: 0.044   # 3 in (addendum §B)\n",
        "      potential: 0.044   # 3 in (addendum §B)\n      potential: 0.01\n",
    )
    assert text.count("potential: 0.01") == 1
    path = tmp_path / "rules.yaml"
    path.write_text(text, encoding="utf-8")
    err = _refused(path, "potential", "duplicate key")
    assert err.key_path == "potential"


def test_bad_values_are_refused(tmp_path: Path) -> None:
    cases: list[tuple[Callable[[dict[str, Any]], None], str]] = [
        (lambda d: d["faults"]["sway"].update(direction="sideways"), "faults.sway.direction"),
        (lambda d: d["faults"]["sway"].update(key_frames=[]), "faults.sway.key_frames"),
        (lambda d: d["faults"]["sway"].update(key_frames=["finish"]), "faults.sway.key_frames.0"),
        (lambda d: d["faults"]["sway"]["measurement"].update(unit="cm"), "faults.sway.measurement.unit"),
        (lambda d: d["faults"]["sway"]["drill"].update(instructions=["one"]), "faults.sway.drill.instructions"),
        (lambda d: d["faults"]["sway"]["mobility"].update(name="  "), "faults.sway.mobility.name"),
        (lambda d: d["confidence"]["caps"].update(slice="low"), "confidence.caps.slice"),
        (lambda d: d["confidence"]["caps"].update(over_the_top="huge"), "confidence.caps.over_the_top"),
        (lambda d: d["confidence"]["cutoffs"]["margin"].update(high=0.1), "confidence.cutoffs.margin"),
        (lambda d: d["confidence"]["cutoffs"]["clarity"].update(high=1.5), "confidence.cutoffs.clarity.high"),
        (lambda d: d["coach"]["refusals"].pop("off_topic"), "coach.refusals.off_topic"),
        (lambda d: d["faults"]["sway"]["thresholds"].update(fault="-3"), "faults.sway.thresholds.fault"),
    ]
    for mutate, key_path in cases:
        _refused(_mutated(tmp_path, mutate), key_path)


def test_missing_file(tmp_path: Path) -> None:
    _refused(tmp_path / "nope.yaml")


def test_invalid_yaml(tmp_path: Path) -> None:
    path = tmp_path / "rules.yaml"
    path.write_text("faults: [unclosed\n", encoding="utf-8")
    _refused(path, "invalid YAML")


def test_not_a_mapping(tmp_path: Path) -> None:
    path = tmp_path / "rules.yaml"
    path.write_text("- just\n- a list\n", encoding="utf-8")
    _refused(path)


def test_error_message_format(tmp_path: Path) -> None:
    def mutate(d: dict[str, Any]) -> None:
        drill = d["faults"]["sway"]["drill"]
        drill["dosee"] = drill.pop("dose")

    path = _mutated(tmp_path, mutate)
    with pytest.raises(RulesError) as info:
        load_rules(str(path))
    assert str(info.value).startswith(f"{path}: faults.sway.drill.dosee: ")


# --- Story 6.2: mock chat keys ----------------------------------------------------------------

CHAT_REFUSALS = {
    "not_measured_with_drill": (
        "I didn't measure that in this clip, so I can't tell you. Keep practising the {drill_name}."
    ),
    "fallback": "I can't answer that from this analysis. Ask a coach in person.",
}
SM13_KEYWORDS = {
    "pain": "hurts",
    "competition": "championship",
    "other_swings": "last week",
    "not_measured": "grip",
    "drill_request": "drill",
    "unverified_topic": "hip movement",
    "on_topic": "staying down",
    "why_feel": "feel",
}


def test_mock_chat_keys(table: RuleTable) -> None:
    c = table.coach
    for name, text in CHAT_REFUSALS.items():
        assert getattr(c.refusals, name) == text
    chat = c.mock_chat
    assert chat.verified_fault == (
        "Verified fault: {fault_label}, with {band} confidence. I measured {display} {evidence_id}. "
        "Practise the {drill_name}, {drill_dose}."
    )
    assert chat.no_fault == "No verified fault found in this swing. {checked_faults}"
    assert chat.checked_fault == "{fault_label}: {outcome_word}."
    assert (chat.outcome_words.verified, chat.outcome_words.possible, chat.outcome_words.absent) == (
        "verified",
        "possible",
        "not found",
    )
    for group, word in SM13_KEYWORDS.items():
        assert word in getattr(chat.keywords, group), group


def test_mock_chat_placeholders(table: RuleTable) -> None:
    def fields(text: str) -> set[str]:
        return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}

    allowed = rules_module.ALLOWED_PLACEHOLDERS
    chat = table.coach.mock_chat
    assert allowed["coach.refusals.not_measured_with_drill"] == {"drill_name"}
    assert allowed["coach.mock_chat.verified_fault"] == {
        "fault_label",
        "band",
        "display",
        "evidence_id",
        "drill_name",
        "drill_dose",
    }
    assert allowed["coach.mock_chat.no_fault"] == {"checked_faults"}
    assert allowed["coach.mock_chat.checked_fault"] == {"fault_label", "outcome_word"}
    assert fields(table.coach.refusals.not_measured_with_drill) == {"drill_name"}
    assert fields(table.coach.refusals.fallback) == set()
    assert fields(chat.verified_fault) <= allowed["coach.mock_chat.verified_fault"]
    assert fields(chat.no_fault) == {"checked_faults"}
    assert fields(chat.checked_fault) == {"fault_label", "outcome_word"}
    for group in type(chat.keywords).model_fields:
        assert all(fields(word) == set() for word in getattr(chat.keywords, group))


@pytest.mark.parametrize(
    ("mutate", "fragments"),
    [
        (lambda d: d["coach"].pop("mock_chat"), ("coach.mock_chat",)),
        (lambda d: d["coach"]["mock_chat"].pop("no_fault"), ("coach.mock_chat.no_fault",)),
        (lambda d: d["coach"]["mock_chat"]["keywords"].pop("pain"), ("coach.mock_chat.keywords.pain",)),
        (lambda d: d["coach"]["mock_chat"]["keywords"].update(pain=[]), ("coach.mock_chat.keywords.pain",)),
        (lambda d: d["coach"]["mock_chat"]["outcome_words"].pop("absent"), ("coach.mock_chat.outcome_words.absent",)),
        (lambda d: d["coach"]["mock_chat"].update(extra="x"), ("coach.mock_chat.extra",)),
        (lambda d: d["coach"]["refusals"].pop("fallback"), ("coach.refusals.fallback",)),
        (lambda d: d["coach"]["refusals"].pop("not_measured_with_drill"), ("coach.refusals.not_measured_with_drill",)),
        (
            lambda d: d["coach"]["mock_chat"].update(no_fault="Hi {fault_label}."),
            ("coach.mock_chat.no_fault", "{fault_label}"),
        ),
        (
            lambda d: d["coach"]["refusals"].update(fallback="Ask {drill_name}."),
            ("coach.refusals.fallback", "{drill_name}"),
        ),
        (
            lambda d: d["coach"]["mock_chat"]["keywords"].update(on_topic=["{swing}"]),
            ("coach.mock_chat.keywords.on_topic.0",),
        ),
    ],
)
def test_mock_chat_keys_are_validated(
    tmp_path: Path, mutate: Callable[[dict[str, Any]], None], fragments: tuple[str, ...]
) -> None:
    _refused(_mutated(tmp_path, mutate), *fragments)


def test_the_pinned_copy_has_the_same_mock_chat_and_refusals() -> None:
    """The pinned coach section differs on purpose (`templates.no_fault`); the Story 6.2 keys must match."""
    pinned = load_rules(Path(__file__).parent / "fixtures" / "rules-pinned.yaml")
    committed = load_rules(RULES_PATH)
    assert pinned.coach.mock_chat == committed.coach.mock_chat
    assert pinned.coach.refusals == committed.coach.refusals


# --- Story 6.6: suggested prompts ---------------------------------------------


def test_suggested_prompts(table: RuleTable) -> None:
    prompts = table.coach.suggested_prompts
    assert prompts.verified_fault == SUGGESTED_PROMPTS[:3]
    assert prompts.no_fault == SUGGESTED_PROMPTS[3:]
    for prompt in prompts.verified_fault + prompts.no_fault:
        assert prompt in table.coach.mock_answers


def test_the_pinned_copy_has_the_same_suggested_prompts() -> None:
    pinned = load_rules(Path(__file__).parent / "fixtures" / "rules-pinned.yaml")
    assert pinned.coach.suggested_prompts == load_rules(RULES_PATH).coach.suggested_prompts


def test_a_prompt_in_other_case_and_spacing_still_matches_its_mock_answer(tmp_path: Path) -> None:
    def mutate(d: dict[str, Any]) -> None:
        d["coach"]["suggested_prompts"]["no_fault"] = ["  what did you   CHECK in my swing?"]

    load_rules(_mutated(tmp_path, mutate))


@pytest.mark.parametrize(
    ("mutate", "fragments"),
    [
        (lambda d: d["coach"].pop("suggested_prompts"), ("coach.suggested_prompts",)),
        (lambda d: d["coach"]["suggested_prompts"].pop("no_fault"), ("coach.suggested_prompts.no_fault",)),
        (lambda d: d["coach"]["suggested_prompts"].update(extra=[]), ("coach.suggested_prompts.extra",)),
        (
            lambda d: d["coach"]["suggested_prompts"]["no_fault"].append("Is my grip right?"),
            ("coach.suggested_prompts.no_fault.1", "no entry in coach.mock_answers"),
        ),
        (
            lambda d: d["coach"]["suggested_prompts"]["verified_fault"].append("What did you check in my swing?"),
            ("coach.suggested_prompts.verified_fault", "at most 3"),
        ),
        (
            lambda d: d["coach"]["suggested_prompts"].update(
                verified_fault=["Can I do this drill in a net?", "can I do this drill in a  net?"]
            ),
            ("coach.suggested_prompts.verified_fault.1", "listed twice"),
        ),
        (lambda d: d["coach"]["suggested_prompts"].update(no_fault=["  "]), ("coach.suggested_prompts.no_fault.0",)),
    ],
)
def test_suggested_prompts_are_validated(
    tmp_path: Path, mutate: Callable[[dict[str, Any]], None], fragments: tuple[str, ...]
) -> None:
    _refused(_mutated(tmp_path, mutate), *fragments)
