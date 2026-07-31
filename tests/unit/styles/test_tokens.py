"""Page geometry math tests."""

import pytest

from app.schemas.enums import PageSize
from app.styles.tokens import PAGE_GEOMETRIES, STANDARD_MARGIN_IN


def test_all_page_sizes_have_geometry() -> None:
    assert set(PAGE_GEOMETRIES) == set(PageSize)


@pytest.mark.parametrize("page_size", list(PageSize))
def test_margins_are_service_standard(page_size: PageSize) -> None:
    assert PAGE_GEOMETRIES[page_size].margin_in == STANDARD_MARGIN_IN == 0.75


def test_letter_content_dimensions() -> None:
    geometry = PAGE_GEOMETRIES[PageSize.LETTER]
    assert geometry.content_width_in == 8.5 - 1.5
    assert geometry.content_height_in == 11.0 - 1.5
    assert geometry.content_height_pt == pytest.approx(9.5 * 72)


def test_right_tab_position_differs_by_page_size() -> None:
    letter = PAGE_GEOMETRIES[PageSize.LETTER]
    a4 = PAGE_GEOMETRIES[PageSize.A4]
    assert letter.right_tab_pos_in == letter.content_width_in
    assert a4.right_tab_pos_in == a4.content_width_in
    assert letter.right_tab_pos_in != a4.right_tab_pos_in
