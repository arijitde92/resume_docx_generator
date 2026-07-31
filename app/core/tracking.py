"""Request lifecycle tracking.

A single in-memory, TTL-bounded store serves two purposes:

* **Idempotency** — a ``request_id`` seen again within the TTL is a
  duplicate (HTTP 409).
* **Status lookup** — ``GET /api/v1/resume/status/{request_id}`` reports
  whether a request is in progress, completed, or failed.

Records never contain resume content — only lifecycle metadata.

Scope: per-process. Each container runs one worker, so status is
per-task; a shared store (Redis/DynamoDB) is the documented upgrade path
for multi-task deployments.
"""

import enum
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from threading import Lock


class RequestStatus(enum.StrEnum):
    """Lifecycle states of a generation request."""

    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class RequestRecord:
    """Lifecycle metadata for one generation request (no resume content)."""

    request_id: str
    status: RequestStatus
    template: str
    submitted_at: datetime
    completed_at: datetime | None = None
    duration_ms: float | None = None
    error_code: str | None = None
    sections_rendered: list[str] = field(default_factory=list)
    expires_at_monotonic: float = 0.0


class RequestTracker:
    """TTL-bounded request registry providing idempotency + status lookup.

    A ``Lock`` guards the map so the tracker stays correct even if
    accessed from worker threads; the injectable ``clock`` (monotonic
    seconds) makes TTL behaviour deterministic in tests.
    """

    def __init__(self, ttl_seconds: float, clock: Callable[[], float] = time.monotonic) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be > 0")
        self._ttl = ttl_seconds
        self._clock = clock
        self._records: dict[str, RequestRecord] = {}
        self._lock = Lock()

    def start(self, request_id: str, template: str) -> bool:
        """Register a new request.

        Returns:
            ``True`` if the id was unseen (request may proceed);
            ``False`` if it is a duplicate within the TTL.

        A request whose previous attempt FAILED may be retried with the
        same id — only in-progress and completed requests are duplicates.
        """
        with self._lock:
            self._purge_expired_locked()
            existing = self._records.get(request_id)
            if existing is not None and existing.status is not RequestStatus.FAILED:
                return False
            self._records[request_id] = RequestRecord(
                request_id=request_id,
                status=RequestStatus.IN_PROGRESS,
                template=template,
                submitted_at=datetime.now(UTC),
                expires_at_monotonic=self._clock() + self._ttl,
            )
            return True

    def complete(self, request_id: str, duration_ms: float, sections_rendered: list[str]) -> None:
        """Mark a request as successfully completed."""
        with self._lock:
            record = self._records.get(request_id)
            if record is None:  # pragma: no cover - defensive
                return
            record.status = RequestStatus.COMPLETED
            record.completed_at = datetime.now(UTC)
            record.duration_ms = duration_ms
            record.sections_rendered = list(sections_rendered)

    def fail(self, request_id: str, error_code: str, duration_ms: float | None = None) -> None:
        """Mark a request as failed with the given error code."""
        with self._lock:
            record = self._records.get(request_id)
            if record is None:  # pragma: no cover - defensive
                return
            record.status = RequestStatus.FAILED
            record.completed_at = datetime.now(UTC)
            record.duration_ms = duration_ms
            record.error_code = error_code

    def get(self, request_id: str) -> RequestRecord | None:
        """Return the record for ``request_id`` or ``None`` if unknown/expired."""
        with self._lock:
            self._purge_expired_locked()
            return self._records.get(request_id)

    def __len__(self) -> int:
        with self._lock:
            self._purge_expired_locked()
            return len(self._records)

    def _purge_expired_locked(self) -> None:
        """Drop expired records. Caller must hold the lock."""
        now = self._clock()
        expired = [rid for rid, rec in self._records.items() if rec.expires_at_monotonic <= now]
        for rid in expired:
            del self._records[rid]
