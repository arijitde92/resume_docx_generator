"""Publications section: one bullet per citation with **bold** span support."""

from typing import ClassVar

from app.components.base import Block, RenderContext, SectionComponent
from app.components.primitives import (
    BULLET_GLYPH,
    add_hyperlink,
    add_rich_runs,
    add_styled_run,
)
from app.schemas.enums import SectionKey
from app.schemas.resume import Publication, Resume
from app.schemas.rich_text import parse_spans, plain_text
from app.styles.stylesheet import STYLE_NAMES

PUBLICATION_LINK_TEXT = "link"


class PublicationsComponent(SectionComponent):
    """Renders the publications section."""

    section_key: ClassVar[SectionKey] = SectionKey.PUBLICATIONS
    title: ClassVar[str] = "Publications"

    def applies(self, resume: Resume) -> bool:
        return bool(resume.publications)

    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        assert resume.publications is not None
        return [self._publication_block(pub, ctx) for pub in resume.publications]

    def _publication_block(self, pub: Publication, ctx: RenderContext) -> Block:
        sheet = ctx.sheet
        bullet_width = self.bullet_width_in(sheet)
        text = plain_text(pub.citation) + (" | link" if pub.url else "")
        height = ctx.measurer.paragraph_height_pt(
            text, sheet.bullet, bullet_width, sheet.spacing.bullet
        )

        def _render(context: RenderContext) -> None:
            csheet = context.sheet
            paragraph = context.add_paragraph(STYLE_NAMES["bullet"])
            paragraph.paragraph_format.keep_together = True
            add_styled_run(paragraph, f"{BULLET_GLYPH}\t", csheet.bullet)
            add_rich_runs(paragraph, parse_spans(pub.citation), csheet.bullet)
            if pub.url:
                add_styled_run(paragraph, " | ", csheet.bullet)
                add_hyperlink(paragraph, PUBLICATION_LINK_TEXT, str(pub.url), csheet.hyperlink)

        return Block(render=_render, estimated_height_pt=height)
