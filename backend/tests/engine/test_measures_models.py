"""Stories 2.8-2.9: the four measurements and the fault verdicts with the real pose model on the tuning clips.

A regression guard (no SM targets, no thresholds): every tuning clip gets four
measurements in rule order, each finite with a band, and none raises. Runs only
with the `models` marker gate (MODELS_DIR) and EVAL_DATA_DIR set. Only clips
labelled `split: tuning` are read; evaluation clips are never opened (AD-24).
"""

from __future__ import annotations

import math
import os
from pathlib import Path

import pytest
import yaml
from aicoach_engine import analyse, load_rules, pipeline, pose

from .conftest import REPO_ROOT, RULES_PATH

LABELS_PATH = REPO_ROOT / "eval" / "labels.yaml"


def _tuning_clips() -> list[dict]:
    labels = yaml.safe_load(LABELS_PATH.read_text(encoding="utf-8"))
    return [c for c in labels["clips"] if c["split"] == "tuning" and c.get("expect") != "rejection"]


@pytest.mark.models
@pytest.mark.parametrize("label", _tuning_clips(), ids=lambda c: c["clip_file"])
def test_measurements_on_tuning_clips(label: dict, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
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
    rules = load_rules(RULES_PATH)

    result = analyse(clip, rules, tmp_path / "out")

    assert [r.code for r in result.reasons] == []
    assert [m.key for m in result.measurements] == [f.measurement.key for f in rules.faults.values()]
    for m in result.measurements:
        assert math.isfinite(m.value)
        assert m.band in ("high", "medium", "low")
        assert m.display and m.thresholds.potential.display and m.thresholds.fault.display
    assert "measurements" in [t.step for t in result.step_timings]
    # Story 2.9: the three decided faults are listed and there is a verdict (no expected verdicts:
    # scoring against the labels is Story 2.11)
    decided = [k for k, f in rules.faults.items() if f.status in ("active", "possible_only")]
    assert [f.key for f in result.faults] == decided and len(decided) == 3
    assert result.main_finding is not None and result.main_finding != "cannot_analyse"
    assert "rules" in [t.step for t in result.step_timings]
