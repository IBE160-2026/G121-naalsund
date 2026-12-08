"""Score the engine against the labelled test set and time it (Story 2.11, FR-6, SM-1..SM-6, NFR-1).

    labels = load_labels("eval/labels.yaml")          # strict schema, raises LabelsError
    report = run_eval("tuning", labels, rules, data_dir)
    print(render(report))

`run_eval` opens only the clips labelled with the chosen split (AD-24), runs
`analyse()` on each into a fresh temp folder (removed afterwards) and hands the
results to `score`, a pure function of labels + results that is testable without
clips. A missing clip or an engine error is listed in the report and the run
goes on; in SM-1..SM-4 and SM-6 such a clip counts as not detected / not
passed wherever it is labelled. The event figures count only clips that
produced events (missing, errored and rejected clips are left out of n).
`bench` runs `analyse()` N times on one clip and judges the median wall time
against the NFR-1 limit for the clip's duration.

This module never writes the rule file, the labels or anything in the clip
folder. Every figure is reported as counts (`x of n`).
"""

from __future__ import annotations

import re
import statistics
import tempfile
from collections.abc import Callable, Iterable, Sequence
from datetime import datetime
from pathlib import Path
from time import perf_counter
from typing import Annotated, Any, Literal

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    ValidationError,
    field_validator,
    model_validator,
)

from aicoach_engine.config import EngineConfig
from aicoach_engine.pipeline import analyse
from aicoach_engine.result import SCHEMA_VERSION, AnalysisResult, StepTiming
from aicoach_engine.rules import Band, RuleTable

__all__ = [
    "DEFAULT_LABELS_PATH",
    "BenchReport",
    "EvalEntry",
    "LabelClip",
    "Labels",
    "LabelsError",
    "Report",
    "ReportHeader",
    "bench",
    "bench_verdict",
    "decided_faults",
    "load_labels",
    "make_header",
    "render",
    "render_bench",
    "run_eval",
    "score",
]

DEFAULT_LABELS_PATH = "eval/labels.yaml"  # relative to the working directory (/app/eval/labels.yaml in the container)

Split = Literal["tuning", "evaluation"]
VIDEO_SUFFIXES = (".mov", ".mp4")
SNAKE_CASE = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$")
EVENT_NAMES = ("address", "top", "impact")
IMPACT_TOLERANCE = 1  # frames (FR-6)
TOP_TOLERANCE = 2  # frames (FR-6)
SM4_FAULT = "early_extension"
SM4_MEASUREMENT = "hip_toward_ball"
BENCH_NOTE = "Note: the app's measure adds the mock explanation step; this bench times analyse() only."


# --------------------------------------------------------------------------- labels


class LabelsError(Exception):
    """The labels file is missing, unreadable or does not match the schema."""


