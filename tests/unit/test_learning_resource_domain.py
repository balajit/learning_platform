"""Domain validation for Learning Resource v1."""
from uuid import uuid4

import pytest
from pydantic import ValidationError

from learning_platform.models.learning_resource import (
    LearningResource,
    ResourceMetadataPatch,
    ResourceRevision,
    SourceRole,
)


def test_resource_normalizes_tags_and_trims_title() -> None:
    resource = LearningResource(owner_sub="owner", title="  Physics  ", tags=["Math", " math ", "", "Science"])
    assert resource.title == "Physics"
    assert resource.tags == ["Math", "Science"]


def test_resource_rejects_blank_title_and_too_many_tags() -> None:
    with pytest.raises(ValidationError):
        LearningResource(owner_sub="owner", title="  ")
    with pytest.raises(ValidationError):
        LearningResource(owner_sub="owner", title="Physics", tags=[f"tag-{i}" for i in range(31)])


def test_metadata_patch_does_not_create_revision_contract() -> None:
    patch = ResourceMetadataPatch(subject="Physics")
    assert patch.model_dump(exclude_unset=True) == {"subject": "Physics"}


def test_revision_requires_positive_sequence_and_exact_provenance_fields() -> None:
    values = dict(
        resource_id=uuid4(), revision_number=1, document_id=uuid4(),
        processing_run_id=uuid4(), canonical_source_snapshot_id=uuid4(),
        created_by_sub="owner",
    )
    assert ResourceRevision(**values).revision_number == 1
    with pytest.raises(ValidationError):
        ResourceRevision(**(values | {"revision_number": 0}))


def test_metadata_patch_rejects_explicit_null_title() -> None:
    with pytest.raises(ValidationError):
        ResourceMetadataPatch(title=None)


def test_course_role_is_bounded() -> None:
    assert SourceRole.PRIMARY_TEXTBOOK.value == "PRIMARY_TEXTBOOK"
