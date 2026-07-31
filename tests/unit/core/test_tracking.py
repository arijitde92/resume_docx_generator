"""RequestTracker unit tests (idempotency + status lifecycle + TTL)."""

from app.core.tracking import RequestStatus, RequestTracker


class FakeClock:
    """Deterministic monotonic clock."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


def make_tracker(ttl: float = 60.0) -> tuple[RequestTracker, FakeClock]:
    clock = FakeClock()
    return RequestTracker(ttl_seconds=ttl, clock=clock), clock


def test_first_start_accepted_duplicate_rejected() -> None:
    tracker, _ = make_tracker()
    assert tracker.start("req-1", "modern") is True
    assert tracker.start("req-1", "modern") is False


def test_duplicate_allowed_after_ttl_expiry() -> None:
    tracker, clock = make_tracker(ttl=60.0)
    assert tracker.start("req-1", "modern") is True
    clock.advance(61.0)
    assert tracker.start("req-1", "modern") is True


def test_lifecycle_completed() -> None:
    tracker, _ = make_tracker()
    tracker.start("req-1", "modern")
    record = tracker.get("req-1")
    assert record is not None
    assert record.status is RequestStatus.IN_PROGRESS

    tracker.complete("req-1", duration_ms=123.4, sections_rendered=["summary", "skills"])
    record = tracker.get("req-1")
    assert record is not None
    assert record.status is RequestStatus.COMPLETED
    assert record.duration_ms == 123.4
    assert record.sections_rendered == ["summary", "skills"]
    assert record.completed_at is not None


def test_lifecycle_failed() -> None:
    tracker, _ = make_tracker()
    tracker.start("req-1", "modern")
    tracker.fail("req-1", "RENDER_FAILED", duration_ms=10.0)
    record = tracker.get("req-1")
    assert record is not None
    assert record.status is RequestStatus.FAILED
    assert record.error_code == "RENDER_FAILED"


def test_get_unknown_returns_none_and_expiry_purges() -> None:
    tracker, clock = make_tracker(ttl=30.0)
    assert tracker.get("nope") is None
    tracker.start("req-1", "modern")
    assert len(tracker) == 1
    clock.advance(31.0)
    assert tracker.get("req-1") is None
    assert len(tracker) == 0


def test_updates_to_unknown_ids_are_ignored() -> None:
    tracker, _ = make_tracker()
    tracker.complete("ghost", duration_ms=1.0, sections_rendered=[])
    tracker.fail("ghost", "X")
    assert tracker.get("ghost") is None