FrameIndex = Annotated[StrictInt, Field(ge=0)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LabelEvents(_Strict):
    address: FrameIndex
    top: FrameIndex
    impact: FrameIndex


class LabelClip(_Strict):
    """One labelled clip (mirror of the Story 2.3 schema in `tests/engine/test_labels.py`)."""

    clip_file: str = Field(min_length=1)
    split: Split
    faults: list[str]
    events: LabelEvents | None = None
    expect: Literal["rejection"] | None = None

    @field_validator("clip_file")
    @classmethod
    def _clip_file(cls, value: str) -> str:
        if "\\" in value:
            raise ValueError("clip_file must use forward slashes")
        parts = value.split("/")
        if value.startswith("/") or ":" in value or ".." in parts or "" in parts or "." in parts:
            raise ValueError("clip_file must be a plain relative path")
        if not value.lower().endswith(VIDEO_SUFFIXES):
            raise ValueError("clip_file must end in .mov or .mp4")
        return value

    @field_validator("faults")
    @classmethod
    def _faults(cls, value: list[str]) -> list[str]:
        for key in value:
            if not SNAKE_CASE.match(key):
                raise ValueError(f"fault key {key!r} is not snake_case")
        if len(set(value)) != len(value):
            raise ValueError("fault keys must not repeat")
        return value

    @model_validator(mode="after")
    def _events_required(self) -> LabelClip:
        if self.events is None and self.expect != "rejection":
            raise ValueError("events is required unless expect is 'rejection'")
        if self.expect == "rejection" and self.faults:
            raise ValueError("a clip that should be rejected carries faults: []")
        return self

    @property
    def is_clean(self) -> bool:
        return self.faults == [] and self.expect is None

    @property
    def labelled(self) -> str:
        """`clean`, `rejection` or the labelled fault keys."""
        if self.expect == "rejection":
            return "rejection"
        return ", ".join(self.faults) if self.faults else "clean"


class Labels(_Strict):
    clips: list[LabelClip]

    @model_validator(mode="after")
    def _unique(self) -> Labels:
        seen: set[str] = set()
        for clip in self.clips:
            name = clip.clip_file.lower()
            if name in seen:
                raise ValueError(f"clip_file {clip.clip_file!r} appears more than once")
            seen.add(name)
        return self


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that refuses a mapping key written twice (PyYAML keeps the last one)."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)  # type: ignore[no-untyped-call]
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r}", key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load_labels(path: str | Path) -> Labels:
    """Read and validate the labels file. Raises `LabelsError` naming the file on any problem."""
    try:
        raw = Path(path).read_bytes()
    except OSError as exc:
        raise LabelsError(f"{path}: cannot read labels file: {exc.strerror or exc}") from exc
    try:
        data = yaml.load(raw, Loader=_UniqueKeyLoader)  # noqa: S506 - a SafeLoader subclass
    except yaml.YAMLError as exc:
        raise LabelsError(f"{path}: invalid YAML: {exc}") from exc
    try:
        return Labels.model_validate(data)
    except ValidationError as exc:
        first = exc.errors(include_url=False)[0]
        where = ".".join(str(p) for p in first["loc"]) or "<root>"
        raise LabelsError(f"{path}: {where}: {first['msg']}") from None


# --------------------------------------------------------------------------- report model


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Ratio(_Model):
    hits: int
    n: int

    @property
    def text(self) -> str:
        return f"{self.hits} of {self.n}"


class ReportHeader(_Model):
    split: Split
    date: str  # ISO 8601, local time
    rules_hash: str
    pose_backend: str
    event_detector: str
    schema_version: int
    clip_count: int  # labelled clips of the split


class FaultOutcome(_Model):
    key: str
    outcome: str
    band: Band | None


class EventErrors(_Model):
    """Detected minus labelled frame index, per event (None: not labelled or not detected)."""

    address: int | None = None
    top: int | None = None
    impact: int | None = None


class ObservationRow(_Model):
    """The clip's observation as the report prints it (always band low: unverified)."""

    measurement_key: str
    band: str
    text: str


class ClipRow(_Model):
    clip_file: str
    labelled: str
    status: Literal["ok", "missing", "error"]
    faults: list[FaultOutcome]
    main_finding: str | None
    event_errors: EventErrors | None
    observation: ObservationRow | None = None


class ClipError(_Model):
    clip_file: str
    message: str


class EventsSection(_Model):
    within_tolerance: Ratio  # |impact| <= 1 and |top| <= 2
    address_n: int  # clips in the address figures (labelled address 0 left out)
    address_median_abs: float | None
    address_max_abs: int | None


class SM1Fault(_Model):
    fault: str
    result: Ratio  # verified of labelled
    met: bool
    note: str | None


class SM1(_Model):
    faults: list[SM1Fault]
    met: bool


class SM2(_Model):
    result: Ratio
    met: bool
    note: str | None


class SM3Clip(_Model):
    clip_file: str
    labelled: str
    passed: bool
    offending: list[str]  # decided faults verified on the clip, a non-low observation, or "no result"


class SM3(_Model):
    clips: list[SM3Clip]
    result: Ratio
    met: bool
    note: str | None


class SM4Check(_Model):
    name: str
    present: bool


class SM4Details(_Model):
    """What the engine produced for the early-extension fault on one clip (printed, not scored)."""

    outcome: str | None  # None: the result has no early-extension item
    band: Band | None
    measurement: str | None  # the measurement's display text, e.g. "9% of body height"
    measurement_band: Band | None
    chain: list[str]  # chain link labels, cause first
    key_frames: list[str]  # key-frame events in the result
    drill: str | None
    mobility: str | None


class SM4Clip(_Model):
    clip_file: str
    checks: list[SM4Check]
    complete: bool
    details: SM4Details | None = None  # None: no result (missing or errored clip)


