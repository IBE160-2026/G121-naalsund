"""Story 8.1: the examiner's demo clip `samples/ee-01.mp4` gives the result `samples/README.md` promises.

Runs only with the `models` marker gate (MODELS_DIR holding the pose model) and the real rule table;
skipped when the sample is not in the checkout.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from aicoach_engine import load_rules, pipeline, pose

from .conftest import REPO_ROOT, RULES_PATH

EE_SAMPLE = REPO_ROOT / "samples" / "ee-01.mp4"


@pytest.mark.models
def test_ee_sample_is_a_verified_early_extension(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    if not EE_SAMPLE.is_file():
        pytest.skip("samples/ee-01.mp4 is not in the checkout")
    monkeypatch.setattr(pipeline, "create_estimator", pose.create_estimator)
    for name in ("POSE_BACKEND", "EVENT_DETECTOR"):
        monkeypatch.delenv(name, raising=False)

    result = pipeline.analyse(EE_SAMPLE, load_rules(RULES_PATH), tmp_path / "out")

    assert result.main_finding == "early_extension"
    [fault] = [f for f in result.faults if f.key == "early_extension"]
    assert fault.outcome == "verified"
