"""FileStore: the one place that builds paths and writes or deletes player files under `DATA_DIR` (AR-15).

Paths are built from UUIDs and a validated extension only, never from a client file name:

- clip: `users/{user_id}/clips/{clip_id}/original.{mp4|mov}`, its playback copy `playback.mp4` and
  thumbnail `thumb.jpg`
- temp upload: `tmp/uploads/{uuid4}.part`
- analysis: `users/{user_id}/analyses/{analysis_id}/`, key frames in its `keyframes/{event}.jpg`
- engine scratch: `tmp/{analysis_id}/`
- playback transcode scratch: `tmp/playback/{clip_id}/`

FileStore only ever touches `DATA_DIR/users/` and `DATA_DIR/tmp/`; `DATA_DIR/system/` (the JWT
secret) is out of its reach. It is the mechanism only: the `swings` slice decides what to write
and delete (core never imports a slice).
"""

import os
import shutil
from pathlib import Path
from uuid import UUID, uuid4

from aicoach_engine.evidence import KEY_FRAME_EVENTS

from app.core.settings import get_settings

CLIP_EXTENSIONS = frozenset({"mp4", "mov"})


class FileStore:
    def __init__(self, root: Path) -> None:
        self.root = Path(root)

    # --- Paths ---------------------------------------------------------------------------

    @property
    def users_root(self) -> Path:
        return self.root / "users"

    @property
    def tmp_root(self) -> Path:
        return self.root / "tmp"

    @property
    def uploads_root(self) -> Path:
        return self.tmp_root / "uploads"

    def user_dir(self, user_id: UUID) -> Path:
        return self.users_root / str(_uuid(user_id))

    def clip_dir(self, user_id: UUID, clip_id: UUID) -> Path:
        return self.user_dir(user_id) / "clips" / str(_uuid(clip_id))

    def clip_original(self, user_id: UUID, clip_id: UUID, ext: str) -> Path:
        if ext not in CLIP_EXTENSIONS:
            raise ValueError("clip extension must be mp4 or mov (lowercase)")
        return self.clip_dir(user_id, clip_id) / f"original.{ext}"

    def clip_playback(self, user_id: UUID, clip_id: UUID) -> Path:
        """The clip's H.264 playback copy `playback.mp4`."""
        return self.clip_dir(user_id, clip_id) / "playback.mp4"

    def clip_thumb(self, user_id: UUID, clip_id: UUID) -> Path:
        """The clip's thumbnail `thumb.jpg`."""
        return self.clip_dir(user_id, clip_id) / "thumb.jpg"

    def analysis_dir(self, user_id: UUID, analysis_id: UUID) -> Path:
        return self.user_dir(user_id) / "analyses" / str(_uuid(analysis_id))

    def keyframes_dir(self, user_id: UUID, analysis_id: UUID) -> Path:
        return self.analysis_dir(user_id, analysis_id) / "keyframes"

    def key_frame(self, user_id: UUID, analysis_id: UUID, event: str) -> Path:
        """The stored key frame `keyframes/{event}.jpg`; `event` must be one of `KEY_FRAME_EVENTS`."""
        if event not in KEY_FRAME_EVENTS:
            raise ValueError("key frame event must be address, top or impact")
        path = self.keyframes_dir(user_id, analysis_id) / f"{event}.jpg"
        self._check(path, users_only=True)
        return path

    def scratch_dir(self, analysis_id: UUID) -> Path:
        """The engine's scratch folder `tmp/{analysis_id}/` (its `out_dir`)."""
        return self.tmp_root / str(_uuid(analysis_id))

    def playback_scratch(self, clip_id: UUID) -> Path:
        """The playback transcode's scratch folder `tmp/playback/{clip_id}/`."""
        return self.tmp_root / "playback" / str(_uuid(clip_id))

    def new_upload_temp(self) -> Path:
        """A fresh, not yet existing temp path `tmp/uploads/{uuid4}.part` (its folder is created)."""
        self.uploads_root.mkdir(parents=True, exist_ok=True)
        return self.uploads_root / f"{uuid4()}.part"

    # --- Writes and deletes ----------------------------------------------------------------

    def move_in(self, src: Path, dest: Path) -> None:
        """Move a temp file into the player area (same volume: an atomic `os.replace`)."""
        self._check(src)
        self._check(dest, users_only=True)
        dest.parent.mkdir(parents=True, exist_ok=True)
        os.replace(src, dest)

    def delete_file(self, path: Path) -> None:
        """Delete one file; a missing file is fine."""
        self._check(path)
        Path(path).unlink(missing_ok=True)

    def delete_tree(self, path: Path) -> None:
        """Delete a folder and everything in it; a missing folder is fine. Raises `OSError` on failure."""
        self._check(path)
        path = Path(path)
        if not path.exists():
            return
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink()

    def _check(self, path: Path, *, users_only: bool = False) -> None:
        """Refuse any path outside `users/` (or `tmp/`), or one of the roots themselves."""
        resolved = Path(os.path.abspath(path))
        roots = [self.users_root] if users_only else [self.users_root, self.tmp_root]
        for root in roots:
            base = Path(os.path.abspath(root))
            if resolved != base and resolved.is_relative_to(base):
                return
        raise ValueError("FileStore only touches paths inside DATA_DIR/users/ and DATA_DIR/tmp/")


def _uuid(value: UUID) -> UUID:
    if not isinstance(value, UUID):
        raise TypeError("FileStore paths are built from UUIDs only")
    return value


def get_file_store() -> FileStore:
    return FileStore(Path(get_settings().DATA_DIR))
