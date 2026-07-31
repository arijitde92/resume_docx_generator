"""The render engine: turns a validated request into DOCX bytes.

Pagination contract (the service's core formatting rule): a section that
cannot fit in the space remaining on the current page moves *entirely*
to the next page — a heading is never left alone at a page bottom.
Sections taller than one full page split only at block (entry)
boundaries, with every heading glued to the block that follows it.
"""

import io
from dataclasses import dataclass, field

from docx import Document
from docx.shared import Inches

from app.components.base import Block, RenderContext
from app.components.header import contact_items
from app.core.exceptions import RenderError
from app.schemas.enums import PageSize, SectionKey
from app.schemas.request import GenerateResumeRequest
from app.schemas.resume import Resume
from app.styles.factory import StyleFactory
from app.styles.stylesheet import STYLE_NAMES
from app.templates.base import TemplateBase
from app.templates.measure import TextMeasurer
from app.templates.registry import TemplateRegistry


@dataclass
class RenderExpectation:
    """What the finished document must contain; consumed by the validator.

    Hyperlink URLs are derived from the *request* (not recorded during
    rendering) on purpose: if a component forgets to emit a link, the
    post-render check fails loudly instead of silently agreeing.
    """

    template: str
    page_size: PageSize
    margin_in: float
    page_width_in: float
    page_height_in: float
    style_names: list[str] = field(default_factory=list)
    headings: list[str] = field(default_factory=list)
    hyperlink_urls: list[str] = field(default_factory=list)
    sections_rendered: list[str] = field(default_factory=list)


class RenderEngine:
    """Renders resumes with any registered template."""

    def __init__(self, registry: TemplateRegistry) -> None:
        self._registry = registry
        self._style_factory = StyleFactory()
        self._measurer = TextMeasurer()

    def render(
        self, request: GenerateResumeRequest, template_name: str
    ) -> tuple[bytes, RenderExpectation]:
        """Render ``request.resume`` with ``template_name``.

        Returns the DOCX bytes plus the expectation the post-render
        validator checks against.

        Raises:
            TemplateNotFoundError / TemplateUnavailableError: bad template.
            RenderError: any failure while building the document.
        """
        template = self._registry.get(template_name)
        metadata = request.metadata
        sheet = template.make_stylesheet(metadata)

        try:
            document = Document()
            section = document.sections[0]
            section.page_width = Inches(sheet.geometry.page_width_in)
            section.page_height = Inches(sheet.geometry.page_height_in)
            section.top_margin = Inches(sheet.geometry.margin_in)
            section.bottom_margin = Inches(sheet.geometry.margin_in)
            section.left_margin = Inches(sheet.geometry.margin_in)
            section.right_margin = Inches(sheet.geometry.margin_in)

            self._style_factory.apply(document, sheet)

            ctx = RenderContext(
                document=document,
                sheet=sheet,
                measurer=self._measurer,
                remaining_pt=sheet.geometry.content_height_pt,
            )

            expectation = RenderExpectation(
                template=template.name,
                page_size=metadata.page_size,
                margin_in=sheet.geometry.margin_in,
                page_width_in=sheet.geometry.page_width_in,
                page_height_in=sheet.geometry.page_height_in,
                style_names=list(STYLE_NAMES.values()),
            )

            self._render_header(template, request.resume, ctx)
            order = metadata.section_order or template.default_section_order()
            self._render_sections(template, request.resume, order, ctx, expectation)

            expectation.sections_rendered = [key.value for key in ctx.rendered_sections]
            expectation.hyperlink_urls = collect_expected_hyperlinks(
                request.resume, ctx.rendered_sections
            )

            buffer = io.BytesIO()
            document.save(buffer)
            return buffer.getvalue(), expectation
        except RenderError:
            raise
        except Exception as exc:
            raise RenderError(f"Failed to render document: {exc}") from exc

    # ------------------------------------------------------------------ #
    # Internals
    # ------------------------------------------------------------------ #

    def _render_header(self, template: TemplateBase, resume: Resume, ctx: RenderContext) -> None:
        """Render personal information at the top (never paginated)."""
        header = template.header_component()
        if not header.applies(resume):
            return
        for block in header.blocks(resume, ctx):
            block.render(ctx)
            ctx.consume(block.estimated_height_pt)

    def _render_sections(
        self,
        template: TemplateBase,
        resume: Resume,
        order: list[SectionKey],
        ctx: RenderContext,
        expectation: RenderExpectation,
    ) -> None:
        """Render sections in order, applying the pagination contract."""
        components = template.components()
        for key in order:
            component = components.get(key)
            if component is None or not component.applies(resume):
                continue
            issues = component.validate(resume)
            if issues:
                raise RenderError(
                    f"Section '{key.value}' failed validation",
                    details=[{"section": key.value, "issues": issues}],
                )
            blocks = component.blocks(resume, ctx)
            if not blocks:
                continue
            self._render_blocks(blocks, ctx)
            ctx.rendered_sections.append(key)
            expectation.headings.extend(component.heading_texts(resume))

    def _render_blocks(self, blocks: list[Block], ctx: RenderContext) -> None:
        """Place one section's blocks, breaking pages by the contract."""
        total = sum(block.estimated_height_pt for block in blocks)

        if total <= ctx.remaining_pt:
            pass  # Fits in the space left on the current page.
        elif total <= ctx.page_budget_pt:
            ctx.new_page()  # Move the entire section to a fresh page.
        # else: taller than one page — the loop below splits at block
        # boundaries, keeping each heading with its following block.

        index = 0
        while index < len(blocks):
            block = blocks[index]
            if block.is_heading:
                glued = block.estimated_height_pt
                if index + 1 < len(blocks):
                    glued += blocks[index + 1].estimated_height_pt
                if glued > ctx.remaining_pt:
                    ctx.new_page()
            elif block.estimated_height_pt > ctx.remaining_pt:
                ctx.new_page()
            block.render(ctx)
            ctx.consume(block.estimated_height_pt)
            index += 1


def collect_expected_hyperlinks(resume: Resume, rendered: list[SectionKey]) -> list[str]:
    """Every URL the rendered document must expose as a real hyperlink."""
    urls: list[str] = []
    if resume.personal_information is not None:
        urls.extend(url for _, url in contact_items(resume.personal_information))
    if SectionKey.EXPERIENCE in rendered:
        urls.extend(str(e.company_url) for e in (resume.experience or []) if e.company_url)
    if SectionKey.PROJECTS in rendered:
        urls.extend(str(p.url) for p in (resume.projects or []) if p.url)
    if SectionKey.CERTIFICATIONS in rendered:
        urls.extend(str(c.url) for c in (resume.certifications or []) if c.url)
    if SectionKey.PUBLICATIONS in rendered:
        urls.extend(str(p.url) for p in (resume.publications or []) if p.url)
    if SectionKey.PATENTS in rendered:
        urls.extend(str(p.url) for p in (resume.patents or []) if p.url)
    return urls
