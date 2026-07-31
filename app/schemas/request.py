"""Top-level request models for the generate endpoint."""

import re

from pydantic import Field, field_validator

from app.schemas.enums import PageSize, SectionKey, Theme
from app.schemas.resume import Resume, StrictModel

_FILENAME_SAFE = re.compile(r"[^A-Za-z0-9._ -]")


class Metadata(StrictModel):
    """Request-level options controlling rendering and delivery."""

    request_id: str = Field(min_length=1, max_length=128)
    template: str | None = Field(
        default=None, description="Template name; falls back to the configured default."
    )
    document_name: str | None = Field(
        default=None, max_length=200, description="Base name for the returned .docx file."
    )
    page_size: PageSize = PageSize.LETTER
    font_family: str | None = Field(
        default=None, max_length=100, description="Optional body font override."
    )
    theme: Theme = Theme.DEFAULT
    section_order: list[SectionKey] | None = Field(
        default=None,
        description="Sections to render, in order. None means the template's default order.",
    )

    @field_validator("section_order")
    @classmethod
    def _no_duplicate_sections(cls, value: list[SectionKey] | None) -> list[SectionKey] | None:
        if value is not None and len(value) != len(set(value)):
            raise ValueError("section_order must not contain duplicate sections")
        return value

    def safe_document_name(self) -> str:
        """Filename for Content-Disposition, sanitized, always ending in .docx."""
        base = self.document_name or self.request_id
        base = base.removesuffix(".docx")
        base = _FILENAME_SAFE.sub("_", base).strip() or "resume"
        return f"{base}.docx"


class GenerateResumeRequest(StrictModel):
    """Body of ``POST /api/v1/resume/generate``."""

    metadata: Metadata
    resume: Resume
