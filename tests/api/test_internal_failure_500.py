"""Internal failure paths: render crashes and post-render validation failures."""

import httpx
from fastapi import FastAPI

from app.services.generation import ResumeGenerationService
from app.validators.report import ValidationReport
from tests.conftest import load_fixture


def payload_with_id(request_id: str) -> dict[str, object]:
    payload = load_fixture("minimal_resume.json")
    payload["metadata"]["request_id"] = request_id
    return payload


class ExplodingEngine:
    def render(self, request: object, template_name: str) -> object:
        raise RuntimeError("internal renderer crash with sensitive path /etc/secret")


class FailingValidator:
    def validate(self, docx_bytes: bytes, expectation: object) -> ValidationReport:
        report = ValidationReport()
        report.add_failure("styles_present", "Required style 'RgBody' is missing")
        report.add_failure("no_orphan_headings", "Heading 'SKILLS' has no content after it")
        return report


async def test_engine_crash_returns_500_without_leaking(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    service: ResumeGenerationService = app.state.service
    original = service._engine
    service._engine = ExplodingEngine()  # type: ignore[assignment]
    try:
        response = await client.post("/api/v1/resume/generate", json=payload_with_id("crash-1"))
    finally:
        service._engine = original

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "RENDER_FAILED"
    assert "/etc/secret" not in response.text  # no internal details leak
    assert "Traceback" not in response.text

    status = await client.get("/api/v1/resume/status/crash-1")
    assert status.json()["status"] == "failed"
    assert status.json()["error_code"] == "RENDER_FAILED"


async def test_validation_failure_returns_500_with_diagnostics(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    service: ResumeGenerationService = app.state.service
    original = service._validator
    service._validator = FailingValidator()  # type: ignore[assignment]
    try:
        response = await client.post("/api/v1/resume/generate", json=payload_with_id("baddoc-1"))
    finally:
        service._validator = original

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "DOCUMENT_VALIDATION_FAILED"
    checks = {detail["check"] for detail in body["error"]["details"]}
    assert checks == {"styles_present", "no_orphan_headings"}
