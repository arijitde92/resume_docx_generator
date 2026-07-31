"""Minimal rich-text markup shared by renderer and measurer.

Resume text fields (bullets, summaries, citations) may embed
``**bold**`` spans, e.g. ``"Built pipelines with **PyTorch**"``.
``parse_spans`` is the single source of truth for interpreting that
markup, so components render and the measurer measures the exact same
visible text.
"""

import re
from dataclasses import dataclass

_BOLD_PATTERN = re.compile(r"\*\*(.+?)\*\*")


@dataclass(frozen=True)
class TextSpan:
    """A run of text with uniform formatting."""

    text: str
    bold: bool = False


def parse_spans(text: str) -> list[TextSpan]:
    """Split ``text`` into plain/bold spans.

    Unbalanced ``**`` markers are treated as literal text. Empty input
    yields an empty list.
    """
    if not text:
        return []
    spans: list[TextSpan] = []
    cursor = 0
    for match in _BOLD_PATTERN.finditer(text):
        if match.start() > cursor:
            spans.append(TextSpan(text=text[cursor : match.start()]))
        spans.append(TextSpan(text=match.group(1), bold=True))
        cursor = match.end()
    if cursor < len(text):
        spans.append(TextSpan(text=text[cursor:]))
    return spans


def plain_text(text: str) -> str:
    """Return the visible text with markup markers stripped."""
    return "".join(span.text for span in parse_spans(text))
