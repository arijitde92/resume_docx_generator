"""Skills section: a borderless two-column table (category | skills).

A fixed-layout table keeps category labels and skill lists aligned
regardless of label length — the spec's preferred alignment mechanism.
"""

from typing import ClassVar

from app.components.base import Block, RenderContext, SectionComponent
from app.components.primitives import add_borderless_table, add_styled_run
from app.schemas.enums import SectionKey
from app.schemas.resume import Resume, SkillGroup


class SkillsComponent(SectionComponent):
    """Renders skill groups as an aligned two-column table."""

    section_key: ClassVar[SectionKey] = SectionKey.SKILLS
    title: ClassVar[str] = "Skills"

    def applies(self, resume: Resume) -> bool:
        return bool(resume.skills)

    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        assert resume.skills is not None
        groups = resume.skills
        sheet = ctx.sheet
        category_width = sheet.skills_category_col_in
        values_width = sheet.geometry.content_width_in - category_width

        height = 0.0
        for group in groups:
            category_lines = ctx.measurer.line_count(
                f"{group.category}:", sheet.skill_category, category_width
            )
            value_lines = ctx.measurer.line_count(", ".join(group.skills), sheet.body, values_width)
            row_lines = max(category_lines, value_lines)
            height += row_lines * sheet.body.size_pt * 1.3  # row padding above line height

        def _render(context: RenderContext) -> None:
            context.flush_pending_break()
            table = add_borderless_table(
                context.document,
                rows=len(groups),
                col_widths_in=[category_width, values_width],
            )
            for row_index, group in enumerate(groups):
                self._fill_row(table_row=table.rows[row_index], group=group, ctx=context)

        return [Block(render=_render, estimated_height_pt=height)]

    @staticmethod
    def _fill_row(table_row: object, group: SkillGroup, ctx: RenderContext) -> None:
        """Fill one table row with category label and joined skill list."""
        from docx.table import _Row

        assert isinstance(table_row, _Row)
        sheet = ctx.sheet
        category_para = table_row.cells[0].paragraphs[0]
        add_styled_run(category_para, f"{group.category}:", sheet.skill_category)
        values_para = table_row.cells[1].paragraphs[0]
        add_styled_run(values_para, ", ".join(group.skills), sheet.body)
