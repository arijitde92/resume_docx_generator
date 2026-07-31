"""Caller-defined custom sections.

One component renders *all* ``custom_sections`` entries; each entry gets
its own heading, so this component emits multiple heading blocks. The
engine's block loop keeps every heading glued to the block that follows
it, so pagination stays correct even with several headings.
"""

from typing import ClassVar

from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.components.base import Block, RenderContext, SectionComponent
from app.components.primitives import add_rich_runs, add_styled_run, fill_bullet_paragraph
from app.schemas.enums import SectionKey
from app.schemas.resume import CustomSection, Resume
from app.schemas.rich_text import parse_spans, plain_text
from app.styles.stylesheet import STYLE_NAMES


class CustomSectionsComponent(SectionComponent):
    """Renders all custom sections in payload order."""

    section_key: ClassVar[SectionKey] = SectionKey.CUSTOM_SECTIONS
    title: ClassVar[str] = ""

    def applies(self, resume: Resume) -> bool:
        return any(
            section.paragraphs or section.bullets for section in (resume.custom_sections or [])
        )

    def heading_texts(self, resume: Resume) -> list[str]:
        return [
            section.title.upper()
            for section in (resume.custom_sections or [])
            if section.paragraphs or section.bullets
        ]

    def blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        blocks: list[Block] = []
        for section in resume.custom_sections or []:
            if not (section.paragraphs or section.bullets):
                continue
            blocks.append(self._heading_block(section, ctx))
            blocks.extend(self._content_blocks(section, ctx))
        return blocks

    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        # All blocks (headings included) come from :meth:`blocks`.
        return []

    def _heading_block(self, section: CustomSection, ctx: RenderContext) -> Block:
        text = section.title.upper()
        height = ctx.measurer.paragraph_height_pt(
            text,
            ctx.sheet.section_heading,
            ctx.sheet.geometry.content_width_in,
            ctx.sheet.spacing.section_heading,
        )

        def _render(context: RenderContext) -> None:
            paragraph = context.add_paragraph(STYLE_NAMES["section_heading"])
            add_styled_run(paragraph, text, context.sheet.section_heading)

        return Block(render=_render, estimated_height_pt=height, is_heading=True)

    def _content_blocks(self, section: CustomSection, ctx: RenderContext) -> list[Block]:
        sheet = ctx.sheet
        width = sheet.geometry.content_width_in
        bullet_width = self.bullet_width_in(sheet)
        blocks: list[Block] = []

        for paragraph_text in section.paragraphs:
            height = ctx.measurer.paragraph_height_pt(
                plain_text(paragraph_text), sheet.body, width, sheet.spacing.body
            )

            def _render_para(context: RenderContext, text: str = paragraph_text) -> None:
                paragraph = context.add_paragraph(STYLE_NAMES["body"])
                paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                add_rich_runs(paragraph, parse_spans(text), context.sheet.body)

            blocks.append(Block(render=_render_para, estimated_height_pt=height))

        for bullet_text in section.bullets:
            height = ctx.measurer.paragraph_height_pt(
                plain_text(bullet_text), sheet.bullet, bullet_width, sheet.spacing.bullet
            )

            def _render_bullet(context: RenderContext, text: str = bullet_text) -> None:
                paragraph = context.add_paragraph(STYLE_NAMES["bullet"])
                fill_bullet_paragraph(paragraph, parse_spans(text), context.sheet)

            blocks.append(Block(render=_render_bullet, estimated_height_pt=height))

        return blocks
