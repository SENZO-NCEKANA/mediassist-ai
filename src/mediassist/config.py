"""Application configuration.

Loaded from environment / .env via pydantic-settings. No secrets are hardcoded.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for MediAssist.

    All values are overridable via environment variables prefixed with
    ``MEDIASSIST_`` (except ``ANTHROPIC_API_KEY``, which keeps its standard name
    so the Anthropic SDK picks it up automatically).
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="MEDIASSIST_",
        extra="ignore",
    )

    # Anthropic key uses its conventional, unprefixed name.
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")

    # Model for all reasoning agents and the vision-OCR fallback.
    model: str = "claude-opus-4-8"

    # Default output ceiling for non-streaming structured-output calls.
    max_tokens: int = 16000

    # Hard cap on orchestrator agent/tool steps (spec: MAX_ITERATIONS = 20).
    max_iterations: int = 20

    # Persistence + at-rest encryption.
    database_url: str = "sqlite:///./mediassist.db"
    encryption_key: str | None = None

    # API access key for RBAC. When unset (dev), the key check is skipped but a
    # valid role header is still required.
    api_key: str | None = None


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
