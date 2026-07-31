"""Structured error envelope returned by every non-2xx response."""

from typing import Any

from pydantic import BaseModel


class ErrorBody(BaseModel):
    """The ``error`` object inside the envelope."""

    code: str
    message: str
    details: list[dict[str, Any]] = []


class ErrorResponse(BaseModel):
    """Top-level error envelope: ``{"error": {code, message, details}}``."""

    error: ErrorBody

    @classmethod
    def build(
        cls, code: str, message: str, details: list[dict[str, Any]] | None = None
    ) -> "ErrorResponse":
        """Convenience constructor."""
        return cls(error=ErrorBody(code=code, message=message, details=details or []))
