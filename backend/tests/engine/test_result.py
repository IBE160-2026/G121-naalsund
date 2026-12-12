"""Story 2.4: the typed, versioned AnalysisResult (AD-9)."""

from __future__ import annotations

import inspect
from collections.abc import Iterator
from typing import Any

import aicoach_engine
import pytest
from aicoach_engine import SCHEMA_VERSION, STEP_IDS, AnalysisResult, format_display
from aicoach_engine import result as result_module
from aicoach_engine.result import (
    ChainLink,
    ClipCheck,
    ClipInfo,
    EvidenceItem,
    Exercise,
    Explanation,
    FaultItem,
    FilmBetter,
    KeyFrame,
    MeasurementItem,
    MeasurementThresholds,
    ObservationItem,
    OverlayArrow,
    OverlayPoint,
    OverlayPolyline,
    OverlaySegment,
    Point2,
    ReasonItem,
    StepTiming,
    SwingEventItem,
    ThresholdValue,
)
from aicoach_engine.rules import REASON_CODES
from pydantic import BaseModel, ValidationError

HASH = "0" * 63 + "a"


def _measurement(key: str, label: str, value: float, unit: str, potential: float, fault: float) -> MeasurementItem:
    return MeasurementItem(
        key=key,  # type: ignore[arg-type]
        label=label,
        value=value,
        unit=unit,  # type: ignore[arg-type]
        display=format_display(value, unit),  # type: ignore[arg-type]
        band="medium",
        thresholds=MeasurementThresholds(
            potential=ThresholdValue(value=potential, display=format_display(potential, unit)),  # type: ignore[arg-type]
            fault=ThresholdValue(value=fault, display=format_display(fault, unit)),  # type: ignore[arg-type]
        ),
    )


def sample_result() -> AnalysisResult:
    """A result with every section populated (what Stories 2.5-2.10 will fill)."""
    drill = Exercise(name="Chair drill", dose="10 reps", instructions=["Set a chair behind you.", "Keep contact."])
    mobility = Exercise(
        name="Hip hinge", dose="2 x 8", instructions=["Hinge.", "Hold.", "Return."], notice="Not medical advice."
    )
    hip = _measurement("hip_toward_ball", "Hip toward the ball", 0.093, "body_height_ratio", 0.044, 0.087)
    posture = _measurement("posture_angle_change", "Posture angle change", 6.4, "deg", 5, 10)
    return AnalysisResult(
        clip=ClipInfo(fps=120, duration_ms=1700.833, width=2160, height=3840, rotation=90),
        clip_checks=[
            ClipCheck(key="view", outcome="pass", display="Down the line"),
            ClipCheck(key="fps", outcome="pass", display=format_display(120, "fps")),
        ],
        fps_warning=None,
        events=[
            SwingEventItem(event="address", frame_index=12, t_ms=100.0, clarity=0.9),
            SwingEventItem(event="top", frame_index=96, t_ms=800.0, clarity=0.8),
            SwingEventItem(event="impact", frame_index=130, t_ms=1083.333, clarity=0.95),
        ],
        measurements=[hip, posture],
        faults=[
            FaultItem(
                key="early_extension",
                label="Early extension",
                outcome="verified",
                band="medium",
                deciding_measurement="hip_toward_ball",
                chain=[
                    ChainLink(role="cause", label="Tight hips", likely=True, evidence_ids=[]),
                    ChainLink(role="mechanism", label="Hips move toward the ball", likely=False, evidence_ids=["E3"]),
                    ChainLink(role="fault", label="Early extension", likely=False, evidence_ids=["E1", "E2"]),
                ],
                drill=drill,
                mobility=mobility,
            ),
            FaultItem(
                key="loss_of_posture",
                label="Loss of posture",
                outcome="possible",
                band="low",
                deciding_measurement="posture_angle_change",
                chain=[],
                drill=None,
                mobility=None,
            ),
            FaultItem(
                key="over_the_top",
                label="Over the top",
                outcome="absent",
                band=None,
                deciding_measurement="hand_path_over_top",
                chain=[],
                drill=None,
                mobility=None,
            ),
        ],
        observation=ObservationItem(
            measurement_key="trail_hip_sway",
            template_text="Your trail hip moved {display}.",
            text="Your trail hip moved 4°.",
            band="low",
        ),
        film_better=[FilmBetter(code="low_fps", guide_step="frame-rate")],
        reasons=[
            ReasonItem(code="not_dtl", guide_step="view", label="Face-on view detected", detail="Film from behind.")
        ],
        evidence=[
            EvidenceItem(id="E1", kind="key_frame", event="address", label="Address", frame_index=12, t_ms=100.0),
            EvidenceItem(id="E2", kind="key_frame", event="impact", label="Impact", frame_index=130, t_ms=1083.333),
            EvidenceItem(
                id="E3", kind="measurement", measurement_key="hip_toward_ball", label=hip.label, display=hip.display
            ),
            EvidenceItem(id="E4", kind="key_frame", event="top", label="Top", frame_index=96, t_ms=800.0),
        ],
        key_frames=[
            KeyFrame(
                event="impact",
                image="keyframes/impact.jpg",
                width=720,
                height=1280,
                overlay=[
                    OverlayPoint(
                        kind="point", role="pose", at=Point2(x=0.5, y=0.25), style="solid", joint="nose", visibility=0.9
                    ),
                    OverlaySegment(
                        kind="segment", role="address_line", start=Point2(x=0, y=0), end=Point2(x=1, y=1), style="dashed"
                    ),
                    OverlayArrow(
                        kind="arrow",
                        role="dimension",
                        start=Point2(x=0.4, y=0.6),
                        end=Point2(x=0.45, y=0.6),
                        style="solid",
                        label=hip.display,
                    ),
                    OverlayPoint(
                        kind="point",
                        role="hip",
                        at=Point2(x=0.45, y=0.6),
                        style="solid",
                        joint="mid_hip",
                        visibility=0.99,
                        ring=True,
                    ),
                    OverlayPolyline(
                        kind="polyline",
                        role="downswing_path",
                        points=[Point2(x=0.1, y=0.2), Point2(x=0.2, y=0.3), Point2(x=0.3, y=0.2)],
                        style="dashed",
                    ),
                ],
            )
        ],
        explanation=Explanation(text="Your hips moved toward the ball [E3].", source="mock"),
        main_finding="early_extension",
        step_timings=[StepTiming(step=s, ms=10.0 * (i + 1)) for i, s in enumerate(STEP_IDS)],
        rules_hash=HASH,
        pose_backend="mediapipe",
    )


