"""Document header: name, location, and the hyperlinked contact line.

The header always renders first and has no section heading, so it
overrides :meth:`blocks` and :meth:`heading_texts`.
"""

from typing import ClassVar

from app.components.base import Block, RenderContext, SectionComponent
from app.components.primitives import add_hyperlink, add_styled_run
from app.schemas.enums import SectionKey
from app.schemas.resume import PersonalInformation, Resume
from app.styles.stylesheet import STYLE_NAMES


def contact_items(info: PersonalInformation) -> list[tuple[str, str]]:
    """(display_text, url) pairs for the contact line, in render order."""
    items: list[tuple[str, str]] = []
    if info.phone:
        items.append((info.phone, f"tel:{info.phone.replace(' ', '')}"))
    if info.email:
        items.append((str(info.email), f"mailto:{info.email}"))
    if info.github:
        items.append((str(info.github), str(info.github)))
    if info.linkedin:
        items.append((str(info.linkedin), str(info.linkedin)))
    if info.website:
        items.append((str(info.website), str(info.website)))
    return items


class HeaderComponent(SectionComponent):
    """Renders personal information at the top of the document."""

    # The header is not orderable; SectionKey is unused but required by the ABC.
    section_key: ClassVar[SectionKey] = SectionKey.SUMMARY
    title: ClassVar[str] = ""

    def applies(self, resume: Resume) -> bool:
        return resume.personal_information is not None

    def heading_texts(self, resume: Resume) -> list[str]:
        return []

    def blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        return self.content_blocks(resume, ctx)

    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        info = resume.personal_information
        assert info is not None
        sheet = ctx.sheet
        width = sheet.geometry.content_width_in

        height = ctx.measurer.paragraph_height_pt(info.name, sheet.name, width)
        if info.location:
            height += ctx.measurer.paragraph_height_pt(info.location, sheet.location, width)
        items = contact_items(info)
        if items:
            joined = sheet.contact_separator.join(text for text, _ in items)
            height += ctx.measurer.paragraph_height_pt(joined, sheet.contact, width)

        def _render(context: RenderContext) -> None:
            name_para = context.add_paragraph(STYLE_NAMES["name"])
            add_styled_run(name_para, info.name, context.sheet.name)
            if info.location:
                loc_para = context.add_paragraph(STYLE_NAMES["location"])
                add_styled_run(loc_para, info.location, context.sheet.location)
            if items:
                contact_para = context.add_paragraph(STYLE_NAMES["contact"])
                for index, (text, url) in enumerate(items):
                    if index > 0:
                        add_styled_run(
                            contact_para, context.sheet.contact_separator, context.sheet.contact
                        )
                    add_hyperlink(contact_para, text, url, context.sheet.contact)

        return [Block(render=_render, estimated_height_pt=height)]
