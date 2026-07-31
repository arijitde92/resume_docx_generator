"""GET /api/v1/resume/status/{request_id} — request lifecycle lookup.

Lets a caller that timed out (or another system) check whether a
generation request is in progress, completed, or failed — pairing with
the idempotency behaviour of the generate endpoint.
"""

from fastapi import APIRouter

from app.api.deps import TrackerDep
from app.core.exceptions import RequestNotFoundError
from app.schemas.errors import ErrorResponse
from app.schemas.status import RequestStatusResponse

router = APIRouter()


@router.get(
    "/resume/status/{request_id}",
    summary="Check the status of a generation request",
    responses={404: {"model": ErrorResponse}},
)
async def get_request_status(request_id: str, tracker: TrackerDep) -> RequestStatusResponse:
    """Return lifecycle status for a previously submitted request id."""
    record = tracker.get(request_id)
    if record is None:
        raise RequestNotFoundError(
            f"No request with id '{request_id}' is known (it may have expired)",
            details=[{"request_id": request_id}],
        )
    return RequestStatusResponse.from_record(record)
