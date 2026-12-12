"""Runtime settings, loaded from the environment (and `.env` in dev).

Every variable of setup-guide §3 is declared here. Optional values default to an
empty string; unknown variables are ignored so later slices can add their own.
Never log these values.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]

# Dev runs from backend/ with the repo-root `.env`; a `backend/.env` wins if present.
# Real environment variables always win over both files (Compose passes them that way).
ENV_FILES = (BACKEND_DIR.parent / ".env", BACKEND_DIR / ".env")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ENV_FILES,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 3.1 Core
    APP_ENV: Literal["local", "demo"] = "local"
    DATABASE_URL: str = "postgresql+asyncpg://aicoach:aicoach@localhost:5432/aicoach"
    JWT_SECRET: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 43200
    DATA_DIR: str = "/data"
    HTTP_PORT: int = 8080

    # 3.2 Analysis
    POSE_BACKEND: str = ""
    MODELS_DIR: str = "/app/models"
    EVENT_DETECTOR: str = "wrist"
    RULES_PATH: str = "config/rules.yaml"
    MAX_UPLOAD_MB: int = 300
    MAX_CLIP_SECONDS: int = 15
    MAX_CLIPS_PER_PLAYER: int = 50
    ANALYSIS_TIMEOUT_SECONDS: int = 600
    SLOW_ANALYSIS_SECONDS: int = 180
    EVAL_DATA_DIR: str = ""

    # 3.3 Language model
    LLM_MODE: Literal["auto", "mock"] = "auto"
    OPENROUTER_API_KEY: str = ""
    OPENROUTER_MODEL: str = ""
    LLM_TIMEOUT_SECONDS: int = 20
    AI_USD_NOK: float = 10.5

    # 3.4 Features and dev
    FEATURE_CHAT: bool = True
    FEATURE_HISTORY: bool = False
    BACKEND_UPSTREAM: str = "backend:8000"
    FRONTEND_UPSTREAM: str = "frontend:3000"
    DEV_LAN_ORIGIN: str = ""


def is_mock_mode(settings: Settings) -> bool:
    """Mock mode when `LLM_MODE=mock` or no OpenRouter key is set (blank after strip). Never raises.

    The one definition: `GET /api/config` and `coach.llm.get_coach_llm` both use it.
    """
    return settings.LLM_MODE == "mock" or (settings.OPENROUTER_API_KEY or "").strip() == ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
