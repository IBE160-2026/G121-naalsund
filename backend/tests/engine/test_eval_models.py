"""Story 2.11: the eval harness on the real tuning split with the real pose model.

Runs only with the `eval` marker gate (EVAL_DATA_DIR set and MODELS_DIR holding
the model). Asserts that the run is complete, not that the SM targets are met
(tuning is Story 2.12). Only clips labelled `split: tuning` are opened; the
evaluation split is never touched (AD-24).
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from aicoach_engine import evaluation, load_rules, pipeline, pose

from .conftest import REPO_ROOT, RULES_PATH

LABELS_PATH = REPO_ROOT / "eval" / "labels.yaml"


@pytest.mark.eval
def test_tuning_split_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    data_dir = Path(os.environ["EVAL_DATA_DIR"].strip())
    monkeypatch.setattr(pipeline, "create_estimator", pose.create_estimator)
    for name in ("POSE_BACKEND", "EVENT_DETECTOR"):
        monkeypatch.delenv(name, raising=False)
    opened: list[Path] = []
    real = evaluation.analyse

    def recording(path, rules, out):  # type: ignore[no-untyped-def]
        opened.append(Path(path))
        return real(path, rules, out)

    monkeypatch.setattr(evaluation, "analyse", recording)
    rules = load_rules(RULES_PATH)
    labels = evaluation.load_labels(LABELS_PATH)
    tuning = {c.clip_file for c in labels.clips if c.split == "tuning"}

    report = evaluation.run_eval("tuning", labels, rules, data_dir)

    h = report.header
    assert (h.split, h.clip_count, h.rules_hash, h.pose_backend, h.event_detector) == (
        "tuning", len(tuning), rules.rules_hash, "mediapipe", "wrist",
    )  # fmt: skip
    assert len(report.clips) == len(tuning)
    assert report.missing == [] and report.errors == []
    assert len(opened) == len(tuning)
    assert {p.relative_to(data_dir).as_posix() for p in opened} == tuning
    assert all(not p.relative_to(data_dir).as_posix().startswith("evaluering/") for p in opened)
    text = evaluation.render(report)
    for section in ("Events (FR-6)", "SM-1", "SM-2", "SM-3", "SM-4", "SM-5", "SM-6"):
        assert section in text
