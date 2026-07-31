"""Tests for summary, education, projects, publications, lists, and custom sections."""

from docx.oxml.ns import qn

from app.components.base import RenderContext
from app.components.custom import CustomSectionsComponent
from app.components.education import EducationComponent, education_dates, education_line
from app.components.projects import ProjectsComponent
from app.components.publications import PublicationsComponent
from app.components.simple_lists import (
    AchievementsComponent,
    AwardsComponent,
    LanguagesComponent,
    PatentsComponent,
)
from app.components.summary import SummaryComponent
from app.schemas.resume import EducationEntry, Resume
from tests.conftest import paragraph_xml


def render_all(component: object, resume: Resume, ctx: RenderContext) -> str:
    from app.components.base import SectionComponent

    assert isinstance(component, SectionComponent)
    for block in component.blocks(resume, ctx):
        block.render(ctx)
    return paragraph_xml(ctx)


def test_summary(render_ctx: RenderContext) -> None:
    resume = Resume.model_validate({"summary": "Expert in **RAG** pipelines."})
    xml = render_all(SummaryComponent(), resume, render_ctx)
    assert "PROFESSIONAL SUMMARY" in xml
    assert "RAG" in xml
    assert SummaryComponent().applies(Resume.model_validate({"summary": "  "})) is False


def test_education_lines() -> None:
    entry = EducationEntry.model_validate(
        {
            "degree": "M.Tech. CSE",
            "institution": "Jadavpur University",
            "location": "India",
            "gpa": "8.83",
            "start_date": "AUG 2016",
            "end_date": "JUN 2018",
        }
    )
    assert education_line(entry) == "M.Tech. CSE | Jadavpur University, India | GPA - 8.83"
    assert education_dates(entry) == "AUG 2016 – JUN 2018"
    only_end = EducationEntry.model_validate(
        {"degree": "PhD", "institution": "JU", "end_date": "2025"}
    )
    assert education_dates(only_end) == "2025"


def test_education_renders(render_ctx: RenderContext) -> None:
    resume = Resume.model_validate(
        {"education": [{"degree": "PhD", "institution": "JU", "end_date": "2025"}]}
    )
    xml = render_all(EducationComponent(), resume, render_ctx)
    assert "EDUCATION" in xml
    assert "PhD | JU" in xml


def test_projects_with_hyperlink(render_ctx: RenderContext) -> None:
    resume = Resume.model_validate(
        {
            "projects": [
                {
                    "name": "Doctor Appointment Scheduler",
                    "url": "https://github.com/arijitde92/Doctor_Appointment_Scheduler",
                    "bullets": ["Multi-agent booking system on **Google ADK**."],
                }
            ]
        }
    )
    xml = render_all(ProjectsComponent(), resume, render_ctx)
    assert "PROJECTS" in xml
    assert "Doctor Appointment Scheduler" in xml
    hyperlinks = list(render_ctx.document.element.body.iter(qn("w:hyperlink")))
    assert len(hyperlinks) == 1


def test_publications_bold_author(render_ctx: RenderContext) -> None:
    resume = Resume.model_validate(
        {"publications": [{"citation": "**A. De**, Some Paper, IEEE, 2025."}]}
    )
    xml = render_all(PublicationsComponent(), resume, render_ctx)
    assert "PUBLICATIONS" in xml
    bold_runs = [
        run.text
        for paragraph in render_ctx.document.paragraphs
        for run in paragraph.runs
        if run.font.bold and run.text.strip()
    ]
    assert "A. De" in bold_runs


def test_patents_awards_achievements_languages(render_ctx: RenderContext) -> None:
    resume = Resume.model_validate(
        {
            "patents": [{"title": "Method X", "number": "US123", "year": "2024"}],
            "awards": [{"title": "Best Paper", "issuer": "IEEE", "year": "2023"}],
            "achievements": [{"description": "Ranked #1 in national olympiad."}],
            "languages": [
                {"name": "English", "proficiency": "Fluent"},
                {"name": "Bengali", "proficiency": "Native"},
            ],
        }
    )
    for component in (
        PatentsComponent(),
        AwardsComponent(),
        AchievementsComponent(),
        LanguagesComponent(),
    ):
        assert component.applies(resume)
        for block in component.blocks(resume, render_ctx):
            block.render(render_ctx)
    xml = paragraph_xml(render_ctx)
    assert "PATENTS" in xml
    assert "Method X | Patent No. US123 | 2024" in xml
    assert "Best Paper | IEEE | 2023" in xml
    assert "ACHIEVEMENTS" in xml
    assert "English (Fluent), Bengali (Native)" in xml


def test_custom_sections(render_ctx: RenderContext) -> None:
    resume = Resume.model_validate(
        {
            "custom_sections": [
                {"title": "Volunteering", "bullets": ["Mentor at bootcamp."]},
                {"title": "Interests", "paragraphs": ["Chess, hiking, **piano**."]},
            ]
        }
    )
    component = CustomSectionsComponent()
    assert component.heading_texts(resume) == ["VOLUNTEERING", "INTERESTS"]
    for block in component.blocks(resume, render_ctx):
        block.render(render_ctx)
    xml = paragraph_xml(render_ctx)
    assert "VOLUNTEERING" in xml
    assert "INTERESTS" in xml
    assert "Mentor at bootcamp." in xml


def test_custom_sections_skip_empty() -> None:
    resume = Resume.model_validate({"custom_sections": [{"title": "Empty"}]})
    component = CustomSectionsComponent()
    assert component.applies(resume) is False
    assert component.heading_texts(resume) == []
