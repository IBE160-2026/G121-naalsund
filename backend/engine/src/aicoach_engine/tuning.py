"""Threshold tuning on the tuning split only (Story 2.12, OQ3, AD-24).

    cache = PoseCache(resolve_cache_dir(None), EngineConfig.from_env())
    report = run_tune("tuning", labels, rules, data_dir, cache)
    print(render(report))

The tool never reads the evaluation split: `run_tune` refuses any split but
`tuning` with `EvaluationSplitError` before it looks at a label or a clip, and
re-checks every entry it is about to open. It never writes the rule file, the
labels or anything in the clip folder; a human (or agent) edits the rule
table by the selection rule printed with each grid.

Each clip runs the same code path as `analyse()`: `pipeline.window_pose`
(ingest, coarse pass, clip checks, full-rate window pose), then `smooth`, the
event detector, `measure_detailed` and `decide`. The expensive part, the
unsmoothed window track, is kept in a pose cache outside the repository (one
`.npz` file per clip, no pickle), keyed by the clip bytes, the pose backend,
the model SHA-256 from the manifest, the platform, `POSE_LONG_SIDE`,
`CACHE_VERSION` and the rule table's fps limits (`confidence.reject_below`,
`confidence.high_min`, the only rule values the clip checks read; threshold
edits still hit the cache). A hit never runs pose; a corrupt entry is
recomputed and overwritten. A rejected clip is cached with its reason codes.

Grid and selection rule (per fault): the candidates are the current `fault`
value, every midpoint between consecutive distinct measured values and one
value past each extreme by a tenth of the value range, rounded to 3 decimals
(`body_height_ratio`) or 0.1 (`deg`). For each candidate: `detected` (clips
labelled with the fault strictly past it), `FP clean` (clean clips past it),
`FP outside` (clips labelled only with other faults past it) and
`score = detected - (FP clean + FP outside)`. The chosen value has the highest
score; ties go to the current value if it is tied, else to the candidate with
the fewest verified verdicts on all measured clips (then the highest value for
`above`, the lowest for `below`).
"""

from __future__ import annotations

import hashlib
import io
import os
import platform
import statistics
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np

from aicoach_engine.confidence import margin
from aicoach_engine.config import EngineConfig
from aicoach_engine.decide import decide
from aicoach_engine.evaluation import LabelClip, Labels, ReportHeader, make_header
from aicoach_engine.events import DetectedEvent, create_event_detector
from aicoach_engine.formatting import format_display
from aicoach_engine.measures import MEASURES, measure_detailed, swing_for
from aicoach_engine.models import DEFAULT_MANIFEST, manifest_sha256
from aicoach_engine.pipeline import POSE_LONG_SIDE, window_pose
from aicoach_engine.pose import PixelTrack, smooth
from aicoach_engine.result import MeasurementUnit
from aicoach_engine.rules import Band, Direction, Fault, RuleTable, outcome

__all__ = [
    "BACKEND_MODELS",
    "CACHE_DIRNAME",
    "CACHE_ENV",
    "CACHE_VERSION",
    "REFUSAL",
    "Candidate",
    "ClipPose",
    "ClipRun",
    "EvaluationSplitError",
    "FaultSection",
    "PoseCache",
    "TuneError",
    "TuneReport",
    "candidates",
    "check_cache_dir",
    "choose",
    "grid",
    "inside_git_tree",
    "measure_clip",
    "render",
    "resolve_cache_dir",
    "run_tune",
    "select_clips",
]

