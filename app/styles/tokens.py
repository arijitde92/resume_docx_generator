"""Typography and page-geometry primitives.

This module defines *structure* only. Concrete values for a given look
(fonts, colors, sizes) live in each template's stylesheet — no component
may contain a numeric layout literal.
"""

from dataclasses import dataclass

from app.schemas.enums import PageSize


@dataclass(frozen=True)
class TextStyle:
    """Character-level formatting for one kind of text."""

    font: str
    size_pt: float
    color: str  # hex RGB without '#', e.g. "595959"
    bold: bool = False
    italic: bool = False
    all_caps: bool = False
    underline: bool = False


@dataclass(frozen=True)
class ParagraphSpacing:
    """Paragraph-level spacing in points (line_spacing is a multiple)."""

    before_pt: float = 0.0
    after_pt: float = 0.0
    line_spacing: float = 1.0


@dataclass(frozen=True)
class PageGeometry:
    """Physical page dimensions; every position derives from these."""

    page_width_in: float
    page_height_in: float
    margin_in: float

    @property
    def content_width_in(self) -> float:
        """Usable horizontal space between margins."""
        return self.page_width_in - 2 * self.margin_in

    @property
    def content_height_in(self) -> float:
        """Usable vertical space between margins."""
        return self.page_height_in - 2 * self.margin_in

    @property
    def content_height_pt(self) -> float:
        """Usable vertical space in points (1in = 72pt)."""
        return self.content_height_in * 72.0

    @property
    def right_tab_pos_in(self) -> float:
        """Right-aligned tab stop position: the right content edge."""
        return self.content_width_in


#: Standard geometries. The 0.75in margin is a service-wide requirement.
STANDARD_MARGIN_IN = 0.75

PAGE_GEOMETRIES: dict[PageSize, PageGeometry] = {
    PageSize.LETTER: PageGeometry(
        page_width_in=8.5, page_height_in=11.0, margin_in=STANDARD_MARGIN_IN
    ),
    PageSize.A4: PageGeometry(
        page_width_in=8.27, page_height_in=11.69, margin_in=STANDARD_MARGIN_IN
    ),
}
