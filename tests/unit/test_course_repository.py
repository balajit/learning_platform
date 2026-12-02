"""Tests for LP-owned course identity persistence."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models.base import Base
from learning_platform.infrastructure.persistence.models.course import CourseRow
from learning_platform.infrastructure.persistence.repositories.course import CourseRepository


@pytest.fixture
async def course_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_external_course_reference_resolves_to_stable_lp_uuid(course_session) -> None:
    course_id = uuid4()
    course = CourseRow(
        id=course_id,
        title="Chemistry",
        description="",
        external_system="host-backend",
        external_course_id="42",
    )
    repository = CourseRepository(course_session)
    await repository.save(course)
    await course_session.commit()

    resolved = await repository.find_external("host-backend", "42")

    assert resolved is not None
    assert resolved.id == course_id