REFUSAL = "Tuning tools never read the evaluation split (AD-24)"
TUNING_SPLIT = "tuning"
CACHE_VERSION = 1  # bump when the stored track or the code that produces it changes
CACHE_ENV = "POSE_CACHE_DIR"
CACHE_DIRNAME = "aicoach-pose-cache"
# The manifest entries each pose backend loads (adapters.mediapipe_pose.MODEL_NAME,
# adapters.rtmpose.POSE_MODEL / DETECTOR_MODEL); named here so this module never
# imports an adapter (and so never a pose library).
BACKEND_MODELS: dict[str, tuple[str, ...]] = {
    "mediapipe": ("pose_landmarker_full",),
    "rtmpose": ("rtmpose_m", "yolox_m_humanart"),
}
EVENT_NAMES = ("address", "top", "impact")
_UNITS: dict[str, MeasurementUnit] = {"body_height_ratio": "body_height_ratio", "degrees": "deg"}
_STEP = {"body_height_ratio": 0.001, "degrees": 0.1}
_DECIMALS = {"body_height_ratio": 3, "degrees": 1}
SELECTION_RULE = (
    "Selection rule: chosen = highest score; ties -> the current value if tied, else the candidate "
    "with the fewest verified verdicts on all measured clips (then the highest value for 'above', "
    "the lowest for 'below')."
)


class TuneError(Exception):
    """The tune run cannot start (exit 2): bad cache folder, unknown fault, ..."""


class EvaluationSplitError(TuneError):
    """A tuning tool was asked to read the evaluation split (AD-24)."""

    def __init__(self) -> None:
        super().__init__(REFUSAL)


# --------------------------------------------------------------------------- cache folder


def resolve_cache_dir(flag: str | None, env: Mapping[str, str] | None = None) -> Path:
    """`--cache`, else `POSE_CACHE_DIR`, else `<temp>/aicoach-pose-cache`; resolved to an absolute path."""
    env = os.environ if env is None else env
    chosen = (flag or "").strip() or (env.get(CACHE_ENV) or "").strip()
    path = Path(chosen) if chosen else Path(tempfile.gettempdir()) / CACHE_DIRNAME
    return path.resolve()


def inside_git_tree(path: str | Path) -> bool:
    """True when `path` or any ancestor holds a `.git` entry (a Git working tree)."""
    resolved = Path(path).resolve()
    return any((p / ".git").exists() for p in (resolved, *resolved.parents))


def check_cache_dir(path: str | Path) -> Path:
    """Refuse a cache folder inside a Git working tree, else create it. Raises `TuneError`."""
    resolved = Path(path).resolve()
    if inside_git_tree(resolved):
        raise TuneError(f"refusing a pose cache inside a Git working tree: {resolved} (clips never enter Git)")
    try:
        resolved.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise TuneError(f"cannot create the pose cache folder {resolved}: {exc.strerror or exc}") from exc
    return resolved


# --------------------------------------------------------------------------- pose cache


@dataclass(frozen=True)
class ClipPose:
    """The ingest outcome needed downstream and the unsmoothed full-rate window track."""

    fps: float  # the clip's fps (0 when undecodable)
    width: int  # upright probe width (0 when undecodable)
    height: int
    reasons: tuple[str, ...]  # rejection reason codes, in check order; empty when the clip was read
    raw_track: PixelTrack | None  # None exactly when `reasons` is non-empty


def file_sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compute_clip_pose(clip: str | Path, rules: RuleTable, config: EngineConfig) -> ClipPose:
    """Run `pipeline.window_pose` (the code path of `analyse()`) and keep what tune needs."""
    window = window_pose(clip, rules, config)
    probe = window.probe
    return ClipPose(
        fps=float(probe.fps) if probe is not None else 0.0,
        width=probe.width if probe is not None else 0,
        height=probe.height if probe is not None else 0,
        reasons=tuple(r.code for r in window.reasons),
        raw_track=window.raw_track,
    )


