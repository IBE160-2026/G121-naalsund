"""Upload service: check, store and queue one swing clip (FR-5, AR-19, AR-20, AR-21).

The checks run in exactly this order and stop at the first failure:

1. library count, before any byte is written (`409 library_full`);
2. extension `mp4|mov` from the multipart file name, case-insensitive (`415 unsupported_format`);
3. `ffprobe` finds a video stream (`422 no_video_stream`);
4. container duration <= `MAX_CLIP_SECONDS` (`422 clip_too_long`; unknown duration is `no_video_stream`).

The body is streamed to `tmp/uploads/<uuid4>.part` outside any DB transaction; reading stops at
`MAX_UPLOAD_MB` x 1,000,000 bytes (`413 upload_too_large`). Then one short transaction takes the
per-user lock, re-checks the count, inserts the clip and its `queued` analysis and moves the file in.
Every refusal deletes the temp file and creates no row. One log line per upload, IDs and size only.
"""

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO
from uuid import UUID, uuid4

from python_multipart.multipart import MultipartParser, parse_options_header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import utcnow
from app.core.errors import MESSAGES, ApiError, ErrorCode, not_found
from app.core.files import CLIP_EXTENSIONS, FileStore, get_file_store
from app.core.settings import get_settings
from app.modules.identity import service as identity_service
from app.modules.swings import repo
from app.modules.swings import service as swings_service
from app.modules.swings.upload.probe import probe
from app.modules.swings.upload.schemas import UploadOut

log = logging.getLogger("app.swings.upload")

FILE_FIELD = "file"
ORIGINAL_FILENAME_MAX_CHARS = 255


class UploadRefused(Exception):
    def __init__(self, status: int, code: ErrorCode) -> None:
        self.status = status
        self.code = code
        super().__init__(f"{status} {code}")


@dataclass
class Accepted:
    clip_id: UUID
    analysis_id: UUID


@dataclass
class _Received:
    """What the multipart stream delivered: the file part's name and size."""

    filename: str = ""
    ext: str = ""
    size_bytes: int = 0
    file_parts: int = 0
    done: bool = False
    # Raw part header values (bytes): parsed as bytes so a UTF-8 file name survives intact.
    headers: dict[str, bytes] = field(default_factory=dict)


# --- Multipart streaming ------------------------------------------------------------------------


