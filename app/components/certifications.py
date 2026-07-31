"""Certifications section: one bullet per certification with a "Verify here" link."""

from typing import ClassVar

from app.components.base import Block, RenderContext, SectionComponent
from app.components.primitives import BULLET_GLYPH, add_hyperlink, add_styled_run
from app.schemas.enums import SectionKey
from app.schemas.resume import Certification, Resume
from app.styles.stylesheet import STYLE_NAMES

VERIFY_LINK_TEXT = "here"


def certification_line(cert: Certification) -> str:
    """ "Name | Issuer | Year" portion of the bullet text."""
    parts = [cert.name]
    if cert.issuer:
        parts.append(cert.issuer)
    if cert.year:
        parts.append(cert.year)
    return " | ".join(parts)


class CertificationsComponent(SectionComponent):
    """Renders the certifications section."""

    section_key: ClassVar[SectionKey] = SectionKey.CERTIFICATIONS
    title: ClassVar[str] = "Certifications"

    def applies(self, resume: Resume) -> bool:
        return bool(resume.certifications)

    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        assert resume.certifications is not None
        return [self._cert_block(cert, ctx) for cert in resume.certifications]

    def _cert_block(self, cert: Certification, ctx: RenderContext) -> Block:
        sheet = ctx.sheet
        bullet_width = self.bullet_width_in(sheet)
        text = certification_line(cert) + (" | Verify here" if cert.url else "")
        height = ctx.measurer.paragraph_height_pt(
            text, sheet.bullet, bullet_width, sheet.spacing.bullet
        )

        def _render(context: RenderContext) -> None:
            csheet = context.sheet
            paragraph = context.add_paragraph(STYLE_NAMES["bullet"])
            paragraph.paragraph_format.keep_together = True
            add_styled_run(paragraph, f"{BULLET_GLYPH}\t", csheet.bullet)
            add_styled_run(paragraph, certification_line(cert), csheet.bullet)
            if cert.url:
                add_styled_run(paragraph, " | Verify ", csheet.bullet)
                add_hyperlink(paragraph, VERIFY_LINK_TEXT, str(cert.url), csheet.hyperlink)

        return Block(render=_render, estimated_height_pt=height)
