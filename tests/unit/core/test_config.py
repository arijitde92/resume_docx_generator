"""Settings unit tests."""

import pytest

from app.core.config import Settings


def test_defaults() -> None:
    settings = Settings(_env_file=None)
    assert settings.max_concurrent_requests == 4
    assert settings.default_template == "modern"
    assert settings.max_request_size_mb == 2.0


def test_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAX_CONCURRENT_REQUESTS", "8")
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")
    settings = Settings(_env_file=None)
    assert settings.max_concurrent_requests == 8
    assert settings.log_level == "DEBUG"


def test_size_limit_in_bytes() -> None:
    settings = Settings(_env_file=None, max_request_size_mb=1.5)
    assert settings.max_request_size_bytes == int(1.5 * 1024 * 1024)
