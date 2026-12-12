"""The playback transcode (Story 5.1): every clip gets an H.264 `playback.mp4` and a `thumb.jpg`.

It is the one transcode path. It runs as the analysis worker's after-terminal hook (registered once at
app start with `register_playback_hook`), after `result`, `rejection` and `failed`, in the worker
slot; the startup catch-up (`swings/startup.py`) calls `transcode_clip` for the clips a stopped process
left `pending`. It never touches `analyses`.

Per clip:

1. skip when the clip is gone or already `ready`;
2. `ffmpeg` (CLI, in a worker thread, killed after `FFMPEG_TIMEOUT_SECONDS`) writes into the per-clip
   scratch `tmp/playback/{clip_id}/`: `playback.mp4` (libx264, yuv420p, `+faststart`, upright through
   ffmpeg's autorotate, no audio, even dimensions) and, with its own command, `thumb.jpg` (the frame
   at the result's `address` event, else the first frame; 320 px wide, never cropped);
3. if the transcode failed (non-zero exit or timeout), ffprobe the original: `h264` → `ready` (the
   original is served), else `failed`;
4. re-read the clip row; if it is gone, delete the scratch and write nothing under `users/`; else
   move the outputs in with `FileStore.move_in` and write the state in one conditional UPDATE; if that
   matches no row, delete what was moved in.

One log line per clip: `event=playback_transcode outcome=<ready|fallback|failed> clip_id=…
analysis_id=…|none`, plus `exit=<code|timeout>` on fallback/failed and `thumb=yes|no` on
ready/fallback. Never a file name or path.
"""

import asyncio
import logging
import subprocess
import threading
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.db import get_sessionmaker
from app.core.files import FileStore, get_file_store
from app.modules.swings import repo
from app.modules.swings import service as swings_service
from app.modules.swings.models import ClipPlayback
from app.modules.swings.upload.probe import run_ffprobe

log = logging.getLogger("app.swings.library")

FFMPEG_TIMEOUT_SECONDS = 120.0
THUMB_WIDTH = 320
_POLL_SECONDS = 0.2
PLAYBACK_FILE = "playback.mp4"
THUMB_FILE = "thumb.jpg"


# --- Commands ------------------------------------------------------------------------------------


# The playback copy's longer side and frame rate are capped, so a 4K 120 fps phone clip stays
# decodable on phones (H.264 High at a sane level) and transcodes well inside the kill timeout.
MAX_SIDE = 1920
MAX_FPS = 60


