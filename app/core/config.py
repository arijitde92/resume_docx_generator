"""Application configuration backed by environment variables.

All runtime tunables live here; nothing else in the codebase reads
``os.environ`` directly.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-driven application settings.

    Every field maps 1:1 to an environment variable of the same
    (upper-cased) name, e.g. ``MAX_CONCURRENT_REQUESTS``.
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "resume-generation-service"
    log_level: str = Field(default="INFO", description="Root log level (DEBUG/INFO/WARNING/ERROR).")
    aws_region: str = Field(default="us-east-1", description="AWS region for deployment metadata.")
    max_concurrent_requests: int = Field(
        default=4,
        ge=1,
        description="Maximum simultaneous resume generations; excess requests receive 429.",
    )
    default_template: str = Field(
        default="modern",
        description="Template used when the request metadata omits one.",
    )
    max_request_size_mb: float = Field(
        default=2.0,
        gt=0,
        description="Maximum accepted request body size in megabytes; larger bodies receive 413.",
    )
    request_ttl_seconds: float = Field(
        default=600.0,
        gt=0,
        description="How long request ids are remembered for idempotency and status lookup.",
    )

    @property
    def max_request_size_bytes(self) -> int:
        """Request body limit expressed in bytes."""
        return int(self.max_request_size_mb * 1024 * 1024)


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings singleton (cached)."""
    return Settings()