def test_public_exports() -> None:
    for name in ("analyse", "AnalysisResult", "STEP_IDS", "SCHEMA_VERSION", "format_display"):
        assert hasattr(aicoach_engine, name)
        assert name in aicoach_engine.__all__


def test_schema_version_and_step_ids() -> None:
    assert SCHEMA_VERSION == 1
    assert STEP_IDS == ("pose", "events", "measurements", "rules", "explanation")
    assert sample_result().schema_version == 1


def test_every_ad9_field_is_present() -> None:
    expected = {
        "schema_version", "clip", "clip_checks", "fps_warning", "events", "measurements", "faults",
        "observation", "film_better", "reasons", "evidence", "key_frames", "explanation", "main_finding",
        "step_timings", "rules_hash", "pose_backend",
    }  # fmt: skip
    assert set(AnalysisResult.model_fields) == expected


def test_round_trip_through_json_is_lossless() -> None:
    original = sample_result()
    again = AnalysisResult.model_validate_json(original.model_dump_json())
    assert again == original
    assert again.model_dump() == original.model_dump()


def _models() -> list[type[BaseModel]]:
    return [
        obj
        for _, obj in inspect.getmembers(result_module, inspect.isclass)
        if issubclass(obj, BaseModel) and obj.__module__ == result_module.__name__ and not obj.__name__.startswith("_")
    ]


def test_every_model_forbids_extra_keys() -> None:
    models = _models()
    assert len(models) >= 20
    for model in models:
        assert model.model_config.get("extra") == "forbid", model.__name__


def _walk(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from _walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value)


TYPED_KEYS = {"type", "$ref", "anyOf", "oneOf", "allOf", "enum", "const"}


@pytest.mark.parametrize("mode", ["validation", "serialization"])
def test_json_schema_has_no_untyped_object(mode: str) -> None:
    schema = AnalysisResult.model_json_schema(mode=mode)  # type: ignore[arg-type]
    for node in _walk(schema):
        assert node.get("additionalProperties") is not True, node
        assert not isinstance(node.get("additionalProperties"), dict), f"dict-typed field: {node}"
        if node.get("type") == "object":
            assert "properties" in node, node
        # every property and list item has a type: no `Any`
        for prop, sub in (node.get("properties") or {}).items():
            assert TYPED_KEYS & sub.keys(), f"untyped property {prop}: {sub}"
        if node.get("type") == "array":
            assert TYPED_KEYS & node["items"].keys(), node
    defs = schema["$defs"]
    for name, sub in defs.items():
        if sub.get("type") == "object":
            assert sub.get("additionalProperties") is False, name