def transcode_command(src: Path, dest: Path) -> list[str]:
    """`ffmpeg` arguments for the H.264 playback copy (autorotate is on by default: the frames are
    turned upright before the scale and no rotation metadata is written). The longer side is at most
    `MAX_SIDE` (aspect kept, never cropped, even dimensions), the frame rate at most `MAX_FPS`."""
    scale = (
        f"scale=w='min(iw,{MAX_SIDE})':h='min(ih,{MAX_SIDE})'"
        ":force_original_aspect_ratio=decrease:force_divisible_by=2"
    )
    return [
        "ffmpeg", "-v", "error", "-nostdin", "-y",
        "-i", str(src),
        "-map", "0:V:0", "-an", "-sn", "-dn", "-map_metadata", "-1",
        "-vf", scale, "-fpsmax", str(MAX_FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-f", "mp4", str(dest),
    ]  # fmt: skip


def thumb_command(src: Path, dest: Path, at_ms: float | None) -> list[str]:
    """`ffmpeg` arguments for the thumbnail: one upright frame at `at_ms` (else the first), 320 px wide."""
    seek = ["-ss", f"{at_ms / 1000:.3f}"] if at_ms is not None and at_ms > 0 else []
    return [
        "ffmpeg", "-v", "error", "-nostdin", "-y",
        *seek, "-i", str(src),
        "-map", "0:V:0", "-an", "-frames:v", "1",
        "-vf", f"scale={THUMB_WIDTH}:-2", "-q:v", "3",
        "-f", "image2", str(dest),
    ]  # fmt: skip


def run_command(args: list[str], timeout: float, stop: threading.Event | None = None) -> int | None:
    """Run one command; its exit code, or None when it was killed (timeout or `stop` set)."""
    process = subprocess.Popen(
        args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    deadline = monotonic() + timeout
    while True:
        try:
            return process.wait(timeout=_POLL_SECONDS)
        except subprocess.TimeoutExpired:
            if monotonic() >= deadline or (stop is not None and stop.is_set()):
                process.kill()
                process.wait()
                return None


async def _run(args: list[str]) -> int | None:
    """`run_command` in a worker thread; a cancelled caller kills the process and waits until it is
    gone (within one poll), so no ffmpeg outlives the transcode or its scratch folder."""
    stop = threading.Event()
    thread = asyncio.ensure_future(asyncio.to_thread(run_command, args, FFMPEG_TIMEOUT_SECONDS, stop))
    try:
        return await asyncio.shield(thread)
    except asyncio.CancelledError:
        stop.set()
        await asyncio.gather(thread, return_exceptions=True)
        raise


def video_codec(data: dict[str, Any] | None) -> str | None:
    """`codec_name` of the first video stream that is not an attached picture."""
    for stream in (data or {}).get("streams") or []:
        if (
            isinstance(stream, dict)
            and stream.get("codec_type") == "video"
            and not (stream.get("disposition") or {}).get("attached_pic")
        ):
            name = stream.get("codec_name")
            return name if isinstance(name, str) else None
    return None


def address_ms(result: dict[str, Any] | None) -> float | None:
    """`t_ms` of the stored result's `address` event, else None."""
    events = (result or {}).get("events") if isinstance(result, dict) else None
    for event in events or []:
        if isinstance(event, dict) and event.get("event") == "address":
            value = event.get("t_ms")
            if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                return float(value)
    return None


# --- The transcode -------------------------------------------------------------------------------


def _is_file(path: Path) -> bool:
    return path.is_file() and path.stat().st_size > 0


def _delete(store: FileStore, path: Path, clip_id: UUID) -> None:
    try:
        store.delete_tree(path)
    except OSError as exc:  # the startup sweep retries
        log.warning("event=playback_cleanup outcome=failed clip_id=%s exc=%s", clip_id, type(exc).__name__)


async def transcode_clip(
    sessionmaker: async_sessionmaker[AsyncSession],
    store: FileStore,
    *,
    user_id: UUID,
    clip_id: UUID,
    analysis_id: UUID | None,
) -> ClipPlayback | None:
    """Make the clip's playback copy and thumbnail; the state written, or None when skipped/discarded."""
    async with sessionmaker() as session:
        clip = await repo.get_clip(session, user_id=user_id, clip_id=clip_id)
        if clip is None or clip.playback_state == ClipPlayback.READY.value:
            return None
        ext = clip.ext
        at_ms: float | None = None
        if analysis_id is not None:
            found = await repo.get_analysis_with_clip(session, user_id=user_id, analysis_id=analysis_id)
            if found is not None:
                at_ms = address_ms(found[0].result)

    original = store.clip_original(user_id, clip_id, ext)
    scratch = store.playback_scratch(clip_id)
    await asyncio.to_thread(store.delete_tree, scratch)
    scratch.mkdir(parents=True, exist_ok=True)
    try:
        return await _transcode_in(sessionmaker, store, user_id, clip_id, analysis_id, original, scratch, at_ms)
    finally:
        _delete(store, scratch, clip_id)


async def _transcode_in(
    sessionmaker: async_sessionmaker[AsyncSession],
    store: FileStore,
    user_id: UUID,
    clip_id: UUID,
    analysis_id: UUID | None,
    original: Path,
    scratch: Path,
    at_ms: float | None,
) -> ClipPlayback | None:
    playback_tmp, thumb_tmp = scratch / PLAYBACK_FILE, scratch / THUMB_FILE
    exit_code = await _run(transcode_command(original, playback_tmp))
    transcoded = exit_code == 0 and _is_file(playback_tmp)

    if transcoded or video_codec(await asyncio.to_thread(run_ffprobe, original)) == "h264":
        state = ClipPlayback.READY
        await _run(thumb_command(original, thumb_tmp, at_ms))
        if not _is_file(thumb_tmp) and at_ms is not None:
            # The address time lies past the last frame: the first frame instead.
            await _run(thumb_command(original, thumb_tmp, None))
    else:
        state = ClipPlayback.FAILED

    # The clip may have been deleted meanwhile: nothing may land under `users/` for it then.
    async with sessionmaker() as session:
        if await repo.get_clip(session, user_id=user_id, clip_id=clip_id) is None:
            log.info("event=playback_transcode outcome=discarded clip_id=%s analysis_id=%s", clip_id, analysis_id or "none")
            return None
    moved: list[Path] = []
    if state is ClipPlayback.READY:
        for src, dest in (
            (playback_tmp, store.clip_playback(user_id, clip_id)),
            (thumb_tmp, store.clip_thumb(user_id, clip_id)),
        ):
            if (src is thumb_tmp or transcoded) and _is_file(src):
                await asyncio.to_thread(store.move_in, src, dest)
                moved.append(dest)
    async with sessionmaker() as session:
        matched = await repo.set_playback_state(session, user_id=user_id, clip_id=clip_id, state=state)
        await session.commit()
    if not matched:
        # The row went away after the re-read: the clip folder is an orphan now (the original too).
        for path in moved:
            _delete(store, path, clip_id)
        _delete(store, store.clip_dir(user_id, clip_id), clip_id)
        log.info("event=playback_transcode outcome=discarded clip_id=%s analysis_id=%s", clip_id, analysis_id or "none")
        return None

    thumb = "yes" if store.clip_thumb(user_id, clip_id) in moved else "no"
    if transcoded:
        log.info(
            "event=playback_transcode outcome=ready clip_id=%s analysis_id=%s thumb=%s",
            clip_id,
            analysis_id or "none",
            thumb,
        )
    elif state is ClipPlayback.READY:
        log.warning(
            "event=playback_transcode outcome=fallback clip_id=%s analysis_id=%s exit=%s thumb=%s",
            clip_id,
            analysis_id or "none",
            "timeout" if exit_code is None else exit_code,
            thumb,
        )
    else:
        log.warning(
            "event=playback_transcode outcome=failed clip_id=%s analysis_id=%s exit=%s",
            clip_id,
            analysis_id or "none",
            "timeout" if exit_code is None else exit_code,
        )
    return state


# --- The after-terminal hook ---------------------------------------------------------------------


async def playback_after_terminal(analysis_id: UUID, user_id: UUID, status: str) -> None:
    """After every terminal write (`result`, `rejection`, `failed`): transcode the analysis's clip."""
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        found = await repo.get_analysis_with_clip(session, user_id=user_id, analysis_id=analysis_id)
    if found is None or found[1] is None:
        return
    await transcode_clip(sessionmaker, get_file_store(), user_id=user_id, clip_id=found[1].id, analysis_id=analysis_id)


def register_playback_hook() -> None:
    """Register the transcode as an after-terminal hook, once (a second call changes nothing)."""
    if playback_after_terminal not in swings_service.after_terminal_hooks():
        swings_service.register_after_terminal_hook(playback_after_terminal)
