"""Resume content models.

Every top-level section is optional: a resume may hold only a summary
and experience, or only publications. The renderer decides what to emit
based on which sections are present and the requested section order.
"""

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl


class StrictModel(BaseModel):
    """Base model that rejects unknown fields."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PersonalInformation(StrictModel):
    """Identity and contact details rendered in the document header."""

    name: str = Field(min_length=1, max_length=200)
    location: str | None = None
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=32)
    github: HttpUrl | None = None
    linkedin: HttpUrl | None = None
    website: HttpUrl | None = None


class ExperienceEntry(StrictModel):
    """One employment entry."""

    job_title: str = Field(min_length=1, max_length=200)
    company: str = Field(min_length=1, max_length=200)
    company_url: HttpUrl | None = None
    location: str | None = None
    work_mode: str | None = Field(
        default=None, max_length=50, description='e.g. "Remote", "Onsite", "Hybrid".'
    )
    start_date: str = Field(min_length=1, max_length=40, description='e.g. "JAN 2024".')
    end_date: str | None = Field(
        default=None, max_length=40, description='e.g. "PRESENT" or "DEC 2025".'
    )
    bullets: list[str] = Field(default_factory=list, description="Supports **bold** spans.")


class EducationEntry(StrictModel):
    """One degree/qualification."""

    degree: str = Field(min_length=1, max_length=300)
    institution: str = Field(min_length=1, max_length=300)
    location: str | None = None
    gpa: str | None = Field(default=None, max_length=40)
    start_date: str | None = Field(default=None, max_length=40)
    end_date: str | None = Field(default=None, max_length=40)
    details: list[str] = Field(default_factory=list)


class SkillGroup(StrictModel):
    """A named category of skills, e.g. Languages: Python, C++."""

    category: str = Field(min_length=1, max_length=100)
    skills: list[str] = Field(min_length=1)


class Project(StrictModel):
    """A personal or professional project."""

    name: str = Field(min_length=1, max_length=200)
    url: HttpUrl | None = None
    description: str | None = None
    bullets: list[str] = Field(default_factory=list, description="Supports **bold** spans.")


class Certification(StrictModel):
    """A professional certification, optionally with a verification URL."""

    name: str = Field(min_length=1, max_length=300)
    issuer: str | None = Field(default=None, max_length=200)
    year: str | None = Field(default=None, max_length=20)
    url: HttpUrl | None = None


class Publication(StrictModel):
    """A publication citation; supports **bold** spans (e.g. author name)."""

    citation: str = Field(min_length=1)
    url: HttpUrl | None = None


class Patent(StrictModel):
    """A patent entry."""

    title: str = Field(min_length=1, max_length=500)
    number: str | None = Field(default=None, max_length=100)
    year: str | None = Field(default=None, max_length=20)
    url: HttpUrl | None = None


class Award(StrictModel):
    """An award or honor."""

    title: str = Field(min_length=1, max_length=300)
    issuer: str | None = Field(default=None, max_length=200)
    year: str | None = Field(default=None, max_length=20)
    description: str | None = None


class Achievement(StrictModel):
    """A notable achievement; supports **bold** spans."""

    description: str = Field(min_length=1)


class LanguageEntry(StrictModel):
    """A spoken/written language and optional proficiency level."""

    name: str = Field(min_length=1, max_length=100)
    proficiency: str | None = Field(default=None, max_length=100)


class CustomSection(StrictModel):
    """A caller-defined section with free-form content."""

    title: str = Field(min_length=1, max_length=200)
    paragraphs: list[str] = Field(default_factory=list, description="Supports **bold** spans.")
    bullets: list[str] = Field(default_factory=list, description="Supports **bold** spans.")


class Resume(StrictModel):
    """Full resume payload; every section is optional."""

    personal_information: PersonalInformation | None = None
    summary: str | None = None
    experience: list[ExperienceEntry] | None = None
    education: list[EducationEntry] | None = None
    skills: list[SkillGroup] | None = None
    projects: list[Project] | None = None
    certifications: list[Certification] | None = None
    publications: list[Publication] | None = None
    patents: list[Patent] | None = None
    awards: list[Award] | None = None
    achievements: list[Achievement] | None = None
    languages: list[LanguageEntry] | None = None
    custom_sections: list[CustomSection] | None = None
