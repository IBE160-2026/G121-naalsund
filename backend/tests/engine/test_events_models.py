"""Story 2.6: swing and events with the real pose model on the tuning clips.

A regression guard, not the SM targets (Story 2.11 scores those). Runs only with
the `models` marker gate (MODELS_DIR) and EVAL_DATA_DIR set. Only clips labelled
`split: tuning` are read; evaluation clips are never opened (AD-24).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
import yaml
from aicoach_engine import analyse, load_rules, pipeline, pose

from .conftest import REPO_ROOT, RULES_PATH

LABELS_PATH = REPO_ROOT / "eval" / "labels.yaml"
TOLERANCE = 5  # frames, top and impact


def _tuning_clips() -> list[dict]:
    labels = yaml.safe_load(LABELS_PATH.read_text(encoding="utf-8"))
    return [c for c in labels["clips"] if c["split"] == "tuning" and "events" in c]


@pytest.mark.models
@pytest.mark.parametrize("label", _tuning_clips(), ids=lambda c: c["clip_file"])
def test_events_on_tuning_clips(label: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert label["split"] == "tuning"  # never the evaluation split
    eval_dir = os.environ.get("EVAL_DATA_DIR")
    if not eval_dir:
        pytest.skip("EVAL_DATA_DIR not set")
    clip = Path(eval_dir) / label["clip_file"]
    if not clip.is_file():
        pytest.skip(f"{clip} not found")
    monkeypatch.setattr(pipeline, "create_estimator", pose.create_estimator)
    for name in ("POSE_BACKEND", "EVENT_DETECTOR"):
        monkeypatch.delenv(name, raising=False)

    result = analyse(clip, load_rules(RULES_PATH), tmp_path / "out")

    assert [r.code for r in result.reasons] == []
    events = {e.event: e for e in result.events}
    assert list(events) == ["address", "top", "impact"]
    assert events["address"].frame_index < events["top"].frame_index < events["impact"].frame_index
    assert all(0.0 <= e.clarity <= 1.0 for e in result.events)
    expected = label["events"]
    assert abs(events["top"].frame_index - expected["top"]) <= TOLERANCE
    assert abs(events["impact"].frame_index - expected["impact"]) <= TOLERANCE
