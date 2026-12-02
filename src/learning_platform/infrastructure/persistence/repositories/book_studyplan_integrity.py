"""Revision-scoped persistence for Book readiness and validation reports."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import UUID

from learning_platform.infrastructure.persistence.repositories.book import BookRepository

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from learning_platform.models.book import BookRevision


class BookRevisionReadinessRepository:
    """Persist and reload readiness through the immutable Book revision."""

    def __init__(self, session: AsyncSession) -> None:
        self._book_repository = BookRepository(session)

    async def save_result(self, revision: BookRevision) -> BookRevision:
        """Save the validation report and readiness with its revision, no commit."""
        return await self._book_repository.save_revision(revision)

    async def find_by_revision(self, revision_id: UUID) -> BookRevision | None:
        """Load a report only through the revision that owns it."""
        return await self._book_repository.find_revision_by_id(revision_id)
