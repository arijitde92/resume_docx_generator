"""Shared enumerations for request metadata and section identity."""

import enum


class PageSize(enum.StrEnum):
    """Supported physical page sizes."""

    LETTER = "letter"
    A4 = "a4"


class Theme(enum.StrEnum):
    """Visual theme variants (only ``default`` exists today)."""

    DEFAULT = "default"


class SectionKey(enum.StrEnum):
    """Orderable resume sections.

    The header (personal information) always renders first and is
    intentionally absent from this enum.
    """

    SUMMARY = "summary"
    EXPERIENCE = "experience"
    EDUCATION = "education"
    SKILLS = "skills"
    PROJECTS = "projects"
    CERTIFICATIONS = "certifications"
    PUBLICATIONS = "publications"
    PATENTS = "patents"
    AWARDS = "awards"
    ACHIEVEMENTS = "achievements"
    LANGUAGES = "languages"
    CUSTOM_SECTIONS = "custom_sections"