class PoseCache:
    """One `.npz` file per clip under `directory` (no pickle)."""

    def __init__(self, directory: str | Path, config: EngineConfig, manifest: str | Path = DEFAULT_MANIFEST) -> None:
        self.directory = Path(directory)
        self.config = config
        names = BACKEND_MODELS.get(config.pose_backend)
        if names is None:
            raise TuneError(f"no model list for pose backend {config.pose_backend!r}")
        # raises ModelFileError when the manifest does not list the backend's models
        self.model_shas = tuple(manifest_sha256(name, manifest) for name in names)
        self.compute: Callable[[str | Path, RuleTable, EngineConfig], ClipPose] = compute_clip_pose

    def key(self, clip_sha: str, rules: RuleTable | None = None) -> str:
        """The cache key; with `rules`, also the fps limits the clip checks read (not the thresholds)."""
        parts = [
            f"cache_version={CACHE_VERSION}",
            f"clip={clip_sha}",
            f"pose_backend={self.config.pose_backend}",
            "models=" + ",".join(self.model_shas),
            f"platform={sys.platform}/{platform.machine()}",
            f"pose_long_side={POSE_LONG_SIDE}",
        ]
        if rules is not None:
            c = rules.confidence
            parts.append(f"fps_limits={c.reject_below!r}/{c.high_min!r}")
        return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()

    def path(self, key: str) -> Path:
        return self.directory / f"{key}.npz"

    def get(self, clip: str | Path, rules: RuleTable) -> tuple[ClipPose, bool]:
        """The clip's pose, from the cache if a valid entry exists; (pose, hit)."""
        key = self.key(file_sha256(clip), rules)
        path = self.path(key)
        cached = _load(path, key)
        if cached is not None:
            return cached, True
        pose = self.compute(clip, rules, self.config)
        _store(path, key, pose)
        return pose, False


def _store(path: Path, key: str, pose: ClipPose) -> None:
    track = pose.raw_track
    arrays: dict[str, np.ndarray] = {
        "version": np.array(CACHE_VERSION, dtype=np.int64),
        "key": np.array(key),
        "fps": np.array(pose.fps, dtype=np.float64),
        "size": np.array([pose.width, pose.height], dtype=np.int64),
        "reasons": np.array(list(pose.reasons), dtype=np.str_).reshape(len(pose.reasons)),
        "has_track": np.array(track is not None),
    }
    if track is not None:
        arrays |= {
            "xy": track.xy,
            "visibility": track.visibility,
            "frame_index": track.frame_index,
            "t_ms": track.t_ms,
            "track_fps": np.array(track.fps, dtype=np.float64),
        }
    buffer = io.BytesIO()
    np.savez(buffer, **arrays)  # plain numeric / unicode arrays: no pickle
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    tmp.write_bytes(buffer.getvalue())
    os.replace(tmp, path)


def _load(path: Path, key: str) -> ClipPose | None:
    """The cached pose, or None when there is no entry or it is unreadable, stale or corrupt."""
    if not path.is_file():
        return None
    try:
        with np.load(path, allow_pickle=False) as z:
            if int(z["version"]) != CACHE_VERSION or str(z["key"]) != key:
                return None
            width, height = (int(v) for v in z["size"])
            reasons = tuple(str(r) for r in z["reasons"])
            track: PixelTrack | None = None
            if bool(z["has_track"]):
                track = PixelTrack(
                    xy=np.asarray(z["xy"], dtype=np.float64),
                    visibility=np.asarray(z["visibility"], dtype=np.float64),
                    frame_index=np.asarray(z["frame_index"], dtype=np.int64),
                    t_ms=np.asarray(z["t_ms"], dtype=np.float64),
                    fps=float(z["track_fps"]),
                )
                n = track.xy.shape[0]
                if track.visibility.shape[0] != n or track.frame_index.shape != (n,) or track.t_ms.shape != (n,):
                    return None
            if (track is None) == (not reasons):
                return None  # a track exactly when the clip was not rejected
            return ClipPose(fps=float(z["fps"]), width=width, height=height, reasons=reasons, raw_track=track)
    except Exception:  # noqa: BLE001 - any unreadable entry is recomputed and overwritten
        return None


