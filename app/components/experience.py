"""Work experience section.

Each entry is one atomic block: a keep-with-next heading line
("Title | Company, Location | Mode" with a right-tabbed date range)
followed by justified bullets that support **bold** keywords.
"""

from typing import ClassVar

from app.components.base import Block, RenderContext, SectionComponent
from app.components.primitives import (
    add_hyperlink,
    add_styled_run,
    fill_bullet_paragraph,
    set_right_tab,
)
from app.schemas.enums import SectionKey
from app.schemas.resume import ExperienceEntry, Resume
from app.schemas.rich_text import parse_spans, plain_text
from app.styles.stylesheet import STYLE_NAMES


def format_date_range(start: str, end: str | None) -> str:
    """ "JAN 2024 – PRESENT" style range."""
    return f"{start} – {end or 'PRESENT'}"


def entry_heading_text(entry: ExperienceEntry) -> str:
    """Left-hand text of the entry heading line."""
    parts = [entry.job_title]
    company = entry.company
    if entry.location:
        company = f"{company}, {entry.location}"
    parts.append(company)
    if entry.work_mode:
        parts.append(entry.work_mode)
    return " | ".join(parts)


class ExperienceComponent(SectionComponent):
    """Renders the work-experience section."""

    section_key: ClassVar[SectionKey] = SectionKey.EXPERIENCE
    title: ClassVar[str] = "Work Experience"

    def applies(self, resume: Resume) -> bool:
        return bool(resume.experience)

    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        assert resume.experience is not None
        return [self._entry_block(entry, ctx) for entry in resume.experience]

    def _entry_block(self, entry: ExperienceEntry, ctx: RenderContext) -> Block:
        sheet = ctx.sheet
        width = sheet.geometry.content_width_in
        bullet_width = self.bullet_width_in(sheet)

        heading_line = (
            f"{entry_heading_text(entry)} {format_date_range(entry.start_date, entry.end_date)}"
        )
        height = ctx.measurer.paragraph_height_pt(
            heading_line, sheet.job_title, width, sheet.spacing.entry_heading
        )
        for bullet in entry.bullets:
            height += ctx.measurer.paragraph_height_pt(
                plain_text(bullet), sheet.bullet, bullet_width, sheet.spacing.bullet
            )

        def _render(context: RenderContext) -> None:
            csheet = context.sheet
            paragraph = context.add_paragraph(STYLE_NAMES["entry_heading"])
            set_right_tab(paragraph, csheet.geometry)

            before_company, sep, after_company = entry_heading_text(entry).partition(entry.company)
            if entry.company_url and sep:
                if before_company:
                    add_styled_run(paragraph, before_company, csheet.job_title)
                add_hyperlink(paragraph, entry.company, str(entry.company_url), csheet.company_name)
                if after_company:
                    add_styled_run(paragraph, after_company, csheet.job_title)
            else:
                add_styled_run(paragraph, entry_heading_text(entry), csheet.job_title)
            add_styled_run(
                paragraph,
                f"\t{format_date_range(entry.start_date, entry.end_date)}",
                csheet.date_text,
            )

            for bullet in entry.bullets:
                bullet_para = context.add_paragraph(STYLE_NAMES["bullet"])
                fill_bullet_paragraph(bullet_para, parse_spans(bullet), csheet)

        return Block(render=_render, estimated_height_pt=height)
