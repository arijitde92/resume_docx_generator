"""Low-level python-docx building blocks shared by all components.

python-docx has no public API for external hyperlinks, fixed-layout
borderless tables, or per-paragraph tab stops derived from page
geometry — this module is the single place where that oxml-level work
happens, so components stay declarative.
"""

from typing import cast

from docx.document import Document as DocumentType
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml.parser import OxmlElement
from docx.shared import Inches, Pt, RGBColor
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.text.run import Run

from app.schemas.rich_text import TextSpan
from app.styles.stylesheet import StyleSheet
from app.styles.tokens import PageGeometry, TextStyle

#: Relationship type for external hyperlinks (OOXML standard).
_HYPERLINK_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"

BULLET_GLYPH = "•"


def apply_text_style(run: Run, style: TextStyle, bold_override: bool | None = None) -> None:
    """Apply run-level formatting.

    Run-level properties are set explicitly (not just via named styles)
    because Word/LibreOffice/Google Docs do not cascade character styles
    into hyperlink runs consistently.
    """
    run.font.name = style.font
    run.font.size = Pt(style.size_pt)
    run.font.color.rgb = RGBColor.from_string(style.color)
    run.font.bold = style.bold if bold_override is None else bold_override
    run.font.italic = style.italic
    run.font.all_caps = style.all_caps
    run.font.underline = style.underline
    # Set east-asian/complex-script fonts too so the choice survives
    # locale-specific rendering (the reference document sets all rFonts).
    rpr = run._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.append(rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), style.font)


def add_styled_run(paragraph: Paragraph, text: str, style: TextStyle) -> Run:
    """Append one run with explicit formatting."""
    run = paragraph.add_run(text)
    apply_text_style(run, style)
    return run


def add_rich_runs(paragraph: Paragraph, spans: list[TextSpan], base: TextStyle) -> None:
    """Append spans, honoring per-span bold flags on top of the base style."""
    for span in spans:
        run = paragraph.add_run(span.text)
        apply_text_style(run, base, bold_override=span.bold or base.bold)


def add_hyperlink(paragraph: Paragraph, text: str, url: str, style: TextStyle) -> None:
    """Append a real Word hyperlink (``<w:hyperlink r:id>``) to ``paragraph``.

    The relationship is registered on the document part with
    ``TargetMode="External"``; the visible run carries explicit link
    formatting because character styles don't reliably cascade into
    hyperlink runs across viewers.
    """
    part = paragraph.part
    r_id = part.relate_to(url, _HYPERLINK_REL, is_external=True)

    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")

    rfonts = OxmlElement("w:rFonts")
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), style.font)
    rpr.append(rfonts)

    if style.bold:
        rpr.append(OxmlElement("w:b"))
    if style.italic:
        rpr.append(OxmlElement("w:i"))

    color = OxmlElement("w:color")
    color.set(qn("w:val"), style.color)
    rpr.append(color)

    size = OxmlElement("w:sz")
    size.set(qn("w:val"), str(int(style.size_pt * 2)))  # w:sz is half-points
    rpr.append(size)

    if style.underline:
        underline = OxmlElement("w:u")
        underline.set(qn("w:val"), "single")
        rpr.append(underline)

    run.append(rpr)
    text_el = OxmlElement("w:t")
    text_el.set(qn("xml:space"), "preserve")
    text_el.text = text
    run.append(text_el)
    hyperlink.append(run)
    paragraph._p.append(hyperlink)


def set_right_tab(paragraph: Paragraph, geometry: PageGeometry) -> None:
    """Add a right-aligned tab stop at the right content edge.

    The position is computed from page geometry so the same component
    works for Letter, A4, or any future page size.
    """
    tab_stops = paragraph.paragraph_format.tab_stops
    tab_stops.add_tab_stop(Inches(geometry.right_tab_pos_in), WD_TAB_ALIGNMENT.RIGHT)


def fill_bullet_paragraph(
    paragraph: Paragraph,
    spans: list[TextSpan],
    sheet: StyleSheet,
) -> Paragraph:
    """Fill a paragraph as a bullet: literal glyph + tab + rich text.

    The hanging indent comes from the paragraph's bullet style; a glyph
    plus hanging indent renders identically across viewers and avoids
    fragile ``numbering.xml`` manipulation (deliberate deviation from
    Word list numbering).
    """
    paragraph.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    paragraph.paragraph_format.keep_together = True
    add_styled_run(paragraph, f"{BULLET_GLYPH}\t", sheet.bullet)
    add_rich_runs(paragraph, spans, sheet.bullet)
    return paragraph


def add_borderless_table(document: DocumentType, rows: int, col_widths_in: list[float]) -> Table:
    """Create a fixed-layout table with no visible borders.

    Word's autofit is disabled and each cell width is set explicitly —
    ``table.columns[i].width`` alone is ignored by Word when autofit is
    active.
    """
    # add_table lacks a return annotation upstream, hence the cast.
    table = cast(Table, document.add_table(rows=rows, cols=len(col_widths_in)))
    table.autofit = False

    tbl_pr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl_pr.append(layout)

    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "none")
        element.set(qn("w:sz"), "0")
        element.set(qn("w:space"), "0")
        borders.append(element)
    tbl_pr.append(borders)

    for row in table.rows:
        for cell, width_in in zip(row.cells, col_widths_in, strict=True):
            cell.width = Inches(width_in)
    return table


def mark_page_break_before(paragraph: Paragraph) -> None:
    """Force ``paragraph`` to start on a new page.

    Using ``page_break_before`` (instead of an empty paragraph holding a
    break run) keeps the document free of stray blank blocks, which the
    post-render orphan-heading check relies on.
    """
    paragraph.paragraph_format.page_break_before = True
