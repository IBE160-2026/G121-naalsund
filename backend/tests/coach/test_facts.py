"""`build_coach_facts`: the projection, its errors and data minimisation (Story 4.1, NFR-9)."""

from __future__ import annotations

import inspect
import json
import os
import typing
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from aicoach_engine.result import Explanation
from pydantic import BaseModel

from app.core.settings import Settings
from app.modules.coach import facts as facts_module
from app.modules.coach.facts import ChatInput, ChatTurn, CoachFacts, build_coach_facts
from tests.coach.fixtures import SM7, SM13, build_result, ee_high, no_fault_with_observation, rules, two_verified

FIELDS_FILE = Path(__file__).parent / "coach_facts_fields.txt"
FORBIDDEN_KEYS = {"email", "user_id", "clip_id", "analysis_id", "path", "filename", "original_filename", "url"}
FORBIDDEN_SUFFIXES = (".jpg", ".mp4", ".mov")
FORBIDDEN_FRAGMENTS = ("keyframes/", "http://", "https://", "/api/", "base64", "data:image")


def _models_in(annotation: Any) -> Iterator[type[BaseModel]]:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        yield annotation
        return
    for arg in typing.get_args(annotation):
        yield from _models_in(arg)


def field_paths(model: type[BaseModel], prefix: str = "") -> list[str]:
    """Every dotted field path of `model`, walked through lists and optionals."""
    paths: list[str] = []
    for name, field in model.model_fields.items():
        path = f"{prefix}{name}"
        paths.append(path)
        for nested in _models_in(field.annotation):
            paths += field_paths(nested, f"{path}.")
    return paths


def _walk(node: Any) -> Iterator[tuple[str | None, Any]]:
    if isinstance(node, dict):
        for key, value in node.items():
            yield key, value
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield None, value
            yield from _walk(value)


def _data_dir_prefixes() -> list[str]:
    prefixes = [Settings.model_fields["DATA_DIR"].default]
    if os.environ.get("DATA_DIR"):
        prefixes.append(os.environ["DATA_DIR"])
    return [p.replace("\\", "/") for p in prefixes if p]


# --- Projection -------------------------------------------------------------------------------


def test_projection_of_a_verified_fault() -> None:
    result = ee_high()
    f = build_coach_facts(result, rules())

    assert f.main_finding == "early_extension"
    assert [(x.key, x.outcome, x.band) for x in f.faults] == [
        ("early_extension", "verified", "high"),
        ("loss_of_posture", "possible", "medium"),
        ("over_the_top", "absent", None),
    ]
    ee = f.faults[0]
    m = next(m for m in result.measurements if m.key == "hip_toward_ball")
    assert ee.deciding_measurement == "hip_toward_ball" and ee.display == m.display
    assert [c.role for c in ee.chain] == ["cause", "mechanism", "fault"]
    assert ee.chain[0].label == "Restricted hip rotation" and ee.chain[1].evidence_ids == ["E3"]
    assert ee.drill is not None and ee.drill.name == "Wall drill" and ee.drill.dose == "3 × 10"
    assert ee.mobility is not None and ee.mobility.name == "90/90 hip rotation"
    assert len(ee.mobility.instructions) == 3
    assert f.faults[1].chain == [] and f.faults[1].drill is None and f.faults[1].mobility is None

    assert [x.key for x in f.measurements] == [m.key for m in result.measurements]
    hip = f.measurements[0]
    assert (hip.label, hip.display, hip.band) == (m.label, m.display, m.band)
    assert (hip.thresholds.potential, hip.thresholds.fault) == ("5% of body height", "9% of body height")
    assert f.observation is None

    assert [e.id for e in f.evidence] == [e.id for e in result.evidence]
    e1, e3 = f.evidence[0], f.evidence[2]
    assert (e1.kind, e1.event, e1.t_ms, e1.measurement_key) == ("key_frame", "address", 10.0, None)
    assert (e3.kind, e3.measurement_key, e3.label) == ("measurement", "hip_toward_ball", m.label)

    table = rules()
    assert [x.key for x in f.rule_table.faults] == list(table.faults)
    sway = next(x for x in f.rule_table.faults if x.key == "sway")
    assert (sway.label, sway.cause, sway.drill, sway.mobility) == (
        table.faults["sway"].label,
        table.faults["sway"].cause,
        table.faults["sway"].drill.name,
        table.faults["sway"].mobility.name,
    )
    assert f.rule_table.word_limits.explanation == table.coach.word_limits.explanation
    assert f.rule_table.word_limits.chat == table.coach.word_limits.chat
    assert f.rule_table.blocklist == list(table.coach.blocklist)


