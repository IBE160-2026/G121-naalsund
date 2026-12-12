"""The engine's own small config, read from the environment once per `analyse()` call.

The engine reads only these variables and never opens `.env` itself; the app or
the shell puts them in the environment.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

__all__ = ["EngineConfig", "EngineConfigError"]

POSE_BACKENDS = ("mediapipe", "rtmpose")
EVENT_DETECTORS = ("wrist",)


class EngineConfigError(ValueError):
    """An engine environment variable has a value the engine does not support."""


@dataclass(frozen=True)
class EngineConfig:
    pose_backend: Literal["mediapipe", "rtmpose"] = "mediapipe"
    models_dir: Path = Path("/app/models")
    event_detector: Literal["wrist"] = "wrist"

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> EngineConfig:
        env = os.environ if env is None else env
        pose_backend = (env.get("POSE_BACKEND") or "mediapipe").strip()
        if pose_backend not in POSE_BACKENDS:
            raise EngineConfigError(f"POSE_BACKEND must be one of {', '.join(POSE_BACKENDS)}, got {pose_backend!r}")
        event_detector = (env.get("EVENT_DETECTOR") or "wrist").strip()
        if event_detector not in EVENT_DETECTORS:
            raise EngineConfigError(
                f"EVENT_DETECTOR must be one of {', '.join(EVENT_DETECTORS)}, got {event_detector!r}"
            )
        models_dir = Path((env.get("MODELS_DIR") or "/app/models").strip())
        return cls(
            pose_backend=cast(Literal["mediapipe", "rtmpose"], pose_backend),
            models_dir=models_dir,
            event_detector=cast(Literal["wrist"], event_detector),
        )
