"""Rich-text span parsing tests."""

from app.schemas.rich_text import TextSpan, parse_spans, plain_text


def test_plain_string_single_span() -> None:
    assert parse_spans("hello world") == [TextSpan("hello world")]


def test_bold_span_extracted() -> None:
    assert parse_spans("uses **PyTorch** daily") == [
        TextSpan("uses "),
        TextSpan("PyTorch", bold=True),
        TextSpan(" daily"),
    ]


def test_multiple_bold_spans() -> None:
    spans = parse_spans("**A**, **B** and C")
    assert spans == [
        TextSpan("A", bold=True),
        TextSpan(", "),
        TextSpan("B", bold=True),
        TextSpan(" and C"),
    ]


def test_unbalanced_markers_literal() -> None:
    assert parse_spans("2 ** 3 is eight") == [TextSpan("2 ** 3 is eight")]


def test_empty_string() -> None:
    assert parse_spans("") == []


def test_plain_text_strips_markers() -> None:
    assert plain_text("uses **PyTorch** daily") == "uses PyTorch daily"