class SM4(_Model):
    clips: list[SM4Clip]
    result: Ratio
    met: bool
    note: str


class SM5Band(_Model):
    band: Band
    result: Ratio  # correct of verified with this band


class SM5(_Model):
    bands: list[SM5Band]
    verdict: Literal["pass", "fail", "counts only", "no clips"]


class SM6Reason(_Model):
    code: str
    label: str
    guide_step: str


class SM6Clip(_Model):
    clip_file: str
    passed: bool
    problems: list[str]
    reasons: list[SM6Reason] = Field(default_factory=list)


class SM6(_Model):
    clips: list[SM6Clip]
    result: Ratio
    met: bool
    note: str | None


class Report(_Model):
    header: ReportHeader
    clips: list[ClipRow]
    missing: list[str]
    errors: list[ClipError]
    events: EventsSection
    sm1: SM1
    sm2: SM2
    sm3: SM3
    sm4: SM4
    sm5: SM5
    sm6: SM6

    @property
    def complete(self) -> bool:
        return not self.missing and not self.errors


class EvalEntry(_Model):
    """One labelled clip and what the run produced for it (`result` is None when missing or errored)."""

    label: LabelClip
    status: Literal["ok", "missing", "error"] = "ok"
    result: AnalysisResult | None = None
    error: str | None = None


# --------------------------------------------------------------------------- scoring (pure)


def decided_faults(rules: RuleTable) -> list[str]:
    """The faults the engine decides (active + possible_only), in rule order."""
    return [key for key, fault in rules.faults.items() if fault.status in ("active", "possible_only")]


def make_header(split: Split, rules: RuleTable, clip_count: int, config: EngineConfig | None = None) -> ReportHeader:
    config = EngineConfig.from_env() if config is None else config
    return ReportHeader(
        split=split,
        date=datetime.now().astimezone().isoformat(timespec="seconds"),
        rules_hash=rules.rules_hash,
        pose_backend=config.pose_backend,
        event_detector=config.event_detector,
        schema_version=SCHEMA_VERSION,
        clip_count=clip_count,
    )


def _verified(result: AnalysisResult | None, key: str) -> bool:
    return result is not None and any(f.key == key and f.outcome == "verified" for f in result.faults)


def _event_errors(entry: EvalEntry) -> EventErrors | None:
    labelled = entry.label.events
    if labelled is None or entry.result is None:
        return None
    detected = {e.event: e.frame_index for e in entry.result.events}
    return EventErrors(
        **{name: detected[name] - getattr(labelled, name) for name in EVENT_NAMES if name in detected}
    )


def _clip_row(entry: EvalEntry, decided: Sequence[str]) -> ClipRow:
    result = entry.result
    faults: list[FaultOutcome] = []
    if result is not None:
        by_key = {f.key: f for f in result.faults}
        faults = [FaultOutcome(key=k, outcome=by_key[k].outcome, band=by_key[k].band) for k in decided if k in by_key]
    return ClipRow(
        clip_file=entry.label.clip_file,
        labelled=entry.label.labelled,
        status=entry.status,
        faults=faults,
        main_finding=result.main_finding if result is not None else None,
        event_errors=_event_errors(entry),
        observation=_observation(result),
    )


def _observation(result: AnalysisResult | None) -> ObservationRow | None:
    obs = result.observation if result is not None else None
    if obs is None:
        return None
    return ObservationRow(measurement_key=obs.measurement_key, band=obs.band, text=obs.text)


def _sm4_details(result: AnalysisResult | None) -> SM4Details | None:
    if result is None:
        return None
    fault = next((f for f in result.faults if f.key == SM4_FAULT), None)
    measurement = next((m for m in result.measurements if m.key == SM4_MEASUREMENT), None)
    return SM4Details(
        outcome=fault.outcome if fault is not None else None,
        band=fault.band if fault is not None else None,
        measurement=measurement.display if measurement is not None else None,
        measurement_band=measurement.band if measurement is not None else None,
        chain=[link.label for link in fault.chain] if fault is not None else [],
        key_frames=[k.event for k in result.key_frames],
        drill=fault.drill.name if fault is not None and fault.drill is not None else None,
        mobility=fault.mobility.name if fault is not None and fault.mobility is not None else None,
    )


