"""`ffprobe` for an uploaded clip: does it hold a video stream, and how long is the container?

Runs the `ffprobe` command line in a worker thread with a timeout, never on the event loop.
Only the route's two checks use it; fps, view and framing belong to the engine (AR-20).
"""

import asyncio
import json
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PROBE_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class Probe:
    has_video: bool
    # Container duration in seconds, or None when ffprobe cannot tell.
    duration_s: float | None


def run_ffprobe(path: Path) -> dict[str, Any] | None:
    """The parsed `ffprobe` JSON, or None when ffprobe refuses the file or times out."""
    try:
        completed = subprocess.run(
            ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)],
            capture_output=True,
            timeout=PROBE_TIMEOUT_SECONDS,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return None
    if completed.returncode != 0:
        return None
    try:
        data = json.loads(completed.stdout.decode("utf-8", errors="replace") or "{}")
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def read_probe(data: dict[str, Any] | None) -> Probe:
    if not data:
        return Probe(has_video=False, duration_s=None)
    streams = data.get("streams") or []
    has_video = any(
        isinstance(s, dict)
        and s.get("codec_type") == "video"
        # Cover art in an audio file is a "video" stream of one picture, not a clip.
        and not (s.get("disposition") or {}).get("attached_pic")
        for s in streams
    )
    duration_s: float | None = None
    raw = (data.get("format") or {}).get("duration")
    try:
        value = float(raw) if raw is not None else None
    except (TypeError, ValueError):
        value = None
    if value is not None and math.isfinite(value) and value >= 0:
        duration_s = value
    return Probe(has_video=has_video, duration_s=duration_s)


async def probe(path: Path) -> Probe:
    return read_probe(await asyncio.to_thread(run_ffprobe, path))
