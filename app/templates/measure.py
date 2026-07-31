"""Heuristic text measurement for pagination decisions.

python-docx cannot ask Word how tall a paragraph will render, so the
engine estimates: average character width per font gives characters per
line, greedy word wrapping gives line counts, and line count times line
height gives paragraph height.

Estimates are deliberately *pessimistic* (slightly too tall): moving a
section to the next page a little early costs whitespace; moving it too
late would orphan a heading. Word-native ``keep_with_next``/``keepLines``
rules are the correctness backstop either way.
"""

import math

from app.styles.tokens import ParagraphSpacing, TextStyle

#: Approximate average glyph width as a fraction of font size, per family.
AVG_CHAR_WIDTH_RATIO: dict[str, float] = {
    "Calibri": 0.47,
    "Garamond": 0.45,
    "Georgia": 0.52,
    "Arial": 0.52,
    "Times New Roman": 0.48,
}
DEFAULT_CHAR_WIDTH_RATIO = 0.52

#: Single-spaced line height as a multiple of font size.
LINE_HEIGHT_FACTOR = 1.18

#: Global inflation applied to estimated heights (pessimism bias).
HEIGHT_SAFETY_FACTOR = 1.06


class TextMeasurer:
    """Estimates wrapped line counts and paragraph heights in points."""

    def chars_per_line(self, style: TextStyle, width_in: float) -> int:
        """How many average characters fit on one line of ``width_in`` inches."""
        ratio = AVG_CHAR_WIDTH_RATIO.get(style.font, DEFAULT_CHAR_WIDTH_RATIO)
        char_width_pt = style.size_pt * ratio
        width_pt = width_in * 72.0
        return max(1, int(width_pt / char_width_pt))

    def line_count(self, text: str, style: TextStyle, width_in: float) -> int:
        """Greedy word-wrap line count; a blank paragraph still occupies one line."""
        if not text.strip():
            return 1
        cpl = self.chars_per_line(style, width_in)
        lines = 1
        current = 0
        for word in text.split():
            needed = len(word) if current == 0 else len(word) + 1  # +1 for the space
            if current + needed <= cpl:
                current += needed
            elif len(word) > cpl:
                # Unbreakable token (e.g. a URL) longer than the line.
                lines += math.ceil(len(word) / cpl)
                current = len(word) % cpl or cpl
            else:
                lines += 1
                current = len(word)
        return lines

    def paragraph_height_pt(
        self,
        text: str,
        style: TextStyle,
        width_in: float,
        spacing: ParagraphSpacing | None = None,
    ) -> float:
        """Estimated rendered height of one paragraph, including spacing."""
        lines = self.line_count(text, style, width_in)
        line_height = (
            style.size_pt * LINE_HEIGHT_FACTOR * (spacing.line_spacing if spacing else 1.0)
        )
        height = lines * line_height
        if spacing is not None:
            height += spacing.before_pt + spacing.after_pt
        return height * HEIGHT_SAFETY_FACTOR
