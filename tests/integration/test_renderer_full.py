"""Full-resume rendering: reopen the DOCX and verify the physical document."""

import io

import pytest
from docx import Document
from docx.shared import Inches

from app.schemas.request import GenerateResumeRequest
from app.styles.stylesheet import STYLE_NAMES
from app.templates.engine import RenderEngine
from app.templates.registry import load_builtin_templates, registry
from app.validators.document import DocxValidator
from tests.conftest import load_fixture


@pytest.fixture(scope="module")
def engine() -> RenderEngine:
    load_builtin_templates()
    return RenderEngine(registry)


def render_fixture(
    engine: RenderEngine, name: str, **metadata_overrides: object
) -> tuple[bytes, object]:
    payload = load_fixture(name)
    payload["metadata"].update(metadata_overrides)
    request = GenerateResumeRequest.model_validate(payload)
    return engine.render(request, request.metadata.template or "modern")


def test_full_resume_renders_and_validates(engine: RenderEngine) -> None:
    docx_bytes, expectation = render_fixture(engine, "full_resume.json")
    report = DocxValidator().validate(docx_bytes, expectation)  # type: ignore[arg-type]
    assert report.passed, report.as_details()


def test_margins_and_page_size_letter(engine: RenderEngine) -> None:
    docx_bytes, _ = render_fixture(engine, "full_resume.json", page_size="letter")
    document = Document(io.BytesIO(docx_bytes))
    section = document.sections[0]
    assert section.left_margin == Inches(0.75)
    assert section.right_margin == Inches(0.75)
    assert section.top_margin == Inches(0.75)
    assert section.bottom_margin == Inches(0.75)
    assert section.page_width == Inches(8.5)
    assert section.page_height == Inches(11.0)


def test_page_size_a4(engine: RenderEngine) -> None:
    docx_bytes, expectation = render_fixture(engine, "full_resume.json", page_size="a4")
    document = Document(io.BytesIO(docx_bytes))
    section = document.sections[0]
    # Word stores page sizes in whole twips (1/1440in), so allow that rounding.
    twip = 635  # EMU
    assert section.page_width is not None and section.page_height is not None
    assert abs(int(section.page_width) - int(Inches(8.27))) <= twip
    assert abs(int(section.page_height) - int(Inches(11.69))) <= twip
    report = DocxValidator().validate(docx_bytes, expectation)  # type: ignore[arg-type]
    assert report.passed, report.as_details()


def test_all_required_styles_exist(engine: RenderEngine) -> None:
    docx_bytes, _ = render_fixture(engine, "full_resume.json")
    document = Document(io.BytesIO(docx_bytes))
    present = {style.name for style in document.styles}
    for name in STYLE_NAMES.values():
        assert name in present


def test_sections_render_in_requested_order(engine: RenderEngine) -> None:
    docx_bytes, _ = render_fixture(engine, "full_resume.json")
    document = Document(io.BytesIO(docx_bytes))
    headings = [
        p.text
        for p in document.paragraphs
        if p.style is not None and p.style.name == "RgSectionHeading"
    ]
    assert headings == [
        "PROFESSIONAL SUMMARY",
        "WORK EXPERIENCE",
        "EDUCATION",
        "SKILLS",
        "PUBLICATIONS",
        "PROJECTS",
        "CERTIFICATIONS",
    ]


def test_font_family_override(engine: RenderEngine) -> None:
    docx_bytes, expectation = render_fixture(engine, "minimal_resume.json", font_family="Arial")
    document = Document(io.BytesIO(docx_bytes))
    body_style = document.styles[STYLE_NAMES["body"]]
    assert body_style.font.name == "Arial"
    report = DocxValidator().validate(docx_bytes, expectation)  # type: ignore[arg-type]
    assert report.passed, report.as_details()


def test_generated_bytes_are_valid_zip(engine: RenderEngine) -> None:
    docx_bytes, _ = render_fixture(engine, "full_resume.json")
    assert docx_bytes[:4] == b"PK\x03\x04"
