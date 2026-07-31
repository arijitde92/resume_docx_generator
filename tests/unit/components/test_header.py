"""Header component tests: name/location rendering + contact hyperlinks."""

from app.components.base import RenderContext
from app.components.header import HeaderComponent, contact_items
from app.schemas.resume import PersonalInformation, Resume
from tests.conftest import paragraph_xml


def make_resume() -> Resume:
    return Resume.model_validate(
        {
            "personal_information": {
                "name": "Arijit De",
                "location": "Kolkata, India",
                "email": "arijitde2050@gmail.com",
                "phone": "+91 8981 800329",
                "github": "https://github.com/arijitde92",
                "linkedin": "https://www.linkedin.com/in/de-arijit/",
                "website": "https://arijit.dev",
            }
        }
    )


def test_contact_items_build_proper_urls() -> None:
    resume = make_resume()
    info = resume.personal_information
    assert isinstance(info, PersonalInformation)
    urls = dict(contact_items(info))
    assert urls["+91 8981 800329"] == "tel:+918981800329"  # spaces stripped
    assert urls["arijitde2050@gmail.com"] == "mailto:arijitde2050@gmail.com"
    assert "https://github.com/arijitde92" in urls.values()


def test_header_renders_name_and_hyperlinks(render_ctx: RenderContext) -> None:
    component = HeaderComponent()
    resume = make_resume()
    assert component.applies(resume)
    assert component.heading_texts(resume) == []

    for block in component.blocks(resume, render_ctx):
        block.render(render_ctx)

    xml = paragraph_xml(render_ctx)
    assert "Arijit De" in xml
    assert "Kolkata, India" in xml
    assert xml.count("<w:hyperlink") == 5  # phone, email, github, linkedin, website


def test_header_skipped_without_personal_information(render_ctx: RenderContext) -> None:
    assert HeaderComponent().applies(Resume()) is False
