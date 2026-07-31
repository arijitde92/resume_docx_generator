"""Registers named Word paragraph styles on a Document from a StyleSheet.

Creating real named styles (rather than formatting every run ad hoc)
keeps the document editable in Word and lets the post-render validator
assert the styles exist. Components still apply run-level formatting for
visually critical properties because Word's style cascade is unreliable
across viewers (see primitives module).
"""

from docx.document import Document as DocumentType
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from docx.styles.style import ParagraphStyle

from app.styles.stylesheet import STYLE_NAMES, StyleSheet
from app.styles.tokens import ParagraphSpacing, TextStyle


class StyleFactory:
    """Creates the service's named paragraph styles on a document."""

    def apply(self, document: DocumentType, sheet: StyleSheet) -> None:
        """Register every named style from :data:`STYLE_NAMES` on ``document``."""
        self._add(document, STYLE_NAMES["name"], sheet.name, alignment=WD_ALIGN_PARAGRAPH.CENTER)
        self._add(
            document, STYLE_NAMES["location"], sheet.location, alignment=WD_ALIGN_PARAGRAPH.CENTER
        )
        self._add(
            document, STYLE_NAMES["contact"], sheet.contact, alignment=WD_ALIGN_PARAGRAPH.CENTER
        )
        self._add(
            document,
            STYLE_NAMES["section_heading"],
            sheet.section_heading,
            spacing=sheet.spacing.section_heading,
            keep_with_next=True,
        )
        self._add(document, STYLE_NAMES["body"], sheet.body, spacing=sheet.spacing.body)
        self._add(
            document,
            STYLE_NAMES["bullet"],
            sheet.bullet,
            spacing=sheet.spacing.bullet,
            alignment=WD_ALIGN_PARAGRAPH.JUSTIFY,
            left_indent_in=sheet.spacing.bullet_indent_in,
            hanging_in=sheet.spacing.bullet_hanging_in,
        )
        self._add(
            document,
            STYLE_NAMES["entry_heading"],
            sheet.job_title,
            spacing=sheet.spacing.entry_heading,
            keep_with_next=True,
        )
        self._add(document, STYLE_NAMES["skill_category"], sheet.skill_category)

    def _add(
        self,
        document: DocumentType,
        style_name: str,
        text: TextStyle,
        spacing: ParagraphSpacing | None = None,
        alignment: WD_ALIGN_PARAGRAPH | None = None,
        keep_with_next: bool = False,
        left_indent_in: float | None = None,
        hanging_in: float | None = None,
    ) -> None:
        """Create one paragraph style with the given character/paragraph props."""
        styles = document.styles
        if style_name in [s.name for s in styles]:
            return
        style = styles.add_style(style_name, WD_STYLE_TYPE.PARAGRAPH)
        assert isinstance(style, ParagraphStyle)
        style.base_style = styles["Normal"]
        style.quick_style = True

        font = style.font
        font.name = text.font
        font.size = Pt(text.size_pt)
        font.bold = text.bold
        font.italic = text.italic
        font.color.rgb = RGBColor.from_string(text.color)
        font.all_caps = text.all_caps
        font.underline = text.underline

        fmt = style.paragraph_format
        if spacing is not None:
            fmt.space_before = Pt(spacing.before_pt)
            fmt.space_after = Pt(spacing.after_pt)
            fmt.line_spacing = spacing.line_spacing
        if alignment is not None:
            fmt.alignment = alignment
        if keep_with_next:
            fmt.keep_with_next = True
        fmt.widow_control = True
        if left_indent_in is not None:
            fmt.left_indent = Inches(left_indent_in)
        if hanging_in is not None:
            # Hanging indent = negative first-line indent.
            fmt.first_line_indent = Inches(-hanging_in)
