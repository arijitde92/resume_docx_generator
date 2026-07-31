"""Hyperlink relationships: every URL must be a real external Word hyperlink."""

import io
import re
import zipfile

import pytest

from app.schemas.request import GenerateResumeRequest
from app.templates.engine import RenderEngine
from app.templates.registry import load_builtin_templates, registry
from tests.conftest import load_fixture


@pytest.fixture(scope="module")
def rendered() -> tuple[bytes, object]:
    load_builtin_templates()
    engine = RenderEngine(registry)
    request = GenerateResumeRequest.model_validate(load_fixture("full_resume.json"))
    return engine.render(request, "modern")


def rels_xml(docx_bytes: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as archive:
        return archive.read("word/_rels/document.xml.rels").decode("utf-8")


def test_expected_urls_are_external_relationships(rendered: tuple[bytes, object]) -> None:
    docx_bytes, expectation = rendered
    xml = rels_xml(docx_bytes)
    for url in expectation.hyperlink_urls:  # type: ignore[attr-defined]
        pattern = re.compile(
            rf'Target="{re.escape(url)}"[^>]*TargetMode="External"|'
            rf'TargetMode="External"[^>]*Target="{re.escape(url)}"'
        )
        assert pattern.search(xml), f"{url} not an external relationship"


def test_contact_links_include_tel_and_mailto(rendered: tuple[bytes, object]) -> None:
    docx_bytes, _ = rendered
    xml = rels_xml(docx_bytes)
    assert 'Target="tel:+918981800329"' in xml
    assert 'Target="mailto:arijitde2050@gmail.com"' in xml


def test_every_hyperlink_element_resolves(rendered: tuple[bytes, object]) -> None:
    docx_bytes, _ = rendered
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as archive:
        document_xml = archive.read("word/document.xml").decode("utf-8")
    rel_ids_used = set(re.findall(r'<w:hyperlink[^>]*r:id="([^"]+)"', document_xml))
    rel_ids_defined = set(re.findall(r'<Relationship[^>]*Id="([^"]+)"', rels_xml(docx_bytes)))
    assert rel_ids_used, "document contains no hyperlinks"
    assert rel_ids_used <= rel_ids_defined


def test_no_plain_url_without_hyperlink(rendered: tuple[bytes, object]) -> None:
    # The project URL must appear inside a hyperlink element, not as plain text.
    docx_bytes, _ = rendered
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as archive:
        document_xml = archive.read("word/document.xml").decode("utf-8")
    project_url = "https://github.com/arijitde92/Doctor_Appointment_Scheduler"
    for match in re.finditer(re.escape(project_url), document_xml):
        preceding = document_xml[: match.start()]
        last_hyperlink_open = preceding.rfind("<w:hyperlink")
        last_hyperlink_close = preceding.rfind("</w:hyperlink>")
        assert last_hyperlink_open > last_hyperlink_close, "URL rendered outside a hyperlink"
