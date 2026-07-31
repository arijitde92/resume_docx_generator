"""The StyleSheet contract: everything a component may know about looks.

A template supplies one ``StyleSheet``; components consume only this
object for fonts, colors, spacing, and derived positions. Word style
names are exposed via :data:`STYLE_NAMES` so the style factory and the
post-render validator agree on what must exist in the document.
"""

from dataclasses import dataclass

from app.styles.tokens import PageGeometry, ParagraphSpacing, TextStyle


@dataclass(frozen=True)
class SpacingScale:
    """Vertical rhythm and indentation shared across sections."""

    section_heading: ParagraphSpacing
    body: ParagraphSpacing
    bullet: ParagraphSpacing
    entry_heading: ParagraphSpacing
    bullet_indent_in: float
    bullet_hanging_in: float


@dataclass(frozen=True)
class StyleSheet:
    """Complete visual specification for one template."""

    # Character styles
    name: TextStyle
    location: TextStyle
    contact: TextStyle
    section_heading: TextStyle
    body: TextStyle
    bullet: TextStyle
    company_name: TextStyle
    job_title: TextStyle
    date_text: TextStyle
    project_title: TextStyle
    hyperlink: TextStyle
    skill_category: TextStyle

    spacing: SpacingScale
    geometry: PageGeometry
    skills_category_col_in: float
    contact_separator: str


#: Word paragraph-style names registered by the StyleFactory and asserted
#: by the DocxValidator. "Rg" = Resume Generator namespace.
STYLE_NAMES: dict[str, str] = {
    "name": "RgName",
    "location": "RgLocation",
    "contact": "RgContact",
    "section_heading": "RgSectionHeading",
    "body": "RgBody",
    "bullet": "RgBullet",
    "entry_heading": "RgEntryHeading",
    "skill_category": "RgSkillCategory",
}
