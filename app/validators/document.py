"""Sanity checks on the generated DOCX before it is returned.

The validator reopens the rendered bytes with python-docx and verifies
them against the :class:`RenderExpectation` produced by the engine. A
failure means the service returns 500 with per-check diagnostics rather
than shipping a broken document.
"""

import io

from docx import Document
from docx.document import Document as DocumentType
from docx.oxml.ns import qn
from docx.shared import Inches, Length

from app.templates.engine import RenderExpectation
from app.validators.report import ValidationReport

#: Comparison tolerance for lengths: two twips, in EMU.
_LENGTH_TOLERANCE_EMU = 2 * 635

_HYPERLINK_RELTYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink"


class DocxValidator:
    """Runs every post-render sanity check and aggregates a report."""

    def validate(self, docx_bytes: bytes, expectation: RenderExpectation) -> ValidationReport:
        """Validate ``docx_bytes`` against ``expectation``."""
        report = ValidationReport()

        report.checks_run.append("opens_cleanly")
        try:
            document = Document(io.BytesIO(docx_bytes))
        except Exception as exc:
            report.add_failure("opens_cleanly", f"Document could not be opened: {exc}")
            return report

        self._check_page_setup(document, expectation, report)
        self._check_styles(document, expectation, report)
        heading_texts = self._collect_heading_texts(document)
        self._check_headings(heading_texts, expectation, report)
        self._check_hyperlinks(document, expectation, report)
        self._check_orphan_headings(document, report)
        self._check_tables(document, report)
        return report

    # ------------------------------------------------------------------ #
    # Individual checks
    # ------------------------------------------------------------------ #

    def _check_page_setup(
        self, document: DocumentType, expectation: RenderExpectation, report: ValidationReport
    ) -> None:
        report.checks_run.append("page_setup")
        section = document.sections[0]
        expected_margin = Inches(expectation.margin_in)
        margins = {
            "top": section.top_margin,
            "bottom": section.bottom_margin,
            "left": section.left_margin,
            "right": section.right_margin,
        }
        for edge, actual in margins.items():
            if actual is None or not self._close(actual, expected_margin):
                report.add_failure(
                    "page_setup",
                    f"{edge} margin is {actual}, expected {expected_margin}",
                )
        for label, actual_size, expected_in in (
            ("width", section.page_width, expectation.page_width_in),
            ("height", section.page_height, expectation.page_height_in),
        ):
            if actual_size is None or not self._close(actual_size, Inches(expected_in)):
                report.add_failure(
                    "page_setup", f"page {label} is {actual_size}, expected {expected_in}in"
                )

    def _check_styles(
        self, document: DocumentType, expectation: RenderExpectation, report: ValidationReport
    ) -> None:
        report.checks_run.append("styles_present")
        present = {style.name for style in document.styles}
        for name in expectation.style_names:
            if name not in present:
                report.add_failure("styles_present", f"Required style '{name}' is missing")

    def _check_headings(
        self,
        heading_texts: list[str],
        expectation: RenderExpectation,
        report: ValidationReport,
    ) -> None:
        report.checks_run.append("sections_present")
        for heading in expectation.headings:
            count = heading_texts.count(heading)
            if count == 0:
                report.add_failure("sections_present", f"Heading '{heading}' was not rendered")
            elif count > 1:
                report.add_failure("sections_present", f"Heading '{heading}' appears {count} times")

        report.checks_run.append("section_order")
        rendered_expected = [text for text in heading_texts if text in expectation.headings]
        if rendered_expected != [
            heading for heading in expectation.headings if heading in heading_texts
        ]:
            report.add_failure(
                "section_order",
                f"Headings out of order: expected {expectation.headings}, "
                f"found {heading_texts}",
            )

    def _check_hyperlinks(
        self, document: DocumentType, expectation: RenderExpectation, report: ValidationReport
    ) -> None:
        report.checks_run.append("hyperlinks")
        rels = document.part.rels
        external_targets = {
            rel.target_ref for rel in rels.values() if rel.reltype == _HYPERLINK_RELTYPE
        }
        for url in expectation.hyperlink_urls:
            if url not in external_targets:
                report.add_failure("hyperlinks", f"Expected hyperlink target missing: {url}")

        for hyperlink_el in document.element.body.iter(qn("w:hyperlink")):
            r_id = hyperlink_el.get(qn("r:id"))
            if r_id is None or r_id not in rels:
                report.add_failure(
                    "hyperlinks", f"Hyperlink references unknown relationship id '{r_id}'"
                )

    def _check_orphan_headings(self, document: DocumentType, report: ValidationReport) -> None:
        report.checks_run.append("no_orphan_headings")
        body_children = [
            child for child in document.element.body if child.tag in (qn("w:p"), qn("w:tbl"))
        ]
        for index, child in enumerate(body_children):
            if child.tag != qn("w:p") or not self._is_heading_paragraph(child):
                continue
            heading_text = self._element_text(child)
            following = body_children[index + 1 :]
            has_content_after = any(
                el.tag == qn("w:tbl") or self._element_text(el).strip() for el in following[:1]
            )
            if not has_content_after:
                report.add_failure(
                    "no_orphan_headings",
                    f"Heading '{heading_text}' has no content after it",
                )

    def _check_tables(self, document: DocumentType, report: ValidationReport) -> None:
        report.checks_run.append("no_empty_tables")
        for position, table in enumerate(document.tables):
            if not self._element_text(table._tbl).strip():
                report.add_failure("no_empty_tables", f"Table #{position} is empty")

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    def _collect_heading_texts(self, document: DocumentType) -> list[str]:
        """Text of every section-heading paragraph, in document order."""
        return [
            self._element_text(paragraph._p)
            for paragraph in document.paragraphs
            if paragraph.style is not None and paragraph.style.name == "RgSectionHeading"
        ]

    def _is_heading_paragraph(self, p_element: object) -> bool:
        """Whether a ``w:p`` element uses the section-heading style."""
        from docx.oxml.text.paragraph import CT_P

        assert isinstance(p_element, CT_P)
        ppr = p_element.find(qn("w:pPr"))
        if ppr is None:
            return False
        pstyle = ppr.find(qn("w:pStyle"))
        return pstyle is not None and str(pstyle.get(qn("w:val"), "")).startswith(
            "RgSectionHeading"
        )

    @staticmethod
    def _element_text(element: object) -> str:
        """All ``w:t`` text inside an XML element (hyperlinks included)."""
        from lxml import etree

        assert isinstance(element, etree._Element)
        return "".join(node.text or "" for node in element.iter(qn("w:t")))

    @staticmethod
    def _close(actual: Length, expected: Length) -> bool:
        """Length comparison with a two-twip tolerance."""
        return abs(int(actual) - int(expected)) <= _LENGTH_TOLERANCE_EMU
