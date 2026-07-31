"""Centralized exception handling.

Every non-2xx response uses the structured envelope
``{"error": {"code", "message", "details"}}``. Stack traces are logged,
never returned; pydantic error details are sanitized so client payload
values (which may contain personal information) are not echoed back.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.exceptions import AppError, ConcurrencyLimitError
from app.core.logging import get_logger
from app.schemas.errors import ErrorResponse

logger = get_logger(__name__)


def _sanitize_pydantic_errors(errors: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Keep location/message/type; drop echoed input values (may hold PII)."""
    return [
        {
            "loc": list(map(str, error.get("loc", []))),
            "msg": error.get("msg", ""),
            "type": error.get("type", ""),
        }
        for error in errors
    ]


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse.build(code=code, message=message, details=details)
    return JSONResponse(status_code=status_code, content=body.model_dump(), headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach all exception handlers to ``app``."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        headers = {"Retry-After": "1"} if isinstance(exc, ConcurrencyLimitError) else None
        return _error_response(exc.http_status, exc.code, exc.message, exc.details, headers)

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = _sanitize_pydantic_errors(list(exc.errors()))
        return _error_response(422, "VALIDATION_FAILED", "Request validation failed", details)

    @app.exception_handler(ValidationError)
    async def handle_pydantic_validation(request: Request, exc: ValidationError) -> JSONResponse:
        details = _sanitize_pydantic_errors(list(exc.errors()))
        return _error_response(422, "VALIDATION_FAILED", "Request validation failed", details)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return _error_response(exc.status_code, f"HTTP_{exc.status_code}", str(exc.detail))

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_exception", path=request.url.path)
        return _error_response(500, "INTERNAL_ERROR", "An internal error occurred")