def test_schema_enums_match_the_spine() -> None:
    defs = AnalysisResult.model_json_schema()["$defs"]
    assert defs["ClipCheck"]["properties"]["key"]["enum"] == ["view", "framing", "fps", "light", "swing"]
    assert defs["ClipCheck"]["properties"]["outcome"]["enum"] == ["pass", "warn", "fail"]
    assert defs["FaultItem"]["properties"]["outcome"]["enum"] == ["verified", "possible", "absent"]
    assert defs["MeasurementItem"]["properties"]["band"]["enum"] == ["high", "medium", "low"]
    assert defs["MeasurementItem"]["properties"]["unit"]["enum"] == ["body_height_ratio", "deg", "ms", "frames"]
    assert defs["Explanation"]["properties"]["source"]["enum"] == ["llm", "template", "mock"]
    assert defs["StepTiming"]["properties"]["step"]["enum"] == list(STEP_IDS)
    assert defs["ReasonItem"]["properties"]["code"]["enum"] == list(REASON_CODES)
    assert defs["ObservationItem"]["properties"]["band"]["const"] == "low"


def test_every_display_comes_from_the_formatter() -> None:
    r = sample_result()
    assert r.clip is not None
    fps_check = next(c for c in r.clip_checks if c.key == "fps")
    assert fps_check.display == format_display(r.clip.fps, "fps")
    by_key = {}
    for m in r.measurements:
        assert m.display == format_display(m.value, m.unit)
        assert m.thresholds.potential.display == format_display(m.thresholds.potential.value, m.unit)
        assert m.thresholds.fault.display == format_display(m.thresholds.fault.value, m.unit)
        by_key[m.key] = m
    for e in r.evidence:
        if e.kind == "measurement":
            assert e.measurement_key is not None
            assert e.display == by_key[e.measurement_key].display


def test_explanation_defaults_to_null() -> None:
    data = sample_result().model_dump()
    del data["explanation"]
    assert AnalysisResult.model_validate(data).explanation is None


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("evidence", 0, "id"), "E0"),
        (("evidence", 0, "id"), "e1"),
        (("key_frames", 0, "overlay", 0, "at", "x"), 1.01),
        (("key_frames", 0, "overlay", 1, "style"), "dotted"),
        (("clip_checks", 0, "key"), "duration"),
        (("faults", 0, "outcome"), "maybe"),
        (("observation", "band"), "medium"),
        (("clip", "rotation"), 45),
        (("reasons", 0, "code"), "bad_code"),
        (("step_timings", 0, "step"), "evidence"),
        (("pose_backend",), "yolo"),
        (("rules_hash",), "abc"),
    ],
)
def test_invalid_values_are_refused(path: tuple[Any, ...], value: Any) -> None:
    data = sample_result().model_dump()
    node = data
    for part in path[:-1]:
        node = node[part]
    node[path[-1]] = value
    with pytest.raises(ValidationError):
        AnalysisResult.model_validate(data)


def test_unknown_keys_are_refused() -> None:
    data = sample_result().model_dump()
    data["faults"][0]["extra"] = 1
    with pytest.raises(ValidationError):
        AnalysisResult.model_validate(data)


# --------------------------------------------------------------------------- Story 2.10: overlay and exercise fields


def test_story_2_10_fields_round_trip() -> None:
    original = sample_result()
    again = AnalysisResult.model_validate_json(original.model_dump_json())
    [frame] = again.key_frames
    point, _, arrow, ring, _ = frame.overlay
    assert point.kind == "point" and (point.role, point.joint, point.visibility, point.ring) == ("pose", "nose", 0.9, False)
    assert ring.kind == "point" and (ring.role, ring.joint, ring.ring) == ("hip", "mid_hip", True)
    assert arrow.kind == "arrow" and (arrow.role, arrow.label) == ("dimension", "9% of body height")
    early = again.faults[0]
    assert early.mobility is not None and early.mobility.notice == "Not medical advice."
    assert early.drill is not None and early.drill.notice is None  # defaults to None


