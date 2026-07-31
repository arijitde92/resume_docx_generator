"""Application error taxonomy.

Every failure mode the API can report maps to exactly one ``AppError``
subclass carrying its HTTP status and stable machine-readable code.
The API layer serializes these into the documented error envelope::

    {"error": {"code": "...", "message": "...", "details": [...]}}
"""

from typing import Any, ClassVar


class AppError(Exception):
    """Base class for all expected application errors."""

    http_status: ClassVar[int] = 500
    code: ClassVar[str] = "INTERNAL_ERROR"

    def __init__(self, message: str, details: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details: list[dict[str, Any]] = details or []


class BadRequestError(AppError):
    """Malformed request body (e.g. invalid JSON)."""

    http_status = 400
    code = "BAD_REQUEST"


class TemplateNotFoundError(AppError):
    """The requested template name is not registered."""

    http_status = 404
    code = "TEMPLATE_NOT_FOUND"


class RequestNotFoundError(AppError):
    """Status lookup for an unknown or expired request id."""

    http_status = 404
    code = "REQUEST_NOT_FOUND"


class DuplicateRequestError(AppError):
    """A request with the same request_id was already accepted recently."""

    http_status = 409
    code = "DUPLICATE_REQUEST"


class PayloadTooLargeError(AppError):
    """Request body exceeded the configured size limit."""

    http_status = 413
    code = "PAYLOAD_TOO_LARGE"


class UnsupportedMediaTypeError(AppError):
    """Request Content-Type is not application/json."""

    http_status = 415
    code = "UNSUPPORTED_MEDIA_TYPE"


class ConcurrencyLimitError(AppError):
    """All render slots are busy; the request was rejected immediately."""

    http_status = 429
    code = "TOO_MANY_REQUESTS"


class RenderError(AppError):
    """The template engine failed while producing the document."""

    http_status = 500
    code = "RENDER_FAILED"


class DocumentValidationError(AppError):
    """The generated document failed post-render sanity checks."""

    http_status = 500
    code = "DOCUMENT_VALIDATION_FAILED"


class TemplateUnavailableError(AppError):
    """The template exists but could not be loaded/instantiated."""

    http_status = 503
    code = "TEMPLATE_UNAVAILABLE"