def _events(entries: Sequence[EvalEntry]) -> EventsSection:
    hits = n = 0
    address_abs: list[int] = []
    for entry in entries:
        errors = _event_errors(entry)
        if errors is None or errors.top is None or errors.impact is None or errors.address is None:
            continue  # not labelled with events, or no events produced
        n += 1
        if abs(errors.impact) <= IMPACT_TOLERANCE and abs(errors.top) <= TOP_TOLERANCE:
            hits += 1
        assert entry.label.events is not None
        if entry.label.events.address != 0:  # address 0 = takeaway before clip start
            address_abs.append(abs(errors.address))
    return EventsSection(
        within_tolerance=Ratio(hits=hits, n=n),
        address_n=len(address_abs),
        address_median_abs=float(statistics.median(address_abs)) if address_abs else None,
        address_max_abs=max(address_abs) if address_abs else None,
    )


def _two_thirds(hits: int, n: int) -> bool:
    return hits * 3 >= n * 2


def _sm1(entries: Sequence[EvalEntry], decided: Sequence[str]) -> SM1:
    rows: list[SM1Fault] = []
    for key in decided:
        labelled = [e for e in entries if key in e.label.faults]
        verified = sum(_verified(e.result, key) for e in labelled)  # possible never counts (FR-9)
        n = len(labelled)
        note = "no clips" if n == 0 else "fewer than 3 clips" if n < 3 else None
        rows.append(SM1Fault(fault=key, result=Ratio(hits=verified, n=n), met=n >= 3 and _two_thirds(verified, n),
                             note=note))  # fmt: skip
    return SM1(faults=rows, met=bool(rows) and all(r.met for r in rows))


def _sm2(entries: Sequence[EvalEntry]) -> SM2:
    clean = [e for e in entries if e.label.is_clean]
    hits = sum(e.result is not None and e.result.main_finding == "no_fault" for e in clean)
    n = len(clean)
    note = "no clips" if n == 0 else "fewer than 3 clips" if n < 3 else None
    return SM2(result=Ratio(hits=hits, n=n), met=n >= 3 and _two_thirds(hits, n), note=note)


def _sm3(entries: Sequence[EvalEntry], decided: Sequence[str]) -> SM3:
    rows: list[SM3Clip] = []
    for e in entries:
        lab = e.label
        if not lab.faults or lab.expect is not None or any(k in decided for k in lab.faults):
            continue
        offending: list[str]
        if e.result is None:
            offending = ["no result"]
        else:
            offending = [k for k in decided if _verified(e.result, k)]
            if e.result.observation is not None and e.result.observation.band != "low":
                offending.append(f"observation band {e.result.observation.band}")
        rows.append(SM3Clip(clip_file=lab.clip_file, labelled=lab.labelled, passed=not offending, offending=offending))
    n = len(rows)
    passed = sum(r.passed for r in rows)
    note = "no clips" if n == 0 else "fewer than 2 clips" if n < 2 else None
    return SM3(clips=rows, result=Ratio(hits=passed, n=n), met=n >= 2 and passed == n, note=note)


def _sm4(entries: Sequence[EvalEntry], rules: RuleTable) -> SM4:
    rule = rules.faults.get(SM4_FAULT)
    rows: list[SM4Clip] = []
    for e in entries:
        if SM4_FAULT not in e.label.faults:
            continue
        result = e.result
        fault = next((f for f in result.faults if f.key == SM4_FAULT), None) if result is not None else None
        frames = {k.event for k in result.key_frames} if result is not None else set()
        wanted = set(rule.key_frames) if rule is not None else set()
        checks = [
            SM4Check(name="fault verified", present=fault is not None and fault.outcome == "verified"),
            SM4Check(name=f"measurement {SM4_MEASUREMENT}",
                     present=result is not None and any(m.key == SM4_MEASUREMENT for m in result.measurements)),
            SM4Check(name="fault band", present=fault is not None and fault.band is not None),
            SM4Check(name="chain (3 links)", present=fault is not None and len(fault.chain) == 3),
            SM4Check(name="key frames", present=bool(wanted) and wanted <= frames),
            SM4Check(name="drill", present=fault is not None and fault.drill is not None),
            SM4Check(name="mobility", present=fault is not None and fault.mobility is not None),
        ]  # fmt: skip
        rows.append(SM4Clip(clip_file=e.label.clip_file, checks=checks, complete=all(c.present for c in checks),
                            details=_sm4_details(result)))  # fmt: skip
    complete = sum(r.complete for r in rows)
    note = "explanation is filled by the app (Epic 4), not the engine"
    if not rows:
        note = "no clips; " + note
    return SM4(clips=rows, result=Ratio(hits=complete, n=len(rows)), met=complete >= 1, note=note)


