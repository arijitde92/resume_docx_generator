"""Professional summary section: heading plus one justified paragraph."""

from typing import ClassVar

from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.components.base import Block, RenderContext, SectionComponent
from app.components.primitives import add_rich_runs
from app.schemas.enums import SectionKey
from app.schemas.resume import Resume
from app.schemas.rich_text import parse_spans, plain_text
from app.styles.stylesheet import STYLE_NAMES


class SummaryComponent(SectionComponent):
    """Renders the professional summary."""

    section_key: ClassVar[SectionKey] = SectionKey.SUMMARY
    title: ClassVar[str] = "Professional Summary"

    def applies(self, resume: Resume) -> bool:
        return bool(resume.summary and resume.summary.strip())

    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        summary = resume.summary
        assert summary is not None
        sheet = ctx.sheet
        height = ctx.measurer.paragraph_height_pt(
            plain_text(summary), sheet.body, sheet.geometry.content_width_in, sheet.spacing.body
        )

        def _render(context: RenderContext) -> None:
            paragraph = context.add_paragraph(STYLE_NAMES["body"])
            paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            add_rich_runs(paragraph, parse_spans(summary), context.sheet.body)

        return [Block(render=_render, estimated_height_pt=height)]