def test_projection_of_two_verified_faults() -> None:
    f = build_coach_facts(two_verified(), rules())
    verified = [x for x in f.faults if x.outcome == "verified"]
    assert [(x.key, x.band) for x in verified] == [("early_extension", "high"), ("over_the_top", "medium")]
    assert all(x.drill is not None and x.mobility is not None for x in verified)


def test_projection_of_the_observation() -> None:
    result = no_fault_with_observation()
    f = build_coach_facts(result, rules())
    sway = next(m for m in result.measurements if m.key == "trail_hip_sway")
    assert f.main_finding == "no_fault"
    assert f.observation is not None
    assert f.observation.model_dump() == {
        "measurement_key": "trail_hip_sway",
        "label": sway.label,
        "display": sway.display,
        "template_text": rules().observations["trail_hip_sway"].template,
        "band": "low",
    }


def test_the_displays_come_from_the_result() -> None:
    f = build_coach_facts(ee_high({"hip_toward_ball": "7% of body height"}), rules())
    assert f.faults[0].display == f.measurements[0].display == "7% of body height"


# --- Errors -----------------------------------------------------------------------------------


@pytest.mark.parametrize("main_finding", [None, "cannot_analyse"])
def test_not_a_result_raises(main_finding: str | None) -> None:
    result = ee_high().model_copy(update={"main_finding": main_finding})
    with pytest.raises(ValueError, match="not an analysis result"):
        build_coach_facts(result, rules())


def test_missing_deciding_measurement_raises() -> None:
    result = ee_high()
    result = result.model_copy(update={"measurements": [m for m in result.measurements if m.key != "hip_toward_ball"]})
    with pytest.raises(ValueError, match="hip_toward_ball"):
        build_coach_facts(result, rules())


def test_missing_observation_measurement_raises() -> None:
    result = no_fault_with_observation()
    result = result.model_copy(update={"measurements": [m for m in result.measurements if m.key != "trail_hip_sway"]})
    with pytest.raises(ValueError, match="observation"):
        build_coach_facts(result, rules())


def test_signature_takes_only_the_result_and_the_rules() -> None:
    assert list(inspect.signature(build_coach_facts).parameters) == ["result", "rules"]


def test_every_model_forbids_extra_fields() -> None:
    models = [
        obj
        for obj in vars(facts_module).values()
        if isinstance(obj, type) and issubclass(obj, BaseModel) and obj.__module__ == facts_module.__name__
    ]
    assert CoachFacts in models
    for model in models:
        assert model.model_config.get("extra") == "forbid", model.__name__


# --- Data minimisation (NFR-9) ----------------------------------------------------------------


@pytest.mark.parametrize("name", list(SM7))
def test_no_personal_data_or_files_reach_the_facts(name: str) -> None:
    result = SM7[name]()
    assert any(k.image.endswith(".jpg") for k in result.key_frames)  # the result has paths; the facts must not
    data = json.loads(build_coach_facts(result, rules()).model_dump_json())
    prefixes = _data_dir_prefixes()
    for key, value in _walk(data):
        assert key not in FORBIDDEN_KEYS, key
        if isinstance(value, str):
            assert not value.lower().endswith(FORBIDDEN_SUFFIXES), value
            for prefix in prefixes:
                assert prefix not in value.replace("\\", "/"), value