def _ext_of(filename: str) -> str | None:
    """The lowercase extension when it is `mp4` or `mov`, else None."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    if "." not in name:
        return None
    ext = name.rsplit(".", 1)[1].lower()
    return ext if ext in CLIP_EXTENSIONS else None


def display_name(filename: str) -> str:
    """The file name for display only: base name, no control characters, at most 255 characters."""
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch.isprintable())
    return name[:ORIGINAL_FILENAME_MAX_CHARS]


def _boundary(content_type: str | None) -> bytes:
    kind, params = parse_options_header(content_type or "")
    boundary = params.get(b"boundary")
    if kind != b"multipart/form-data" or not boundary:
        raise UploadRefused(422, ErrorCode.VALIDATION_ERROR)
    return boundary


async def _stream_to(
    chunks: AsyncIterator[bytes], content_type: str | None, out: BinaryIO, limit: int, received: _Received
) -> None:
    """Feed the request body into python-multipart's push parser, writing the one `file` part to `out`.

    Raises `UploadRefused` as soon as a rule fails: a part other than one `file` file part
    (`validation_error`), a file name that is not mp4/mov (`unsupported_format`, checked when the
    part headers arrive), or a body over `limit` bytes (`upload_too_large`).
    """
    boundary = _boundary(content_type)
    state = {"in_file": False, "field": b"", "value": b""}

    def on_part_begin() -> None:
        received.headers = {}
        state["in_file"] = False

    def on_header_field(data: bytes, start: int, end: int) -> None:
        state["field"] += data[start:end]

    def on_header_value(data: bytes, start: int, end: int) -> None:
        state["value"] += data[start:end]

    def on_header_end() -> None:
        received.headers[state["field"].decode("latin-1").strip().lower()] = bytes(state["value"])
        state["field"] = b""
        state["value"] = b""

    def on_headers_finished() -> None:
        # Bytes in, bytes out: python-multipart round-trips bytes through latin-1 unchanged.
        _, params = parse_options_header(received.headers.get("content-disposition", b""))
        name = params.get(b"name")
        filename = params.get(b"filename")
        if name != FILE_FIELD.encode() or filename is None:
            raise UploadRefused(422, ErrorCode.VALIDATION_ERROR)
        received.file_parts += 1
        if received.file_parts > 1:
            raise UploadRefused(422, ErrorCode.VALIDATION_ERROR)
        text = filename.decode("utf-8", "replace")
        ext = _ext_of(text)
        if ext is None:
            raise UploadRefused(415, ErrorCode.UNSUPPORTED_FORMAT)
        received.filename = display_name(text)
        received.ext = ext
        state["in_file"] = True

    def on_part_data(data: bytes, start: int, end: int) -> None:
        if state["in_file"]:
            out.write(data[start:end])
            received.size_bytes += end - start

    def on_part_end() -> None:
        state["in_file"] = False

    def on_end() -> None:
        received.done = True

    parser = MultipartParser(
        boundary,
        {
            "on_part_begin": on_part_begin,
            "on_header_field": on_header_field,
            "on_header_value": on_header_value,
            "on_header_end": on_header_end,
            "on_headers_finished": on_headers_finished,
            "on_part_data": on_part_data,
            "on_part_end": on_part_end,
            "on_end": on_end,
        },
    )
    total = 0
    try:
        async for chunk in chunks:
            if not chunk:
                continue
            total += len(chunk)
            if total > limit:
                raise UploadRefused(413, ErrorCode.UPLOAD_TOO_LARGE)
            parser.write(chunk)
        parser.finalize()
    except (UploadRefused, OSError):
        # A refusal answers its own code; a disk error (full, permissions) is a server error (500).
        raise
    except Exception:  # noqa: BLE001 - any malformed multipart body is a validation error
        raise UploadRefused(422, ErrorCode.VALIDATION_ERROR) from None
    if not received.done or received.file_parts != 1:
        raise UploadRefused(422, ErrorCode.VALIDATION_ERROR)


# --- The upload --------------------------------------------------------------------------------


def _log(outcome: str, user_id: UUID, size_bytes: int, accepted: Accepted | None = None) -> None:
    if accepted is None:
        log.info("event=upload outcome=%s user_id=%s size_bytes=%d", outcome, user_id, size_bytes)
    else:
        log.info(
            "event=upload outcome=%s user_id=%s clip_id=%s analysis_id=%s size_bytes=%d",
            outcome, user_id, accepted.clip_id, accepted.analysis_id, size_bytes,
        )  # fmt: skip


def _refusal(status: int, code: ErrorCode) -> ApiError:
    return ApiError(status, code, MESSAGES[code])


async def upload_clip(
    session: AsyncSession,
    user_id: UUID,
    chunks: AsyncIterator[bytes],
    content_type: str | None,
) -> UploadOut:
    settings = get_settings()
    store = get_file_store()
    max_clips = settings.MAX_CLIPS_PER_PLAYER

    # 1. Library count: a fast pre-check before any byte is written.
    if await repo.count_clips(session, user_id=user_id) >= max_clips:
        _log(ErrorCode.LIBRARY_FULL.value, user_id, 0)
        raise _refusal(409, ErrorCode.LIBRARY_FULL)
    # Stream outside any DB transaction: end the read transaction (auth load + count) first.
    await session.rollback()

    received = _Received()
    temp = store.new_upload_temp()
    try:
        try:
            with temp.open("wb") as out:
                await _stream_to(chunks, content_type, out, settings.MAX_UPLOAD_MB * 1_000_000, received)

            # 3. A video stream, 4. its duration.
            probed = await probe(temp)
            if not probed.has_video or probed.duration_s is None:
                raise UploadRefused(422, ErrorCode.NO_VIDEO_STREAM)
            if probed.duration_s > float(settings.MAX_CLIP_SECONDS):
                raise UploadRefused(422, ErrorCode.CLIP_TOO_LONG)

            accepted = await _store(session, store, user_id, temp, received, round(probed.duration_s * 1000), max_clips)
        except UploadRefused as refused:
            _log(refused.code.value, user_id, received.size_bytes)
            raise _refusal(refused.status, refused.code) from None
    finally:
        _delete_quietly(store, temp)

    _log("accepted", user_id, received.size_bytes, accepted)
    return UploadOut(analysis_id=accepted.analysis_id, clip_id=accepted.clip_id)


async def _store(
    session: AsyncSession,
    store: FileStore,
    user_id: UUID,
    temp: Path,
    received: _Received,
    duration_ms: int,
    max_clips: int,
) -> Accepted:
    """The one short transaction: lock the player, re-count, insert both rows, move the file in, commit."""
    accepted = Accepted(clip_id=uuid4(), analysis_id=uuid4())
    dest = store.clip_original(user_id, accepted.clip_id, received.ext)
    moved = False
    try:
        if not await identity_service.lock_user(session, user_id):
            # The account was deleted while the body streamed.
            _log(ErrorCode.NOT_FOUND.value, user_id, received.size_bytes)
            raise not_found()
        if await repo.count_clips(session, user_id=user_id) >= max_clips:
            raise UploadRefused(409, ErrorCode.LIBRARY_FULL)
        await repo.insert_clip_and_analysis(
            session,
            user_id=user_id,
            clip_id=accepted.clip_id,
            analysis_id=accepted.analysis_id,
            original_filename=received.filename,
            ext=received.ext,
            size_bytes=received.size_bytes,
            duration_ms=duration_ms,
            progress=swings_service.initial_progress(),
            now=utcnow(),
        )
        store.move_in(temp, dest)
        moved = True
        await session.commit()
    except Exception:
        await session.rollback()
        if moved:
            _delete_quietly(store, dest)
            _delete_quietly_tree(store, dest.parent)
        raise
    return accepted


def _delete_quietly(store: FileStore, path: Path) -> None:
    try:
        store.delete_file(path)
    except OSError as exc:
        log.warning("event=upload_cleanup outcome=delete_failed exc=%s", type(exc).__name__)


def _delete_quietly_tree(store: FileStore, path: Path) -> None:
    try:
        store.delete_tree(path)
    except OSError as exc:
        log.warning("event=upload_cleanup outcome=delete_failed exc=%s", type(exc).__name__)
