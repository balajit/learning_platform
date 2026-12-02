"""Repository for canonical documents."""

from __future__ import annotations

import hashlib
import json
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.infrastructure.persistence.repositories.document_image import (
    DocumentImageRepository,
)
from learning_platform.models.document import CanonicalDocument, DocumentMetadata, DocumentNode

_NODE_LIST_ADAPTER: TypeAdapter[list[DocumentNode]] = TypeAdapter(list[DocumentNode])


class DocumentRepository(BaseRepository[CanonicalDocumentRow]):
    """Persists and retrieves ``CanonicalDocument`` instances."""

    model_class = CanonicalDocumentRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def save_document(
        self,
        doc: CanonicalDocument,
        doc_id: UUID | None = None,
        owner_sub: str | None = None,
        source_type: str | None = None,
    ) -> UUID:
        """Serialize and persist a ``CanonicalDocument``.  Returns its ID.

        When *doc_id* is provided it is used as the primary key; otherwise
        the first document node's ID is used.

        If a document row already exists for the same ID, it is updated in
        place so reruns do not hit primary-key collisions.
        """
        if doc_id is None:
            doc_id = doc.nodes[0].id if doc.nodes else UUID(int=0)

        # Derive source_type from explicit param or URL detection
        inferred_type = source_type
        if inferred_type is None:
            from learning_platform.core.source_identity import is_url_source as _is_url

            inferred_type = "url" if _is_url(doc.source) else None

        existing = await self.find_by_id(doc_id)
        if existing is not None:
            existing.source = doc.source
            existing.source_type = inferred_type
            existing.title = doc.title
            if owner_sub is not None:
                existing.owner_sub = owner_sub
            existing.metadata_json = doc.metadata.model_dump()
            existing.nodes_json = self._serialize_nodes(doc.nodes)
            await self.save(existing)
            await DocumentImageRepository(self._session).save_for_document(existing.id, doc.nodes)
            return existing.id

        row = CanonicalDocumentRow(
            id=doc_id,
            source=doc.source,
            source_type=inferred_type,
            title=doc.title,
            owner_sub=owner_sub,
            metadata_json=doc.metadata.model_dump(),
            nodes_json=self._serialize_nodes(doc.nodes),
        )
        await self.save(row)
        await DocumentImageRepository(self._session).save_for_document(row.id, doc.nodes)
        return row.id

    async def find_document(self, doc_id: UUID) -> CanonicalDocument | None:
        """Load the current canonical document, or a pre-run legacy projection.

        Once processing-run history exists, a missing or inconsistent current
        selection is an error rather than permission to read mutable document
        JSON. Legacy projection reads remain available only when no run history
        exists for the document.
        """
        pointer_stmt = select(DocumentCurrentRunRow).where(
            DocumentCurrentRunRow.document_id == doc_id
        )
        pointer = (await self._session.execute(pointer_stmt)).scalar_one_or_none()
        if pointer is not None:
            run_stmt = select(DocumentProcessingRunRow).where(
                DocumentProcessingRunRow.document_id == doc_id,
                DocumentProcessingRunRow.id == pointer.processing_run_id,
            )
            run = (await self._session.execute(run_stmt)).scalar_one_or_none()
            if run is None:
                raise ValueError(
                    f"Current run pointer for document {doc_id} references a missing run"
                )
            if run.status not in {"published", "legacy_snapshot"}:
                raise ValueError(
                    f"Current run pointer for document {doc_id} references run "
                    f"{run.id} in invalid state {run.status}"
                )
            return await self.find_document_by_run(doc_id, run.id)

        run_exists_stmt = (
            select(DocumentProcessingRunRow.id)
            .where(DocumentProcessingRunRow.document_id == doc_id)
            .limit(1)
        )
        if (await self._session.execute(run_exists_stmt)).scalar_one_or_none() is not None:
            raise ValueError(
                f"Document {doc_id} has processing-run history but no current-run pointer"
            )

        row = await self.find_by_id(doc_id)
        if row is None:
            return None
        return self._to_domain(row)

    async def find_document_by_run(
        self, doc_id: UUID, processing_run_id: UUID
    ) -> CanonicalDocument:
        """Load the canonical snapshot selected by one exact run artifact.

        A missing run, artifact, or matching snapshot is treated as broken
        provenance and fails closed instead of returning ``lp_documents`` data.
        """
        run_stmt = select(DocumentProcessingRunRow.id).where(
            DocumentProcessingRunRow.document_id == doc_id,
            DocumentProcessingRunRow.id == processing_run_id,
        )
        if (await self._session.execute(run_stmt)).scalar_one_or_none() is None:
            raise ValueError(
                f"Processing run {processing_run_id} does not belong to document {doc_id}"
            )

        artifact_stmt = select(DocumentProcessingRunArtifactRow).where(
            DocumentProcessingRunArtifactRow.document_id == doc_id,
            DocumentProcessingRunArtifactRow.processing_run_id == processing_run_id,
        )
        artifact = (await self._session.execute(artifact_stmt)).scalar_one_or_none()
        if artifact is None:
            raise ValueError(
                f"Processing run {processing_run_id} has no selected artifact"
            )

        snapshot_stmt = select(CanonicalSourceSnapshotRow).where(
            CanonicalSourceSnapshotRow.id == artifact.canonical_source_snapshot_id,
            CanonicalSourceSnapshotRow.document_id == doc_id,
            CanonicalSourceSnapshotRow.processing_run_id == processing_run_id,
        )
        snapshot = (await self._session.execute(snapshot_stmt)).scalar_one_or_none()
        if snapshot is None:
            raise ValueError(
                f"Artifact for processing run {processing_run_id} selects an invalid "
                "canonical source snapshot"
            )
        return self._to_domain(snapshot)

    async def stage_source_snapshot(
        self,
        doc_id: UUID,
        processing_run_id: UUID,
        doc: CanonicalDocument,
        source_archive_id: str | None = None,
        source_type: str | None = None,
    ) -> CanonicalSourceSnapshotRow:
        """Append the immutable canonical source payload for one processing run.

        This intentionally does not write or update ``lp_documents``. Repeating
        an identical call returns the existing snapshot; changing any stored
        payload or archive identity for the same run raises ``ValueError``.
        """
        document_exists = await self.find_by_id(doc_id)
        if document_exists is None:
            raise ValueError(f"Canonical document {doc_id} does not exist")

        run_stmt = (
            select(DocumentProcessingRunRow)
            .where(
            DocumentProcessingRunRow.document_id == doc_id,
            DocumentProcessingRunRow.id == processing_run_id,
            )
            .with_for_update()
        )
        if (await self._session.execute(run_stmt)).scalar_one_or_none() is None:
            raise ValueError(
                f"Processing run {processing_run_id} does not belong to document {doc_id}"
            )

        inferred_type = source_type
        if inferred_type is None:
            from learning_platform.core.source_identity import is_url_source

            inferred_type = "url" if is_url_source(doc.source) else None

        metadata_json = doc.metadata.model_dump(mode="json")
        nodes_json = self._serialize_nodes(doc.nodes)
        digest_payload = {
            "source": doc.source,
            "source_type": inferred_type,
            "title": doc.title,
            "metadata": metadata_json,
            "nodes": nodes_json,
        }
        digest_bytes = json.dumps(
            digest_payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        source_digest = hashlib.sha256(digest_bytes).hexdigest()

        existing_stmt = select(CanonicalSourceSnapshotRow).where(
            CanonicalSourceSnapshotRow.document_id == doc_id,
            CanonicalSourceSnapshotRow.processing_run_id == processing_run_id,
        )
        existing = (await self._session.execute(existing_stmt)).scalar_one_or_none()
        if existing is not None:
            existing_payload = (
                existing.source,
                existing.source_type,
                existing.title,
                existing.metadata_json,
                existing.nodes_json,
                existing.source_digest,
                existing.source_archive_id,
            )
            requested_payload = (
                doc.source,
                inferred_type,
                doc.title,
                metadata_json,
                nodes_json,
                source_digest,
                source_archive_id,
            )
            if existing_payload != requested_payload:
                raise ValueError(
                    "A canonical source snapshot already exists with different content "
                    f"for processing run {processing_run_id}"
                )
            return existing

        row = CanonicalSourceSnapshotRow(
            document_id=doc_id,
            processing_run_id=processing_run_id,
            source=doc.source,
            source_type=inferred_type,
            title=doc.title,
            metadata_json=metadata_json,
            nodes_json=nodes_json,
            source_digest=source_digest,
            source_archive_id=source_archive_id,
        )
        self._session.add(row)
        await self._session.flush()
        return row

    async def find_source_snapshot_by_run(
        self, doc_id: UUID, processing_run_id: UUID
    ) -> CanonicalSourceSnapshotRow | None:
        """Find the immutable snapshot for a document processing run."""
        stmt = select(CanonicalSourceSnapshotRow).where(
            CanonicalSourceSnapshotRow.document_id == doc_id,
            CanonicalSourceSnapshotRow.processing_run_id == processing_run_id,
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def find_source_snapshot(
        self, snapshot_id: UUID
    ) -> CanonicalSourceSnapshotRow | None:
        """Find an immutable canonical snapshot by its snapshot ID."""
        stmt = select(CanonicalSourceSnapshotRow).where(
            CanonicalSourceSnapshotRow.id == snapshot_id
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def load_source_snapshot_by_run(
        self, doc_id: UUID, processing_run_id: UUID
    ) -> CanonicalDocument | None:
        """Reconstruct historical canonical content for a document run."""
        row = await self.find_source_snapshot_by_run(doc_id, processing_run_id)
        return None if row is None else self._to_domain(row)

    async def load_source_snapshot(self, snapshot_id: UUID) -> CanonicalDocument | None:
        """Reconstruct historical canonical content by snapshot ID."""
        row = await self.find_source_snapshot(snapshot_id)
        return None if row is None else self._to_domain(row)

    async def find_owner_sub(self, doc_id: UUID) -> str | None:
        """Return owner subject for a document, or ``None`` if not owned/public."""
        stmt = select(CanonicalDocumentRow.owner_sub).where(CanonicalDocumentRow.id == doc_id)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def find_id_by_source(self, source: str) -> UUID | None:
        """Best-effort document ID lookup by exact source (triage correlation)."""
        stmt = (
            select(CanonicalDocumentRow.id)
            .where(CanonicalDocumentRow.source == source)
            .order_by(CanonicalDocumentRow.created_at.desc())
            .limit(1)
        )
        val = (await self._session.execute(stmt)).scalar_one_or_none()
        if val is None:
            return None
        return val if isinstance(val, UUID) else UUID(str(val))

    async def delete_by_id(self, doc_id: UUID) -> bool:
        """Delete a document by ID.  Returns True if found."""
        row = await self.find_by_id(doc_id)
        if row is None:
            return False
        await self.delete(row)
        return True

    async def delete_document_cascade(self, doc_id: UUID) -> None:
        """Delete all per-document artifacts for *doc_id* (reprocess-safe).

        Removes graph rows, study-plan trees, concepts, units, and
        annotations.  The document row itself is left intact — callers
        overwrite it via :meth:`save_document`.
        """
        from sqlalchemy import delete

        from learning_platform.infrastructure.persistence.models.annotation import AnnotationRow
        from learning_platform.infrastructure.persistence.models.concept import (
            ConceptRelationshipRow,
            ConceptRow,
        )
        from learning_platform.infrastructure.persistence.models.knowledge_graph import (
            GraphEdgeRow,
            GraphNodeRow,
            KnowledgeGraphRow,
        )
        from learning_platform.infrastructure.persistence.models.learning_unit import (
            LearningUnitRow,
        )
        from learning_platform.infrastructure.persistence.models.sequence import (
            CheckpointRow,
            LessonRow,
            MilestoneRow,
            StudyPlanRow,
        )

        session = self._session
        graph_ids = select(KnowledgeGraphRow.id).where(KnowledgeGraphRow.document_id == doc_id)
        study_plan_ids = select(StudyPlanRow.id).where(StudyPlanRow.document_id == doc_id)

        await session.execute(delete(GraphEdgeRow).where(GraphEdgeRow.graph_id.in_(graph_ids)))
        await session.execute(delete(GraphNodeRow).where(GraphNodeRow.graph_id.in_(graph_ids)))
        await session.execute(
            delete(KnowledgeGraphRow).where(KnowledgeGraphRow.document_id == doc_id)
        )
        await session.execute(
            delete(CheckpointRow).where(CheckpointRow.study_plan_id.in_(study_plan_ids))
        )
        await session.execute(delete(LessonRow).where(LessonRow.study_plan_id.in_(study_plan_ids)))
        await session.execute(
            delete(MilestoneRow).where(MilestoneRow.study_plan_id.in_(study_plan_ids))
        )
        await session.execute(delete(StudyPlanRow).where(StudyPlanRow.document_id == doc_id))
        await session.execute(
            delete(ConceptRelationshipRow).where(ConceptRelationshipRow.document_id == doc_id)
        )
        await session.execute(delete(ConceptRow).where(ConceptRow.document_id == doc_id))
        await session.execute(delete(LearningUnitRow).where(LearningUnitRow.document_id == doc_id))
        await session.execute(delete(AnnotationRow).where(AnnotationRow.document_id == doc_id))

    # ── internal ─────────────────────────────────────────────────────────

    @staticmethod
    def _strip_image_base64(node_dict: dict[str, object]) -> None:
        """Recursively strip ``image_base64`` from Figure content blocks in-place."""
        content = node_dict.get("content")
        if isinstance(content, dict) and content.get("type") == "figure":
            content.pop("image_base64", None)
        for child in node_dict.get("children") or []:
            if isinstance(child, dict):
                DocumentRepository._strip_image_base64(child)

    @staticmethod
    def _serialize_nodes(nodes: list[DocumentNode]) -> list[dict[str, object]]:
        """Recursively serialize the node tree to a JSON-safe list.

        ``image_base64`` is stripped from all Figure content blocks before
        persisting — binary image data is stored separately in
        ``lp_document_images`` and fetched lazily via the image endpoint.
        """
        result: list[dict[str, object]] = []
        for node in nodes:
            d = node.model_dump(mode="json")
            DocumentRepository._strip_image_base64(d)
            result.append(d)
        return result

    @staticmethod
    def _to_domain(
        row: CanonicalDocumentRow | CanonicalSourceSnapshotRow,
    ) -> CanonicalDocument:
        """Reconstruct a ``CanonicalDocument`` from a persisted row."""
        nodes = _NODE_LIST_ADAPTER.validate_python(row.nodes_json or [])
        meta = DocumentMetadata.model_validate(row.metadata_json or {})
        doc = CanonicalDocument(
            source=row.source,
            title=row.title,
            metadata=meta,
            nodes=nodes,
        )
        doc.rebuild_index()
        return doc