# --------------------------------------------------------------------------- one clip


@dataclass(frozen=True)
class FaultValue:
    """One fault's measurement on one clip, with the raw band inputs."""

    value: float
    display: str
    outcome: str  # verified / possible / absent (reserve: the threshold outcome, reference only)
    band: Band
    visibility: float  # mean visibility of the measurement's joints over its key frames
    margin: float  # confidence.margin at the current thresholds
    clarity: float  # the lowest clarity of the fault's key-frame events


@dataclass
class ClipRun:
    label: LabelClip
    status: Literal["ok", "rejected", "missing", "error"] = "ok"
    reasons: list[str] = field(default_factory=list)
    error: str | None = None
    cache_hit: bool | None = None
    detected: dict[str, int] = field(default_factory=dict)  # event -> frame index
    impact_lag_ms: float | None = None  # labelled - detected
    faults: dict[str, FaultValue] = field(default_factory=dict)


def _t_at(track: PixelTrack, frame_index: int, fallback_from: tuple[int, float], fps: float) -> float:
    rows = np.flatnonzero(track.frame_index == frame_index)
    if rows.size:
        return float(track.t_ms[rows[0]])
    ref_index, ref_t = fallback_from
    return ref_t + (frame_index - ref_index) * 1000.0 / fps


def measure_clip(label: LabelClip, pose: ClipPose, rules: RuleTable, config: EngineConfig) -> ClipRun:
    """Smooth, detect events, measure and decide one clip (the analyse() steps after pose).

    Engine errors (e.g. `MeasurementError`) propagate; the caller lists them.
    """
    run = ClipRun(label=label)
    if pose.raw_track is None:
        run.status, run.reasons = "rejected", list(pose.reasons)
        return run
    track = smooth(pose.raw_track)
    events = create_event_detector(config).detect(track)
    if events is None:
        run.status, run.reasons = "rejected", ["no_swing"]
        return run
    run.detected = {e.event: e.frame_index for e in events}
    by_event = {e.event: e for e in events}
    if label.events is not None:
        impact = by_event["impact"]
        labelled_t = _t_at(track, label.events.impact, (impact.frame_index, impact.t_ms), pose.fps)
        run.impact_lag_ms = labelled_t - impact.t_ms

    detailed = measure_detailed(track, events, rules, pose.fps)
    measurements = [item for item, _ in detailed]
    decision = decide(measurements, {item.key: parts for item, parts in detailed}, rules, pose.fps, [])
    decided = {f.key: f.outcome for f in decision.faults}
    swing = swing_for(track, events)
    items = {item.key: item for item in measurements}
    for key, fault in rules.faults.items():
        item = items[fault.measurement.key]
        measured = MEASURES[fault.measurement.key](swing, fault.key_frames)
        run.faults[key] = FaultValue(
            value=item.value,
            display=item.display,
            outcome=decided.get(key, outcome(item.value, fault)),
            band=item.band,
            visibility=float(measured.visibility),
            margin=float(margin(item.value, fault)),
            clarity=_clarity(events, fault),
        )
    return run


def _clarity(events: Sequence[DetectedEvent], fault: Fault) -> float:
    return min(e.clarity for e in events if e.event in fault.key_frames)


# --------------------------------------------------------------------------- grid


def _past(value: float, threshold: float, direction: Direction) -> bool:
    return value > threshold if direction == "above" else value < threshold


def _round(value: float, unit: str) -> float:
    return round(value, _DECIMALS[unit]) + 0.0  # + 0.0: no "-0.0"


def candidates(values: Sequence[float], current: float, unit: str) -> list[float]:
    """The current value, every midpoint between consecutive distinct values and one past each extreme."""
    out = {_round(current, unit)}
    distinct = sorted(set(values))
    if distinct:
        for a, b in zip(distinct[:-1], distinct[1:], strict=True):
            out.add(_round((a + b) / 2.0, unit))
        spread = distinct[-1] - distinct[0]
        step = spread / 10.0 if spread > 0 else max(abs(distinct[0]) / 10.0, _STEP[unit])
        out.add(_round(distinct[0] - step, unit))
        out.add(_round(distinct[-1] + step, unit))
    return sorted(out)


