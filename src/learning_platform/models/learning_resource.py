"""Domain contracts for independent Learning Resources and Course associations.

These contracts are internal application-layer types in Phase 1. No HTTP route
or authentication integration is provided until Phase 2.
"""
from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class LearningResourceModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceRole(StrEnum):
    PRIMARY_TEXTBOOK = "PRIMARY_TEXTBOOK"
    REFERENCE_MATERIAL = "REFERENCE_MATERIAL"
    INSTRUCTOR_NOTES = "INSTRUCTOR_NOTES"
    COURSE_SYLLABUS = "COURSE_SYLLABUS"
    LECTURE_MATERIAL = "LECTURE_MATERIAL"
    STUDY_GUIDE = "STUDY_GUIDE"
    ASSESSMENT_EXAMINATION = "ASSESSMENT_EXAMINATION"
    SUPPLEMENTAL_READING = "SUPPLEMENTAL_READING"
    OTHER = "OTHER"


def normalize_tags(values: list[str]) -> list[str]:
    if len(values) > 30:
        raise ValueError("tags must contain at most 30 entries")
    result: list[str] = []
    seen: set[str] = set()
    for raw in values:
        tag = raw.strip()
        if not tag:
            continue
        if len(tag) > 64:
            raise ValueError("each tag must be at most 64 characters")
        key = tag.casefold()
        if key not in seen:
            seen.add(key)
            result.append(tag)
    return result


class LearningResource(LearningResourceModel):
    id: UUID = Field(default_factory=uuid4)
    owner_sub: str = Field(min_length=1, max_length=255)
    document_id: UUID | None = None
    title: str = Field(min_length=1, max_length=512)
    description: str | None = Field(default=None, max_length=4000)
    subject: str | None = Field(default=None, max_length=128)
    intended_level: str | None = Field(default=None, max_length=64)
    tags: list[str] = Field(default_factory=list)
    owner_notes: str | None = Field(default=None, max_length=4000)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("title")
    @classmethod
    def title_is_trimmed(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("title must not be blank")
        return value

    @field_validator("owner_sub")
    @classmethod
    def owner_is_trimmed(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("owner_sub must not be blank")
        return value

    @field_validator("tags")
    @classmethod
    def tags_are_normalized(cls, value: list[str]) -> list[str]:
        return normalize_tags(value)


class ResourceMetadataPatch(LearningResourceModel):
    title: str | None = Field(default=None, max_length=512)
    description: str | None = Field(default=None, max_length=4000)
    subject: str | None = Field(default=None, max_length=128)
    intended_level: str | None = Field(default=None, max_length=64)
    tags: list[str] | None = None
    owner_notes: str | None = Field(default=None, max_length=4000)

    @field_validator("title")
    @classmethod
    def patch_title_is_nonempty(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = value.strip()
        if not value:
            raise ValueError("title must not be blank")
        return value

    @model_validator(mode="after")
    def patch_title_cannot_be_null(self) -> ResourceMetadataPatch:
        if "title" in self.model_fields_set and self.title is None:
            raise ValueError("title cannot be null")
        return self

    @field_validator("tags")
    @classmethod
    def patch_tags_are_normalized(cls, value: list[str] | None) -> list[str] | None:
        return normalize_tags(value) if value is not None else None


class ResourceRevision(LearningResourceModel):
    id: UUID = Field(default_factory=uuid4)
    resource_id: UUID
    revision_number: int = Field(gt=0)
    document_id: UUID
    processing_run_id: UUID
    canonical_source_snapshot_id: UUID
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    created_by_sub: str = Field(min_length=1, max_length=255)


class CourseLearningResource(LearningResourceModel):
    course_id: UUID
    learning_resource_id: UUID
    source_role: SourceRole
    position: int | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=4000)
    created_by_sub: str = Field(min_length=1, max_length=255)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_by_sub: str | None = Field(default=None, max_length=255)
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