def test_field_names_equal_the_committed_allow_list() -> None:
    committed = [line.strip() for line in FIELDS_FILE.read_text("utf-8").splitlines() if line.strip()]
    assert field_paths(CoachFacts) == committed, (
        "CoachFacts fields changed: review NFR-9 and update tests/coach/coach_facts_fields.txt"
    )


def test_every_fixture_main_finding_projects() -> None:
    for name, make in SM7.items():
        assert build_coach_facts(make(), rules()).main_finding == make().main_finding, name
    assert build_result({}).main_finding == "no_fault"


# --- Chat fields (Story 6.2) ------------------------------------------------------------------


@pytest.mark.parametrize("name", list(SM13))
def test_each_measurement_carries_its_measurement_evidence_id(name: str) -> None:
    result = SM13[name]()
    f = build_coach_facts(result, rules())
    by_key = {e.measurement_key: e.id for e in result.evidence if e.kind == "measurement"}
    assert [m.evidence_id for m in f.measurements] == [by_key[m.key] for m in result.measurements]
    for m in f.measurements:
        item = next(e for e in result.evidence if e.id == m.evidence_id)
        assert (item.kind, item.display) == ("measurement", m.display)


def test_a_measurement_without_an_evidence_item_has_no_evidence_id() -> None:
    result = ee_high()
    kept = [e for e in result.evidence if e.measurement_key != "hip_toward_ball"]
    result = result.model_copy(update={"evidence": kept})
    f = build_coach_facts(result, rules())
    assert f.measurements[0].key == "hip_toward_ball" and f.measurements[0].evidence_id is None
    assert all(m.evidence_id is not None for m in f.measurements[1:])


def test_the_explanation_text_is_projected() -> None:
    assert build_coach_facts(ee_high(), rules()).explanation is None  # at explain time
    text = "I found Early extension, and I'm sure of it."
    result = ee_high().model_copy(update={"explanation": Explanation(text=text, source="mock")})
    f = build_coach_facts(result, rules())
    assert f.explanation == text
    assert [e.label for e in f.evidence if e.kind == "key_frame"] == ["Address", "Impact", "Top"]


@pytest.mark.parametrize("name", list(SM13))
def test_the_chat_input_holds_no_personal_data_or_files(name: str) -> None:
    """NFR-9: facts + history + question carry no email, user/clip ID, filename, path, key-frame URL or image."""
    result = SM13[name]()
    assert any(k.image.endswith(".jpg") for k in result.key_frames)
    result = result.model_copy(update={"explanation": Explanation(text="Your swing, explained.", source="mock")})
    chat = ChatInput(
        facts=build_coach_facts(result, rules()),
        history=[
            ChatTurn(role="player", text="Why does it feel like I'm staying down when I'm not?"),
            ChatTurn(role="coach", text="I measured it at [E3]."),
        ],
        question="Can you give me a drill for the hip movement?",
    )
    raw = chat.model_dump_json()
    data = json.loads(raw)
    assert set(data) == {"facts", "history", "question"}
    assert all(set(turn) == {"role", "text"} for turn in data["history"])
    prefixes = _data_dir_prefixes()
    for key, value in _walk(data):
        assert key not in FORBIDDEN_KEYS, key
        assert key not in {"image", "key_frames", "frame_index", "overlay"}, key
        if isinstance(value, str):
            assert not value.lower().endswith(FORBIDDEN_SUFFIXES), value
            for fragment in FORBIDDEN_FRAGMENTS:
                assert fragment not in value, value
            for prefix in prefixes:
                assert prefix not in value.replace("\\", "/"), value
    assert "@" not in raw
    assert all(k.image not in raw for k in result.key_frames)


def test_the_chat_input_forbids_extra_fields() -> None:
    facts = build_coach_facts(ee_high(), rules())
    with pytest.raises(ValueError):
        ChatInput.model_validate({"facts": facts.model_dump(), "history": [], "question": "q", "user_id": "u"})
    with pytest.raises(ValueError):
        ChatTurn.model_validate({"role": "player", "text": "q", "email": "a@b.c"})
    with pytest.raises(ValueError):
        ChatTurn.model_validate({"role": "system", "text": "q"})
