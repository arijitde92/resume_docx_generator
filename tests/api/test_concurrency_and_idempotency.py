"""Concurrency (429), idempotency (409), and status-endpoint API tests."""

import asyncio
import threading

import httpx
from fastapi import FastAPI

from app.services.generation import ResumeGenerationService
from app.templates.engine import RenderEngine
from tests.conftest import load_fixture


def payload_with_id(request_id: str) -> dict[str, object]:
    payload = load_fixture("minimal_resume.json")
    payload["metadata"]["request_id"] = request_id
    return payload


class BlockingEngine:
    """Engine stub whose render blocks until released (runs in a thread)."""

    def __init__(self, real: RenderEngine) -> None:
        self._real = real
        self.release = threading.Event()
        self.started = 0

    def render(self, request: object, template_name: str) -> object:
        self.started += 1
        assert self.release.wait(timeout=30), "release event never set"
        return self._real.render(request, template_name)  # type: ignore[arg-type]


async def test_fifth_concurrent_request_gets_429(app: FastAPI, client: httpx.AsyncClient) -> None:
    service: ResumeGenerationService = app.state.service
    blocking = BlockingEngine(service._engine)
    service._engine = blocking  # type: ignore[assignment]
    try:
        tasks = [
            asyncio.create_task(
                client.post("/api/v1/resume/generate", json=payload_with_id(f"conc-{i}"))
            )
            for i in range(5)
        ]
        # Wait until four renders occupy all slots and the fifth is rejected.
        for _ in range(200):
            await asyncio.sleep(0.01)
            done_count = sum(task.done() for task in tasks)
            if blocking.started >= 4 and done_count >= 1:
                break
        blocking.release.set()
        responses = await asyncio.gather(*tasks)
    finally:
        blocking.release.set()
        service._engine = blocking._real  # type: ignore[assignment]

    statuses = sorted(response.status_code for response in responses)
    assert statuses == [200, 200, 200, 200, 429]
    rejected = next(r for r in responses if r.status_code == 429)
    assert rejected.json()["error"]["code"] == "TOO_MANY_REQUESTS"
    assert rejected.headers.get("retry-after") == "1"


async def test_duplicate_request_id_gets_409(client: httpx.AsyncClient) -> None:
    payload = payload_with_id("dup-1")
    first = await client.post("/api/v1/resume/generate", json=payload)
    assert first.status_code == 200
    second = await client.post("/api/v1/resume/generate", json=payload)
    assert second.status_code == 409
    assert second.json()["error"]["code"] == "DUPLICATE_REQUEST"


async def test_failed_request_id_may_be_retried(client: httpx.AsyncClient) -> None:
    payload = payload_with_id("retry-after-404")
    payload["metadata"]["template"] = "does-not-exist"
    first = await client.post("/api/v1/resume/generate", json=payload)
    assert first.status_code == 404

    payload["metadata"]["template"] = "modern"
    second = await client.post("/api/v1/resume/generate", json=payload)
    assert second.status_code == 200


async def test_status_completed_after_success(client: httpx.AsyncClient) -> None:
    await client.post("/api/v1/resume/generate", json=payload_with_id("status-ok"))
    response = await client.get("/api/v1/resume/status/status-ok")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "completed"
    assert body["template"] == "modern"
    assert body["duration_ms"] > 0
    assert "summary" in body["sections_rendered"]


async def test_status_failed_after_error(client: httpx.AsyncClient) -> None:
    payload = payload_with_id("status-fail")
    payload["metadata"]["template"] = "ghost"
    await client.post("/api/v1/resume/generate", json=payload)
    response = await client.get("/api/v1/resume/status/status-fail")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "failed"
    assert body["error_code"] == "TEMPLATE_NOT_FOUND"


async def test_status_in_progress_while_rendering(app: FastAPI, client: httpx.AsyncClient) -> None:
    service: ResumeGenerationService = app.state.service
    blocking = BlockingEngine(service._engine)
    service._engine = blocking  # type: ignore[assignment]
    try:
        task = asyncio.create_task(
            client.post("/api/v1/resume/generate", json=payload_with_id("status-progress"))
        )
        for _ in range(200):
            await asyncio.sleep(0.01)
            if blocking.started:
                break
        status = await client.get("/api/v1/resume/status/status-progress")
        assert status.status_code == 200
        assert status.json()["status"] == "in_progress"
        blocking.release.set()
        response = await task
        assert response.status_code == 200
    finally:
        blocking.release.set()
        service._engine = blocking._real  # type: ignore[assignment]


async def test_status_unknown_request_returns_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/resume/status/never-seen")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "REQUEST_NOT_FOUND"


async def test_status_response_contains_no_resume_content(client: httpx.AsyncClient) -> None:
    await client.post("/api/v1/resume/generate", json=payload_with_id("status-privacy"))
    response = await client.get("/api/v1/resume/status/status-privacy")
    assert "Jane Doe" not in response.text
    assert "jane.doe@example.com" not in response.text
