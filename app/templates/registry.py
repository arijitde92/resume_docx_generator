"""Template discovery and lookup.

Templates self-register via the :func:`register_template` decorator;
:func:`load_builtin_templates` imports the built-in template packages
(called once at application startup) so registration has no import-time
side effects elsewhere.
"""

from app.core.exceptions import TemplateNotFoundError, TemplateUnavailableError
from app.templates.base import TemplateBase


class TemplateRegistry:
    """Name → template-class registry."""

    def __init__(self) -> None:
        self._templates: dict[str, type[TemplateBase]] = {}

    def register(self, template_cls: type[TemplateBase]) -> type[TemplateBase]:
        """Register a template class under its ``name``."""
        name = template_cls.name
        if name in self._templates:
            raise ValueError(f"Template '{name}' is already registered")
        self._templates[name] = template_cls
        return template_cls

    def get(self, name: str) -> TemplateBase:
        """Instantiate the template registered under ``name``.

        Raises:
            TemplateNotFoundError: unknown name (HTTP 404).
            TemplateUnavailableError: registered but failed to build (HTTP 503).
        """
        template_cls = self._templates.get(name)
        if template_cls is None:
            raise TemplateNotFoundError(
                f"Unknown template '{name}'. Available: {', '.join(sorted(self._templates))}",
                details=[{"template": name, "available": sorted(self._templates)}],
            )
        try:
            return template_cls()
        except Exception as exc:  # pragma: no cover - defensive
            raise TemplateUnavailableError(
                f"Template '{name}' could not be loaded", details=[{"template": name}]
            ) from exc

    def names(self) -> list[str]:
        """Sorted names of all registered templates."""
        return sorted(self._templates)


#: Process-wide registry instance.
registry = TemplateRegistry()


def register_template(template_cls: type[TemplateBase]) -> type[TemplateBase]:
    """Class decorator registering a template on the global registry."""
    return registry.register(template_cls)


def load_builtin_templates() -> None:
    """Import built-in template packages, triggering their registration."""
    import app.templates.modern  # noqa: F401
