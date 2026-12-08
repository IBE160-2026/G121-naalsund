"""Demo startup check for the bundled sample clips (Story 8.1, AR-3).

With `APP_ENV=demo` the backend logs one line listing the sample clips in `/app/samples` (the
Compose mount of `samples/`), or a warning when there are none. It is a log check only: it creates
no users, clips or analyses, because no clip may be stored without library consent. It never
raises, so a missing or unreadable folder never stops the start.
"""

import logging
from pathlib import Path

from app.core.settings import Settings

log = logging.getLogger("app")

SAMPLES_DIR = Path("/app/samples")
SAMPLE_SUFFIXES = (".mp4", ".mov")


def find_samples(samples_dir: Path) -> list[str]:
    """The clip file names in `samples_dir` (case-insensitive `.mp4`/`.mov`), sorted; [] if unreadable."""
    try:
        return sorted(
            entry.name
            for entry in samples_dir.iterdir()
            if entry.suffix.lower() in SAMPLE_SUFFIXES and entry.is_file()
        )
    except OSError:
        return []


def log_bundled_samples(settings: Settings, samples_dir: Path = SAMPLES_DIR) -> None:
    """Log the bundled samples when `APP_ENV=demo`; does nothing otherwise."""
    if settings.APP_ENV != "demo":
        return
    try:
        names = find_samples(samples_dir)
    except Exception:  # noqa: BLE001 - the check never fails the start
        names = []
    if names:
        log.info("event=samples_found count=%d files=%s", len(names), ",".join(names))
    else:
        log.warning("event=samples_missing dir=%s", samples_dir.as_posix())
