"""Repositories for unit/page tracking rows."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select

from learning_platform.infrastructure.persistence.models.document_units import (
    DocumentPageRow,
    DocumentUnitRow,
    UnitStageStatusRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository

_LOG = logging.getLogger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class DocumentUnitRepository(BaseRepository[DocumentUnitRow]):
    model_class = DocumentUnitRow

    async def create_units(
        self, process_id: UUID, plans: list[dict[str, object]]
    ) -> list[DocumentUnitRow]:
        """Insert division-plan rows. Caller owns the transaction."""
        rows = [
            DocumentUnitRow(
                process_id=process_id,
                seq=i,
                kind=str(plan.get("kind", "unit")),
                title=str(plan.get("title", "")),
                page_start=int(plan.get("page_start", 1)),  # type: ignore[arg-type]
                page_end=int(plan.get("page_end", 1)),  # type: ignore[arg-type]
                status="pending",
            )
            for i, plan in enumerate(plans)
        ]
        return await self.save_all(rows)

    async def find_by_process(self, process_id: UUID) -> list[DocumentUnitRow]:
        stmt = (
            select(DocumentUnitRow)
            .where(DocumentUnitRow.process_id == process_id)
            .order_by(DocumentUnitRow.seq.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def claim_next_pending(self, process_id: UUID) -> DocumentUnitRow | None:
        """Return the lowest-seq pending unit (caller marks scanning)."""
        stmt = (
            select(DocumentUnitRow)
            .where(
                DocumentUnitRow.process_id == process_id,
                DocumentUnitRow.status == "pending",
            )
            .order_by(DocumentUnitRow.seq.asc())
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def mark_status(self, row: DocumentUnitRow, status: str) -> None:
        row = await self._session.merge(row)
        row.status = status
        row.updated_at = _utcnow()
        await self._session.flush()

    async def mark_failed(self, row: DocumentUnitRow, error_message: str) -> None:
        row = await self._session.merge(row)
        row.status = "failed"
        row.error_message = error_message
        row.updated_at = _utcnow()
        await self._session.flush()

    async def bump_version(self, row: DocumentUnitRow, *, partial: bool) -> None:
        """Record a content refresh (e.g. late concepts/full capture landed)."""
        row = await self._session.merge(row)
        row.content_version += 1
        row.content_partial = partial
        row.updated_at = _utcnow()
        await self._session.flush()


class DocumentPageRepository(BaseRepository[DocumentPageRow]):
    model_class = DocumentPageRow

    async def upsert_page(
        self,
        process_id: UUID,
        page_no: int,
        *,
        unit_id: UUID | None = None,
        document_id: UUID | None = None,
        depth: str | None = None,
        text_chars: int | None = None,
        image_count: int | None = None,
        has_vector_drawings: bool | None = None,
        likely_table: bool | None = None,
        likely_formula: bool | None = None,
        needs_ocr: bool | None = None,
        nodes_json: dict[str, object] | list[object] | None = None,
    ) -> DocumentPageRow:
        """Insert or refresh a page row (per-page commit granularity).

        ``None`` means "leave the stored value alone", so later passes can
        update depth/nodes without re-supplying the prescan needs catalog.
        """
        stmt = select(DocumentPageRow).where(
            DocumentPageRow.process_id == process_id,
            DocumentPageRow.page_no == page_no,
        )
        row = (await self._session.execute(stmt)).scalars().first()
        if row is None:
            row = DocumentPageRow(process_id=process_id, page_no=page_no)
            self._session.add(row)
        if unit_id is not None:
            row.unit_id = unit_id
        if document_id is not None:
            row.document_id = document_id
        if depth is not None:
            row.depth = depth
        if text_chars is not None:
            row.text_chars = text_chars
        if image_count is not None:
            row.image_count = image_count
        if has_vector_drawings is not None:
            row.has_vector_drawings = has_vector_drawings
        if likely_table is not None:
            row.likely_table = likely_table
        if likely_formula is not None:
            row.likely_formula = likely_formula
        if needs_ocr is not None:
            row.needs_ocr = needs_ocr
        if nodes_json is not None:
            row.nodes_json = nodes_json
        row.error_message = None
        row.updated_at = _utcnow()
        await self._session.flush()
        return row

    async def find_by_process_page(
        self, process_id: UUID, page_no: int
    ) -> DocumentPageRow | None:
        stmt = select(DocumentPageRow).where(
            DocumentPageRow.process_id == process_id,
            DocumentPageRow.page_no == page_no,
        )
        return (await self._session.execute(stmt)).scalars().first()

    async def find_by_process(self, process_id: UUID) -> list[DocumentPageRow]:
        """Return all pages for a process in source page order."""
        stmt = (
            select(DocumentPageRow)
            .where(DocumentPageRow.process_id == process_id)
            .order_by(DocumentPageRow.page_no.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def find_by_unit(self, unit_id: UUID) -> list[DocumentPageRow]:
        stmt = (
            select(DocumentPageRow)
            .where(DocumentPageRow.unit_id == unit_id)
            .order_by(DocumentPageRow.page_no.asc())
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def mark_failed(
        self, process_id: UUID, page_no: int, error_message: str
    ) -> None:
        row = await self.find_by_process_page(process_id, page_no)
        if row is None:
            return
        row = await self._session.merge(row)
        row.error_message = error_message
        row.updated_at = _utcnow()
        await self._session.flush()


class UnitStageStatusRepository(BaseRepository[UnitStageStatusRow]):
    model_class = UnitStageStatusRow

    async def set_status(
        self,
        unit_id: UUID,
        stage: str,
        status: str,
        *,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> UnitStageStatusRow:
        """Upsert a unit/stage outcome (idempotent on unit+stage)."""
        stmt = select(UnitStageStatusRow).where(
            UnitStageStatusRow.unit_id == unit_id,
            UnitStageStatusRow.stage == stage,
        )
        row = (await self._session.execute(stmt)).scalars().first()
        if row is None:
            row = UnitStageStatusRow(unit_id=unit_id, stage=stage, status=status)
            self._session.add(row)
        else:
            row.status = status
        row.attempts = (row.attempts or 0) + 1
        row.error_code = error_code
        row.error_message = error_message
        row.updated_at = _utcnow()
        await self._session.flush()
        return row

    async def find_degraded(self, stage: str, limit: int = 100) -> list[UnitStageStatusRow]:
        """Units owed backfill for *stage* (capability was missing)."""
        stmt = (
            select(UnitStageStatusRow)
            .where(
                UnitStageStatusRow.stage == stage,
                UnitStageStatusRow.status == "degraded",
            )
            .order_by(UnitStageStatusRow.updated_at.asc())
            .limit(limit)
        )
        return list((await self._session.execute(stmt)).scalars().all())

    async def find_by_unit(self, unit_id: UUID) -> list[UnitStageStatusRow]:
        stmt = select(UnitStageStatusRow).where(UnitStageStatusRow.unit_id == unit_id)
        return list((await self._session.execute(stmt)).scalars().all())