def _sm5(entries: Sequence[EvalEntry], decided: Sequence[str]) -> SM5:
    counts: dict[str, list[int]] = {"high": [0, 0], "medium": [0, 0], "low": [0, 0]}
    for e in entries:
        if e.result is None:
            continue
        for f in e.result.faults:
            if f.key in decided and f.outcome == "verified" and f.band is not None:
                counts[f.band][1] += 1
                counts[f.band][0] += f.key in e.label.faults
    bands = [SM5Band(band=b, result=Ratio(hits=c[0], n=c[1])) for b, c in counts.items()]  # type: ignore[arg-type]
    (hc, hn), (lc, ln) = counts["high"], counts["low"]
    verdict: Literal["pass", "fail", "counts only", "no clips"]
    if sum(c[1] for c in counts.values()) == 0:
        verdict = "no clips"
    elif hn >= 3 and ln >= 3:
        verdict = "pass" if hc * ln > lc * hn else "fail"  # high rate > low rate, in integers
    else:
        verdict = "counts only"
    return SM5(bands=bands, verdict=verdict)


def _sm6(entries: Sequence[EvalEntry]) -> SM6:
    rows: list[SM6Clip] = []
    for e in entries:
        if e.label.expect != "rejection":
            continue
        problems: list[str] = []
        r = e.result
        if r is None:
            problems.append("no result")
        else:
            if r.main_finding != "cannot_analyse":
                problems.append(f"main_finding is {r.main_finding!r}, not 'cannot_analyse'")
            if not r.reasons:
                problems.append("no reason")
            if any(not reason.guide_step.strip() for reason in r.reasons):
                problems.append("a reason has no guide step")
            problems += [f"fault {f.key} is {f.outcome}" for f in r.faults if f.outcome != "absent"]
        reasons = [SM6Reason(code=x.code, label=x.label, guide_step=x.guide_step) for x in r.reasons] if r else []
        rows.append(SM6Clip(clip_file=e.label.clip_file, passed=not problems, problems=problems, reasons=reasons))
    n = len(rows)
    passed = sum(r.passed for r in rows)
    return SM6(clips=rows, result=Ratio(hits=passed, n=n), met=n >= 1 and passed == n,
               note="no clips" if n == 0 else None)  # fmt: skip


def score(split: Split, entries: Sequence[EvalEntry], rules: RuleTable, header: ReportHeader) -> Report:
    """Score one split's results against its labels. Pure: no I/O, no clock."""
    entries = [e for e in entries if e.label.split == split]
    decided = decided_faults(rules)
    return Report(
        header=header,
        clips=[_clip_row(e, decided) for e in entries],
        missing=[e.label.clip_file for e in entries if e.status == "missing"],
        errors=[ClipError(clip_file=e.label.clip_file, message=e.error or "error") for e in entries
                if e.status == "error"],  # fmt: skip
        events=_events(entries),
        sm1=_sm1(entries, decided),
        sm2=_sm2(entries),
        sm3=_sm3(entries, decided),
        sm4=_sm4(entries, rules),
        sm5=_sm5(entries, decided),
        sm6=_sm6(entries),
    )


# --------------------------------------------------------------------------- running


def run_eval(
    split: Split,
    labels: Labels,
    rules: RuleTable,
    data_dir: str | Path,
    *,
    on_clip: Callable[[str], None] | None = None,
) -> Report:
    """Run `analyse()` on every clip labelled `split` and score the results.

    Clips of the other split are never opened. Each clip gets a fresh temp
    output folder that is removed afterwards.
    """
    chosen = [c for c in labels.clips if c.split == split]
    header = make_header(split, rules, len(chosen))
    base = Path(data_dir)
    entries: list[EvalEntry] = []
    for label in chosen:
        if on_clip is not None:
            on_clip(label.clip_file)
        path = base / label.clip_file
        if not path.is_file():
            entries.append(EvalEntry(label=label, status="missing"))
            continue
        try:
            with tempfile.TemporaryDirectory(prefix="aicoach-eval-", ignore_cleanup_errors=True) as out:
                result = analyse(path, rules, out)
        except Exception as exc:  # noqa: BLE001 - one clip's error is reported, the run goes on
            entries.append(EvalEntry(label=label, status="error", error=str(exc) or type(exc).__name__))
            continue
        entries.append(EvalEntry(label=label, result=result))
    return score(split, entries, rules, header)


