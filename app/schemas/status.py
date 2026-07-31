"""Response model for the request-status endpoint."""

from datetime import datetime

from pydantic import BaseModel

from app.core.tracking import RequestRecord, RequestStatus


class RequestStatusResponse(BaseModel):
    """Lifecycle status of a previously submitted generation request."""

    request_id: str
    status: RequestStatus
    template: str
    submitted_at: datetime
    completed_at: datetime | None = None
    duration_ms: float | None = None
    error_code: str | None = None
    sections_rendered: list[str] = []

    @classmethod
    def from_record(cls, record: RequestRecord) -> "RequestStatusResponse":
        """Build the API response from a tracker record."""
        return cls(
            request_id=record.request_id,
            status=record.status,
            template=record.template,
            submitted_at=record.submitted_at,
            completed_at=record.completed_at,
            duration_ms=record.duration_ms,
            error_code=record.error_code,
            sections_rendered=record.sections_rendered,
        )
