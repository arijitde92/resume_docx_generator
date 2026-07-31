"""Design tokens for the "modern" template.

Values are lifted from the reference resume document (fonts, colors,
sizes, relative spacing). Positions and margins deliberately are NOT —
they derive from :data:`app.styles.tokens.PAGE_GEOMETRIES` so the
template works on any supported page size with the required 0.75in
margins.

This module is the single home of every magic number in the modern look.
"""

from app.schemas.enums import PageSize
from app.styles.stylesheet import SpacingScale, StyleSheet
from app.styles.tokens import PAGE_GEOMETRIES, ParagraphSpacing, TextStyle

# Font families
FONT_DISPLAY = "Garamond"  # name + section headings
FONT_ACCENT = "Georgia"  # location line
FONT_BODY = "Calibri"  # everything else

# Colors (hex, no '#')
COLOR_INK = "2D2D2D"  # name, headings
COLOR_MUTED = "666666"  # location
COLOR_TEXT = "595959"  # body text, bullets, dates
COLOR_LINK = "1155CC"  # hyperlinks, entry title lines
COLOR_TITLE = "000000"  # project titles

# Sizes (points)
SIZE_NAME = 30.0
SIZE_HEADING = 11.0
SIZE_BODY = 10.0

# Spacing (points / inches)
SPACE_BEFORE_HEADING_PT = 10.0
SPACE_AFTER_HEADING_PT = 2.0
SPACE_BEFORE_ENTRY_PT = 4.0
BULLET_INDENT_IN = 0.30
BULLET_HANGING_IN = 0.25
SKILLS_CATEGORY_COL_IN = 1.9
CONTACT_SEPARATOR = "  |  "


def build_stylesheet(page_size: PageSize, body_font_override: str | None = None) -> StyleSheet:
    """Build the modern stylesheet for a page size.

    ``body_font_override`` swaps the body font family (display fonts for
    the name and headings are part of the template's identity and stay).
    """
    body_font = body_font_override or FONT_BODY
    return StyleSheet(
        name=TextStyle(font=FONT_DISPLAY, size_pt=SIZE_NAME, color=COLOR_INK),
        location=TextStyle(font=FONT_ACCENT, size_pt=SIZE_BODY, color=COLOR_MUTED),
        contact=TextStyle(font=body_font, size_pt=SIZE_BODY, color=COLOR_TEXT),
        section_heading=TextStyle(
            font=FONT_DISPLAY, size_pt=SIZE_HEADING, color=COLOR_INK, bold=True
        ),
        body=TextStyle(font=body_font, size_pt=SIZE_BODY, color=COLOR_TEXT),
        bullet=TextStyle(font=body_font, size_pt=SIZE_BODY, color=COLOR_TEXT),
        company_name=TextStyle(font=body_font, size_pt=SIZE_BODY, color=COLOR_LINK, bold=True),
        job_title=TextStyle(font=body_font, size_pt=SIZE_BODY, color=COLOR_LINK, bold=True),
        date_text=TextStyle(font=body_font, size_pt=SIZE_BODY, color=COLOR_TEXT, bold=True),
        project_title=TextStyle(font=body_font, size_pt=SIZE_BODY, color=COLOR_TITLE),
        hyperlink=TextStyle(font=body_font, size_pt=SIZE_BODY, color=COLOR_LINK, underline=True),
        skill_category=TextStyle(font=body_font, size_pt=SIZE_BODY, color=COLOR_TEXT),
        spacing=SpacingScale(
            section_heading=ParagraphSpacing(
                before_pt=SPACE_BEFORE_HEADING_PT, after_pt=SPACE_AFTER_HEADING_PT
            ),
            body=ParagraphSpacing(),
            bullet=ParagraphSpacing(),
            entry_heading=ParagraphSpacing(before_pt=SPACE_BEFORE_ENTRY_PT),
            bullet_indent_in=BULLET_INDENT_IN,
            bullet_hanging_in=BULLET_HANGING_IN,
        ),
        geometry=PAGE_GEOMETRIES[page_size],
        skills_category_col_in=SKILLS_CATEGORY_COL_IN,
        contact_separator=CONTACT_SEPARATOR,
    )
