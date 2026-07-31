"""Skills component tests: two-column borderless table."""

from docx.shared import Inches

from app.components.base import RenderContext
from app.components.skills import SkillsComponent
from app.schemas.resume import Resume
from tests.conftest import paragraph_xml


def make_resume() -> Resume:
    return Resume.model_validate(
        {
            "skills": [
                {"category": "Languages", "skills": ["Python", "C++", "SQL"]},
                {"category": "Cloud & Ops", "skills": ["AWS", "GCP", "Docker"]},
            ]
        }
    )


def test_table_shape_and_widths(render_ctx: RenderContext) -> None:
    component = SkillsComponent()
    resume = make_resume()
    for block in component.blocks(resume, render_ctx):
        block.render(render_ctx)

    tables = render_ctx.document.tables
    assert len(tables) == 1
    table = tables[0]
    assert len(table.rows) == 2
    assert len(table.columns) == 2
    expected = Inches(render_ctx.sheet.skills_category_col_in)
    assert table.rows[0].cells[0].width == expected


def test_table_has_no_borders_and_fixed_layout(render_ctx: RenderContext) -> None:
    component = SkillsComponent()
    for block in component.blocks(make_resume(), render_ctx):
        block.render(render_ctx)
    xml = paragraph_xml(render_ctx)
    assert '<w:tblLayout w:type="fixed"/>' in xml
    assert xml.count('w:val="none"') >= 6  # all six border edges disabled


def test_cell_content(render_ctx: RenderContext) -> None:
    component = SkillsComponent()
    for block in component.blocks(make_resume(), render_ctx):
        block.render(render_ctx)
    table = render_ctx.document.tables[0]
    assert table.rows[0].cells[0].text == "Languages:"
    assert table.rows[0].cells[1].text == "Python, C++, SQL"
    assert table.rows[1].cells[0].text == "Cloud & Ops:"


def test_no_skills_not_applicable() -> None:
    assert SkillsComponent().applies(Resume()) is False
