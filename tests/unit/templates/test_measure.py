"""TextMeasurer behavior pinning."""

import pytest

from app.styles.tokens import ParagraphSpacing, TextStyle
from app.templates.measure import TextMeasurer

BODY = TextStyle(font="Calibri", size_pt=10.0, color="595959")


@pytest.fixture
def measurer() -> TextMeasurer:
    return TextMeasurer()


def test_chars_per_line_reasonable(measurer: TextMeasurer) -> None:
    # 7in of 10pt Calibri: 504pt / 4.7pt ≈ 107 chars.
    assert 90 <= measurer.chars_per_line(BODY, 7.0) <= 120


def test_line_count_monotonic_in_text_length(measurer: TextMeasurer) -> None:
    short = measurer.line_count("word " * 10, BODY, 7.0)
    long = measurer.line_count("word " * 100, BODY, 7.0)
    assert long > short


def test_line_count_blank_is_one(measurer: TextMeasurer) -> None:
    assert measurer.line_count("", BODY, 7.0) == 1
    assert measurer.line_count("   ", BODY, 7.0) == 1


def test_long_unbreakable_token_counts_lines(measurer: TextMeasurer) -> None:
    cpl = measurer.chars_per_line(BODY, 1.0)
    url = "x" * (cpl * 3)
    assert measurer.line_count(url, BODY, 1.0) >= 3


def test_narrow_width_wraps_more(measurer: TextMeasurer) -> None:
    text = "alpha beta gamma delta epsilon zeta eta theta " * 4
    assert measurer.line_count(text, BODY, 2.0) > measurer.line_count(text, BODY, 7.0)


def test_paragraph_height_includes_spacing(measurer: TextMeasurer) -> None:
    spacing = ParagraphSpacing(before_pt=10.0, after_pt=5.0)
    with_spacing = measurer.paragraph_height_pt("hello", BODY, 7.0, spacing)
    without = measurer.paragraph_height_pt("hello", BODY, 7.0)
    assert with_spacing > without
    assert with_spacing >= 10.0 + 5.0


def test_height_is_pessimistic(measurer: TextMeasurer) -> None:
    # One 10pt line must estimate above the nominal 10 * 1.18 line height.
    height = measurer.paragraph_height_pt("hello", BODY, 7.0)
    assert height > 10.0 * 1.18