@dataclass(frozen=True)
class Candidate:
    value: float
    detected: int
    fp_clean: int
    fp_outside: int
    verdicts: int  # verified verdicts on every measured clip
    current: bool = False
    chosen: bool = False

    @property
    def score(self) -> int:
        return self.detected - (self.fp_clean + self.fp_outside)


ClipGroup = Literal["labelled", "clean", "outside", "other"]


def _group(label: LabelClip, fault_key: str) -> ClipGroup:
    if fault_key in label.faults:
        return "labelled"
    if label.is_clean:
        return "clean"
    if label.faults and label.expect is None:
        return "outside"
    return "other"


def grid(
    fault_key: str, values: Sequence[tuple[LabelClip, float]], current: float, unit: str, direction: Direction
) -> list[Candidate]:
    """Every candidate's counts, `current` and `chosen` marked (see the module docstring)."""
    rows: list[Candidate] = []
    current_value = _round(current, unit)
    for c in candidates([v for _, v in values], current, unit):
        counts = {"labelled": 0, "clean": 0, "outside": 0, "other": 0}
        verdicts = 0
        for label, value in values:
            if _past(value, c, direction):
                verdicts += 1
                counts[_group(label, fault_key)] += 1
        rows.append(Candidate(value=c, detected=counts["labelled"], fp_clean=counts["clean"],
                              fp_outside=counts["outside"], verdicts=verdicts, current=c == current_value))  # fmt: skip
    best = choose(rows, direction)
    return [Candidate(**{**r.__dict__, "chosen": r is best}) for r in rows]


def choose(rows: Sequence[Candidate], direction: Direction) -> Candidate:
    """The selection rule: highest score; ties -> current, else fewest verdicts, then the strictest value."""
    if not rows:
        raise ValueError("no candidates")
    top = max(r.score for r in rows)
    tied = [r for r in rows if r.score == top]
    for r in tied:
        if r.current:
            return r
    sign = -1.0 if direction == "above" else 1.0  # above: highest value first; below: lowest first
    return min(tied, key=lambda r: (r.verdicts, sign * r.value))


# --------------------------------------------------------------------------- report


@dataclass(frozen=True)
class Count:
    hits: int
    n: int

    @property
    def text(self) -> str:
        return f"{self.hits} of {self.n}"


@dataclass(frozen=True)
class FaultSection:
    key: str
    fault: Fault
    rows: list[tuple[ClipRun, FaultValue]]
    detected: Count
    possible: Count
    fp_clean: Count
    fp_outside: Count
    grid: list[Candidate]


@dataclass(frozen=True)
class TuneReport:
    header: ReportHeader
    cache_dir: str
    runs: list[ClipRun]
    sections: list[FaultSection]

    @property
    def missing(self) -> list[ClipRun]:
        return [r for r in self.runs if r.status == "missing"]

    @property
    def errors(self) -> list[ClipRun]:
        return [r for r in self.runs if r.status == "error"]

    @property
    def complete(self) -> bool:
        return not self.missing and not self.errors


def _section(key: str, rules: RuleTable, runs: Sequence[ClipRun]) -> FaultSection:
    fault = rules.faults[key]
    measured = [(r, r.faults[key]) for r in runs if r.status == "ok" and key in r.faults]
    groups: dict[ClipGroup, list[ClipRun]] = {"labelled": [], "clean": [], "outside": [], "other": []}
    for r in runs:
        groups[_group(r.label, key)].append(r)

    def count(group: ClipGroup, wanted: str) -> Count:
        clips = groups[group]
        return Count(sum(r.status == "ok" and r.faults[key].outcome == wanted for r in clips), len(clips))

    unit = fault.measurement.unit
    return FaultSection(
        key=key,
        fault=fault,
        rows=measured,
        detected=count("labelled", "verified"),
        possible=count("labelled", "possible"),
        fp_clean=count("clean", "verified"),
        fp_outside=count("outside", "verified"),
        grid=grid(key, [(r.label, v.value) for r, v in measured], fault.thresholds.fault, unit, fault.direction),
    )


