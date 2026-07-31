"""StyleFactory tests: every named style exists with correct properties."""

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Pt, RGBColor

from app.schemas.enums import PageSize
from app.styles.factory import StyleFactory
from app.styles.stylesheet import STYLE_NAMES
from app.templates.modern.stylesheet import build_stylesheet


def test_all_named_styles_created() -> None:
    document = Document()
    StyleFactory().apply(document, build_stylesheet(PageSize.LETTER))
    present = {style.name for style in document.styles}
    for style_name in STYLE_NAMES.values():
        assert style_name in present, f"missing style {style_name}"


def test_section_heading_style_properties() -> None:
    document = Document()
    sheet = build_stylesheet(PageSize.LETTER)
    StyleFactory().apply(document, sheet)
    style = document.styles[STYLE_NAMES["section_heading"]]
    assert style.type == WD_STYLE_TYPE.PARAGRAPH
    assert style.font.name == sheet.section_heading.font
    assert style.font.size == Pt(sheet.section_heading.size_pt)
    assert style.font.bold is True
    assert style.font.color.rgb == RGBColor.from_string(sheet.section_heading.color)
    assert style.paragraph_format.keep_with_next is True


def test_bullet_style_has_hanging_indent() -> None:
    document = Document()
    sheet = build_stylesheet(PageSize.LETTER)
    StyleFactory().apply(document, sheet)
    fmt = document.styles[STYLE_NAMES["bullet"]].paragraph_format
    assert fmt.left_indent is not None
    assert fmt.first_line_indent is not None
    assert int(fmt.first_line_indent) < 0  # hanging


def test_apply_is_idempotent() -> None:
    document = Document()
    sheet = build_stylesheet(PageSize.LETTER)
    factory = StyleFactory()
    factory.apply(document, sheet)
    factory.apply(document, sheet)  # must not raise on duplicates