def test_overlay_role_enum() -> None:
    defs = AnalysisResult.model_json_schema()["$defs"]
    roles = ["pose", "hip", "address_line", "ghost", "dimension", "backswing_path", "downswing_path"]
    for name in ("OverlayPoint", "OverlaySegment", "OverlayArrow", "OverlayPolyline"):
        assert defs[name]["properties"]["role"]["enum"] == roles
        assert "role" in defs[name]["required"]


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("key_frames", 0, "overlay", 0, "role"), "club"),
        (("key_frames", 0, "overlay", 0, "visibility"), 1.5),
        (("key_frames", 0, "overlay", 0, "joint"), ""),
        (("key_frames", 0, "overlay", 2, "label"), ""),
        (("faults", 0, "mobility", "notice"), ""),
    ],
)
def test_story_2_10_invalid_values_are_refused(path: tuple[Any, ...], value: Any) -> None:
    data = sample_result().model_dump()
    node = data
    for part in path[:-1]:
        node = node[part]
    node[path[-1]] = value
    with pytest.raises(ValidationError):
        AnalysisResult.model_validate(data)


def test_overlay_items_need_a_role() -> None:
    data = sample_result().model_dump()
    del data["key_frames"][0]["overlay"][1]["role"]
    with pytest.raises(ValidationError):
        AnalysisResult.model_validate(data)


# --------------------------------------------------------------------------- Story 4.5: the optional ruler


def test_measurement_ruler_is_optional_in_the_schema() -> None:
    defs = AnalysisResult.model_json_schema()["$defs"]
    item = defs["MeasurementItem"]
    assert "ruler" in item["properties"]
    assert "ruler" not in item["required"]
    ruler = defs["MeasurementRuler"]
    assert set(ruler["properties"]) == {"value_display", "unit_line", "start", "end", "potential", "fault"}
    assert set(defs["RulerMark"]["properties"]) == {"value", "display"}
    assert SCHEMA_VERSION == 1  # no bump: the ruler is optional


def test_a_result_without_ruler_still_validates() -> None:
    data = sample_result().model_dump()
    for m in data["measurements"]:
        m.pop("ruler", None)
    again = AnalysisResult.model_validate(data)
    assert all(m.ruler is None for m in again.measurements)


def test_a_ruler_round_trips() -> None:
    from aicoach_engine.measures import ruler_for

    data = sample_result().model_dump()
    m = data["measurements"][0]
    t = m["thresholds"]
    ruler = ruler_for(m["value"], t["potential"]["value"], t["fault"]["value"], m["unit"], "above")
    m["ruler"] = ruler.model_dump()
    again = AnalysisResult.model_validate_json(AnalysisResult.model_validate(data).model_dump_json())
    assert again.measurements[0].ruler == ruler
    m["ruler"]["extra"] = 1
    with pytest.raises(ValidationError):
        AnalysisResult.model_validate(data)


# --------------------------------------------------------------------------- Story 4.7: snapshotted coaching copy


def test_lead_feel_cue_and_film_better_copy_are_optional_in_the_schema() -> None:
    defs = AnalysisResult.model_json_schema()["$defs"]
    for model, fields in (("FaultItem", ("lead", "feel_cue")), ("FilmBetter", ("label", "detail"))):
        for name in fields:
            assert name in defs[model]["properties"], (model, name)
            assert name not in defs[model].get("required", []), (model, name)
    assert SCHEMA_VERSION == 1  # no bump: the new fields are optional


def test_a_stored_result_without_the_story_4_7_fields_still_validates() -> None:
    data = sample_result().model_dump()
    for f in data["faults"]:
        f.pop("lead", None)
        f.pop("feel_cue", None)
    for h in data["film_better"]:
        h.pop("label", None)
        h.pop("detail", None)
    again = AnalysisResult.model_validate(data)
    assert all(f.lead is None and f.feel_cue is None for f in again.faults)
    assert all(h.label is None and h.detail is None for h in again.film_better)


def test_the_story_4_7_fields_round_trip() -> None:
    data = sample_result().model_dump()
    data["faults"][0].update(lead="Your hips move. That's early extension", feel_cue="It may feel like it.")
    data["film_better"][0].update(label="Low frame rate", detail="Film at 120 fps.")
    again = AnalysisResult.model_validate_json(AnalysisResult.model_validate(data).model_dump_json())
    assert again.faults[0].lead == "Your hips move. That's early extension"
    assert again.faults[0].feel_cue == "It may feel like it."
    assert (again.film_better[0].label, again.film_better[0].detail) == ("Low frame rate", "Film at 120 fps.")
