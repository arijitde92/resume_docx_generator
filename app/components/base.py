"""The component contract every resume section implements.

A component turns its slice of the resume into a list of :class:`Block`
objects — atomic render units the engine may reorder across page
boundaries but never split. The first block of a section is its heading.

Components receive all styling through the :class:`RenderContext`'s
stylesheet, which is what makes them reusable across templates.
"""

from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import ClassVar

from docx.document import Document as DocumentType
from docx.text.paragraph import Paragraph

from app.components.primitives import add_styled_run, mark_page_break_before
from app.schemas.enums import SectionKey
from app.schemas.resume import Resume
from app.styles.stylesheet import STYLE_NAMES, StyleSheet
from app.templates.measure import TextMeasurer


@dataclass
class RenderContext:
    """Mutable state threaded through one document render.

    Components must create paragraphs via :meth:`add_paragraph` so a
    pending page break lands on the next real paragraph instead of an
    empty spacer.
    """

    document: DocumentType
    sheet: StyleSheet
    measurer: TextMeasurer
    remaining_pt: float
    rendered_sections: list[SectionKey] = field(default_factory=list)
    pending_page_break: bool = False

    @property
    def page_budget_pt(self) -> float:
        """Usable height of one full page."""
        return self.sheet.geometry.content_height_pt

    def add_paragraph(self, style_name: str | None = None) -> Paragraph:
        """Append a paragraph, applying any pending page break to it."""
        paragraph = self.document.add_paragraph(style=style_name)
        if self.pending_page_break:
            mark_page_break_before(paragraph)
            self.pending_page_break = False
        return paragraph

    def new_page(self) -> None:
        """Start a new page before the next paragraph and reset the budget."""
        self.pending_page_break = True
        self.remaining_pt = self.page_budget_pt

    def flush_pending_break(self) -> None:
        """Force a pending page break out before content that is not a paragraph.

        Tables cannot carry ``page_break_before``, so a component about
        to emit a table calls this; the rare cost is one empty spacer
        paragraph.
        """
        if self.pending_page_break:
            paragraph = self.document.add_paragraph()
            mark_page_break_before(paragraph)
            self.pending_page_break = False

    def consume(self, height_pt: float) -> None:
        """Deduct rendered height from the current page budget."""
        self.remaining_pt -= height_pt


@dataclass(frozen=True)
class Block:
    """An atomic render unit: rendered entirely on one page."""

    render: Callable[[RenderContext], None]
    estimated_height_pt: float
    is_heading: bool = False


class SectionComponent(ABC):
    """Base class for all resume section components.

    Subclasses define ``section_key``/``title`` and implement
    :meth:`content_blocks`. The public interface used by the engine is
    ``applies`` / ``validate`` / ``blocks`` / ``estimate_height``.
    """

    section_key: ClassVar[SectionKey]
    title: ClassVar[str]

    @abstractmethod
    def applies(self, resume: Resume) -> bool:
        """Whether this section has renderable data."""

    def validate(self, resume: Resume) -> list[str]:
        """Semantic issues beyond schema validation (empty = valid)."""
        return []

    def heading_texts(self, resume: Resume) -> list[str]:
        """Heading strings this component will emit (for post-render checks)."""
        return [self.title.upper()]

    @abstractmethod
    def content_blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        """Blocks for the section body (excluding the section heading)."""

    def blocks(self, resume: Resume, ctx: RenderContext) -> list[Block]:
        """Heading block followed by content blocks."""
        return [self.heading_block(ctx), *self.content_blocks(resume, ctx)]

    def estimate_height(self, resume: Resume, ctx: RenderContext) -> float:
        """Total estimated height of the section in points."""
        return sum(block.estimated_height_pt for block in self.blocks(resume, ctx))

    # ------------------------------------------------------------------ #
    # Shared helpers
    # ------------------------------------------------------------------ #

    def heading_block(self, ctx: RenderContext) -> Block:
        """Build the section-heading block (keep-with-next is in the style)."""
        text = self.title.upper()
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

    def bullet_width_in(self, sheet: StyleSheet) -> float:
        """Text width available inside an indented bullet."""
        return sheet.geometry.content_width_in - sheet.spacing.bullet_indent_in
