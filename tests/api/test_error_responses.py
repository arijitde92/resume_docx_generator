"""Error-path API tests: 400, 404, 413, 415, 422 with the structured envelope."""

import httpx

from tests.conftest import load_fixture


def assert_error_envelope(body: dict[str, object], code: str) -> None:
    assert "error" in body
    error = body["error"]
    assert isinstance(error, dict)
    assert error["code"] == code
    assert isinstance(error["message"], str) and error["message"]
    assert isinstance(error["details"], list)


async def test_malformed_json_returns_400(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/resume/generate",
        content=b'{"metadata": {broken',
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 400
    assert_error_envelope(response.json(), "BAD_REQUEST")


async def test_unknown_template_returns_404(client: httpx.AsyncClient) -> None:
    payload = load_fixture("minimal_resume.json")
    payload["metadata"]["request_id"] = "unknown-template"
    payload["metadata"]["template"] = "executive"
    response = await client.post("/api/v1/resume/generate", json=payload)
    assert response.status_code == 404
    body = response.json()
    assert_error_envelope(body, "TEMPLATE_NOT_FOUND")
    assert body["error"]["details"][0]["available"] == ["modern"]


async def test_wrong_media_type_returns_415(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/resume/generate",
        content=b"metadata=none",
        headers={"content-type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 415
    assert_error_envelope(response.json(), "UNSUPPORTED_MEDIA_TYPE")


async def test_missing_content_type_returns_415(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/v1/resume/generate", content=b"{}")
    assert response.status_code == 415


async def test_schema_violation_returns_422(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/v1/resume/generate",
        json={"metadata": {"request_id": "v"}, "resume": {"experience": [{"company": "X"}]}},
    )
    assert response.status_code == 422
    body = response.json()
    assert_error_envelope(body, "VALIDATION_FAILED")
    assert body["error"]["details"], "details must locate the invalid fields"
    assert all(set(d) == {"loc", "msg", "type"} for d in body["error"]["details"])


async def test_422_details_do_not_echo_input_values(client: httpx.AsyncClient) -> None:
    secret = "SuperSecretName"
    response = await client.post(
        "/api/v1/resume/generate",
        json={
            "metadata": {"request_id": "priv"},
            "resume": {"personal_information": {"name": secret, "email": "bad-email"}},
        },
    )
    assert response.status_code == 422
    assert secret not in response.text


async def test_payload_too_large_returns_413(client: httpx.AsyncClient) -> None:
    payload = load_fixture("minimal_resume.json")
    payload["metadata"]["request_id"] = "huge"
    payload["resume"]["summary"] = "x" * (2 * 1024 * 1024)  # limit is 1MB in tests
    response = await client.post("/api/v1/resume/generate", json=payload)
    assert response.status_code == 413
    assert_error_envelope(response.json(), "PAYLOAD_TOO_LARGE")


async def test_unknown_route_uses_envelope(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/v1/resume/nope")
    assert response.status_code == 404
    assert "error" in response.json()


async def test_invalid_section_order_returns_422(client: httpx.AsyncClient) -> None:
    payload = load_fixture("minimal_resume.json")
    payload["metadata"]["request_id"] = "bad-order"
    payload["metadata"]["section_order"] = ["summary", "summary"]
    response = await client.post("/api/v1/resume/generate", json=payload)
    assert response.status_code == 422
