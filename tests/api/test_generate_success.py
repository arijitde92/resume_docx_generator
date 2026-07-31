"""Happy-path API tests for POST /api/v1/resume/generate."""

import httpx

from app.services.generation import DOCX_MEDIA_TYPE
from tests.conftest import load_fixture


async def test_generate_returns_docx(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/v1/resume/generate", json=load_fixture("full_resume.json"))
    assert response.status_code == 200
    assert response.headers["content-type"] == DOCX_MEDIA_TYPE
    assert 'filename="Arijit De Resume.docx"' in response.headers["content-disposition"]
    assert response.content[:4] == b"PK\x03\x04"  # ZIP magic → real DOCX
    assert "x-request-id" in response.headers


async def test_generate_minimal_resume(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/resume/generate", json=load_fixture("minimal_resume.json")
    )
    assert response.status_code == 200
    assert 'filename="minimal-001.docx"' in response.headers["content-disposition"]


async def test_octet_stream_never_used_for_success(client: httpx.AsyncClient) -> None:
    payload = load_fixture("minimal_resume.json")
    payload["metadata"]["request_id"] = "content-type-check"
    response = await client.post("/api/v1/resume/generate", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/vnd.openxmlformats")


async def test_health_probes(client: httpx.AsyncClient) -> None:
    live = await client.get("/health/live")
    assert live.status_code == 200
    ready = await client.get("/health/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["templates"] == ["modern"]
    assert body["max_concurrent"] == 4
    assert body["active_renders"] == 0
