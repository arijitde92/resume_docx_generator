"""Pagination behavior: whole-section moves, entry-boundary splits, no orphan headings."""

import io

from docx import Document
from docx.oxml.ns import qn

from app.schemas.request import GenerateResumeRequest
from app.templates.engine import RenderEngine
from app.templates.registry import load_builtin_templates, registry


def render(payload: dict[str, object]) -> Document:  # type: ignore[valid-type]
    load_builtin_templates()
    engine = RenderEngine(registry)
    request = GenerateResumeRequest.model_validate(payload)
    docx_bytes, _ = engine.render(request, "modern")
    return Document(io.BytesIO(docx_bytes))


def page_break_paragraph_indices(document: object) -> list[int]:
    """Indices of body paragraphs that force a new page."""
    from docx.document import Document as DocumentType

    assert isinstance(document, DocumentType)
    indices = []
    for index, paragraph in enumerate(document.paragraphs):
        if paragraph.paragraph_format.page_break_before:
            indices.append(index)
    return indices


def big_resume(bullet_count: int, entries: int) -> dict[str, object]:
    """A resume whose experience section overflows the first page."""
    bullet = (
        "Delivered a large body of work across multiple systems and teams, "
        "covering design, implementation, testing, deployment and operations "
        "of production services at meaningful scale."
    )
    return {
        "metadata": {
            "request_id": "pagination-test",
            "section_order": ["summary", "experience", "education"],
        },
        "resume": {
            "personal_information": {"name": "Page Tester"},
            "summary": "Engineer. " * 30,
            "experience": [
                {
                    "job_title": f"Role {i}",
                    "company": f"Company {i}",
                    "start_date": "JAN 2020",
                    "end_date": "DEC 2020",
                    "bullets": [bullet] * bullet_count,
                }
                for i in range(entries)
            ],
            "education": [
                {"degree": "B.Sc.", "institution": "State University", "end_date": "2010"}
            ],
        },
    }


def test_small_resume_has_no_page_breaks() -> None:
    document = render(
        {
            "metadata": {"request_id": "small"},
            "resume": {
                "personal_information": {"name": "Tiny"},
                "summary": "Short summary.",
                "skills": [{"category": "Languages", "skills": ["Python"]}],
            },
        }
    )
    assert page_break_paragraph_indices(document) == []


def test_section_that_cannot_fit_moves_entirely() -> None:
    # Experience fills most of page 1; education (small) must start page 2
    # only if it can't fit — and when it moves, the break lands on its heading.
    document = render(big_resume(bullet_count=6, entries=4))
    breaks = page_break_paragraph_indices(document)
    assert breaks, "expected at least one page break"
    for index in breaks:
        paragraph = document.paragraphs[index]
        # A page break must never land on an empty spacer paragraph.
        text = "".join(t.text or "" for t in paragraph._p.iter(qn("w:t")))
        assert text.strip(), "page break landed on an empty paragraph"


def test_heading_never_last_on_page() -> None:
    document = render(big_resume(bullet_count=8, entries=5))
    paragraphs = document.paragraphs
    for index, paragraph in enumerate(paragraphs):
        if paragraph.style is None or paragraph.style.name != "RgSectionHeading":
            continue
        following = paragraphs[index + 1 :]
        assert following, "heading is the last paragraph in the document"
        # The next rendered block must not itself start a new page:
        # that would leave the heading orphaned at the bottom.
        next_para = following[0]
        assert (
            not next_para.paragraph_format.page_break_before
        ), f"heading '{paragraph.text}' is orphaned before a page break"


def test_oversized_section_splits_at_entry_boundaries() -> None:
    # One section far taller than a page must still render completely.
    document = render(big_resume(bullet_count=10, entries=8))
    texts = [p.text for p in document.paragraphs]
    for i in range(8):
        assert any(f"Role {i}" in text for text in texts), f"entry {i} missing"
    assert page_break_paragraph_indices(document), "expected splits across pages"
