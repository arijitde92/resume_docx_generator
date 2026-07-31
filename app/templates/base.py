"""The template contract.

A template is nothing more than a stylesheet, a component map, and a
default section order — all rendering mechanics live in the engine, so
adding a template means adding one small package.
"""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import ClassVar

from app.components.base import SectionComponent
from app.components.header import HeaderComponent
from app.schemas.enums import SectionKey
from app.schemas.request import Metadata
from app.styles.stylesheet import StyleSheet


class TemplateBase(ABC):
    """Base class every resume template implements."""

    name: ClassVar[str]

    @abstractmethod
    def make_stylesheet(self, metadata: Metadata) -> StyleSheet:
        """Build the stylesheet for this render (page size / font overrides)."""

    @abstractmethod
    def components(self) -> Mapping[SectionKey, SectionComponent]:
        """Section components this template supports, keyed by section."""

    @abstractmethod
    def default_section_order(self) -> list[SectionKey]:
        """Order used when the request does not specify ``section_order``."""

    def header_component(self) -> SectionComponent:
        """Component for personal information; always rendered first."""
        return HeaderComponent()
