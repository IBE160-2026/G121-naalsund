"""Story 2.3: validate the labelled test set in eval/labels.yaml.

The clips are already filmed, split (EVAL_DATA_DIR/fordeling.md) and labelled (D5);
these tests only read them. EVAL_DATA_DIR is taken from the process environment
(never from .env) and only checked for file existence and the text of fordeling.md.
Evaluation clips are never opened or decoded.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Any, Literal

import pytest
import yaml
from aicoach_engine import load_rules
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictInt,
    ValidationError,
    field_validator,
    model_validator,
)

REPO_ROOT = Path(__file__).parents[3]
LABELS_PATH = REPO_ROOT / "eval" / "labels.yaml"
RULES_PATH = REPO_ROOT / "config" / "rules.yaml"

# Fault keys allowed in labels although they are not rule-table keys (faults the
# engine does not measure). Anything else outside the rule table is a typo.
OUTSIDE_RULE_TABLE = frozenset({"short_backswing", "under_plane", "reverse_pivot"})

# Faults that need >= 3 evaluation clips each (SM-1); sway needs >= 2 (FR-13).
VERIFIED_FAULTS = ("early_extension", "loss_of_posture", "over_the_top")

SPLIT_FOLDER = {"tuning": "tuning/", "evaluation": "evaluering/"}
FORBIDDEN_FOLDERS = ("ekstra/", "_originaler/")
VIDEO_SUFFIXES = (".mov", ".mp4")
SNAKE_CASE = re.compile(r"^[a-z][a-z0-9]*(_[a-z0-9]+)*$")

FrameIndex = Annotated[StrictInt, Field(ge=0)]


# --- strict schema (AR-33) --------------------------------------------------


class Events(BaseModel):
    model_config = ConfigDict(extra="forbid")

    address: FrameIndex
    top: FrameIndex
    impact: FrameIndex


class Clip(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clip_file: str = Field(min_length=1)
    split: Literal["tuning", "evaluation"]
    faults: list[str]
    events: Events | None = None
    expect: Literal["rejection"] | None = None

    @field_validator("clip_file")
    @classmethod
    def _clip_file(cls, value: str) -> str:
        if "\\" in value:
            raise ValueError("clip_file must use forward slashes")
        parts = value.split("/")
        if value.startswith("/") or ".." in parts or "" in parts or "." in parts:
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
    def _events_required(self) -> Clip:
        if self.events is None and self.expect != "rejection":
            raise ValueError("events is required unless expect is 'rejection'")
        if self.expect == "rejection" and self.faults:
            raise ValueError("a clip that should be rejected carries faults: []")
        return self


class Labels(BaseModel):
    model_config = ConfigDict(extra="forbid")

    clips: list[Clip]


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader that refuses a mapping key written twice (PyYAML keeps the last one)."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen: set[Any] = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=True)  # type: ignore[no-untyped-call]
            if key in seen:
                raise ValueError(f"duplicate key {key!r} on line {key_node.start_mark.line + 1}")
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def load_yaml(text: str) -> Any:
    return yaml.load(text, Loader=_UniqueKeyLoader)  # noqa: S506 - a SafeLoader subclass


def parse_labels(data: Any) -> Labels:
    """Validate raw YAML data; raises pydantic.ValidationError on any schema problem."""
    return Labels.model_validate(data)


# --- pure checks: each returns a list of problems (empty = fine) ------------


def duplicate_clips(labels: Labels) -> list[str]:
    counts = Counter(clip.clip_file.lower() for clip in labels.clips)
    return [f"{name} appears {n} times" for name, n in counts.items() if n > 1]


def bad_event_order(labels: Labels) -> list[str]:
    problems = []
    for clip in labels.clips:
        ev = clip.events
        if ev is not None and not (ev.address < ev.top < ev.impact):
            problems.append(f"{clip.clip_file}: address {ev.address}, top {ev.top}, impact {ev.impact}")
    return problems


def unknown_fault_keys(labels: Labels, rule_keys: Iterable[str]) -> list[str]:
    allowed = set(rule_keys) | OUTSIDE_RULE_TABLE
    return [
        f"{clip.clip_file}: unknown fault key {key!r}"
        for clip in labels.clips
        for key in clip.faults
        if key not in allowed
    ]


def split_folder_mismatches(labels: Labels) -> list[str]:
    problems = []
    for clip in labels.clips:
        if clip.clip_file.startswith(FORBIDDEN_FOLDERS):
            problems.append(f"{clip.clip_file}: clips under ekstra/ or _originaler/ are in no split")
        elif not clip.clip_file.startswith(SPLIT_FOLDER[clip.split]):
            problems.append(f"{clip.clip_file}: split {clip.split!r} needs folder {SPLIT_FOLDER[clip.split]}")
    return problems


def _is_clean(clip: Clip) -> bool:
    return clip.faults == [] and clip.expect is None


def count_shortfalls(labels: Labels, rule_keys: Iterable[str]) -> list[str]:
    """Minimum counts per split (Story 2.3 ACs). Each problem names the bucket."""
    rule_keys = list(rule_keys)
    tuning = [c for c in labels.clips if c.split == "tuning"]
    evaluation = [c for c in labels.clips if c.split == "evaluation"]

    def with_fault(clips: list[Clip], key: str) -> int:
        return sum(key in c.faults for c in clips)

    def rejections_under(folder: str) -> int:
        return sum(c.expect == "rejection" and c.clip_file.startswith(folder) for c in evaluation)

    buckets: list[tuple[str, int, int]] = []
    for key in VERIFIED_FAULTS:
        buckets.append((f"evaluation/{key}", with_fault(evaluation, key), 3))
    buckets.append(("evaluation/clean", sum(_is_clean(c) for c in evaluation), 3))
    buckets.append(
        (
            "evaluation/first fault outside rule table",
            sum(bool(c.faults) and c.faults[0] not in rule_keys for c in evaluation),
            2,
        )
    )
    buckets.append(("evaluation/sway", with_fault(evaluation, "sway"), 2))
    buckets.append(("evaluation/rejection face-on", rejections_under("evaluering/face-on/"), 1))
    buckets.append(("evaluation/rejection utenfor-bildet", rejections_under("evaluering/utenfor-bildet/"), 1))
    for key in rule_keys:
        buckets.append((f"tuning/{key}", with_fault(tuning, key), 2))
    buckets.append(("tuning/clean", sum(_is_clean(c) for c in tuning), 1))

    return [f"{name}: {have} < {need}" for name, have, need in buckets if have < need]


# --- fixtures ---------------------------------------------------------------


@pytest.fixture(scope="module")
def rule_keys() -> list[str]:
    return list(load_rules(RULES_PATH).faults)


@pytest.fixture(scope="module")
def labels() -> Labels:
    return parse_labels(load_yaml(LABELS_PATH.read_text(encoding="utf-8")))


def _clip(clip_file: str, split: str = "tuning", faults: list[str] | None = None, **extra: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {"clip_file": clip_file, "split": split, "faults": faults or []}
    if "events" not in extra and extra.get("expect") != "rejection":
        entry["events"] = {"address": 1, "top": 10, "impact": 20}
    entry.update(extra)
    return entry


def _labels(*clips: dict[str, Any]) -> Labels:
    return parse_labels({"clips": list(clips)})


# --- the committed file -----------------------------------------------------


def test_committed_file_parses(labels: Labels) -> None:
    assert len(labels.clips) > 0


def test_committed_clip_files_are_unique(labels: Labels) -> None:
    assert duplicate_clips(labels) == []


def test_committed_events_are_ordered(labels: Labels) -> None:
    assert bad_event_order(labels) == []


def test_committed_fault_keys_are_known(labels: Labels, rule_keys: list[str]) -> None:
    assert unknown_fault_keys(labels, rule_keys) == []


def test_committed_split_follows_folder(labels: Labels) -> None:
    assert split_folder_mismatches(labels) == []


def test_committed_splits_are_disjoint(labels: Labels) -> None:
    tuning = {c.clip_file for c in labels.clips if c.split == "tuning"}
    evaluation = {c.clip_file for c in labels.clips if c.split == "evaluation"}
    assert tuning and evaluation
    assert tuning.isdisjoint(evaluation)


def test_committed_counts_meet_minimums(labels: Labels, rule_keys: list[str]) -> None:
    assert count_shortfalls(labels, rule_keys) == []


def test_outside_rule_table_set_does_not_shadow_rule_keys(rule_keys: list[str]) -> None:
    assert OUTSIDE_RULE_TABLE.isdisjoint(rule_keys)


def test_counted_fault_keys_are_rule_keys(rule_keys: list[str]) -> None:
    assert set(VERIFIED_FAULTS) | {"sway"} <= set(rule_keys)


def test_header_records_backup() -> None:
    header = []
    for line in LABELS_PATH.read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            break
        header.append(line)
    backup = [line for line in header if line.startswith("# Backup:")]
    assert backup, "leading comment needs a '# Backup:' line"
    assert re.search(r"\d{4}-\d{2}-\d{2}", backup[0]), "the '# Backup:' line needs the date of the backup"


def test_no_clips_in_git() -> None:
    git = shutil.which("git")
    if git is None:
        pytest.skip("git is not installed")
    probe = subprocess.run(
        [git, "-C", str(REPO_ROOT), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        text=True,
        check=False,
    )
    if probe.returncode != 0 or probe.stdout.strip() != "true":
        pytest.skip("repository root is not a git work tree")
    listed = subprocess.run(
        [git, "-C", str(REPO_ROOT), "ls-files", "-z"],
        capture_output=True,
        check=True,
    ).stdout.decode("utf-8", errors="replace")
    clips = [name for name in listed.split("\0") if name.lower().endswith(VIDEO_SUFFIXES)]
    # Only the author's bundled sample clips are committed (Story 8.1); no labelled or eval clip is.
    assert [name for name in clips if not name.startswith("samples/")] == []


# --- negative cases: each helper reports the problem ------------------------


@pytest.mark.parametrize(
    "entry",
    [
        pytest.param(_clip("tuning/a/x.MOV", reason="face-on"), id="extra-key"),
        pytest.param({"clip_file": "tuning/a/x.MOV", "split": "tuning", "faults": []}, id="missing-events"),
        pytest.param(_clip("tuning/a/x.MOV", split="test"), id="bad-split"),
        pytest.param(_clip("tuning/a/x.MOV", events={"address": "5", "top": 10, "impact": 20}), id="string-frame"),
        pytest.param(_clip("tuning/a/x.MOV", events={"address": -1, "top": 10, "impact": 20}), id="negative-frame"),
        pytest.param(_clip("tuning/a/x.MOV", events={"address": 1, "top": 10}), id="missing-impact"),
        pytest.param(_clip("tuning/a/x.MOV", events={"address": 1, "top": 10, "impact": 20, "finish": 30}), id="extra-event"),
        pytest.param(_clip("tuning/a/x.MOV", expect="pass"), id="bad-expect"),
        pytest.param(_clip("tuning\\a\\x.MOV"), id="backslashes"),
        pytest.param(_clip("tuning/a/x.avi"), id="bad-suffix"),
        pytest.param(_clip("tuning/../ekstra/x.MOV"), id="dot-dot"),
        pytest.param(_clip("/tuning/a/x.MOV"), id="absolute"),
        pytest.param(_clip("tuning//x.MOV"), id="empty-segment"),
        pytest.param(
            _clip("evaluering/face-on/f.MP4", "evaluation", ["over_the_top"], expect="rejection"),
            id="rejection-with-faults",
        ),
        pytest.param(_clip(""), id="empty-clip-file"),
        pytest.param(_clip("tuning/a/x.MOV", faults=["Early-Extension"]), id="not-snake-case"),
        pytest.param(_clip("tuning/a/x.MOV", faults=["sway", "sway"]), id="duplicate-fault"),
    ],
)
def test_bad_schema_is_refused(entry: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        _labels(entry)


def test_bad_top_level_is_refused() -> None:
    with pytest.raises(ValidationError):
        parse_labels({"clips": [], "version": 1})
    with pytest.raises(ValidationError):
        parse_labels([_clip("tuning/a/x.MOV")])


def test_rejection_clip_needs_no_events() -> None:
    parsed = _labels(_clip("evaluering/face-on/f.MP4", split="evaluation", expect="rejection"))
    assert parsed.clips[0].events is None


def test_suffix_is_case_insensitive() -> None:
    _labels(_clip("tuning/a/x.mov"), _clip("tuning/a/y.MP4"))


def test_duplicate_yaml_key_is_refused() -> None:
    text = "clips:\n  - clip_file: tuning/a/x.MOV\n    split: tuning\n    split: evaluation\n"
    with pytest.raises(ValueError, match="duplicate key 'split'"):
        load_yaml(text)


def test_duplicate_clip_differing_in_case_is_reported() -> None:
    parsed = _labels(_clip("tuning/a/x.MOV"), _clip("tuning/a/x.mov"))
    assert duplicate_clips(parsed) == ["tuning/a/x.mov appears 2 times"]


def test_duplicate_clip_is_reported() -> None:
    parsed = _labels(_clip("tuning/a/x.MOV"), _clip("tuning/a/x.MOV"))
    assert duplicate_clips(parsed) == ["tuning/a/x.mov appears 2 times"]


def test_clip_in_both_splits_is_reported() -> None:
    parsed = _labels(_clip("tuning/a/x.MOV"), _clip("tuning/a/x.MOV", split="evaluation"))
    assert duplicate_clips(parsed)
    assert split_folder_mismatches(parsed) == ["tuning/a/x.MOV: split 'evaluation' needs folder evaluering/"]


@pytest.mark.parametrize(
    "events",
    [
        {"address": 10, "top": 10, "impact": 20},
        {"address": 11, "top": 10, "impact": 20},
        {"address": 1, "top": 20, "impact": 20},
        {"address": 1, "top": 21, "impact": 20},
    ],
)
def test_bad_event_order_is_reported(events: dict[str, int]) -> None:
    parsed = _labels(_clip("tuning/a/x.MOV", events=events))
    assert len(bad_event_order(parsed)) == 1


def test_misspelt_fault_key_is_reported(rule_keys: list[str]) -> None:
    parsed = _labels(_clip("tuning/a/x.MOV", faults=["early_extention"]), _clip("tuning/a/y.MOV", faults=["under_plane"]))
    assert unknown_fault_keys(parsed, rule_keys) == ["tuning/a/x.MOV: unknown fault key 'early_extention'"]


@pytest.mark.parametrize(
    ("clip_file", "split"),
    [
        ("evaluering/a/x.MOV", "tuning"),
        ("tuning/a/x.MOV", "evaluation"),
        ("ekstra/a/x.MOV", "tuning"),
        ("_originaler/x.MOV", "evaluation"),
        ("x.MOV", "tuning"),
    ],
)
def test_split_folder_mismatch_is_reported(clip_file: str, split: str) -> None:
    assert len(split_folder_mismatches(_labels(_clip(clip_file, split=split)))) == 1


def _minimal_set(rule_keys: list[str]) -> list[dict[str, Any]]:
    """Synthetic labels that meet every minimum exactly."""
    clips: list[dict[str, Any]] = []
    for key in VERIFIED_FAULTS:
        clips += [_clip(f"evaluering/{key}/{i}.MOV", "evaluation", [key]) for i in range(3)]
    clips += [_clip(f"evaluering/sway/{i}.MOV", "evaluation", ["sway"]) for i in range(2)]
    clips += [_clip(f"evaluering/ren/{i}.MOV", "evaluation") for i in range(3)]
    clips += [_clip(f"evaluering/annen-feil/{k}.MOV", "evaluation", [k]) for k in ("under_plane", "short_backswing")]
    clips.append(_clip("evaluering/face-on/f.MP4", "evaluation", expect="rejection"))
    clips.append(_clip("evaluering/utenfor-bildet/u.MP4", "evaluation", expect="rejection"))
    for key in rule_keys:
        clips += [_clip(f"tuning/{key}/{i}.MOV", "tuning", [key]) for i in range(2)]
    clips.append(_clip("tuning/ren/0.MOV"))
    return clips


def test_minimal_set_meets_every_minimum(rule_keys: list[str]) -> None:
    assert count_shortfalls(_labels(*_minimal_set(rule_keys)), rule_keys) == []


@pytest.mark.parametrize(
    ("folder", "bucket"),
    [
        ("evaluering/early_extension/", "evaluation/early_extension: 2 < 3"),
        ("evaluering/loss_of_posture/", "evaluation/loss_of_posture: 2 < 3"),
        ("evaluering/over_the_top/", "evaluation/over_the_top: 2 < 3"),
        ("evaluering/sway/", "evaluation/sway: 1 < 2"),
        ("evaluering/ren/", "evaluation/clean: 2 < 3"),
        ("evaluering/annen-feil/", "evaluation/first fault outside rule table: 1 < 2"),
        ("evaluering/face-on/", "evaluation/rejection face-on: 0 < 1"),
        ("evaluering/utenfor-bildet/", "evaluation/rejection utenfor-bildet: 0 < 1"),
        ("tuning/early_extension/", "tuning/early_extension: 1 < 2"),
        ("tuning/loss_of_posture/", "tuning/loss_of_posture: 1 < 2"),
        ("tuning/over_the_top/", "tuning/over_the_top: 1 < 2"),
        ("tuning/sway/", "tuning/sway: 1 < 2"),
        ("tuning/ren/", "tuning/clean: 0 < 1"),
    ],
)
def test_one_too_few_is_reported_by_bucket(rule_keys: list[str], folder: str, bucket: str) -> None:
    clips = _minimal_set(rule_keys)
    drop = next(i for i, c in enumerate(clips) if c["clip_file"].startswith(folder))
    del clips[drop]
    assert count_shortfalls(_labels(*clips), rule_keys) == [bucket]


@pytest.mark.parametrize(
    "extra",
    [
        pytest.param(_clip("evaluering/sway/x.MOV", "evaluation", ["sway"]), id="sway-is-not-outside"),
        pytest.param(_clip("evaluering/face-on/x.MP4", "evaluation", expect="rejection"), id="rejection-is-not-clean"),
    ],
)
def test_sway_and_rejection_clips_do_not_fill_clean_or_outside(rule_keys: list[str], extra: dict[str, Any]) -> None:
    removed = ("evaluering/ren/0.MOV", "evaluering/annen-feil/under_plane.MOV")
    clips = [c for c in _minimal_set(rule_keys) if c["clip_file"] not in removed]
    clips.append(extra)
    shortfalls = count_shortfalls(_labels(*clips), rule_keys)
    assert shortfalls == ["evaluation/clean: 2 < 3", "evaluation/first fault outside rule table: 1 < 2"]


# --- EVAL_DATA_DIR (read-only, never from .env) ------------------------------


def _eval_data_dir() -> Path:
    value = os.environ.get("EVAL_DATA_DIR", "").strip()
    if not value:
        pytest.skip("EVAL_DATA_DIR is not set in the process environment (clips live outside Git)")
    root = Path(value)
    if not root.is_dir():
        pytest.fail(f"EVAL_DATA_DIR={value!r} is not a directory")
    return root


def fordeling_paths(text: str) -> dict[str, set[str]]:
    """Paths per set ('tuning', 'evaluering', 'ekstra') from the tables in fordeling.md."""
    paths: dict[str, set[str]] = {"tuning": set(), "evaluering": set(), "ekstra": set()}
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) < 3 or cells[0] not in paths:
            continue
        sett, serie, fil = cells[0], cells[1], cells[2].strip("`")
        path = f"{sett}/{fil}" if "/" in fil else f"{sett}/{serie}/{fil}"
        paths[sett].add(path)
    return paths


def test_fordeling_parser() -> None:
    text = (
        "| Sett | Serie | Fil | Opprinnelig navn |\n|---|---|---|---|\n"
        "| tuning | ren | `A.MOV` |  |\n| evaluering | sway | `B.MOV` | b.MOV |\n"
        "| ekstra | pro-referanse | `pro-referanse/p.MP4` | x |\n"
    )
    assert fordeling_paths(text) == {
        "tuning": {"tuning/ren/A.MOV"},
        "evaluering": {"evaluering/sway/B.MOV"},
        "ekstra": {"ekstra/pro-referanse/p.MP4"},
    }


def missing_clips(labels: Labels, root: Path) -> list[str]:
    return [c.clip_file for c in labels.clips if not (root / c.clip_file).is_file()]


def test_missing_clip_is_reported(tmp_path: Path) -> None:
    (tmp_path / "tuning" / "a").mkdir(parents=True)
    (tmp_path / "tuning" / "a" / "x.MOV").write_bytes(b"")
    parsed = _labels(_clip("tuning/a/x.MOV"), _clip("tuning/a/y.MOV"))
    assert missing_clips(parsed, tmp_path) == ["tuning/a/y.MOV"]


def test_every_clip_exists(labels: Labels) -> None:
    root = _eval_data_dir()
    missing = missing_clips(labels, root)
    assert missing == [], f"missing in EVAL_DATA_DIR: {missing}"


def test_labels_follow_fordeling(labels: Labels) -> None:
    root = _eval_data_dir()
    paths = fordeling_paths((root / "fordeling.md").read_text(encoding="utf-8"))
    assert paths["tuning"] and paths["evaluering"] and paths["ekstra"], "no table rows parsed from fordeling.md"
    for sett, split in (("tuning", "tuning"), ("evaluering", "evaluation")):
        labelled = {c.clip_file for c in labels.clips if c.split == split}
        assert labelled == paths[sett], (
            f"{split}: only in labels {sorted(labelled - paths[sett])}, "
            f"only in fordeling.md {sorted(paths[sett] - labelled)}"
        )
    labelled_all = {c.clip_file for c in labels.clips}
    assert labelled_all.isdisjoint(paths["ekstra"])
