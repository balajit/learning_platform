"""Repository for annotations."""

from __future__ import annotations

from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import select

if TYPE_CHECKING:
    from uuid import UUID

    from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.annotation import AnnotationRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.models.annotation import (
    Annotation,
    CalloutAnnotation,
    CrossReferenceAnnotation,
    DefinitionAnnotation,
    EquationAssociationAnnotation,
    ExampleAnnotation,
    ExerciseAnnotation,
    FigureAssociationAnnotation,
    KeyTermAnnotation,
    ObjectiveAnnotation,
    SummaryAnnotation,
)

_ANNOTATION_MAP: dict[str, type] = {
    "definition": DefinitionAnnotation,
    "example": ExampleAnnotation,
    "exercise": ExerciseAnnotation,
    "objective": ObjectiveAnnotation,
    "summary": SummaryAnnotation,
    "callout": CalloutAnnotation,
    "key_term": KeyTermAnnotation,
    "cross_reference": CrossReferenceAnnotation,
    "figure_association": FigureAssociationAnnotation,
    "equation_association": EquationAssociationAnnotation,
}


class AnnotationRepository(BaseRepository[AnnotationRow]):
    """Persists and retrieves ``Annotation`` instances."""

    model_class = AnnotationRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def save_annotation(
        self,
        annotation: Annotation,
        document_id: UUID,
        *,
        processing_run_id: UUID,
    ) -> UUID:
        """Persist one annotation, idempotently within ``processing_run_id``.

        Run-versioned rows use a fresh storage primary key; ``semantic_id``
        retains the domain annotation ID. Legacy null-provenance rows are
        read-only and are not modified by this write API.
        """
        await self._upsert_annotation(annotation, document_id, processing_run_id)
        return annotation.id

    async def save_all_annotations(
        self,
        annotations: list[Annotation],
        document_id: UUID,
        *,
        processing_run_id: UUID,
    ) -> list[UUID]:
        """Persist annotations, rejecting conflicting identities before writes."""
        expected_by_semantic: dict[UUID, tuple[object, ...]] = {}
        for annotation in annotations:
            signature = self._annotation_signature(annotation)
            previous = expected_by_semantic.setdefault(annotation.id, signature)
            if previous != signature:
                raise ValueError(
                    f"Conflicting annotation payload for semantic ID {annotation.id}"
                )

        if expected_by_semantic:
            result = await self._session.execute(
                select(AnnotationRow).where(
                    AnnotationRow.document_id == document_id,
                    AnnotationRow.processing_run_id == processing_run_id,
                    AnnotationRow.semantic_id.in_(expected_by_semantic),
                )
            )
            for row in result.scalars().all():
                if self._row_signature(row) != expected_by_semantic[row.semantic_id]:
                    raise ValueError(
                        f"Conflicting annotation payload for semantic ID {row.semantic_id} "
                        f"in processing run {processing_run_id}"
                    )

        for ann in annotations:
            await self._upsert_annotation(ann, document_id, processing_run_id)
        return [ann.id for ann in annotations]

    async def _upsert_annotation(
        self,
        annotation: Annotation,
        document_id: UUID,
        processing_run_id: UUID,
    ) -> AnnotationRow:
        payload = annotation.model_dump(mode="json")
        for field in ("id", "type", "node_id", "confidence", "detector"):
            payload.pop(field, None)

        stmt = select(AnnotationRow).where(
            AnnotationRow.document_id == document_id,
            AnnotationRow.processing_run_id == processing_run_id,
            AnnotationRow.semantic_id == annotation.id,
        )
        result = await self._session.execute(stmt)
        row = result.scalars().first()

        if row is None:
            row = AnnotationRow(
                id=uuid4(),
                semantic_id=annotation.id,
                document_id=document_id,
                processing_run_id=processing_run_id,
                type=annotation.type,
                node_id=annotation.node_id,
                confidence=annotation.confidence,
                detector=annotation.detector,
                payload=payload,
            )
            await self.save(row)
        elif self._row_signature(row) != self._annotation_signature(annotation):
            raise ValueError(
                f"Conflicting annotation payload for semantic ID {annotation.id} "
                f"in processing run {processing_run_id}"
            )
        return row

    @staticmethod
    def _annotation_signature(annotation: Annotation) -> tuple[object, ...]:
        payload = annotation.model_dump(mode="json")
        for field in ("id", "type", "node_id", "confidence", "detector"):
            payload.pop(field, None)
        return (
            annotation.type,
            annotation.node_id,
            annotation.confidence,
            annotation.detector,
            payload,
        )

    @staticmethod
    def _row_signature(row: AnnotationRow) -> tuple[object, ...]:
        return (
            row.type,
            row.node_id,
            row.confidence,
            row.detector,
            row.payload or {},
        )

    async def find_by_document(
        self,
        document_id: UUID,
    ) -> list[Annotation]:
        """Return the published run's annotations, or legacy rows if unpublished."""
        current_run_id = await self._current_run_id(document_id)
        return await self._find_for_run(document_id, current_run_id)

    async def find_by_legacy_document(self, document_id: UUID) -> list[Annotation]:
        """Return only legacy null-provenance annotations for a document."""
        return await self._find_for_run(document_id, None)

    async def _find_for_run(
        self,
        document_id: UUID,
        processing_run_id: UUID | None,
    ) -> list[Annotation]:
        stmt = select(AnnotationRow).where(
            AnnotationRow.document_id == document_id,
            AnnotationRow.processing_run_id == processing_run_id,
        )
        result = await self._session.execute(stmt)
        return [self._to_domain(r) for r in result.scalars().all()]

    async def find_by_run(self, document_id: UUID, processing_run_id: UUID) -> list[Annotation]:
        """Return annotations belonging to one processing run."""
        return await self._find_for_run(document_id, processing_run_id)

    async def _current_run_id(self, document_id: UUID) -> UUID | None:
        result = await self._session.execute(
            select(DocumentCurrentRunRow.processing_run_id).where(
                DocumentCurrentRunRow.document_id == document_id
            )
        )
        return result.scalar_one_or_none()

    async def delete_by_document(self, document_id: UUID) -> int:
        """Compatibility no-op: annotation history is append-only."""
        _ = document_id
        return 0

    @staticmethod
    def _to_domain(row: AnnotationRow) -> Annotation:
        """Reconstruct an ``Annotation`` from a persisted row."""
        ann_cls = _ANNOTATION_MAP.get(row.type)
        if ann_cls is None:
            msg = f"Unknown annotation type: {row.type}"
            raise ValueError(msg)
        data = dict(row.payload or {})
        data["id"] = row.semantic_id or row.id
        data["type"] = row.type
        data["node_id"] = row.node_id
        data["confidence"] = row.confidence
        data["detector"] = row.detector
        return ann_cls.model_validate(data)  # type: ignore[no-any-return]
