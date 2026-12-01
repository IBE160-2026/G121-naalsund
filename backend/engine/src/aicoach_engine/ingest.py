"""Ingest: read the clip and run the checks that need only the video stream.

Story 2.4 runs decodability and fps (FR-8, AD-15). `undecodable` is the only
short-circuit; Story 2.7 adds the view, framing, light and swing checks. The
engine never re-checks the extension or the duration: the upload route did.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from aicoach_engine.adapters.video_cv import UndecodableError, VideoProbe, VideoReader
from aicoach_engine.formatting import format_display, fps_number
from aicoach_engine.result import ClipCheck, FilmBetter, ReasonItem
from aicoach_engine.rules import ReasonCode, RuleTable

__all__ = ["IngestOutcome", "ingest", "reason_item"]


@dataclass(frozen=True)
class IngestOutcome:
    probe: VideoProbe | None
    clip_checks: list[ClipCheck] = field(default_factory=list)
    fps_warning: str | None = None
    film_better: list[FilmBetter] = field(default_factory=list)
    reasons: list[ReasonItem] = field(default_factory=list)

    @property
    def rejected(self) -> bool:
        return bool(self.reasons)


def reason_item(rules: RuleTable, code: ReasonCode, **values: str) -> ReasonItem:
    """A rejection reason with its label and detail copied from the rule table."""
    reason = rules.reasons[code]
    return ReasonItem(
        code=code,
        guide_step=reason.guide_step,
        label=reason.label.format(**values),
        detail=reason.detail.format(**values),
    )


def ingest(video_path: str | Path, rules: RuleTable) -> IngestOutcome:
    try:
        probe = VideoReader(video_path).probe()
    except UndecodableError:
        return IngestOutcome(probe=None, reasons=[reason_item(rules, "undecodable")])

    fps = probe.fps
    shown = fps_number(fps)
    display = format_display(fps, "fps")
    if fps < rules.confidence.reject_below:
        return IngestOutcome(
            probe=probe,
            clip_checks=[ClipCheck(key="fps", outcome="fail", display=display)],
            reasons=[reason_item(rules, "fps_below_30", fps=shown)],
        )
    if fps < rules.confidence.high_min:
        low = rules.reasons["low_fps"]
        return IngestOutcome(
            probe=probe,
            clip_checks=[ClipCheck(key="fps", outcome="warn", display=display)],
            fps_warning=rules.coach.fps_warning.format(fps=shown),
            film_better=[FilmBetter(code="low_fps", guide_step=low.guide_step)],
        )
    return IngestOutcome(probe=probe, clip_checks=[ClipCheck(key="fps", outcome="pass", display=display)])
