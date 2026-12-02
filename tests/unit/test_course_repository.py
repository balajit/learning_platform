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
async def test_lp_course_round_trip_preserves_lp_generated_uuid(course_session) -> None:
    course_id = uuid4()
    course = CourseRow(
        id=course_id,
        title="Chemistry",
        description="",
    )
    repository = CourseRepository(course_session)
    await repository.save(course)
    await course_session.commit()

    resolved = await repository.get(course_id)

    assert resolved is not None
    assert resolved.id == course_id
