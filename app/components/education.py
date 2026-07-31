"""Education section: one line per degree with a right-tabbed date range."""

from typing import ClassVar

from app.components.base import Block, RenderContext, SectionComponent
from app.components.primitives import add_styled_run, fill_bullet_paragraph, set_right_tab
from app.schemas.enums import SectionKey
from app.schemas.resume import EducationEntry, Resume
from app.schemas.rich_text import parse_spans, plain_text
from app.styles.stylesheet import STYLE_NAMES


def education_line(entry: EducationEntry) -> str:
    """ "Degree | Institution, Location | GPA - X" left-hand text."""
    institution = entry.institution
    if entry.location:
        institution = f"{institution}, {entry.location}"
    parts = [entry.degree, institution]
    if entry.gpa:
        parts.append(f"GPA - {entry.gpa}")
    return " | ".join(parts)


def education_dates(entry: EducationEntry) -> str:
    """Date range text, possibly empty."""
    if entry.start_date and entry.end_date:
        return f"{entry.start_date} – {entry.end_date}"
    return entry.end_date or entry.start_date or ""


class EducationComponent(SectionComponent):
    """Renders the education section."""

    section_key: ClassVar[SectionKey] = SectionKey.EDUCATION
    title: ClassVar[str] = "Education"

    def applies(self, resume: Resume) -> bool:
        return bool(resume.education)

    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        assert resume.education is not None
        return [self._entry_block(entry, ctx) for entry in resume.education]

    def _entry_block(self, entry: EducationEntry, ctx: RenderContext) -> Block:
        sheet = ctx.sheet
        width = sheet.geometry.content_width_in
        bullet_width = self.bullet_width_in(sheet)

        line = f"{education_line(entry)} {education_dates(entry)}"
        height = ctx.measurer.paragraph_height_pt(line, sheet.body, width, sheet.spacing.body)
        for detail in entry.details:
            height += ctx.measurer.paragraph_height_pt(
                plain_text(detail), sheet.bullet, bullet_width, sheet.spacing.bullet
            )

        def _render(context: RenderContext) -> None:
            csheet = context.sheet
            paragraph = context.add_paragraph(STYLE_NAMES["body"])
            set_right_tab(paragraph, csheet.geometry)
            add_styled_run(paragraph, education_line(entry), csheet.body)
            dates = education_dates(entry)
            if dates:
                add_styled_run(paragraph, f"\t{dates}", csheet.date_text)
            for detail in entry.details:
                detail_para = context.add_paragraph(STYLE_NAMES["bullet"])
                fill_bullet_paragraph(detail_para, parse_spans(detail), csheet)

        return Block(render=_render, estimated_height_pt=height)