# --------------------------------------------------------------------------- text report


def _met(met: bool) -> str:
    return "met" if met else "not met"


def _signed(value: int | None) -> str:
    return "-" if value is None else f"{value:+d}"


def render(report: Report) -> str:
    h = report.header
    lines = [
        f"AIcoach evaluation report: split {h.split}",
        f"Date: {h.date}",
        f"Rules hash: {h.rules_hash}",
        f"Pose backend: {h.pose_backend}",
        f"EVENT_DETECTOR: {h.event_detector}",
        f"Schema version: {h.schema_version}",
        f"Clips: {h.clip_count}",
        "",
        "Per clip (event errors in frames, detected - labelled)",
    ]
    for row in report.clips:
        lines.append(f"- {row.clip_file}")
        lines.append(f"    labelled: {row.labelled}")
        if row.status != "ok":
            lines.append(f"    status: {row.status}")
            continue
        faults = ", ".join(f"{f.key} {f.outcome}" + (f" ({f.band})" if f.band else "") for f in row.faults)
        lines.append(f"    faults: {faults or '-'}")
        lines.append(f"    main_finding: {row.main_finding}")
        ev = row.event_errors
        if ev is None:
            lines.append("    events: -")
        else:
            lines.append(f"    events: address {_signed(ev.address)}, top {_signed(ev.top)}, impact {_signed(ev.impact)}")
        if row.observation is not None:
            o = row.observation
            lines.append(f"    observation: {o.measurement_key} ({o.band}, unverified): {o.text}")
    lines += ["", "Missing"]
    lines += [f"- {m}" for m in report.missing] or ["- none"]
    lines += ["", "Errors"]
    lines += [f"- {e.clip_file}: {e.message}" for e in report.errors] or ["- none"]

    ev = report.events
    lines += [
        "",
        "Events (FR-6)",
        f"- impact within ±{IMPACT_TOLERANCE} and top within ±{TOP_TOLERANCE} frames: {ev.within_tolerance.text} clips with detected events"
        + (" (no clips)" if ev.within_tolerance.n == 0 else ""),
    ]
    if ev.address_n:
        lines.append(f"- address (described only, {ev.address_n} clips, labelled address 0 left out): "
                     f"median |error| {ev.address_median_abs:g}, max |error| {ev.address_max_abs}")  # fmt: skip
    else:
        lines.append("- address (described only): no clips")

    lines += ["", f"SM-1 detection (verified of labelled; possible does not count): {_met(report.sm1.met)}"]
    for f in report.sm1.faults:
        note = f", {f.note}" if f.note else ""
        lines.append(f"- {f.fault}: {f.result.text}, {_met(f.met)}{note}")

    s2 = report.sm2
    lines += ["", f"SM-2 clean clips with main_finding no_fault: {s2.result.text}, {_met(s2.met)}"
              + (f" ({s2.note})" if s2.note else "")]  # fmt: skip

    s3 = report.sm3
    lines += ["", f"SM-3 no forced fit (faults outside the decided ones): {s3.result.text} clean, {_met(s3.met)}"
              + (f" ({s3.note})" if s3.note else "")]  # fmt: skip
    for c in s3.clips:
        lines.append(f"- {c.clip_file} ({c.labelled}): " + ("pass" if c.passed else "fail: " + ", ".join(c.offending)))

    s4 = report.sm4
    lines += ["", f"SM-4 complete early-extension result: {s4.result.text} complete, {_met(s4.met)}"]
    for c in s4.clips:
        checks = ", ".join(f"{k.name} {'present' if k.present else 'absent'}" for k in c.checks)
        lines.append(f"- {c.clip_file}: {checks}")
        lines += _sm4_detail_lines(c.details)
    lines.append(f"  Note: {s4.note}.")

    s5 = report.sm5
    lines += ["", f"SM-5 band calibration (correct of verified): {s5.verdict}"]
    lines += [f"- {b.band}: {b.result.text}" for b in s5.bands]

    s6 = report.sm6
    lines += ["", f"SM-6 rejections: {s6.result.text} pass, {_met(s6.met)}" + (f" ({s6.note})" if s6.note else "")]
    for c in s6.clips:
        lines.append(f"- {c.clip_file}: " + ("pass" if c.passed else "fail: " + "; ".join(c.problems)))
        lines += [f"    reason {x.code}: {x.label} \u2014 {x.guide_step}" for x in c.reasons]
    return "\n".join(lines) + "\n"


