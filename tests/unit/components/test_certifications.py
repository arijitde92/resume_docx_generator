"""Certifications component tests: bullet line + 'Verify here' hyperlink."""

from docx.oxml.ns import qn

from app.components.base import RenderContext
from app.components.certifications import CertificationsComponent, certification_line
from app.schemas.resume import Certification, Resume
from tests.conftest import paragraph_xml


def test_line_formatting() -> None:
    cert = Certification.model_validate(
        {"name": "Multi AI Agent Systems", "issuer": "CrewAI", "year": "2025"}
    )
    assert certification_line(cert) == "Multi AI Agent Systems | CrewAI | 2025"
    bare = Certification.model_validate({"name": "Solo Cert"})
    assert certification_line(bare) == "Solo Cert"


def test_render_with_verify_link(render_ctx: RenderContext) -> None:
    resume = Resume.model_validate(
        {
            "certifications": [
                {
                    "name": "Agentic AI",
                    "issuer": "LinkedIn",
                    "year": "2026",
                    "url": "https://verify.example.com/123",
                },
                {"name": "MCPS", "issuer": "Microsoft"},
            ]
        }
    )
    component = CertificationsComponent()
    for block in component.blocks(resume, render_ctx):
        block.render(render_ctx)

    xml = paragraph_xml(render_ctx)
    assert "CERTIFICATIONS" in xml
    assert "Agentic AI | LinkedIn | 2026" in xml
    assert "Verify" in xml

    hyperlinks = list(render_ctx.document.element.body.iter(qn("w:hyperlink")))
    assert len(hyperlinks) == 1  # only the cert with a URL gets a link
    link_texts = ["".join(t.text or "" for t in link.iter(qn("w:t"))) for link in hyperlinks]
    assert link_texts == ["here"]
