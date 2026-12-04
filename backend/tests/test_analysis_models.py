"""The worker with the real engine (Story 3.3): an uploaded clip ends in `result` or `rejection`, never `failed`.

Needs the pose model (`MODELS_DIR`); uses the first `samples/*.mp4|mov` if present, else a 3 s
120 fps ffmpeg `testsrc` clip. All tests run in mock mode (no network).
"""

import shutil
import subprocess
from pathlib import Path
from uuid import UUID

import pytest

from app.core import db
from app.core.files import get_file_store
from app.core.rules import get_rule_table
from app.modules.swings.analysis.worker import AnalysisWorker
from app.modules.swings.models import Analysis
from tests.conftest import CSRF, PlayerClient

pytestmark = pytest.mark.models

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def real_clip(tmp_path: Path) -> Path:
    samples = REPO_ROOT / "samples"
    if samples.is_dir():
        found = sorted(p for p in samples.iterdir() if p.suffix.lower() in (".mp4", ".mov"))
        if found:
            return found[0]
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        pytest.skip("ffmpeg/ffprobe is not on PATH")
    clip = tmp_path / "testsrc.mp4"
    subprocess.run(
        [
            "ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "lavfi", "-i", "testsrc=s=640x360:r=120",
            "-t", "3", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(clip),
        ],  # fmt: skip
        check=True,
        capture_output=True,
    )
    return clip


async def test_the_real_engine_ends_in_result_or_rejection(player_client: PlayerClient, real_clip: Path) -> None:
    player = await player_client()
    ext = real_clip.suffix.lower()
    response = await player.post(
        "/api/clips", files={"file": (f"clip{ext}", real_clip.read_bytes(), "video/mp4")}, headers=CSRF
    )
    assert response.status_code == 201, response.text
    analysis_id = UUID(response.json()["analysis_id"])

    worker = AnalysisWorker(db.get_sessionmaker(), get_file_store(), get_rule_table())
    try:
        assert await worker.run_once() is True
    finally:
        await worker.stop()

    async with db.get_sessionmaker()() as session:
        row = await session.get(Analysis, analysis_id)
    assert row is not None
    assert row.status in ("result", "rejection"), (row.status, row.error)
    assert row.result is not None and row.error is None
    assert row.finished_at is not None and row.started_at is not None

    body = (await player.get(f"/api/analyses/{analysis_id}")).json()
    assert body["status"] == row.status and body["result"] is not None
