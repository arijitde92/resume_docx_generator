"""Experience component tests."""

from docx.oxml.ns import qn

from app.components.base import RenderContext
from app.components.experience import (
    ExperienceComponent,
    entry_heading_text,
    format_date_range,
)
from app.schemas.resume import Resume
from tests.conftest import paragraph_xml


def make_resume(**overrides: object) -> Resume:
    entry = {
        "job_title": "Senior AI Engineer",
        "company": "Common Lab Ventures",
        "location": "Singapore",
        "work_mode": "Remote",
        "start_date": "SEP 2025",
        "bullets": ["Shipped a **LangGraph** platform raising efficiency 70%."],
    }
    entry.update(overrides)
    return Resume.model_validate({"experience": [entry]})


def test_heading_line_format() -> None:
    resume = make_resume()
    assert resume.experience is not None
    entry = resume.experience[0]
    assert (
        entry_heading_text(entry) == "Senior AI Engineer | Common Lab Ventures, Singapore | Remote"
    )
    assert format_date_range(entry.start_date, entry.end_date) == "SEP 2025 – PRESENT"


def test_render_includes_right_tab_and_bold_keyword(render_ctx: RenderContext) -> None:
    component = ExperienceComponent()
    resume = make_resume()
    for block in component.blocks(resume, render_ctx):
        block.render(render_ctx)

    xml = paragraph_xml(render_ctx)
    assert "WORK EXPERIENCE" in xml
    assert 'w:val="right"' in xml  # right-aligned tab stop for the dates
    assert "SEP 2025 – PRESENT" in xml
    assert "LangGraph" in xml

    bold_texts: list[str] = []
    for paragraph in render_ctx.document.paragraphs:
        for run in paragraph.runs:
            if run.font.bold and run.text.strip():
                bold_texts.append(run.text)
    assert "LangGraph" in bold_texts


def test_company_hyperlink_when_url_present(render_ctx: RenderContext) -> None:
    component = ExperienceComponent()
    resume = make_resume(company_url="https://mvizn.com/")
    for block in component.blocks(resume, render_ctx):
        block.render(render_ctx)

    hyperlinks = list(render_ctx.document.element.body.iter(qn("w:hyperlink")))
    assert len(hyperlinks) == 1
    xml = paragraph_xml(render_ctx)
    assert "Common Lab Ventures" in xml


def test_entry_block_per_experience_entry(render_ctx: RenderContext) -> None:
    resume = Resume.model_validate(
        {
            "experience": [
                {"job_title": "A", "company": "X", "start_date": "2020"},
                {"job_title": "B", "company": "Y", "start_date": "2021"},
            ]
        }
    )
    blocks = ExperienceComponent().blocks(resume, render_ctx)
    assert len(blocks) == 3  # heading + one block per entry
    assert blocks[0].is_heading


def test_empty_experience_not_applicable() -> None:
    assert ExperienceComponent().applies(Resume.model_validate({"experience": []})) is False