def select_clips(labels: Labels, split: str) -> list[LabelClip]:
    """The labelled clips of `split`, in file order."""
    return [c for c in labels.clips if c.split == split]


def run_tune(
    split: str,
    labels: Labels,
    rules: RuleTable,
    data_dir: str | Path,
    cache: PoseCache,
    *,
    fault: str | None = None,
    config: EngineConfig | None = None,
    on_clip: Callable[[str, bool | None], None] | None = None,
) -> TuneReport:
    """Measure every tuning clip (through the pose cache) and build the per-fault grids.

    Raises `EvaluationSplitError` for any split but `tuning`, and for any
    selected entry that is not labelled `tuning`, before a clip is opened.
    """
    if split != TUNING_SPLIT:
        raise EvaluationSplitError()
    if fault is not None and fault not in rules.faults:
        raise TuneError(f"unknown fault {fault!r}: expected one of {', '.join(rules.faults)}")
    chosen = select_clips(labels, TUNING_SPLIT)
    if any(c.split != TUNING_SPLIT for c in chosen):  # re-checked before any clip is opened
        raise EvaluationSplitError()
    config = cache.config if config is None else config
    header = make_header(TUNING_SPLIT, rules, len(chosen), config)
    base = Path(data_dir)
    runs: list[ClipRun] = []
    for label in chosen:
        if label.split != TUNING_SPLIT:  # and again for the entry about to be opened
            raise EvaluationSplitError()
        path = base / label.clip_file
        if not path.is_file():
            runs.append(ClipRun(label=label, status="missing"))
            if on_clip is not None:
                on_clip(label.clip_file, None)
            continue
        try:
            pose, hit = cache.get(path, rules)
            if on_clip is not None:
                on_clip(label.clip_file, hit)
            run = measure_clip(label, pose, rules, config)
            run.cache_hit = hit
        except Exception as exc:  # noqa: BLE001 - one clip's error is listed, the run goes on
            run = ClipRun(label=label, status="error", error=str(exc) or type(exc).__name__)
        runs.append(run)
    keys = [fault] if fault is not None else list(rules.faults)
    return TuneReport(header=header, cache_dir=str(cache.directory), runs=runs,
                      sections=[_section(k, rules, runs) for k in keys])  # fmt: skip


def _signed(value: int) -> str:
    return f"{value:+d}"


def _num(value: float, unit: str) -> str:
    return f"{value:.{_DECIMALS[unit] + 1}f}"


def _cand(value: float, unit: str) -> str:
    return f"{value:.{_DECIMALS[unit]}f}"


def median_impact_lag(runs: Sequence[ClipRun]) -> tuple[float, float, int] | None:
    """(median lag ms, median lag frames, n) over clips with a detected and labelled impact."""
    rows = [r for r in runs if r.status == "ok" and r.impact_lag_ms is not None and r.label.events is not None]
    if not rows:
        return None
    ms = statistics.median(r.impact_lag_ms for r in rows if r.impact_lag_ms is not None)
    frames = statistics.median(r.label.events.impact - r.detected["impact"] for r in rows if r.label.events)
    return float(ms), float(frames), len(rows)


