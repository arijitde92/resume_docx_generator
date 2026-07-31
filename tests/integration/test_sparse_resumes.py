"""Sparse payloads: the renderer must handle any subset of sections."""

import io

import pytest
from docx import Document

from app.schemas.request import GenerateResumeRequest
from app.templates.engine import RenderEngine
from app.templates.registry import load_builtin_templates, registry
from app.validators.document import DocxValidator
from tests.conftest import load_fixture


@pytest.fixture(scope="module")
def engine() -> RenderEngine:
    load_builtin_templates()
    return RenderEngine(registry)


def render_and_validate(engine: RenderEngine, payload: dict[str, object]) -> Document:  # type: ignore[valid-type]
    request = GenerateResumeRequest.model_validate(payload)
    docx_bytes, expectation = engine.render(request, "modern")
    report = DocxValidator().validate(docx_bytes, expectation)
    assert report.passed, report.as_details()
    return Document(io.BytesIO(docx_bytes))


def headings_of(document: object) -> list[str]:
    from docx.document import Document as DocumentType

    assert isinstance(document, DocumentType)
    return [
        p.text
        for p in document.paragraphs
        if p.style is not None and p.style.name == "RgSectionHeading"
    ]


def test_publications_only(engine: RenderEngine) -> None:
    document = render_and_validate(engine, load_fixture("publications_only.json"))
    assert headings_of(document) == ["PUBLICATIONS"]


def test_no_education(engine: RenderEngine) -> None:
    document = render_and_validate(engine, load_fixture("no_education.json"))
    headings = headings_of(document)
    assert "EDUCATION" not in headings
    assert "VOLUNTEERING" in headings  # custom section rendered


def test_empty_experience_list_skips_section(engine: RenderEngine) -> None:
    payload = {
        "metadata": {"request_id": "empty-exp"},
        "resume": {
            "personal_information": {"name": "No Jobs"},
            "summary": "Summary only.",
            "experience": [],
        },
    }
    document = render_and_validate(engine, payload)
    assert headings_of(document) == ["PROFESSIONAL SUMMARY"]


def test_resume_with_no_orderable_sections(engine: RenderEngine) -> None:
    payload = {
        "metadata": {"request_id": "header-only"},
        "resume": {"personal_information": {"name": "Just A. Name"}},
    }
    document = render_and_validate(engine, payload)
    assert headings_of(document) == []
    assert any("Just A. Name" in p.text for p in document.paragraphs)


def test_sections_missing_from_order_are_not_rendered(engine: RenderEngine) -> None:
    payload = load_fixture("full_resume.json")
    payload["metadata"]["section_order"] = ["skills", "summary"]
    document = render_and_validate(engine, payload)
    assert headings_of(document) == ["SKILLS", "PROFESSIONAL SUMMARY"]
