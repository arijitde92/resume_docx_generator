"""Template registry tests."""

import pytest

from app.core.exceptions import TemplateNotFoundError
from app.templates.base import TemplateBase
from app.templates.registry import TemplateRegistry, load_builtin_templates, registry


def test_builtin_modern_registered() -> None:
    load_builtin_templates()
    assert "modern" in registry.names()
    template = registry.get("modern")
    assert template.name == "modern"
    assert template.default_section_order()


def test_unknown_template_raises_not_found() -> None:
    fresh = TemplateRegistry()
    with pytest.raises(TemplateNotFoundError) as exc_info:
        fresh.get("executive")
    assert exc_info.value.http_status == 404
    assert exc_info.value.code == "TEMPLATE_NOT_FOUND"


def test_duplicate_registration_rejected() -> None:
    fresh = TemplateRegistry()

    class Dummy(TemplateBase):
        name = "dummy"

        def make_stylesheet(self, metadata: object) -> object:  # type: ignore[override]
            raise NotImplementedError

        def components(self) -> dict[object, object]:  # type: ignore[override]
            raise NotImplementedError

        def default_section_order(self) -> list[object]:  # type: ignore[override]
            raise NotImplementedError

    fresh.register(Dummy)
    with pytest.raises(ValueError):
        fresh.register(Dummy)
