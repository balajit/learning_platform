"""Repository for canonical documents."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from uuid import UUID

from pydantic import TypeAdapter
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.document import (
    CanonicalDocumentRow,
    DocumentNodeRow,
    DocumentRevisionRow,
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
            revision = await self._create_revision(existing, doc.nodes)
            existing.active_revision_id = revision.id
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
        revision = await self._create_revision(row, doc.nodes)
        row.active_revision_id = revision.id
        await self.save(row)
        await DocumentImageRepository(self._session).save_for_document(row.id, doc.nodes)
        return row.id

    async def list_revisions(self, doc_id: UUID) -> list[DocumentRevisionRow]:
        """Return immutable revisions in deterministic revision order."""
        result = await self._session.execute(
            select(DocumentRevisionRow)
            .where(DocumentRevisionRow.document_id == doc_id)
            .order_by(DocumentRevisionRow.revision_no)
        )
        return list(result.scalars().all())

    async def _create_revision(
        self, document: CanonicalDocumentRow, nodes: list[DocumentNode]
    ) -> DocumentRevisionRow:
        latest = await self._session.scalar(
            select(func.max(DocumentRevisionRow.revision_no)).where(
                DocumentRevisionRow.document_id == document.id
            )
        )
        canonical = self._serialize_nodes(nodes)
        payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
        revision = DocumentRevisionRow(
            document_id=document.id,
            revision_no=int(latest or 0) + 1,
            status="published",
            source_checksum=getattr(document.metadata_json, "get", lambda _: None)("checksum"),
            content_checksum=hashlib.sha256(payload.encode()).hexdigest(),
            canonical_document_json={"nodes": canonical},
            published_at=datetime.now(timezone.utc),
        )
        self._session.add(revision)
        await self._session.flush()
        for order_index, node in enumerate(nodes):
            self._session.add(
                DocumentNodeRow(
                    revision_id=revision.id,
                    node_id=node.id,
                    parent_node_id=node.parent_id,
                    node_type=str(getattr(node.content, "type", "unknown")),
                    order_index=order_index,
                    page_no=node.page,
                    source_location_json=node.source.model_dump(mode="json"),
                    bbox_json=node.bbox.model_dump(mode="json"),
                    style_json=node.style.model_dump(mode="json") if node.style else None,
                    content_json=node.content.model_dump(mode="json"),
                )
            )
        return revision

    async def find_document(self, doc_id: UUID) -> CanonicalDocument | None:
        """Load a ``CanonicalDocument`` by ID."""
        row = await self.find_by_id(doc_id)
        if row is None:
            return None
        return self._to_domain(row)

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
    def _to_domain(row: CanonicalDocumentRow) -> CanonicalDocument:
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
