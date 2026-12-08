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
OTT_SAMPLE = REPO_ROOT / "samples" / "ott-01.mp4"


@pytest.mark.models
def test_ee_sample_is_a_possible_early_extension(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # Story 8.4: early extension failed SM-1 on the evaluation set, so FR-9 set it to possible_only.
    if not EE_SAMPLE.is_file():
        pytest.skip("samples/ee-01.mp4 is not in the checkout")
    monkeypatch.setattr(pipeline, "create_estimator", pose.create_estimator)
    for name in ("POSE_BACKEND", "EVENT_DETECTOR"):
        monkeypatch.delenv(name, raising=False)

    result = pipeline.analyse(EE_SAMPLE, load_rules(RULES_PATH), tmp_path / "out")

    assert result.main_finding == "no_fault"
    [fault] = [f for f in result.faults if f.key == "early_extension"]
    assert fault.outcome == "possible"


@pytest.mark.models
def test_ott_sample_is_a_verified_over_the_top(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # Story 8.4: the READMEs point to ott-01.mp4 for a verified fault with chain, drill and mobility.
    if not OTT_SAMPLE.is_file():
        pytest.skip("samples/ott-01.mp4 is not in the checkout")
    monkeypatch.setattr(pipeline, "create_estimator", pose.create_estimator)
    for name in ("POSE_BACKEND", "EVENT_DETECTOR"):
        monkeypatch.delenv(name, raising=False)

    result = pipeline.analyse(OTT_SAMPLE, load_rules(RULES_PATH), tmp_path / "out")

    assert result.main_finding == "over_the_top"
    [fault] = [f for f in result.faults if f.key == "over_the_top"]
    assert fault.outcome == "verified"
    assert len(fault.chain) == 3
    assert fault.drill is not None and fault.mobility is not None
