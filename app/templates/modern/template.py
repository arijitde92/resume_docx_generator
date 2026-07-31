"""The "modern" resume template."""

from collections.abc import Mapping
from typing import ClassVar

from app.components.base import SectionComponent
from app.components.certifications import CertificationsComponent
from app.components.custom import CustomSectionsComponent
from app.components.education import EducationComponent
from app.components.experience import ExperienceComponent
from app.components.projects import ProjectsComponent
from app.components.publications import PublicationsComponent
from app.components.simple_lists import (
    AchievementsComponent,
    AwardsComponent,
    LanguagesComponent,
    PatentsComponent,
)
from app.components.skills import SkillsComponent
from app.components.summary import SummaryComponent
from app.schemas.enums import SectionKey
from app.schemas.request import Metadata
from app.styles.stylesheet import StyleSheet
from app.templates.base import TemplateBase
from app.templates.modern.stylesheet import build_stylesheet
from app.templates.registry import register_template


@register_template
class ModernTemplate(TemplateBase):
    """Single-column professional template matching the reference resume."""

    name: ClassVar[str] = "modern"

    def __init__(self) -> None:
        self._components: dict[SectionKey, SectionComponent] = {
            SectionKey.SUMMARY: SummaryComponent(),
            SectionKey.EXPERIENCE: ExperienceComponent(),
            SectionKey.EDUCATION: EducationComponent(),
            SectionKey.SKILLS: SkillsComponent(),
            SectionKey.PROJECTS: ProjectsComponent(),
            SectionKey.CERTIFICATIONS: CertificationsComponent(),
            SectionKey.PUBLICATIONS: PublicationsComponent(),
            SectionKey.PATENTS: PatentsComponent(),
            SectionKey.AWARDS: AwardsComponent(),
            SectionKey.ACHIEVEMENTS: AchievementsComponent(),
            SectionKey.LANGUAGES: LanguagesComponent(),
            SectionKey.CUSTOM_SECTIONS: CustomSectionsComponent(),
        }

    def make_stylesheet(self, metadata: Metadata) -> StyleSheet:
        return build_stylesheet(metadata.page_size, metadata.font_family)

    def components(self) -> Mapping[SectionKey, SectionComponent]:
        return self._components

    def default_section_order(self) -> list[SectionKey]:
        return [
            SectionKey.SUMMARY,
            SectionKey.EXPERIENCE,
            SectionKey.EDUCATION,
            SectionKey.SKILLS,
            SectionKey.PUBLICATIONS,
            SectionKey.PROJECTS,
            SectionKey.CERTIFICATIONS,
            SectionKey.PATENTS,
            SectionKey.AWARDS,
            SectionKey.ACHIEVEMENTS,
            SectionKey.LANGUAGES,
            SectionKey.CUSTOM_SECTIONS,
        ]
