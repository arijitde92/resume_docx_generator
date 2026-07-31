"""Resume generation orchestration.

Coordinates the full request lifecycle: concurrency slot → idempotency →
threaded render → post-render validation → response payload, with the
request tracker updated at every exit path.
"""

from dataclasses import dataclass
from time import perf_counter

import anyio.to_thread

from app.core.concurrency import ConcurrencyLimiter
from app.core.config import Settings
from app.core.exceptions import (
    AppError,
    ConcurrencyLimitError,
    DocumentValidationError,
    DuplicateRequestError,
    RenderError,
)
from app.core.logging import get_logger
from app.core.tracking import RequestTracker
from app.schemas.request import GenerateResumeRequest
from app.templates.engine import RenderEngine
from app.validators.document import DocxValidator

DOCX_MEDIA_TYPE = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

logger = get_logger(__name__)


@dataclass(frozen=True)
class GeneratedDocument:
    """The successful result of one generation request."""

    content: bytes
    filename: str
    media_type: str = DOCX_MEDIA_TYPE


class ResumeGenerationService:
    """Coordinates rendering, validation, limits, and tracking."""

    def __init__(
        self,
        engine: RenderEngine,
        validator: DocxValidator,
        tracker: RequestTracker,
        limiter: ConcurrencyLimiter,
        settings: Settings,
    ) -> None:
        self._engine = engine
        self._validator = validator
        self._tracker = tracker
        self._limiter = limiter
        self._settings = settings

    async def generate(self, request: GenerateResumeRequest) -> GeneratedDocument:
        """Generate a DOCX for ``request``.

        Raises the appropriate :class:`AppError` subclass on every
        failure path (409, 429, 404, 500, 503 …).
        """
        request_id = request.metadata.request_id
        template_name = request.metadata.template or self._settings.default_template

        if not self._tracker.start(request_id, template_name):
            raise DuplicateRequestError(
                f"Request id '{request_id}' was already accepted recently",
                details=[{"request_id": request_id}],
            )

        started = perf_counter()
        logger.info("generation_started", template=template_name)
        try:
            try:
                async with self._limiter.slot():
                    docx_bytes, expectation = await anyio.to_thread.run_sync(
                        self._engine.render, request, template_name
                    )
                    report = await anyio.to_thread.run_sync(
                        self._validator.validate, docx_bytes, expectation
                    )
            except ConcurrencyLimitError:
                logger.warning("generation_rejected_concurrency", template=template_name)
                raise

            if not report.passed:
                raise DocumentValidationError(
                    "Generated document failed post-render validation",
                    details=report.as_details(),
                )

            duration_ms = (perf_counter() - started) * 1000.0
            self._tracker.complete(request_id, duration_ms, expectation.sections_rendered)
            logger.info(
                "generation_completed",
                template=template_name,
                duration_ms=round(duration_ms, 2),
                sections_rendered=expectation.sections_rendered,
                validation="passed",
                document_bytes=len(docx_bytes),
            )
            return GeneratedDocument(
                content=docx_bytes, filename=request.metadata.safe_document_name()
            )
        except AppError as error:
            duration_ms = (perf_counter() - started) * 1000.0
            self._tracker.fail(request_id, error.code, duration_ms)
            logger.error(
                "generation_failed",
                template=template_name,
                duration_ms=round(duration_ms, 2),
                error_code=error.code,
            )
            raise
        except Exception as exc:
            duration_ms = (perf_counter() - started) * 1000.0
            self._tracker.fail(request_id, RenderError.code, duration_ms)
            logger.exception(
                "generation_crashed", template=template_name, duration_ms=round(duration_ms, 2)
            )
            raise RenderError("Resume generation failed unexpectedly") from exc
