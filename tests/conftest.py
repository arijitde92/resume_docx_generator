"""Shared fixtures: app instance, HTTP client, render context, payload loaders."""

import io
import json
import zipfile
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from docx import Document
from fastapi import FastAPI

from app.components.base import RenderContext
from app.core.config import Settings
from app.main import create_app
from app.schemas.enums import PageSize
from app.styles.factory import StyleFactory
from app.templates.measure import TextMeasurer
from app.templates.modern.stylesheet import build_stylesheet

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> dict[str, Any]:
    """Load a JSON payload from tests/fixtures."""
    return json.loads((FIXTURES_DIR / name).read_text())  # type: ignore[no-any-return]


@pytest.fixture
def test_settings() -> Settings:
    """Settings tuned for fast, isolated tests."""
    return Settings(
        log_level="WARNING",
        max_concurrent_requests=4,
        default_template="modern",
        max_request_size_mb=1.0,
        request_ttl_seconds=600.0,
    )


@pytest.fixture
async def app(test_settings: Settings) -> AsyncIterator[FastAPI]:
    """A fully wired application with its lifespan running."""
    application = create_app(test_settings)
    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    """Async HTTP client bound to the test app."""
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as http:
        yield http


@pytest.fixture
def render_ctx() -> RenderContext:
    """A fresh RenderContext with the modern stylesheet on Letter paper."""
    sheet = build_stylesheet(PageSize.LETTER)
    document = Document()
    StyleFactory().apply(document, sheet)
    return RenderContext(
        document=document,
        sheet=sheet,
        measurer=TextMeasurer(),
        remaining_pt=sheet.geometry.content_height_pt,
    )


def docx_xml(docx_bytes: bytes, part: str = "word/document.xml") -> str:
    """Raw XML of one part inside a DOCX byte string."""
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as archive:
        return archive.read(part).decode("utf-8")


def paragraph_xml(ctx: RenderContext) -> str:
    """Serialized XML of the document built on a render context."""
    buffer = io.BytesIO()
    ctx.document.save(buffer)
    return docx_xml(buffer.getvalue())
