"""The player's swing library: counts (Story 5.7) and clip media (Story 5.1).

`library_counts` gives the number of analyses and clips for `GET /api/me` (through
`swings.service.library_counts`); the clip count is the same `repo.count_clips` the 50-clip upload
check uses, so a `clip_deleted` analysis counts as an analysis, never as a clip.

Clip media: the playback video (with HTTP Range) and the thumbnail.

Another player's or an unknown clip is `404 not_found`. An existing clip whose playback copy is not
made yet is `409 playback_not_ready`; one that cannot be played (`failed`, or `ready` without the
file asked for) is `409 playback_unavailable`. The video is `playback.mp4`, else (when the transcode
failed on an H.264 original) the original itself.
"""

import os
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO, NamedTuple
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import MESSAGES, ApiError, ErrorCode, not_found
from app.core.files import get_file_store
from app.modules.swings import repo
from app.modules.swings.models import ClipPlayback

CHUNK_BYTES = 64 * 1024
_ORIGINAL_TYPES = {"mp4": "video/mp4", "mov": "video/quicktime"}
_RANGE = re.compile(r"^bytes=(\d*)-(\d*)$", re.ASCII)


class LibraryCounts(NamedTuple):
    """The player's library counts for `GET /api/me`."""

    analyses: int
    clips: int


async def library_counts(session: AsyncSession, *, user_id: UUID) -> LibraryCounts:
    """The number of analyses and clips the player has (the clip count is the upload limit's count)."""
    return LibraryCounts(
        analyses=await repo.count_analyses(session, user_id=user_id),
        clips=await repo.count_clips(session, user_id=user_id),
    )


def _conflict(code: ErrorCode) -> ApiError:
    return ApiError(409, code, MESSAGES[code])


async def _ready_clip_ext(session: AsyncSession, *, user_id: UUID, clip_id: UUID) -> str:
    """The clip's `ext` once its playback state is `ready`; 404 / 409 otherwise."""
    clip = await repo.get_clip(session, user_id=user_id, clip_id=clip_id)
    if clip is None:
        raise not_found()
    if clip.playback_state == ClipPlayback.PENDING.value:
        raise _conflict(ErrorCode.PLAYBACK_NOT_READY)
    if clip.playback_state != ClipPlayback.READY.value:
        raise _conflict(ErrorCode.PLAYBACK_UNAVAILABLE)
    return clip.ext


async def video_file(session: AsyncSession, *, user_id: UUID, clip_id: UUID) -> tuple[Path, str]:
    """The file to serve as the clip's video and its media type."""
    ext = await _ready_clip_ext(session, user_id=user_id, clip_id=clip_id)
    store = get_file_store()
    playback = store.clip_playback(user_id, clip_id)
    if playback.is_file():
        return playback, "video/mp4"
    original = store.clip_original(user_id, clip_id, ext)
    if original.is_file():
        return original, _ORIGINAL_TYPES[ext]
    raise _conflict(ErrorCode.PLAYBACK_UNAVAILABLE)


async def thumb_bytes(session: AsyncSession, *, user_id: UUID, clip_id: UUID) -> bytes:
    """The clip's thumbnail JPEG."""
    await _ready_clip_ext(session, user_id=user_id, clip_id=clip_id)
    try:
        return get_file_store().clip_thumb(user_id, clip_id).read_bytes()
    except OSError as exc:  # gone meanwhile, locked, unreadable: the clip exists, so not a 404
        raise _conflict(ErrorCode.PLAYBACK_UNAVAILABLE) from exc


def unsatisfiable(size: int) -> ApiError:
    return ApiError(
        416,
        ErrorCode.RANGE_NOT_SATISFIABLE,
        MESSAGES[ErrorCode.RANGE_NOT_SATISFIABLE],
        headers={"Content-Range": f"bytes */{size}"},
    )


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    """The inclusive byte range `(start, end)` of a single `bytes=` range, or None for the whole file.

    `a-b`, `a-` and `-n` are understood; several ranges or a malformed header mean the whole file.
    A start at or past the end (or `-0`) raises `416 range_not_satisfiable`.
    """
    if header is None:
        return None
    match = _RANGE.fullmatch(header.strip())
    if match is None:
        return None
    first, last = match.group(1), match.group(2)
    if first == "" and last == "":
        return None
    if first == "":
        suffix = int(last)
        if suffix == 0 or size == 0:
            raise unsatisfiable(size)
        return max(0, size - suffix), size - 1
    start = int(first)
    end = int(last) if last != "" else size - 1
    if last != "" and end < start:
        return None
    if start >= size:
        raise unsatisfiable(size)
    return start, min(end, size - 1)


@dataclass
class VideoBody:
    """An open file and the byte range to stream from it."""

    handle: BinaryIO
    size: int
    start: int
    end: int
    partial: bool

    @property
    def length(self) -> int:
        return self.end - self.start + 1

    def chunks(self) -> Iterator[bytes]:
        """Read the range from disk in chunks (never the whole file in memory), then close the file."""
        try:
            self.handle.seek(self.start)
            remaining = self.length
            while remaining > 0:
                chunk = self.handle.read(min(CHUNK_BYTES, remaining))
                if not chunk:
                    break
                remaining -= len(chunk)
                yield chunk
        finally:
            self.handle.close()


def open_video(path: Path, range_header: str | None) -> VideoBody:
    """Open the file and resolve the requested range against its size."""
    try:
        handle = path.open("rb")
    except OSError as exc:  # gone since the check, locked, unreadable: the clip exists, so not a 404
        raise _conflict(ErrorCode.PLAYBACK_UNAVAILABLE) from exc
    try:
        size = os.fstat(handle.fileno()).st_size
    except OSError as exc:
        handle.close()
        raise _conflict(ErrorCode.PLAYBACK_UNAVAILABLE) from exc
    try:
        requested = parse_range(range_header, size)
    except BaseException:
        handle.close()
        raise
    if requested is None:
        return VideoBody(handle=handle, size=size, start=0, end=size - 1, partial=False)
    return VideoBody(handle=handle, size=size, start=requested[0], end=requested[1], partial=True)
