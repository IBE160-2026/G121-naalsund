"""Story 2.11: scoring the engine against labels (pure, no clips, no models).

Every SM rule and the I/O matrix rows are checked with synthetic labels and
synthetic `AnalysisResult`s built by `make_result`.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from aicoach_engine import evaluation
from aicoach_engine.config import EngineConfig
from aicoach_engine.evaluation import (
    EvalEntry,
    LabelClip,
    Labels,
    LabelsError,
    Report,
    bench_verdict,
    load_labels,
    make_header,
    render,
    score,
)
from aicoach_engine.result import AnalysisResult, ObservationItem
from aicoach_engine.rules import RuleTable, load_rules

from .conftest import PINNED_RULES_PATH, REPO_ROOT

LABELS_PATH = REPO_ROOT / "eval" / "labels.yaml"
MEASURE = {
    "early_extension": "hip_toward_ball",
    "loss_of_posture": "posture_angle_change",
    "over_the_top": "hand_path_over_top",
}
HASH = "a" * 64


@pytest.fixture(scope="module")
def rules() -> RuleTable:
    return load_rules(PINNED_RULES_PATH)


# --------------------------------------------------------------------------- helpers


def label(
    clip_file: str = "tuning/x/a.MOV",
    faults: list[str] | None = None,
    *,
    split: str = "tuning",
    events: tuple[int, int, int] | None = (20, 100, 140),
    expect: str | None = None,
) -> LabelClip:
    data: dict[str, Any] = {"clip_file": clip_file, "split": split, "faults": faults or []}
    if events is not None and expect is None:
        data["events"] = dict(zip(("address", "top", "impact"), events, strict=True))
    if expect is not None:
        data["expect"] = expect
    return LabelClip.model_validate(data)


def _exercise() -> dict[str, Any]:
    return {"name": "Drill", "dose": "3 x 10", "instructions": ["one", "two"]}


def make_result(
    faults: dict[str, tuple[str, str | None]] | None = None,
    *,
    main_finding: str | None = None,
    events: tuple[int, int, int] | None = (20, 100, 140),
    complete: bool = True,
    key_frames: tuple[str, ...] = ("address", "top", "impact"),
    reasons: list[tuple[str, str]] | None = None,
    duration_ms: float = 4000.0,
) -> AnalysisResult:
    """A synthetic result. `faults`: key -> (outcome, band); every decided fault not named is absent.

    `complete`: verified faults get a 3-link chain, drill and mobility. `reasons`: (code, guide_step)
    pairs for a rejection (then there are no faults, events or measurements unless named).
    """
    faults = dict(faults or {})
    rejected = reasons is not None
    items = []
    if not rejected or faults:
        for key in MEASURE:
            outcome, band = faults.get(key, ("absent", None))
            verified = outcome == "verified"
            items.append({
                "key": key, "label": key, "outcome": outcome, "band": band, "deciding_measurement": MEASURE[key],
                "chain": [{"role": r, "label": r, "likely": True, "evidence_ids": ["E1"]}
                          for r in ("cause", "mechanism", "fault")] if verified and complete else [],
                "drill": _exercise() if verified and complete else None,
                "mobility": _exercise() if verified and complete else None,
            })  # fmt: skip
    if main_finding is None:
        verified_keys = [k for k, (o, _) in faults.items() if o == "verified"]
        main_finding = "cannot_analyse" if rejected else verified_keys[0] if verified_keys else "no_fault"
    data: dict[str, Any] = {
        "clip": {"fps": 120, "duration_ms": duration_ms, "width": 720, "height": 1280, "rotation": 0},
        "clip_checks": [],
        "fps_warning": None,
        "events": [] if events is None or rejected else [
            {"event": n, "frame_index": f, "t_ms": f * 8.3, "clarity": 0.9}
            for n, f in zip(("address", "top", "impact"), events, strict=True)
        ],
        "measurements": [] if rejected else [
            {"key": m, "label": m, "value": 0.01, "unit": "body_height_ratio", "display": "1% of body height",
             "band": "high", "thresholds": {"potential": {"value": 0.05, "display": "5%"},
                                            "fault": {"value": 0.08, "display": "8%"}}}
            for m in MEASURE.values()
        ],
        "faults": items,
        "observation": None,
        "film_better": [],
        "reasons": [{"code": c, "guide_step": g, "label": "x", "detail": "y"} for c, g in (reasons or [])],
        "evidence": [],
        "key_frames": [] if rejected else [
            {"event": e, "image": f"keyframes/{e}.jpg", "width": 72, "height": 128, "overlay": []}
            for e in key_frames
        ],
        "main_finding": main_finding,
        "step_timings": [{"step": "pose", "ms": 10.0}],
        "rules_hash": HASH,
        "pose_backend": "mediapipe",
    }  # fmt: skip
    return AnalysisResult.model_validate(data)


def entry(lab: LabelClip, result: AnalysisResult | None = None, status: str = "ok") -> EvalEntry:
    if status == "ok" and result is None:
        result = make_result()
    return EvalEntry(label=lab, result=result if status == "ok" else None, status=status,  # type: ignore[arg-type]
                     error="boom" if status == "error" else None)  # fmt: skip


def run_score(rules: RuleTable, *entries: EvalEntry, split: str = "tuning") -> Report:
    header = make_header(split, rules, len(entries), EngineConfig())  # type: ignore[arg-type]
    return score(split, list(entries), rules, header)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- labels schema


def _write(tmp_path: Path, text: str) -> Path:
    p = tmp_path / "labels.yaml"
    p.write_text(text, encoding="utf-8")
    return p


def test_committed_labels_load() -> None:
    labels = load_labels(LABELS_PATH)
    assert sum(c.split == "tuning" for c in labels.clips) == 9


@pytest.mark.parametrize(
    "body",
    [
        "clips:\n  - {clip_file: a.mov, split: tuning, faults: []}\n",  # events missing
        "clips:\n  - {clip_file: a.mov, split: tuning, faults: [], events: {address: 1, top: 2, impact: 3}, x: 1}\n",
        "clips:\n  - {clip_file: a.mov, split: other, faults: [], events: {address: 1, top: 2, impact: 3}}\n",
        "clips:\n  - {clip_file: a.avi, split: tuning, faults: [], events: {address: 1, top: 2, impact: 3}}\n",
        "clips:\n  - {clip_file: a.mov, split: tuning, faults: [], expect: rejection, events: {address: 1, top: 2, "
        "impact: '3'}}\n",
        "clips:\n  - {clip_file: a.mov, split: tuning, faults: [sway], expect: rejection}\n",
        "clips: []\nclips: []\n",  # duplicate key
        "clips:\n  - {clip_file: a.mov, split: tuning, faults: [], expect: rejection}\n"
        "  - {clip_file: A.MOV, split: tuning, faults: [], expect: rejection}\n",
        "clips: [",
        "clips:\n  - {clip_file: 'C:/x.mov', split: tuning, faults: [], expect: rejection}\n",  # drive-qualified
        "clips:\n  - {clip_file: 'c:x.mov', split: tuning, faults: [], expect: rejection}\n",
    ],
)
def test_bad_labels_raise(tmp_path: Path, body: str) -> None:
    with pytest.raises(LabelsError) as info:
        load_labels(_write(tmp_path, body))
    assert "labels.yaml" in str(info.value)


def test_empty_labels_file_names_the_root(tmp_path: Path) -> None:
    with pytest.raises(LabelsError) as info:
        load_labels(_write(tmp_path, ""))
    assert "labels.yaml: <root>: " in str(info.value)


def test_missing_labels_file_raises(tmp_path: Path) -> None:
    with pytest.raises(LabelsError):
        load_labels(tmp_path / "nope.yaml")


def test_rejection_needs_no_events(tmp_path: Path) -> None:
    labels = load_labels(_write(tmp_path, "clips:\n  - {clip_file: a.mov, split: tuning, faults: [], "
                                          "expect: rejection}\n"))  # fmt: skip
    assert labels.clips[0].labelled == "rejection"


# --------------------------------------------------------------------------- per clip + events


def test_clip_row_and_event_errors(rules: RuleTable) -> None:
    lab = label("tuning/ee/a.MOV", ["early_extension"], events=(20, 100, 140))
    res = make_result({"early_extension": ("verified", "medium"), "over_the_top": ("possible", "low")},
                      events=(22, 99, 141))  # fmt: skip
    report = run_score(rules, entry(lab, res))
    row = report.clips[0]
    assert row.labelled == "early_extension"
    assert [(f.key, f.outcome, f.band) for f in row.faults] == [
        ("early_extension", "verified", "medium"), ("loss_of_posture", "absent", None),
        ("over_the_top", "possible", "low"),
    ]  # fmt: skip
    assert row.main_finding == "early_extension"
    assert row.event_errors is not None
    assert (row.event_errors.address, row.event_errors.top, row.event_errors.impact) == (2, -1, 1)


def test_event_tolerance_and_address(rules: RuleTable) -> None:
    report = run_score(
        rules,
        entry(label("tuning/a.MOV", events=(20, 100, 140)), make_result(events=(23, 102, 141))),  # hit
        entry(label("tuning/b.MOV", events=(20, 100, 140)), make_result(events=(21, 103, 140))),  # top off by 3
        entry(label("tuning/c.MOV", events=(20, 100, 140)), make_result(events=(20, 100, 142))),  # impact off by 2
        entry(label("tuning/d.MOV", events=(0, 100, 140)), make_result(events=(9, 100, 140))),  # address 0: left out
        entry(label("tuning/e.MOV"), status="missing"),  # no events produced: not in n
        entry(label("tuning/f.MOV", expect="rejection"), make_result(reasons=[("not_dtl", "view")])),
    )
    ev = report.events
    assert (ev.within_tolerance.hits, ev.within_tolerance.n) == (2, 4)
    assert ev.address_n == 3
    assert ev.address_median_abs == 1.0
    assert ev.address_max_abs == 3


# --------------------------------------------------------------------------- SM-1


def test_sm1_possible_only_is_not_detected(rules: RuleTable) -> None:
    report = run_score(
        rules,
        *[entry(label(f"tuning/{i}.MOV", ["early_extension"]), make_result({"early_extension": ("possible", "low")}))
          for i in range(3)],
    )  # fmt: skip
    ee = report.sm1.faults[0]
    assert ee.fault == "early_extension"
    assert (ee.result.hits, ee.result.n, ee.met) == (0, 3, False)


def test_sm1_fewer_than_3_clips_is_flagged(rules: RuleTable) -> None:
    report = run_score(
        rules,
        *[entry(label(f"tuning/{i}.MOV", ["loss_of_posture"]), make_result({"loss_of_posture": ("verified", "high")}))
          for i in range(2)],
    )  # fmt: skip
    lop = next(f for f in report.sm1.faults if f.fault == "loss_of_posture")
    assert (lop.result.hits, lop.result.n, lop.met, lop.note) == (2, 2, False, "fewer than 3 clips")
    assert "fewer than 3 clips" in render(report)
    assert next(f for f in report.sm1.faults if f.fault == "over_the_top").note == "no clips"


def test_sm1_two_of_three_met_rejection_counts_as_not_detected(rules: RuleTable) -> None:
    v = make_result({"over_the_top": ("verified", "medium")})
    report = run_score(
        rules,
        entry(label("tuning/a.MOV", ["over_the_top"]), v),
        entry(label("tuning/b.MOV", ["over_the_top"]), v),
        entry(label("tuning/c.MOV", ["over_the_top"]), make_result(reasons=[("not_dtl", "view")])),
    )
    ott = next(f for f in report.sm1.faults if f.fault == "over_the_top")
    assert (ott.result.hits, ott.result.n, ott.met) == (2, 3, True)
    assert report.sm1.met is False  # the other two have no clips
    assert [f.fault for f in report.sm1.faults] == ["early_extension", "loss_of_posture", "over_the_top"]  # no sway


def test_sm1_missing_clip_counts_as_not_detected(rules: RuleTable) -> None:
    v = make_result({"early_extension": ("verified", "high")})
    report = run_score(
        rules,
        entry(label("tuning/a.MOV", ["early_extension"]), v),
        entry(label("tuning/b.MOV", ["early_extension"]), v),
        entry(label("tuning/c.MOV", ["early_extension"]), status="missing"),
        entry(label("tuning/d.MOV", ["early_extension"]), status="error"),
    )
    assert report.sm1.faults[0].result.text == "2 of 4"
    assert report.sm1.faults[0].met is False
    assert report.missing == ["tuning/c.MOV"]
    assert [(e.clip_file, e.message) for e in report.errors] == [("tuning/d.MOV", "boom")]
    assert report.complete is False


def test_sm1_all_faults_met(rules: RuleTable) -> None:
    entries = []
    for key in ("early_extension", "loss_of_posture", "over_the_top"):
        for i in range(3):
            res = make_result({key: ("verified", "medium")}) if i < 2 else make_result()
            entries.append(entry(label(f"tuning/{key}{i}.MOV", [key]), res))
    report = run_score(rules, *entries)
    assert [f.result.text for f in report.sm1.faults] == ["2 of 3"] * 3
    assert report.sm1.met is True


# --------------------------------------------------------------------------- SM-2


def test_sm2(rules: RuleTable) -> None:
    clean = [entry(label(f"tuning/{i}.MOV"), make_result()) for i in range(2)]
    flagged = entry(label("tuning/x.MOV"), make_result({"early_extension": ("verified", "low")}))
    report = run_score(rules, *clean, flagged)
    assert (report.sm2.result.text, report.sm2.met) == ("2 of 3", True)
    small = run_score(rules, *clean)
    assert (small.sm2.met, small.sm2.note) == (False, "fewer than 3 clips")
    none = run_score(rules)
    assert (none.sm2.met, none.sm2.note) == (False, "no clips")


# --------------------------------------------------------------------------- SM-3


def test_sm3_outside_faults(rules: RuleTable) -> None:
    report = run_score(
        rules,
        entry(label("tuning/sb.MOV", ["short_backswing"]), make_result()),
        entry(label("tuning/up.MOV", ["under_plane"]), make_result({"over_the_top": ("possible", "low")})),
        entry(label("tuning/sw.MOV", ["sway"]), make_result({"early_extension": ("verified", "low")})),
        entry(label("tuning/ee.MOV", ["early_extension", "sway"]), make_result()),  # has a decided fault: not SM-3
        entry(label("tuning/c.MOV"), make_result()),  # clean: not SM-3
    )
    s3 = report.sm3
    assert [c.clip_file for c in s3.clips] == ["tuning/sb.MOV", "tuning/up.MOV", "tuning/sw.MOV"]
    assert [c.passed for c in s3.clips] == [True, True, False]
    assert s3.clips[2].offending == ["early_extension"]
    assert (s3.result.text, s3.met) == ("2 of 3", False)
    assert "early_extension" in render(report)
    ok = run_score(rules, entry(label("tuning/sb.MOV", ["short_backswing"])), entry(label("tuning/sw.MOV", ["sway"])))
    assert ok.sm3.met is True
    one = run_score(rules, entry(label("tuning/sb.MOV", ["short_backswing"])))
    assert one.sm3.met is False


# --------------------------------------------------------------------------- SM-4


def test_sm4_complete_and_incomplete(rules: RuleTable) -> None:
    full = make_result({"early_extension": ("verified", "medium")})
    no_chain = make_result({"early_extension": ("verified", "medium")}, complete=False)
    no_frame = make_result({"early_extension": ("verified", "medium")}, key_frames=("address", "top"))
    possible = make_result({"early_extension": ("possible", "low")})
    report = run_score(
        rules,
        entry(label("tuning/a.MOV", ["early_extension"]), full),
        entry(label("tuning/b.MOV", ["early_extension"]), no_chain),
        entry(label("tuning/c.MOV", ["early_extension"]), no_frame),
        entry(label("tuning/d.MOV", ["early_extension"]), possible),
    )
    s4 = report.sm4
    assert [c.complete for c in s4.clips] == [True, False, False, False]
    absent = {c.clip_file: [k.name for k in c.checks if not k.present] for c in s4.clips}
    assert absent["tuning/b.MOV"] == ["chain (3 links)", "drill", "mobility"]
    assert absent["tuning/c.MOV"] == ["key frames"]
    assert "fault verified" in absent["tuning/d.MOV"]
    assert [k.name for k in s4.clips[0].checks] == [
        "fault verified", "measurement hip_toward_ball", "fault band", "chain (3 links)", "key frames", "drill",
        "mobility",
    ]  # fmt: skip
    assert (s4.result.text, s4.met) == ("1 of 4", True)
    assert "Epic 4" in s4.note and "Epic 4" in render(report)
    assert run_score(rules, entry(label("tuning/b.MOV", ["early_extension"]), no_chain)).sm4.met is False
    assert run_score(rules).sm4.met is False


# --------------------------------------------------------------------------- SM-5


def test_sm5_counts_only_when_small(rules: RuleTable) -> None:
    report = run_score(
        rules,
        entry(label("tuning/a.MOV", ["early_extension"]), make_result({"early_extension": ("verified", "high")})),
        entry(label("tuning/b.MOV", ["early_extension"]), make_result({"early_extension": ("verified", "high")})),
        entry(label("tuning/c.MOV"), make_result({"loss_of_posture": ("verified", "low")})),
    )
    bands = {b.band: b.result.text for b in report.sm5.bands}
    assert bands == {"high": "2 of 2", "medium": "0 of 0", "low": "0 of 1"}
    assert report.sm5.verdict == "counts only"


def _sm5_report(rules: RuleTable, high_correct: int, low_correct: int) -> Report:
    entries = []
    for i in range(3):
        lab = label(f"tuning/h{i}.MOV", ["early_extension"] if i < high_correct else [])
        entries.append(entry(lab, make_result({"early_extension": ("verified", "high")})))
    for i in range(3):
        lab = label(f"tuning/l{i}.MOV", ["over_the_top"] if i < low_correct else [])
        entries.append(entry(lab, make_result({"over_the_top": ("verified", "low")})))
    return run_score(rules, *entries)


def test_sm5_tested(rules: RuleTable) -> None:
    assert _sm5_report(rules, 3, 1).sm5.verdict == "pass"
    assert _sm5_report(rules, 1, 1).sm5.verdict == "fail"
    assert _sm5_report(rules, 1, 3).sm5.verdict == "fail"
    assert run_score(rules, entry(label("tuning/c.MOV"))).sm5.verdict == "no clips"


# --------------------------------------------------------------------------- SM-6


def test_sm6(rules: RuleTable) -> None:
    good = make_result(reasons=[("not_dtl", "view"), ("body_out_of_frame", "framing")])
    with_fault = make_result({"early_extension": ("possible", "low")}, reasons=[("not_dtl", "view")])
    accepted = make_result()
    no_reason = make_result(reasons=[])
    report = run_score(
        rules,
        entry(label("evaluering/face-on/a.MOV", split="tuning", expect="rejection"), good),
        entry(label("evaluering/face-on/b.MOV", split="tuning", expect="rejection"), with_fault),
        entry(label("evaluering/face-on/c.MOV", split="tuning", expect="rejection"), accepted),
        entry(label("evaluering/face-on/d.MOV", split="tuning", expect="rejection"), no_reason),
    )
    s6 = report.sm6
    assert [c.passed for c in s6.clips] == [True, False, False, False]
    assert s6.clips[1].problems == ["fault early_extension is possible"]
    assert any("main_finding" in p for p in s6.clips[2].problems)
    assert s6.clips[3].problems == ["no reason"]
    assert (s6.result.text, s6.met) == ("1 of 4", False)
    only_good = run_score(rules, entry(label("x/a.MOV", expect="rejection"), good))
    assert only_good.sm6.met is True
    assert run_score(rules).sm6.met is False
    assert "SM-6 rejections: 0 of 0 pass, not met (no clips)" in render(run_score(rules))


# --------------------------------------------------------------------------- whole report


def test_score_uses_only_the_split(rules: RuleTable) -> None:
    report = run_score(rules, entry(label("tuning/a.MOV")), entry(label("evaluering/b.MOV", split="evaluation")))
    assert [c.clip_file for c in report.clips] == ["tuning/a.MOV"]


def test_render_has_header_and_sections(rules: RuleTable) -> None:
    report = run_score(
        rules,
        entry(label("tuning/a.MOV", ["early_extension"]), make_result({"early_extension": ("verified", "medium")})),
        entry(label("tuning/b.MOV"), status="missing"),
        entry(label("tuning/c.MOV"), status="error"),
    )
    text = render(report)
    h = report.header
    for needle in (
        "split tuning", h.date, rules.rules_hash, "Pose backend: mediapipe",
        "EVENT_DETECTOR: wrist", f"Schema version: {h.schema_version}", "Clips: 3", "Missing", "- tuning/b.MOV",
        "Errors", "- tuning/c.MOV: boom", "Events (FR-6)", "SM-1", "SM-2", "SM-3", "SM-4", "SM-5", "SM-6",
        "early_extension verified (medium)", "address +0, top +0, impact +0", "1 of 1",
    ):  # fmt: skip
        assert needle in text, needle
    assert h.rules_hash == rules.rules_hash


def test_json_round_trip(rules: RuleTable) -> None:
    report = run_score(
        rules,
        entry(label("tuning/a.MOV", ["early_extension"]), make_result({"early_extension": ("verified", "medium")})),
        entry(label("tuning/b.MOV"), status="missing"),
    )
    again = Report.model_validate_json(report.model_dump_json())
    assert again == report


def test_header_reads_engine_config(rules: RuleTable, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POSE_BACKEND", "rtmpose")
    monkeypatch.delenv("EVENT_DETECTOR", raising=False)
    h = make_header("tuning", rules, 9)
    assert (h.pose_backend, h.event_detector, h.clip_count, h.split) == ("rtmpose", "wrist", 9, "tuning")
    assert h.schema_version == 1


def test_run_eval_missing_and_engine_error(rules: RuleTable, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "tuning").mkdir()
    for name in ("ok.MOV", "bad.MOV"):
        (tmp_path / "tuning" / name).write_bytes(b"x")
    seen: list[Path] = []
    outs: list[Path] = []

    def fake(path: Path, rules: RuleTable, out: str) -> AnalysisResult:
        seen.append(Path(path))
        outs.append(Path(out))
        assert Path(out).is_dir()
        if Path(path).name == "bad.MOV":
            raise RuntimeError("engine broke")
        return make_result()

    monkeypatch.setattr(evaluation, "analyse", fake)
    labels = Labels(clips=[
        label("tuning/ok.MOV"), label("tuning/bad.MOV"), label("tuning/gone.MOV"),
        label("evaluering/e.MOV", split="evaluation"),
    ])  # fmt: skip
    report = evaluation.run_eval("tuning", labels, rules, tmp_path)
    assert [p.name for p in seen] == ["ok.MOV", "bad.MOV"]
    assert all(not o.exists() for o in outs)  # temp out-dirs removed
    assert report.header.clip_count == 3
    assert report.missing == ["tuning/gone.MOV"]
    assert [(e.clip_file, e.message) for e in report.errors] == [("tuning/bad.MOV", "engine broke")]
    assert [c.status for c in report.clips] == ["ok", "error", "missing"]
    assert report.sm2.result.text == "1 of 3"


# --------------------------------------------------------------------------- bench verdict


@pytest.mark.parametrize(
    ("duration_ms", "median_s", "limit", "passed", "text"),
    [
        (4_000.0, 50.0, 120.0, True, "pass"),
        (10_000.0, 120.0, 120.0, True, "pass"),
        (10_000.0, 120.5, 120.0, False, "fail"),
        (12_000.0, 150.0, 180.0, True, "pass"),
        (12_000.0, 181.0, 180.0, False, "fail"),
        (15_000.0, 180.0, 180.0, True, "pass"),
        (15_001.0, 10.0, None, None, "no NFR-1 limit (clip longer than 15 s)"),
        (None, 10.0, None, None, "no verdict (rejected)"),
    ],
)
def test_bench_verdict(
    duration_ms: float | None, median_s: float, limit: float | None, passed: bool | None, text: str
) -> None:
    got_limit, verdict, got_passed = bench_verdict(duration_ms, median_s)
    assert (got_limit, got_passed) == (limit, passed)
    assert verdict.startswith(text)


# --------------------------------------------------------------------------- report details (Story 8.4)


def test_sm4_details_are_printed(rules: RuleTable) -> None:
    full = make_result({"early_extension": ("verified", "medium")})
    possible = make_result({"early_extension": ("possible", "low")})
    report = run_score(
        rules,
        entry(label("tuning/a.MOV", ["early_extension"]), full),
        entry(label("tuning/b.MOV", ["early_extension"]), possible),
        entry(label("tuning/c.MOV", ["early_extension"]), status="missing"),
    )
    a, b, c = report.sm4.clips
    assert a.details is not None and b.details is not None
    assert (a.details.outcome, a.details.band, a.details.measurement) == ("verified", "medium", "1% of body height")
    assert a.details.chain == ["cause", "mechanism", "fault"]
    assert a.details.key_frames == ["address", "top", "impact"]
    assert (a.details.drill, a.details.mobility) == ("Drill", "Drill")
    assert (b.details.chain, b.details.drill, b.details.mobility) == ([], None, None)
    assert c.details is None
    assert [k.present for k in c.checks] == [False] * 7  # scoring unchanged: no result, every check absent
    text = render(report)
    for needle in (
        "    fault: verified (medium)", "    measurement hip_toward_ball: 1% of body height (high)",
        "    chain: cause -> mechanism -> fault", "    key frames: address, top, impact", "    drill: Drill",
        "    mobility: Drill", "    fault: possible (low)", "    chain: none", "    drill: none", "    mobility: none",
        "- tuning/c.MOV: fault verified absent", "    no result",
    ):  # fmt: skip
        assert needle in text, needle
    assert (report.sm4.result.text, report.sm4.met) == ("1 of 3", True)


def test_sm4_details_without_fault_item_print_dashes(rules: RuleTable) -> None:
    bare = make_result().model_copy(update={"faults": [], "measurements": []})
    report = run_score(rules, entry(label("tuning/a.MOV", ["early_extension"]), bare))
    d = report.sm4.clips[0].details
    assert d is not None and (d.outcome, d.measurement, d.chain) == (None, None, [])
    text = render(report)
    assert "    fault: -" in text and "    measurement hip_toward_ball: -" in text


def test_sm6_reasons_are_printed(rules: RuleTable) -> None:
    good = make_result(reasons=[("not_dtl", "view"), ("body_out_of_frame", "framing")])
    no_reason = make_result(reasons=[])
    report = run_score(
        rules,
        entry(label("x/a.MOV", expect="rejection"), good),
        entry(label("x/b.MOV", expect="rejection"), no_reason),
        entry(label("x/c.MOV", expect="rejection"), status="missing"),
    )
    a, b, c = report.sm6.clips
    assert [(r.code, r.label, r.guide_step) for r in a.reasons] == [("not_dtl", "x", "view"),
                                                                    ("body_out_of_frame", "x", "framing")]  # fmt: skip
    assert b.reasons == [] and b.problems == ["no reason"]
    assert c.reasons == [] and c.problems == ["no result"]
    text = render(report)
    assert "- x/a.MOV: pass\n    reason not_dtl: x — view\n    reason body_out_of_frame: x — framing\n" in text
    assert "- x/b.MOV: fail: no reason\n" in text
    assert (report.sm6.result.text, report.sm6.met) == ("1 of 3", False)


def test_observation_line(rules: RuleTable) -> None:
    obs = ObservationItem(measurement_key="hip_toward_ball", template_text="t", text="Hips moved a little.", band="low")
    with_obs = make_result().model_copy(update={"observation": obs})
    report = run_score(rules, entry(label("tuning/sb.MOV", ["short_backswing"]), with_obs),
                       entry(label("tuning/c.MOV"), make_result()))  # fmt: skip
    first, second = report.clips
    assert first.observation is not None and first.observation.text == "Hips moved a little."
    assert second.observation is None
    text = render(report)
    assert "    observation: hip_toward_ball (low, unverified): Hips moved a little." in text
    assert text.count("observation:") == 1
    assert report.sm3.clips[0].passed is True  # a low observation is not a forced fit (scoring unchanged)
