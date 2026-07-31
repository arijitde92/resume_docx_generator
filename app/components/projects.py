"""Projects section: hyperlinked title line plus bullets per project."""

from typing import ClassVar

from app.components.base import Block, RenderContext, SectionComponent
from app.components.primitives import (
    add_hyperlink,
    add_styled_run,
    fill_bullet_paragraph,
)
from app.schemas.enums import SectionKey
from app.schemas.resume import Project, Resume
from app.schemas.rich_text import parse_spans, plain_text
from app.styles.stylesheet import STYLE_NAMES


class ProjectsComponent(SectionComponent):
    """Renders the projects section."""

    section_key: ClassVar[SectionKey] = SectionKey.PROJECTS
    title: ClassVar[str] = "Projects"

    def applies(self, resume: Resume) -> bool:
        return bool(resume.projects)

    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        assert resume.projects is not None
        return [self._project_block(project, ctx) for project in resume.projects]

    def _project_block(self, project: Project, ctx: RenderContext) -> Block:
        sheet = ctx.sheet
        width = sheet.geometry.content_width_in
        bullet_width = self.bullet_width_in(sheet)

        title_line = project.name + (f" | {project.url}" if project.url else "")
        height = ctx.measurer.paragraph_height_pt(
            title_line, sheet.project_title, width, sheet.spacing.entry_heading
        )
        if project.description:
            height += ctx.measurer.paragraph_height_pt(
                plain_text(project.description), sheet.body, width, sheet.spacing.body
            )
        for bullet in project.bullets:
            height += ctx.measurer.paragraph_height_pt(
                plain_text(bullet), sheet.bullet, bullet_width, sheet.spacing.bullet
            )

        def _render(context: RenderContext) -> None:
            csheet = context.sheet
            title_para = context.add_paragraph(STYLE_NAMES["entry_heading"])
            add_styled_run(title_para, project.name, csheet.project_title)
            if project.url:
                add_styled_run(title_para, " | ", csheet.project_title)
                add_hyperlink(title_para, str(project.url), str(project.url), csheet.hyperlink)
            if project.description:
                desc_para = context.add_paragraph(STYLE_NAMES["body"])
                add_styled_run(desc_para, plain_text(project.description), csheet.body)
            for bullet in project.bullets:
                bullet_para = context.add_paragraph(STYLE_NAMES["bullet"])
                fill_bullet_paragraph(bullet_para, parse_spans(bullet), csheet)

        return Block(render=_render, estimated_height_pt=height)