def render(report: TuneReport) -> str:
    h = report.header
    lines = [
        f"AIcoach tune report: split {h.split}",
        f"Date: {h.date}",
        f"Rules hash: {h.rules_hash}",
        f"Pose backend: {h.pose_backend}",
        f"EVENT_DETECTOR: {h.event_detector}",
        f"Pose cache: {report.cache_dir}",
        f"Clips: {h.clip_count}",
        "",
        "Clips",
    ]
    for r in report.runs:
        state = {"ok": "measured", "missing": "missing", "rejected": "rejected: " + ", ".join(r.reasons),
                 "error": f"error: {r.error}"}[r.status]  # fmt: skip
        lines.append(f"- {r.label.clip_file} ({r.label.labelled}): {state}")
    lines += ["", "Missing"]
    lines += [f"- {r.label.clip_file}" for r in report.missing] or ["- none"]
    lines += ["", "Errors"]
    lines += [f"- {r.label.clip_file}: {r.error}" for r in report.errors] or ["- none"]
    rejected = [r for r in report.runs if r.status == "rejected"]
    lines += ["", "Rejected (not in the grids)"]
    lines += [f"- {r.label.clip_file}: {', '.join(r.reasons)}" for r in rejected] or ["- none"]

    lines += ["", "Events (frame index detected / labelled, error = detected - labelled)"]
    for r in report.runs:
        if r.status != "ok" or r.label.events is None:
            continue
        parts = []
        for name in EVENT_NAMES:
            d, lab = r.detected[name], getattr(r.label.events, name)
            parts.append(f"{name} {d}/{lab} ({_signed(d - lab)})")
        lag = f", impact lag {r.impact_lag_ms:.1f} ms" if r.impact_lag_ms is not None else ""
        lines.append(f"- {r.label.clip_file}: " + ", ".join(parts) + lag)
    lag = median_impact_lag(report.runs)
    if lag is None:
        lines.append("- median impact lag (labelled - detected): no clips")
    else:
        ms, frames, n = lag
        lines.append(f"- median impact lag (labelled - detected): {ms:.1f} ms, {frames:g} frames ({n} clips)")

    for s in report.sections:
        f = s.fault
        unit = f.measurement.unit
        display_unit = _UNITS[unit]
        t = f.thresholds
        lines += [
            "",
            f"Fault {s.key} ({f.label}), measurement {f.measurement.key} ({unit})",
            f"  status {f.status}, direction {f.direction}, potential {t.potential:g}, fault {t.fault:g}",
        ]
        if f.status == "reserve":
            lines.append("  reserve: never reported, reference only")
        lines.append("  Per clip (value, outcome, band; raw band inputs: visibility, margin, lowest key-frame clarity)")
        for r, v in s.rows:
            lines.append(
                f"  - {r.label.clip_file} ({r.label.labelled}): {v.display} ({_num(v.value, unit)}), {v.outcome}, "
                f"band {v.band}; visibility {v.visibility:.2f}, margin {v.margin:.2f}, clarity {v.clarity:.2f}"
            )
        if not s.rows:
            lines.append("  - no measured clips")
        lines.append(
            f"  At the current thresholds: detected {s.detected.text}, possible {s.possible.text}, "
            f"FP clean {s.fp_clean.text}, FP outside {s.fp_outside.text}"
        )
        lines.append(f"  Grid (candidate fault values, {display_unit}; score = detected - (FP clean + FP outside))")
        lines.append(f"  {SELECTION_RULE}")
        lines.append("    candidate   detected  FP clean  FP outside  score  verdicts")
        for c in s.grid:
            marks = " ".join(m for m, on in (("current", c.current), ("chosen", c.chosen)) if on)
            lines.append(
                f"    {_cand(c.value, unit):>9}   {c.detected:>8}  {c.fp_clean:>8}  {c.fp_outside:>10}  "
                f"{c.score:>5}  {c.verdicts:>8}" + (f"  {marks}" if marks else "")
            )
        chosen = next(c for c in s.grid if c.chosen)
        lines.append(f"  Chosen: {_cand(chosen.value, unit)} ({format_display(chosen.value, display_unit)})")
    return "\n".join(lines) + "\n"