def _sm4_detail_lines(d: SM4Details | None) -> list[str]:
    if d is None:
        return ["    no result"]
    fault = "-" if d.outcome is None else d.outcome + (f" ({d.band})" if d.band else "")
    measurement = "-" if d.measurement is None else f"{d.measurement} ({d.measurement_band})"
    return [
        f"    fault: {fault}",
        f"    measurement {SM4_MEASUREMENT}: {measurement}",
        f"    chain: {' -> '.join(d.chain) or 'none'}",
        f"    key frames: {', '.join(d.key_frames) or 'none'}",
        f"    drill: {d.drill or 'none'}",
        f"    mobility: {d.mobility or 'none'}",
    ]


# --------------------------------------------------------------------------- bench


class BenchRun(_Model):
    wall_s: float
    step_timings: list[StepTiming]


class BenchReport(_Model):
    clip: str
    runs: list[BenchRun]
    median_s: float
    duration_ms: float | None
    limit_s: float | None
    verdict: str
    passed: bool | None


def bench_verdict(duration_ms: float | None, median_s: float) -> tuple[float | None, str, bool | None]:
    """The NFR-1 limit for a clip, the verdict text and pass/fail (None: no verdict).

    `duration_ms` None means the clip was rejected or undecodable.
    """
    if duration_ms is None:
        return None, "no verdict (rejected)", None
    if duration_ms <= 10_000:
        limit = 120.0
    elif duration_ms <= 15_000:
        limit = 180.0
    else:
        return None, "no NFR-1 limit (clip longer than 15 s)", None
    passed = median_s <= limit
    return limit, f"{'pass' if passed else 'fail'} (median {median_s:.2f} s, limit {limit:g} s)", passed


def bench(clip: str | Path, rules: RuleTable, runs: int) -> BenchReport:
    """Run `analyse()` `runs` times on one clip, each into a fresh temp folder. Engine errors propagate."""
    if runs < 1:
        raise ValueError("runs must be at least 1")
    done: list[BenchRun] = []
    last: AnalysisResult | None = None
    for _ in range(runs):
        with tempfile.TemporaryDirectory(prefix="aicoach-bench-", ignore_cleanup_errors=True) as out:
            started = perf_counter()
            last = analyse(clip, rules, out)
            wall = perf_counter() - started
        done.append(BenchRun(wall_s=round(wall, 3), step_timings=list(last.step_timings)))
    assert last is not None
    median_s = round(statistics.median(r.wall_s for r in done), 3)
    rejected = last.clip is None or last.main_finding == "cannot_analyse"
    duration = None if rejected or last.clip is None else last.clip.duration_ms
    limit, verdict, passed = bench_verdict(duration, median_s)
    return BenchReport(clip=str(clip), runs=done, median_s=median_s, duration_ms=duration, limit_s=limit,
                       verdict=verdict, passed=passed)  # fmt: skip


def _timings(timings: Iterable[StepTiming]) -> str:
    return ", ".join(f"{t.step} {t.ms / 1000:.2f} s" for t in timings) or "no step timings"


def render_bench(report: BenchReport) -> str:
    lines = [f"Bench: {report.clip}"]
    for i, run in enumerate(report.runs, start=1):
        lines.append(f"Run {i}: {run.wall_s:.2f} s ({_timings(run.step_timings)})")
    lines.append(f"Median: {report.median_s:.2f} s over {len(report.runs)} runs")
    if report.duration_ms is not None:
        lines.append(f"Clip duration: {report.duration_ms / 1000:.2f} s")
    lines.append(f"NFR-1 verdict: {report.verdict}")
    lines.append(BENCH_NOTE)
    return "\n".join(lines) + "\n"
