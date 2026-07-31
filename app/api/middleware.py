"""Request middleware: body size limiting and request-context logging."""

import time
import uuid

import structlog
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.exceptions import PayloadTooLargeError
from app.core.logging import get_logger
from app.schemas.errors import ErrorResponse

logger = get_logger(__name__)

REQUEST_ID_HEADER = "X-Request-ID"


class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    """Rejects requests whose declared Content-Length exceeds the limit.

    Chunked requests without a Content-Length are backstopped by a
    second check in the route after the body is read.
    """

    def __init__(self, app: object, max_bytes: int) -> None:
        super().__init__(app)  # type: ignore[arg-type]
        self._max_bytes = max_bytes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        content_length = request.headers.get("content-length", "")
        if content_length.isdigit() and int(content_length) > self._max_bytes:
            error = PayloadTooLargeError(
                f"Request body exceeds the {self._max_bytes} byte limit",
                details=[{"limit_bytes": self._max_bytes}],
            )
            body = ErrorResponse.build(error.code, error.message, error.details)
            return JSONResponse(status_code=error.http_status, content=body.model_dump())
        return await call_next(request)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Binds a request id to the log context and logs start/end/duration."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id, path=request.url.path, method=request.method
        )
        started = time.perf_counter()
        logger.info("request_started")
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = (time.perf_counter() - started) * 1000.0
            logger.exception("request_crashed", duration_ms=round(duration_ms, 2))
            raise
        duration_ms = (time.perf_counter() - started) * 1000.0
        logger.info(
            "request_completed",
            status_code=response.status_code,
            duration_ms=round(duration_ms, 2),
        )
        response.headers[REQUEST_ID_HEADER] = request_id
        return response
