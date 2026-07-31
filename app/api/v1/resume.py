"""POST /api/v1/resume/generate — the core endpoint.

The body is parsed manually (rather than as a typed parameter) so the
distinct failure modes keep their proper status codes: wrong media type
→ 415, oversized body → 413, malformed JSON → 400, schema violations →
422. FastAPI's automatic body handling would fold most of those into 422.
"""

import json
from typing import Any

from fastapi import APIRouter, Request, Response

from app.api.deps import ServiceDep, SettingsDep
from app.core.exceptions import (
    BadRequestError,
    PayloadTooLargeError,
    UnsupportedMediaTypeError,
)
from app.schemas.errors import ErrorResponse
from app.schemas.request import GenerateResumeRequest
from app.services.generation import DOCX_MEDIA_TYPE

router = APIRouter()

_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    status: {"model": ErrorResponse} for status in (400, 404, 409, 413, 415, 422, 429, 500, 503)
}


@router.post(
    "/resume/generate",
    summary="Generate a resume DOCX",
    responses={
        200: {
            "content": {DOCX_MEDIA_TYPE: {}},
            "description": "The generated DOCX document.",
        },
        **_ERROR_RESPONSES,
    },
)
async def generate_resume(request: Request, service: ServiceDep, settings: SettingsDep) -> Response:
    """Render the submitted resume JSON into a DOCX and return it."""
    _require_json_content_type(request)
    body = await request.body()
    if len(body) > settings.max_request_size_bytes:
        raise PayloadTooLargeError(
            f"Request body exceeds the {settings.max_request_size_bytes} byte limit",
            details=[{"limit_bytes": settings.max_request_size_bytes}],
        )
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise BadRequestError(
            "Request body is not valid JSON",
            details=[{"line": exc.lineno, "column": exc.colno, "reason": exc.msg}],
        ) from exc

    generate_request = GenerateResumeRequest.model_validate(payload)  # ValidationError → 422
    document = await service.generate(generate_request)
    return Response(
        content=document.content,
        media_type=document.media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{document.filename}"',
            "Content-Length": str(len(document.content)),
        },
    )


def _require_json_content_type(request: Request) -> None:
    """415 unless the request declares an application/json body."""
    content_type = request.headers.get("content-type", "")
    media_type = content_type.split(";")[0].strip().lower()
    if media_type != "application/json":
        raise UnsupportedMediaTypeError(
            f"Content-Type must be application/json, got '{content_type or 'none'}'",
            details=[{"received": content_type}],
        )
