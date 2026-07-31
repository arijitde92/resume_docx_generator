"""DocxValidator tests against good and deliberately broken documents."""

import io

import pytest
from docx import Document

from app.schemas.enums import PageSize
from app.schemas.request import GenerateResumeRequest
from app.styles.stylesheet import STYLE_NAMES
from app.templates.engine import RenderEngine, RenderExpectation
from app.templates.registry import load_builtin_templates, registry
from app.validators.document import DocxValidator
from tests.conftest import load_fixture


@pytest.fixture(scope="module")
def good_render() -> tuple[bytes, RenderExpectation]:
    load_builtin_templates()
    engine = RenderEngine(registry)
    request = GenerateResumeRequest.model_validate(load_fixture("full_resume.json"))
    return engine.render(request, "modern")


def failed_checks(docx_bytes: bytes, expectation: RenderExpectation) -> set[str]:
    report = DocxValidator().validate(docx_bytes, expectation)
    return {failure.check for failure in report.failures}


def test_good_document_passes(good_render: tuple[bytes, RenderExpectation]) -> None:
    report = DocxValidator().validate(*good_render)
    assert report.passed
    assert "opens_cleanly" in report.checks_run
    assert "hyperlinks" in report.checks_run


def test_corrupt_bytes_fail_open_check(good_render: tuple[bytes, RenderExpectation]) -> None:
    _, expectation = good_render
    checks = failed_checks(b"this is not a docx file", expectation)
    assert checks == {"opens_cleanly"}


def test_missing_style_detected(good_render: tuple[bytes, RenderExpectation]) -> None:
    docx_bytes, expectation = good_render
    tampered = RenderExpectation(**{**expectation.__dict__})
    tampered.style_names = [*expectation.style_names, "RgNonexistent"]
    assert "styles_present" in failed_checks(docx_bytes, tampered)


def test_missing_heading_detected(good_render: tuple[bytes, RenderExpectation]) -> None:
    docx_bytes, expectation = good_render
    tampered = RenderExpectation(**{**expectation.__dict__})
    tampered.headings = [*expectation.headings, "AWARDS"]
    assert "sections_present" in failed_checks(docx_bytes, tampered)


def test_missing_hyperlink_detected(good_render: tuple[bytes, RenderExpectation]) -> None:
    docx_bytes, expectation = good_render
    tampered = RenderExpectation(**{**expectation.__dict__})
    tampered.hyperlink_urls = [*expectation.hyperlink_urls, "https://never-rendered.example.com"]
    assert "hyperlinks" in failed_checks(docx_bytes, tampered)


def test_wrong_margins_detected(good_render: tuple[bytes, RenderExpectation]) -> None:
    docx_bytes, expectation = good_render
    tampered = RenderExpectation(**{**expectation.__dict__})
    tampered.margin_in = 1.0  # document was rendered with 0.75
    assert "page_setup" in failed_checks(docx_bytes, tampered)


def test_orphan_heading_detected(good_render: tuple[bytes, RenderExpectation]) -> None:
    _, expectation = good_render
    document = Document()
    from app.styles.factory import StyleFactory
    from app.templates.modern.stylesheet import build_stylesheet

    StyleFactory().apply(document, build_stylesheet(PageSize.LETTER))
    document.add_paragraph("Body text first.", style=STYLE_NAMES["body"])
    document.add_paragraph("LONELY HEADING", style=STYLE_NAMES["section_heading"])
    buffer = io.BytesIO()
    document.save(buffer)

    minimal = RenderExpectation(
        template="modern",
        page_size=expectation.page_size,
        margin_in=0.75,
        page_width_in=8.5,
        page_height_in=11.0,
    )
    checks = failed_checks(buffer.getvalue(), minimal)
    assert "no_orphan_headings" in checks


def test_empty_table_detected(good_render: tuple[bytes, RenderExpectation]) -> None:
    _, expectation = good_render
    document = Document()
    document.add_table(rows=2, cols=2)
    buffer = io.BytesIO()
    document.save(buffer)
    minimal = RenderExpectation(
        template="modern",
        page_size=expectation.page_size,
        margin_in=0.75,
        page_width_in=8.5,
        page_height_in=11.0,
    )
    checks = failed_checks(buffer.getvalue(), minimal)
    assert "no_empty_tables" in checks
