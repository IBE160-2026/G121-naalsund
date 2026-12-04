"""The pool-side half of the worker: runs in the engine's own (spawned) process.

Light on purpose: it imports only `aicoach_engine` and the standard library, so a spawned child
never loads the web app. The parent passes the progress queue and the engine environment through
the pool initializer (`init_child`), and the engine callable as a picklable argument of
`run_engine`, so tests can inject a module-level stub.

Messages on the queue are `(analysis_id, kind, payload)` with JSON-safe payloads:

- `("step", {id, state, detail, partial_evidence, [fps, fps_warning]})` for every `on_step`;
  on `pose` `done` the payload adds the engine-read `fps` and its `fps_warning` text (null at
  >= 120 fps), read with the engine's own `ingest()` (a probe, no pose);
- `("end", None)` always, last, in `finally`: the parent drains up to it before its terminal write.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from aicoach_engine import AnalysisResult, RuleTable
from aicoach_engine.ingest import ingest
from aicoach_engine.result import EvidenceItem

EngineFn = Callable[..., AnalysisResult]

_queue: Any = None


def init_child(queue: Any, env: dict[str, str]) -> None:
    """Pool initializer: keep the progress queue and set the engine's variables in `os.environ`.

    The engine reads only `os.environ`; in dev the values may live only in `.env`, which the
    child never reads, so the parent passes the non-empty `Settings` values here.
    """
    global _queue
    _queue = queue
    for key, value in env.items():
        if value:
            os.environ[key] = value


def _fps(video_path: str, rules: RuleTable) -> tuple[int | None, str | None]:
    try:
        outcome = ingest(video_path, rules)
    except Exception:  # noqa: BLE001 - progress extras never break the run
        return None, None
    fps = outcome.probe.fps if outcome.probe is not None else None
    return fps, outcome.fps_warning


def run_engine(
    engine_fn: EngineFn, analysis_id: str, video_path: str, rules: RuleTable, out_dir: str
) -> AnalysisResult:
    """Run `engine_fn(video_path, rules, out_dir, on_step)`, relaying each step to the parent."""
    queue = _queue

    def put(kind: str, payload: dict[str, Any] | None) -> None:
        if queue is not None:
            queue.put((analysis_id, kind, payload))

    def on_step(step: str, state: str, detail: str | None, partial_evidence: list[EvidenceItem]) -> None:
        payload: dict[str, Any] = {
            "id": step,
            "state": state,
            "detail": detail,
            "partial_evidence": [item.model_dump(mode="json") for item in partial_evidence],
        }
        if step == "pose" and state == "done":
            payload["fps"], payload["fps_warning"] = _fps(video_path, rules)
        put("step", payload)

    try:
        return engine_fn(video_path, rules, str(Path(out_dir)), on_step)
    finally:
        put("end", None)
