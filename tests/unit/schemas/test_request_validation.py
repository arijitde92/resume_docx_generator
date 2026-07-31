"""Request/resume schema validation tests."""

import pytest
from pydantic import ValidationError

from app.schemas.enums import PageSize, SectionKey
from app.schemas.request import GenerateResumeRequest, Metadata
from app.schemas.resume import Resume
from tests.conftest import load_fixture


def test_full_fixture_validates() -> None:
    request = GenerateResumeRequest.model_validate(load_fixture("full_resume.json"))
    assert request.metadata.template == "modern"
    assert request.resume.experience is not None
    assert len(request.resume.experience) == 5


def test_missing_request_id_rejected() -> None:
    with pytest.raises(ValidationError) as exc_info:
        GenerateResumeRequest.model_validate({"metadata": {}, "resume": {}})
    assert any("request_id" in str(error["loc"]) for error in exc_info.value.errors())


def test_unknown_top_level_field_rejected() -> None:
    with pytest.raises(ValidationError):
        GenerateResumeRequest.model_validate(
            {"metadata": {"request_id": "x"}, "resume": {}, "surprise": True}
        )


def test_invalid_email_rejected() -> None:
    with pytest.raises(ValidationError):
        Resume.model_validate({"personal_information": {"name": "A", "email": "not-an-email"}})


def test_invalid_url_rejected() -> None:
    with pytest.raises(ValidationError):
        Resume.model_validate({"personal_information": {"name": "A", "github": "notaurl"}})


def test_invalid_page_size_rejected() -> None:
    with pytest.raises(ValidationError):
        Metadata.model_validate({"request_id": "x", "page_size": "tabloid"})


def test_invalid_section_in_order_rejected() -> None:
    with pytest.raises(ValidationError):
        Metadata.model_validate({"request_id": "x", "section_order": ["hobbies"]})


def test_duplicate_section_order_rejected() -> None:
    with pytest.raises(ValidationError):
        Metadata.model_validate({"request_id": "x", "section_order": ["summary", "summary"]})


def test_empty_skill_group_rejected() -> None:
    with pytest.raises(ValidationError):
        Resume.model_validate({"skills": [{"category": "Languages", "skills": []}]})


def test_safe_document_name_sanitized() -> None:
    metadata = Metadata(request_id="r1", document_name="My/Resume: v2?")
    assert metadata.safe_document_name() == "My_Resume_ v2_.docx"


def test_safe_document_name_defaults_to_request_id() -> None:
    metadata = Metadata(request_id="abc-123")
    assert metadata.safe_document_name() == "abc-123.docx"


def test_page_size_defaults_to_letter() -> None:
    metadata = Metadata(request_id="r1")
    assert metadata.page_size is PageSize.LETTER
    assert metadata.section_order is None


def test_all_section_keys_are_orderable() -> None:
    keys = [key.value for key in SectionKey]
    metadata = Metadata.model_validate({"request_id": "x", "section_order": keys})
    assert metadata.section_order is not None
    assert len(metadata.section_order) == len(keys)
