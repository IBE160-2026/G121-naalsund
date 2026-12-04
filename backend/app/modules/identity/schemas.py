"""Identity request/response models (AR-24)."""

from typing import Any

from pydantic import StrictBool, field_validator

from app.core.schemas import ApiModel


class SignupIn(ApiModel):
    """Sign-up body. Deliberately lenient: the service decides the specific 422 codes."""

    email: str = ""
    password: str = ""
    # Strict: only JSON `true` counts as consent ("true" or 1 do not).
    consent: StrictBool | None = None
    consent_version: str = ""

    @field_validator("consent", mode="before")
    @classmethod
    def _only_true_is_consent(cls, value: Any) -> Any:
        # A non-boolean ("true", 1, {}) is not consent: answer `consent_required`, not `validation_error`.
        return value if isinstance(value, bool) else None


class MeOut(ApiModel):
    """The signed-in player and the size of their swing library."""

    email: str
    analyses_count: int
    clips_count: int


class SigninIn(ApiModel):
    """Sign-in body. Lenient like `SignupIn`: the service answers `invalid_credentials`."""

    email: str = ""
    password: str = ""
