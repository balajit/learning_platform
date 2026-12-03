"""Repository for persisting and loading revisioned semantic Books."""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import AsyncIterable, AsyncIterator, Iterable, Iterator
from datetime import UTC
from itertools import chain, islice
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.book import (
    BookRow,
    BookShelfDocumentRow,
)
from learning_platform.infrastructure.persistence.models.book_revision import (
    BookContentBlockRow,
    BookContentReferenceRow,
    BookContentSourceLineageRow,
    BookLearningUnitMappingRow,
    BookRevisionRow,
    BookSemanticRelationshipRow,
    BookSourceDispositionOwnerRow,
    BookSourceDispositionRow,
    BookStructuralCandidateRow,
    BookStructureNodeRow,
)
from learning_platform.infrastructure.persistence.models.concept import (
    ConceptRelationshipRow,
    ConceptRow,
)
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    CanonicalSourceSnapshotRow,
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
    LearningUnitIdentityRow,
)
from learning_platform.infrastructure.persistence.repositories.concept import ConceptRepository
from learning_platform.models.book import (
    BookConceptEndpoint,
    BookContentBlock,
    BookContentReference,
    BookContentRelationship,
    BookLearningUnitMapping,
    BookRevision,
    BookRevisionManifest,
    BookSemanticRelationship,
    BookSemanticRelationshipEvidence,
    BookSemanticRelationshipStatus,
    BookSemanticTarget,
    BookSemanticTargetKind,
    BookSourceDisposition,
    BookSourceLocation,
    BookStructuralCandidate,
    BookStructureNode,
    BookValidationReport,
    ConceptPrerequisiteEvidenceClaim,
    CoversConceptEvidenceClaim,
    LearningUnitMappingInput,
    SourceLocation,
    canonical_learning_unit_mapping_inventory_digest,
    require_replayable_book_configuration_digest,
    semantic_relationship_binding_digest,
    semantic_relationship_digest,
    semantic_relationship_edge_key,
)
from learning_platform.models.concept import RelationType, concept_version_digest
from learning_platform.models.source_snapshot import (
    canonical_source_snapshot_digest,
)

_LOG = logging.getLogger(__name__)
_BOOK_CONTENT_RELATIONSHIPS_KEY = "__book_content_relationships"
_BOOK_ROW_BATCH_SIZE = 250


class BookRepository:
    """Persist and retrieve revisioned Book domain objects."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # ------------------------------------------------------------------
    # Revision persistence
    # ------------------------------------------------------------------

    async def save_revision(
        self, revision: BookRevision, shelf_id: UUID | None = None
    ) -> BookRevision:
        """Persist a revision without taking ownership of the transaction.

        The stable ``BookRow`` is created when absent. An identical
        ``revision_fingerprint`` returns the persisted revision unchanged.
        Revisions are staged append-only; selecting one as current is a separate
        publication operation. This method never commits or rolls back.
        """
        require_replayable_book_configuration_digest(revision.manifest.configuration_digest)
        if (
            semantic_relationship_digest(
                revision.semantic_relationships,
                schema_version=revision.manifest.semantic_relationship_version,
            )
            != revision.manifest.semantic_relationship_digest
            or semantic_relationship_binding_digest(revision.semantic_relationships)
            != revision.manifest.semantic_relationship_binding_digest
        ):
            raise ValueError("BookRevision semantic relationship digests failed verification")
        document_id = revision.manifest.source_document_id
        await self._lock_document_row(document_id)
        fingerprint = revision.revision_fingerprint.lower()
        existing_result = await self._session.execute(
            select(BookRevisionRow).where(
                BookRevisionRow.book_id == revision.book_id,
                func.lower(BookRevisionRow.revision_fingerprint) == fingerprint,
            )
        )
        existing = existing_result.scalars().first()
        if existing is not None:
            if (
                existing.semantic_relationship_version
                != revision.manifest.semantic_relationship_version
                or existing.semantic_relationship_digest
                != revision.manifest.semantic_relationship_digest
                or existing.semantic_relationship_binding_digest
                != revision.manifest.semantic_relationship_binding_digest
                or existing.source_provenance_version
                != revision.manifest.source_provenance_version
                or existing.processing_run_id != revision.manifest.processing_run_id
                or existing.source_snapshot_id != revision.manifest.source_snapshot_id
                or existing.source_snapshot_digest != revision.manifest.source_snapshot_digest
            ):
                raise ValueError(
                    "matching Book revision fingerprint has different relationship/source provenance"
                )
            return await self._load_revision(existing)

        if revision.manifest.source_provenance_version != 1:
            raise ValueError("persisting a new BookRevision requires exact source provenance")
        await self._verify_source_provenance(
            source_document_id=revision.manifest.source_document_id,
            source_digest=revision.manifest.source_digest,
            source_archive_id=revision.manifest.source_archive_id,
            source_provenance_version=revision.manifest.source_provenance_version,
            processing_run_id=revision.manifest.processing_run_id,
            source_snapshot_id=revision.manifest.source_snapshot_id,
            source_snapshot_digest=revision.manifest.source_snapshot_digest,
        )

        book_row = await self._find_book_row(document_id, for_update=True)
        if book_row is None:
            book_row = BookRow(
                id=revision.book_id,
                document_id=document_id,
                book_shelf_id=shelf_id,
                title=revision.root.title,
            )
            self._session.add(book_row)
            await self._session.flush()
        elif book_row.id != revision.book_id:
            raise ValueError(
                "revision book_id does not match the Book row for its source document"
            )

        next_revision_number = await self._next_revision_number_for_book(revision.book_id)
        revision = revision.model_copy(update={"revision_number": next_revision_number})

        book_row.title = revision.root.title
        if shelf_id is not None:
            book_row.book_shelf_id = shelf_id
        await self._session.flush()

        manifest = revision.manifest
        revision_row = BookRevisionRow(
            id=revision.id,
            book_id=revision.book_id,
            source_document_id=manifest.source_document_id,
            processing_run_id=manifest.processing_run_id,
            source_snapshot_id=manifest.source_snapshot_id,
            source_snapshot_digest=manifest.source_snapshot_digest,
            source_provenance_version=manifest.source_provenance_version,
            revision_number=revision.revision_number,
            revision_fingerprint=fingerprint,
            source_digest=manifest.source_digest,
            source_archive_id=manifest.source_archive_id,
            domain_schema_version=manifest.domain_schema_version,
            structural_analyzer_version=manifest.structural_analyzer_version,
            assembler_version=manifest.assembler_version,
            mapping_version=manifest.mapping_version,
            normalization_version=manifest.normalization_version,
            content_transformation_version=manifest.content_transformation_version,
            configuration_digest=manifest.configuration_digest,
            eligible_learning_unit_ids_json=[
                str(unit_id) for unit_id in manifest.eligible_learning_unit_ids
            ],
            learning_unit_mapping_digest=manifest.learning_unit_mapping_digest,
            semantic_relationship_digest=manifest.semantic_relationship_digest,
            semantic_relationship_binding_digest=manifest.semantic_relationship_binding_digest,
            semantic_relationship_version=manifest.semantic_relationship_version,
            canonical_source_node_ids_json=[
                str(source_id) for source_id in manifest.canonical_source_node_ids
            ],
            validation_report_id=revision.validation_report.id,
            validation_report_json=revision.validation_report.model_dump(mode="json"),
            # Legacy readiness columns are retained in the historical table
            # shape but are deliberately non-authoritative; assessments live
            # in lp_book_readiness_assessment.
            assembly_status="assembled",
            structural_status="not_validated",
            source_fidelity_status="not_evaluated",
            learning_readiness="not_evaluated",
            publication_status="draft",
            readiness_diagnostics_json=[],
            is_current=False,
            created_at=manifest.created_at,
        )
        self._session.add(revision_row)
        await self._session.flush()

        structure_nodes = self._walk_structure(revision.root)
        structure_ids = {node.stable_key: node.id for node, _ in structure_nodes}
        root_node, _ = structure_nodes[0]
        self._session.add(self._structure_row(root_node, revision.id, None))
        await self._session.flush()
        if len(structure_nodes) > 1:
            await self._add_rows_in_batches(
                self._structure_row(node, revision.id, parent_id)
                for node, parent_id in structure_nodes[1:]
            )

        content_ids = {block.stable_key: block.id for block in revision.content_blocks}
        await self._add_rows_in_batches(
            chain(
                (self._content_row(block, revision.id) for block in revision.content_blocks),
                (
                    self._candidate_row(candidate, revision.id)
                    for candidate in revision.structural_candidates
                ),
                (
                    self._disposition_row(disposition, revision.id)
                    for disposition in revision.source_dispositions
                ),
            )
        )

        references = (
            BookContentReferenceRow(
                id=reference.id,
                book_revision_id=revision.id,
                structure_node_id=node.id,
                content_block_id=content_ids[reference.content_block_key],
                order=reference.order,
                shared_content_evidence=reference.shared_content_evidence,
            )
            for node, _ in structure_nodes
            for reference in node.content_references
        )
        disposition_ids = {item.source_node_id: item.id for item in revision.source_dispositions}
        owner_rows = (
            BookSourceDispositionOwnerRow(
                book_revision_id=revision.id,
                source_disposition_id=disposition_ids[disposition.source_node_id],
                structure_node_id=structure_ids[structure_key],
                order=owner_order,
            )
            for disposition in revision.source_dispositions
            for owner_order, structure_key in enumerate(disposition.owning_structure_keys)
        )
        mapping_rows = (
            self._mapping_row(mapping, revision.id, structure_ids, content_ids)
            for mapping in revision.learning_unit_mappings
        )
        await self._add_rows_in_batches(
            chain(references, self._lineage_rows(revision), owner_rows, mapping_rows)
        )
        await self._add_async_rows_in_batches(
            self._semantic_relationship_rows(
                revision,
                source_document_id=document_id,
                structure_ids=structure_ids,
                content_ids=content_ids,
            )
        )
        return revision.model_copy(update={"is_current": False})

    async def _add_rows_in_batches(self, rows: Iterable[object]) -> None:
        """Flush child rows in bounded batches without taking transaction ownership."""
        iterator = iter(rows)
        while batch := list(islice(iterator, _BOOK_ROW_BATCH_SIZE)):
            self._session.add_all(batch)
            await self._session.flush()

    async def _add_async_rows_in_batches(self, rows: AsyncIterable[object]) -> None:
        batch: list[object] = []
        async for row in rows:
            batch.append(row)
            if len(batch) == _BOOK_ROW_BATCH_SIZE:
                self._session.add_all(batch)
                await self._session.flush()
                batch.clear()
        if batch:
            self._session.add_all(batch)
            await self._session.flush()

    async def _verify_source_provenance(
        self,
        *,
        source_document_id: UUID,
        source_digest: str,
        source_archive_id: str,
        source_provenance_version: int,
        processing_run_id: UUID | None,
        source_snapshot_id: UUID | None,
        source_snapshot_digest: str | None,
    ) -> None:
        if source_provenance_version != 1:
            raise ValueError("new BookRevision persistence requires provenance version 1")
        if (
            processing_run_id is None
            or source_snapshot_id is None
            or source_snapshot_digest is None
        ):
            raise ValueError("BookRevision source provenance is incomplete")
        run = await self._session.get(DocumentProcessingRunRow, processing_run_id)
        snapshot = await self._session.get(CanonicalSourceSnapshotRow, source_snapshot_id)
        if run is None or run.document_id != source_document_id:
            raise ValueError(
                "BookRevision ProcessingRun is missing or belongs to another document"
            )
        if (
            snapshot is None
            or snapshot.id != source_snapshot_id
            or snapshot.document_id != source_document_id
            or snapshot.processing_run_id != processing_run_id
        ):
            raise ValueError(
                "BookRevision snapshot is not the exact snapshot for its ProcessingRun"
            )
        snapshot_digest = canonical_source_snapshot_digest(
            source=snapshot.source,
            source_type=snapshot.source_type,
            title=snapshot.title,
            metadata=snapshot.metadata_json or {},
            nodes=snapshot.nodes_json or [],
        )
        if (
            snapshot_digest != snapshot.source_digest
            or snapshot_digest != source_snapshot_digest.lower()
        ):
            raise ValueError("BookRevision source snapshot digest verification failed")
        if (
            snapshot.source_archive_id is not None
            and snapshot.source_archive_id != source_archive_id
        ):
            raise ValueError("BookRevision source archive does not match its exact snapshot")
        metadata = snapshot.metadata_json or {}
        extraction = metadata.get("extraction") if isinstance(metadata, dict) else None
        raw_source_digest = (
            extraction.get("source_sha256") if isinstance(extraction, dict) else None
        )
        if isinstance(raw_source_digest, str) and len(raw_source_digest) == 64:
            if raw_source_digest.lower() != source_digest.lower():
                raise ValueError("BookRevision raw source digest does not match its snapshot")

    async def find_current_revision_by_document(self, document_id: UUID) -> BookRevision | None:
        """Load the revision selected by the document's published run pointer."""
        pointer = await self._session.get(DocumentCurrentRunRow, document_id)
        if pointer is None:
            return None
        artifact = await self._find_run_artifact(pointer.processing_run_id)
        if artifact is None or artifact.document_id != document_id:
            return None
        revision_row = await self._find_revision_row_for_artifact(artifact)
        if revision_row is None:
            return None
        revision = await self._load_revision(revision_row)
        # The pointer is authoritative. The legacy marker may be absent or stale.
        return revision.model_copy(update={"is_current": True})

    async def next_revision_number(self, document_id: UUID) -> int:
        """Return the next number while serializing writers on the stable Book row."""
        await self._lock_document_row(document_id)
        book_row = await self._find_book_row(document_id, for_update=True)
        if book_row is None:
            return 1
        return await self._next_revision_number_for_book(book_row.id)

    async def _next_revision_number_for_book(self, book_id: UUID) -> int:
        result = await self._session.execute(
            select(func.max(BookRevisionRow.revision_number)).where(
                BookRevisionRow.book_id == book_id
            )
        )
        return int(result.scalar_one_or_none() or 0) + 1

    async def find_revision_by_id(self, revision_id: UUID) -> BookRevision | None:
        """Load a revision and all of its normalized, revision-scoped children."""
        row = await self._session.get(BookRevisionRow, revision_id)
        return await self._load_revision(row) if row is not None else None

    async def find_revision_by_processing_run_id(
        self, processing_run_id: UUID
    ) -> BookRevision | None:
        """Load the exact revision selected by one ProcessingRun artifact."""
        artifact = await self._find_run_artifact(processing_run_id)
        if artifact is None:
            return None
        row = await self._find_revision_row_for_artifact(artifact)
        return await self._load_revision(row) if row is not None else None

    async def mark_current_revision_for_run(self, processing_run_id: UUID) -> None:
        """Synchronize the legacy marker after the run pointer's CAS succeeds.

        Call this only in the same transaction as successful ProcessingRun
        publication. Current reads use the pointer and artifact, never this flag.
        """
        artifact = await self._find_run_artifact(processing_run_id)
        pointer = (
            await self._session.get(DocumentCurrentRunRow, artifact.document_id)
            if artifact is not None
            else None
        )
        if artifact is None or pointer is None or pointer.processing_run_id != processing_run_id:
            raise ValueError("ProcessingRun must be the document's published current run")

        if artifact.book_id is None and artifact.book_revision_id is None:
            book = await self._session.scalar(
                select(BookRow).where(BookRow.document_id == artifact.document_id)
            )
            if book is None:
                return
            current_rows = (
                (
                    await self._session.execute(
                        select(BookRevisionRow).where(
                            BookRevisionRow.book_id == book.id,
                            BookRevisionRow.is_current.is_(True),
                        )
                    )
                )
                .scalars()
                .all()
            )
            for row in current_rows:
                row.is_current = False
            if current_rows:
                await self._session.flush()
            return

        selected = await self._find_revision_row_for_artifact(artifact)
        if selected is None:
            raise ValueError("Published ProcessingRun must select a Book revision")

        current_rows = (
            (
                await self._session.execute(
                    select(BookRevisionRow).where(
                        BookRevisionRow.book_id == selected.book_id,
                        BookRevisionRow.is_current.is_(True),
                    )
                )
            )
            .scalars()
            .all()
        )
        for row in current_rows:
            if row.id != selected.id:
                row.is_current = False
        if current_rows:
            await self._session.flush()
        selected.is_current = True
        await self._session.flush()

    async def _find_revision_row_for_artifact(
        self, artifact: DocumentProcessingRunArtifactRow
    ) -> BookRevisionRow | None:
        if artifact.book_id is None or artifact.book_revision_id is None:
            return None
        revision = await self._session.get(BookRevisionRow, artifact.book_revision_id)
        if revision is None or revision.book_id != artifact.book_id:
            return None
        book = await self._session.get(BookRow, artifact.book_id)
        if book is None or book.document_id != artifact.document_id:
            return None
        return revision

    async def _find_run_artifact(
        self, processing_run_id: UUID
    ) -> DocumentProcessingRunArtifactRow | None:
        result = await self._session.execute(
            select(DocumentProcessingRunArtifactRow).where(
                DocumentProcessingRunArtifactRow.processing_run_id == processing_run_id
            )
        )
        return result.scalars().first()

    async def _load_revision(self, row: BookRevisionRow) -> BookRevision:
        """Hydrate one revision with a fixed set of bounded child-table queries."""
        require_replayable_book_configuration_digest(row.configuration_digest)
        revision_id = row.id
        document_id = await self._session.scalar(
            select(BookRow.document_id).where(BookRow.id == row.book_id)
        )
        if document_id is None:
            raise ValueError(f"revision {revision_id} references a missing Book row")
        if row.source_provenance_version == 0:
            if any(
                value is not None
                for value in (
                    row.source_document_id,
                    row.processing_run_id,
                    row.source_snapshot_id,
                    row.source_snapshot_digest,
                )
            ):
                raise ValueError("legacy revision has partial source provenance fields")
        elif row.source_provenance_version == 1:
            if row.source_document_id != document_id:
                raise ValueError("revision source document does not match its Book")
            await self._verify_source_provenance(
                source_document_id=row.source_document_id,
                source_digest=row.source_digest,
                source_archive_id=row.source_archive_id,
                source_provenance_version=row.source_provenance_version,
                processing_run_id=row.processing_run_id,
                source_snapshot_id=row.source_snapshot_id,
                source_snapshot_digest=row.source_snapshot_digest,
            )
        else:
            raise ValueError("revision has an unsupported source provenance version")
        node_rows = list(
            (
                await self._session.execute(
                    select(BookStructureNodeRow).where(
                        BookStructureNodeRow.book_revision_id == revision_id
                    )
                )
            )
            .scalars()
            .all()
        )
        content_rows = list(
            (
                await self._session.execute(
                    select(BookContentBlockRow).where(
                        BookContentBlockRow.book_revision_id == revision_id
                    )
                )
            )
            .scalars()
            .all()
        )
        reference_rows = list(
            (
                await self._session.execute(
                    select(BookContentReferenceRow).where(
                        BookContentReferenceRow.book_revision_id == revision_id
                    )
                )
            )
            .scalars()
            .all()
        )
        lineage_rows = list(
            (
                await self._session.execute(
                    select(BookContentSourceLineageRow).where(
                        BookContentSourceLineageRow.book_revision_id == revision_id
                    )
                )
            )
            .scalars()
            .all()
        )
        candidate_rows = list(
            (
                await self._session.execute(
                    select(BookStructuralCandidateRow).where(
                        BookStructuralCandidateRow.book_revision_id == revision_id
                    )
                )
            )
            .scalars()
            .all()
        )
        disposition_rows = list(
            (
                await self._session.execute(
                    select(BookSourceDispositionRow).where(
                        BookSourceDispositionRow.book_revision_id == revision_id
                    )
                )
            )
            .scalars()
            .all()
        )
        owner_rows = list(
            (
                await self._session.execute(
                    select(BookSourceDispositionOwnerRow).where(
                        BookSourceDispositionOwnerRow.book_revision_id == revision_id
                    )
                )
            )
            .scalars()
            .all()
        )
        mapping_rows = list(
            (
                await self._session.execute(
                    select(BookLearningUnitMappingRow).where(
                        BookLearningUnitMappingRow.book_revision_id == revision_id
                    )
                )
            )
            .scalars()
            .all()
        )
        semantic_relationship_rows = list(
            (
                await self._session.execute(
                    select(BookSemanticRelationshipRow)
                    .where(BookSemanticRelationshipRow.book_revision_id == revision_id)
                    .order_by(BookSemanticRelationshipRow.edge_key)
                )
            )
            .scalars()
            .all()
        )
        if any(
            item.source_provenance_version != row.source_provenance_version
            or (
                row.source_provenance_version == 1
                and item.revision_processing_run_id != row.processing_run_id
            )
            or (row.source_provenance_version == 0 and item.revision_processing_run_id is not None)
            for item in semantic_relationship_rows
        ):
            raise ValueError("semantic edge source provenance does not match its revision")

        concept_storage_ids = {
            concept_storage_id
            for relationship in semantic_relationship_rows
            for concept_storage_id in (
                relationship.concept_storage_id,
                relationship.prerequisite_concept_storage_id,
                relationship.dependent_concept_storage_id,
            )
            if concept_storage_id is not None
        }
        concept_rows_by_id: dict[UUID, ConceptRow] = {}
        if concept_storage_ids:
            result = await self._session.execute(
                select(ConceptRow).where(ConceptRow.id.in_(concept_storage_ids))
            )
            concept_rows_by_id = {concept.id: concept for concept in result.scalars().all()}

        content_key_by_id = {content.id: content.stable_key for content in content_rows}
        references_by_node: dict[UUID, list[BookContentReference]] = defaultdict(list)
        for reference in reference_rows:
            references_by_node[reference.structure_node_id].append(
                BookContentReference(
                    id=reference.id,
                    content_block_key=content_key_by_id[reference.content_block_id],
                    order=reference.order,
                    shared_content_evidence=reference.shared_content_evidence,
                )
            )
        nodes_by_parent: dict[UUID | None, list[BookStructureNodeRow]] = defaultdict(list)
        for node in node_rows:
            nodes_by_parent[node.parent_id].append(node)

        def build_node(node_row: BookStructureNodeRow) -> BookStructureNode:
            children = sorted(nodes_by_parent.get(node_row.id, []), key=lambda item: item.order)
            return BookStructureNode(
                id=node_row.id,
                stable_key=node_row.stable_key,
                type=node_row.node_type,
                title=node_row.title,
                order=node_row.order,
                children=[build_node(child) for child in children],
                content_references=sorted(
                    references_by_node.get(node_row.id, []), key=lambda item: item.order
                ),
                source_node_ids=[UUID(value) for value in node_row.source_node_ids_json],
                metadata=node_row.metadata_json or {},
            )

        roots = nodes_by_parent.get(None, [])
        if len(roots) != 1:
            raise ValueError(f"revision {revision_id} must have exactly one structural root")
        root = build_node(roots[0])

        lineage_by_content: dict[UUID, list[BookContentSourceLineageRow]] = defaultdict(list)
        for lineage in lineage_rows:
            lineage_by_content[lineage.content_block_id].append(lineage)
        content_blocks: list[BookContentBlock] = []
        for content in content_rows:
            lineage = sorted(
                lineage_by_content.get(content.id, []), key=lambda item: item.source_order
            )
            content_metadata = dict(content.metadata_json or {})
            relationship_data = content_metadata.pop(_BOOK_CONTENT_RELATIONSHIPS_KEY, [])
            content_blocks.append(
                BookContentBlock(
                    id=content.id,
                    stable_key=content.stable_key,
                    payload=content.payload_json,
                    source_node_ids=[item.source_node_id for item in lineage],
                    source_locations=[
                        BookSourceLocation(
                            source_node_id=item.source_node_id,
                            location=SourceLocation.model_validate(item.source_location_json),
                        )
                        for item in lineage
                        if item.source_location_json is not None
                    ],
                    transformation_lineage=(
                        list(lineage[0].transformation_lineage_json) if lineage else []
                    ),
                    relationships=[
                        BookContentRelationship.model_validate(item) for item in relationship_data
                    ],
                    metadata=content_metadata,
                )
            )

        candidates = [
            BookStructuralCandidate(
                id=candidate.id,
                candidate_key=candidate.candidate_key,
                proposed_type=candidate.proposed_type,
                source_node_ids=[UUID(value) for value in candidate.source_node_ids_json],
                heading_text=candidate.heading_text,
                numbering_evidence=candidate.numbering_evidence_json,
                toc_evidence=candidate.toc_evidence_json,
                layout_evidence=candidate.layout_evidence_json,
                neighboring_hierarchy=candidate.neighboring_hierarchy_json,
                confidence=candidate.confidence,
                conflicts=candidate.conflicts_json,
                decision=candidate.decision,
                resolved_structure_key=candidate.resolved_structure_key,
                findings=candidate.findings_json,
            )
            for candidate in sorted(candidate_rows, key=lambda item: item.candidate_key)
        ]
        owners_by_disposition: dict[UUID, list[BookSourceDispositionOwnerRow]] = defaultdict(list)
        for owner in owner_rows:
            owners_by_disposition[owner.source_disposition_id].append(owner)
        node_key_by_id = {node.id: node.stable_key for node in node_rows}
        source_order_by_id = {
            UUID(source_id): order
            for order, source_id in enumerate(row.canonical_source_node_ids_json)
        }
        dispositions = [
            BookSourceDisposition(
                id=disposition.id,
                source_node_id=disposition.source_node_id,
                disposition=disposition.disposition,
                owning_structure_keys=[
                    node_key_by_id[owner.structure_node_id]
                    for owner in sorted(
                        owners_by_disposition.get(disposition.id, []),
                        key=lambda item: item.order,
                    )
                ],
                reason=disposition.reason,
                alias_target_source_node_id=disposition.alias_target_source_node_id,
                shared_content_evidence=disposition.shared_content_evidence,
                findings=disposition.findings_json,
            )
            for disposition in sorted(
                disposition_rows,
                key=lambda item: source_order_by_id[item.source_node_id],
            )
        ]
        mappings = [
            BookLearningUnitMapping(
                id=mapping.id,
                learning_unit_id=mapping.learning_unit_id,
                structural_node_key=(
                    node_key_by_id[mapping.structure_node_id]
                    if mapping.structure_node_id is not None
                    else None
                ),
                content_block_key=(
                    content_key_by_id[mapping.content_block_id]
                    if mapping.content_block_id is not None
                    else None
                ),
                method=mapping.method,
                evidence=mapping.evidence_json,
                status=mapping.status,
                confidence=mapping.confidence,
                candidate_alternatives=[
                    UUID(value) for value in mapping.candidate_alternatives_json
                ],
                findings=mapping.findings_json,
            )
            for mapping in sorted(mapping_rows, key=lambda item: str(item.id))
        ]

        def concept_endpoint(
            relationship_row: BookSemanticRelationshipRow,
            semantic_id: UUID | None,
            storage_id: UUID | None,
            version_digest: str | None,
        ) -> BookConceptEndpoint | None:
            if semantic_id is None:
                if storage_id is not None or version_digest is not None:
                    raise ValueError("persisted Concept endpoint has incomplete semantic identity")
                return None
            if storage_id is None:
                if version_digest is not None and len(version_digest) != 64:
                    raise ValueError("unresolved Concept endpoint version digest is malformed")
                return BookConceptEndpoint(
                    semantic_id=semantic_id,
                    version_digest=version_digest,
                )
            concept_row = concept_rows_by_id.get(storage_id)
            if concept_row is None:
                raise ValueError("semantic relationship references a missing Concept storage row")
            if (
                concept_row.document_id != document_id
                or concept_row.processing_run_id != relationship_row.processing_run_id
                or concept_row.semantic_id != semantic_id
            ):
                raise ValueError(
                    "semantic relationship Concept endpoint does not match its exact row/run identity"
                )
            if (
                version_digest is None
                or concept_version_digest(ConceptRepository._to_concept(concept_row))
                != version_digest
            ):
                raise ValueError("semantic relationship Concept endpoint version digest mismatch")
            return BookConceptEndpoint(
                semantic_id=semantic_id,
                version_digest=version_digest,
                storage_id=storage_id,
                processing_run_id=relationship_row.processing_run_id,
            )

        semantic_relationships: list[BookSemanticRelationship] = []
        for relationship_row in semantic_relationship_rows:
            if relationship_row.source_document_id != document_id:
                raise ValueError("semantic relationship belongs to a foreign source document")
            if relationship_row.book_id != row.book_id:
                raise ValueError("semantic relationship belongs to a foreign Book")
            unit_bindings = (
                (relationship_row.learning_unit_id, relationship_row.learning_unit_identity_id),
                (
                    relationship_row.prerequisite_learning_unit_id,
                    relationship_row.prerequisite_learning_unit_identity_id,
                ),
                (
                    relationship_row.dependent_learning_unit_id,
                    relationship_row.dependent_learning_unit_identity_id,
                ),
            )
            for semantic_unit_id, identity_row_id in unit_bindings:
                if identity_row_id is not None and identity_row_id != semantic_unit_id:
                    raise ValueError(
                        "semantic relationship LearningUnit identity binding mismatch"
                    )
                if (
                    semantic_unit_id is not None
                    and identity_row_id is None
                    and relationship_row.status != BookSemanticRelationshipStatus.UNRESOLVED.value
                ):
                    raise ValueError("resolved semantic relationship has no LearningUnit FK")
            if relationship_row.book_target_kind == "structure":
                if relationship_row.book_target_key is None:
                    raise ValueError("semantic relationship is missing its structure target key")
                if relationship_row.structure_node_key is not None and (
                    relationship_row.structure_node_key != relationship_row.book_target_key
                    or relationship_row.structure_node_key not in node_key_by_id.values()
                ):
                    raise ValueError("semantic relationship structure FK/key mismatch")
                if (
                    relationship_row.structure_node_key is None
                    and relationship_row.status != BookSemanticRelationshipStatus.UNRESOLVED.value
                ):
                    raise ValueError("resolved semantic relationship has no structure FK")
                target = BookSemanticTarget(
                    kind=BookSemanticTargetKind.STRUCTURE,
                    stable_key=relationship_row.book_target_key,
                )
            elif relationship_row.book_target_kind == "content":
                if relationship_row.book_target_key is None:
                    raise ValueError("semantic relationship is missing its content target key")
                if relationship_row.content_block_key is not None and (
                    relationship_row.content_block_key != relationship_row.book_target_key
                    or relationship_row.content_block_key not in content_key_by_id.values()
                ):
                    raise ValueError("semantic relationship content FK/key mismatch")
                if (
                    relationship_row.content_block_key is None
                    and relationship_row.status != BookSemanticRelationshipStatus.UNRESOLVED.value
                ):
                    raise ValueError("resolved semantic relationship has no content FK")
                target = BookSemanticTarget(
                    kind=BookSemanticTargetKind.CONTENT,
                    stable_key=relationship_row.book_target_key,
                )
            elif relationship_row.book_target_kind is None:
                target = None
            else:
                raise ValueError("semantic relationship has an unknown Book target kind")

            semantic_relationships.append(
                BookSemanticRelationship(
                    id=relationship_row.id,
                    type=relationship_row.relationship_type,
                    status=relationship_row.status,
                    confidence=relationship_row.confidence,
                    processing_run_id=relationship_row.processing_run_id,
                    book_target=target,
                    learning_unit_id=relationship_row.learning_unit_id,
                    objective_text=relationship_row.objective_text,
                    prerequisite_learning_unit_id=(relationship_row.prerequisite_learning_unit_id),
                    dependent_learning_unit_id=relationship_row.dependent_learning_unit_id,
                    concept=concept_endpoint(
                        relationship_row,
                        relationship_row.concept_semantic_id,
                        relationship_row.concept_storage_id,
                        relationship_row.concept_version_digest,
                    ),
                    prerequisite_concept=concept_endpoint(
                        relationship_row,
                        relationship_row.prerequisite_concept_semantic_id,
                        relationship_row.prerequisite_concept_storage_id,
                        relationship_row.prerequisite_concept_version_digest,
                    ),
                    dependent_concept=concept_endpoint(
                        relationship_row,
                        relationship_row.dependent_concept_semantic_id,
                        relationship_row.dependent_concept_storage_id,
                        relationship_row.dependent_concept_version_digest,
                    ),
                    evidence=[
                        BookSemanticRelationshipEvidence.model_validate(item)
                        for item in relationship_row.evidence_json
                    ],
                    provenance=relationship_row.provenance_json or {},
                    findings=relationship_row.findings_json or [],
                )
            )

        if row.semantic_relationship_version == 2:
            if row.processing_run_id is None:
                raise ValueError("typed semantic relationships require the revision's exact run")
            await self._verify_semantic_evidence_bindings(
                semantic_relationships,
                source_document_id=document_id,
                processing_run_id=row.processing_run_id,
                root=root,
                content_blocks=content_blocks,
            )

        if (
            semantic_relationship_digest(
                semantic_relationships,
                schema_version=row.semantic_relationship_version,
            )
            != row.semantic_relationship_digest
            or semantic_relationship_binding_digest(semantic_relationships)
            != row.semantic_relationship_binding_digest
        ):
            raise ValueError("persisted semantic relationship digest verification failed")

        mapping_inventory: list[LearningUnitMappingInput] = []
        if row.processing_run_id is not None:
            from learning_platform.infrastructure.persistence.repositories.learning_unit import (
                LearningUnitRepository,
            )

            run_units = await LearningUnitRepository(self._session).find_by_run(
                row.processing_run_id
            )
            mapping_inventory = [
                LearningUnitMappingInput.from_learning_unit(unit) for unit in run_units
            ]
            if (
                canonical_learning_unit_mapping_inventory_digest(mapping_inventory)
                != row.learning_unit_mapping_digest
            ):
                raise ValueError(
                    "persisted LearningUnit mapping inventory digest verification failed"
                )

        created_at = row.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        manifest = BookRevisionManifest(
            source_document_id=document_id,
            source_provenance_version=row.source_provenance_version,
            processing_run_id=row.processing_run_id,
            source_snapshot_id=row.source_snapshot_id,
            source_snapshot_digest=row.source_snapshot_digest,
            source_digest=row.source_digest,
            source_archive_id=row.source_archive_id,
            canonical_source_node_ids=[
                UUID(value) for value in row.canonical_source_node_ids_json
            ],
            domain_schema_version=row.domain_schema_version,
            structural_analyzer_version=row.structural_analyzer_version,
            assembler_version=row.assembler_version,
            mapping_version=row.mapping_version,
            normalization_version=row.normalization_version,
            content_transformation_version=row.content_transformation_version,
            configuration_digest=row.configuration_digest,
            learning_unit_mapping_digest=row.learning_unit_mapping_digest,
            learning_unit_mapping_inventory=mapping_inventory,
            semantic_relationship_digest=row.semantic_relationship_digest,
            semantic_relationship_binding_digest=row.semantic_relationship_binding_digest,
            semantic_relationship_version=row.semantic_relationship_version,
            eligible_learning_unit_ids=[
                UUID(value) for value in row.eligible_learning_unit_ids_json
            ],
            revision_fingerprint=row.revision_fingerprint,
            validation_report_id=row.validation_report_id,
            created_at=created_at,
        )
        return BookRevision(
            id=row.id,
            book_id=row.book_id,
            revision_number=row.revision_number,
            revision_fingerprint=row.revision_fingerprint,
            manifest=manifest,
            validation_report=BookValidationReport.model_validate(row.validation_report_json),
            is_current=row.is_current,
            root=root,
            content_blocks=content_blocks,
            structural_candidates=candidates,
            source_dispositions=dispositions,
            learning_unit_mappings=mappings,
            semantic_relationships=semantic_relationships,
        )

    @staticmethod
    def _walk_structure(
        root: BookStructureNode,
    ) -> list[tuple[BookStructureNode, UUID | None]]:
        nodes: list[tuple[BookStructureNode, UUID | None]] = []

        def visit(node: BookStructureNode, parent_id: UUID | None) -> None:
            nodes.append((node, parent_id))
            for child in node.children:
                visit(child, node.id)

        visit(root, None)
        return nodes

    @staticmethod
    def _structure_row(
        node: BookStructureNode, revision_id: UUID, parent_id: UUID | None
    ) -> BookStructureNodeRow:
        return BookStructureNodeRow(
            id=node.id,
            book_revision_id=revision_id,
            parent_id=parent_id,
            stable_key=node.stable_key,
            node_type=node.type.value,
            title=node.title,
            order=node.order,
            source_node_ids_json=[str(value) for value in node.source_node_ids],
            metadata_json=node.model_dump(mode="json")["metadata"],
        )

    @staticmethod
    def _content_row(block: BookContentBlock, revision_id: UUID) -> BookContentBlockRow:
        payload = block.payload.model_dump(mode="json")
        metadata = dict(block.metadata)
        if _BOOK_CONTENT_RELATIONSHIPS_KEY in metadata:
            raise ValueError("content metadata uses a reserved persistence key")
        metadata[_BOOK_CONTENT_RELATIONSHIPS_KEY] = [
            relationship.model_dump(mode="json") for relationship in block.relationships
        ]
        return BookContentBlockRow(
            id=block.id,
            book_revision_id=revision_id,
            stable_key=block.stable_key,
            content_type=str(payload["type"]),
            payload_json=payload,
            metadata_json=metadata,
        )

    @staticmethod
    def _lineage_rows(revision: BookRevision) -> Iterator[BookContentSourceLineageRow]:
        for block in revision.content_blocks:
            location_by_source = {
                location.source_node_id: location.location.model_dump(mode="json")
                for location in block.source_locations
            }
            for source_order, source_id in enumerate(block.source_node_ids):
                yield BookContentSourceLineageRow(
                    book_revision_id=revision.id,
                    content_block_id=block.id,
                    source_node_id=source_id,
                    source_order=source_order,
                    source_location_json=location_by_source.get(source_id),
                    transformation_lineage_json=list(block.transformation_lineage),
                )

    @staticmethod
    def _candidate_row(
        candidate: BookStructuralCandidate, revision_id: UUID
    ) -> BookStructuralCandidateRow:
        return BookStructuralCandidateRow(
            id=candidate.id,
            book_revision_id=revision_id,
            candidate_key=candidate.candidate_key,
            proposed_type=candidate.proposed_type.value,
            source_node_ids_json=[str(value) for value in candidate.source_node_ids],
            heading_text=candidate.heading_text,
            numbering_evidence_json=[
                item.model_dump(mode="json") for item in candidate.numbering_evidence
            ],
            toc_evidence_json=[item.model_dump(mode="json") for item in candidate.toc_evidence],
            layout_evidence_json=[
                item.model_dump(mode="json") for item in candidate.layout_evidence
            ],
            neighboring_hierarchy_json=list(candidate.neighboring_hierarchy),
            confidence=candidate.confidence,
            conflicts_json=list(candidate.conflicts),
            decision=candidate.decision.value,
            resolved_structure_key=candidate.resolved_structure_key,
            findings_json=[item.model_dump(mode="json") for item in candidate.findings],
        )

    @staticmethod
    def _disposition_row(
        disposition: BookSourceDisposition, revision_id: UUID
    ) -> BookSourceDispositionRow:
        return BookSourceDispositionRow(
            id=disposition.id,
            book_revision_id=revision_id,
            source_node_id=disposition.source_node_id,
            disposition=disposition.disposition.value,
            reason=disposition.reason,
            alias_target_source_node_id=disposition.alias_target_source_node_id,
            shared_content_evidence=disposition.shared_content_evidence,
            findings_json=[item.model_dump(mode="json") for item in disposition.findings],
        )

    @staticmethod
    def _mapping_row(
        mapping: BookLearningUnitMapping,
        revision_id: UUID,
        structure_ids: dict[str, UUID],
        content_ids: dict[str, UUID],
    ) -> BookLearningUnitMappingRow:
        return BookLearningUnitMappingRow(
            id=mapping.id,
            book_revision_id=revision_id,
            learning_unit_id=mapping.learning_unit_id,
            structure_node_id=(
                structure_ids[mapping.structural_node_key]
                if mapping.structural_node_key is not None
                else None
            ),
            content_block_id=(
                content_ids[mapping.content_block_key]
                if mapping.content_block_key is not None
                else None
            ),
            method=mapping.method.value,
            evidence_json=[item.model_dump(mode="json") for item in mapping.evidence],
            status=mapping.status.value,
            confidence=mapping.confidence,
            candidate_alternatives_json=[str(value) for value in mapping.candidate_alternatives],
            findings_json=[item.model_dump(mode="json") for item in mapping.findings],
        )

    async def _semantic_relationship_rows(
        self,
        revision: BookRevision,
        *,
        source_document_id: UUID,
        structure_ids: dict[str, UUID],
        content_ids: dict[str, UUID],
    ) -> AsyncIterator[BookSemanticRelationshipRow]:
        relationships = revision.semantic_relationships
        if not relationships:
            return

        if revision.manifest.source_provenance_version != 1:
            raise ValueError("new semantic relationships require exact revision source provenance")
        revision_run_id = revision.manifest.processing_run_id
        if revision_run_id is None:
            raise ValueError("semantic relationships require the revision's exact ProcessingRun")
        run_ids = {item.processing_run_id for item in relationships}
        if run_ids != {revision_run_id}:
            raise ValueError("semantic relationships must use the revision's exact ProcessingRun")
        processing_run_id = next(iter(run_ids))
        run = await self._session.get(DocumentProcessingRunRow, processing_run_id)
        if run is None or run.document_id != source_document_id:
            raise ValueError("semantic relationships require a same-document ProcessingRun")

        concept_storage_ids = {
            endpoint.storage_id
            for relationship in relationships
            for endpoint in (
                relationship.concept,
                relationship.prerequisite_concept,
                relationship.dependent_concept,
            )
            if endpoint is not None and endpoint.storage_id is not None
        }
        concept_rows: dict[UUID, ConceptRow] = {}
        if concept_storage_ids:
            result = await self._session.execute(
                select(ConceptRow).where(ConceptRow.id.in_(concept_storage_ids))
            )
            concept_rows = {row.id: row for row in result.scalars().all()}

        unit_identity_ids = {
            unit_id
            for relationship in relationships
            for unit_id in (
                relationship.learning_unit_id,
                relationship.prerequisite_learning_unit_id,
                relationship.dependent_learning_unit_id,
            )
            if unit_id is not None
        }
        unit_identities: dict[UUID, UUID] = {}
        if unit_identity_ids:
            result = await self._session.execute(
                select(LearningUnitIdentityRow).where(
                    LearningUnitIdentityRow.id.in_(unit_identity_ids)
                )
            )
            unit_identities = {
                identity.id: identity.document_id for identity in result.scalars().all()
            }

        await self._verify_semantic_evidence_bindings(
            relationships,
            source_document_id=source_document_id,
            processing_run_id=processing_run_id,
            root=revision.root,
            content_blocks=revision.content_blocks,
        )

        def verify_concept_endpoint(endpoint: BookConceptEndpoint | None) -> None:
            if endpoint is None or endpoint.storage_id is None:
                return
            row = concept_rows.get(endpoint.storage_id)
            if row is None:
                raise ValueError("semantic relationship references a missing Concept storage row")
            if (
                row.document_id != source_document_id
                or row.processing_run_id != processing_run_id
                or row.semantic_id != endpoint.semantic_id
                or concept_version_digest(ConceptRepository._to_concept(row))
                != endpoint.version_digest
            ):
                raise ValueError(
                    "semantic relationship Concept endpoint does not match its exact row/run version"
                )

        for relationship in relationships:
            if relationship.processing_run_id != processing_run_id:
                raise ValueError("all semantic relationships must belong to one ProcessingRun")
            verify_concept_endpoint(relationship.concept)
            verify_concept_endpoint(relationship.prerequisite_concept)
            verify_concept_endpoint(relationship.dependent_concept)

            def identity_binding(unit_id: UUID | None) -> UUID | None:
                if unit_id is None:
                    return None
                identity_document_id = unit_identities.get(unit_id)
                if identity_document_id == source_document_id:
                    return unit_id
                if relationship.status != BookSemanticRelationshipStatus.UNRESOLVED:
                    raise ValueError(
                        "resolved semantic relationship references a missing or foreign LearningUnit identity"
                    )
                return None

            if relationship.book_target is None:
                book_target_key = None
                structure_node_key = None
                content_block_key = None
                book_target_kind = None
            elif relationship.book_target.kind == BookSemanticTargetKind.STRUCTURE:
                book_target_key = relationship.book_target.stable_key
                structure_node_key = book_target_key if book_target_key in structure_ids else None
                content_block_key = None
                book_target_kind = "structure"
                if structure_node_key is None and (
                    relationship.status != BookSemanticRelationshipStatus.UNRESOLVED
                ):
                    raise ValueError(
                        "semantic relationship structure target is not in this revision"
                    )
            else:
                book_target_key = relationship.book_target.stable_key
                structure_node_key = None
                content_block_key = book_target_key if book_target_key in content_ids else None
                book_target_kind = "content"
                if content_block_key is None and (
                    relationship.status != BookSemanticRelationshipStatus.UNRESOLVED
                ):
                    raise ValueError(
                        "semantic relationship content target is not in this revision"
                    )

            yield BookSemanticRelationshipRow(
                id=relationship.id,
                book_revision_id=revision.id,
                book_id=revision.book_id,
                source_document_id=source_document_id,
                processing_run_id=processing_run_id,
                revision_processing_run_id=revision_run_id,
                source_provenance_version=1,
                edge_key=semantic_relationship_edge_key(relationship),
                relationship_type=relationship.type.value,
                status=relationship.status.value,
                confidence=relationship.confidence,
                book_target_kind=book_target_kind,
                book_target_key=book_target_key,
                structure_node_key=structure_node_key,
                content_block_key=content_block_key,
                learning_unit_id=relationship.learning_unit_id,
                learning_unit_identity_id=identity_binding(relationship.learning_unit_id),
                objective_text=relationship.objective_text,
                prerequisite_learning_unit_id=relationship.prerequisite_learning_unit_id,
                prerequisite_learning_unit_identity_id=identity_binding(
                    relationship.prerequisite_learning_unit_id
                ),
                dependent_learning_unit_id=relationship.dependent_learning_unit_id,
                dependent_learning_unit_identity_id=identity_binding(
                    relationship.dependent_learning_unit_id
                ),
                concept_semantic_id=(
                    relationship.concept.semantic_id if relationship.concept is not None else None
                ),
                concept_storage_id=(
                    relationship.concept.storage_id if relationship.concept is not None else None
                ),
                concept_version_digest=(
                    relationship.concept.version_digest
                    if relationship.concept is not None
                    else None
                ),
                prerequisite_concept_semantic_id=(
                    relationship.prerequisite_concept.semantic_id
                    if relationship.prerequisite_concept is not None
                    else None
                ),
                prerequisite_concept_storage_id=(
                    relationship.prerequisite_concept.storage_id
                    if relationship.prerequisite_concept is not None
                    else None
                ),
                prerequisite_concept_version_digest=(
                    relationship.prerequisite_concept.version_digest
                    if relationship.prerequisite_concept is not None
                    else None
                ),
                dependent_concept_semantic_id=(
                    relationship.dependent_concept.semantic_id
                    if relationship.dependent_concept is not None
                    else None
                ),
                dependent_concept_storage_id=(
                    relationship.dependent_concept.storage_id
                    if relationship.dependent_concept is not None
                    else None
                ),
                dependent_concept_version_digest=(
                    relationship.dependent_concept.version_digest
                    if relationship.dependent_concept is not None
                    else None
                ),
                evidence_json=[item.model_dump(mode="json") for item in relationship.evidence],
                provenance_json=relationship.provenance,
                findings_json=[item.model_dump(mode="json") for item in relationship.findings],
            )

    async def _verify_semantic_evidence_bindings(
        self,
        relationships: list[BookSemanticRelationship],
        *,
        source_document_id: UUID,
        processing_run_id: UUID,
        root: BookStructureNode,
        content_blocks: list[BookContentBlock],
    ) -> None:
        semantic_ids = {
            endpoint.semantic_id
            for relationship in relationships
            for endpoint in (
                relationship.concept,
                relationship.prerequisite_concept,
                relationship.dependent_concept,
            )
            if endpoint is not None
        }
        concept_rows_by_semantic: dict[UUID, ConceptRow] = {}
        if semantic_ids:
            result = await self._session.execute(
                select(ConceptRow).where(
                    ConceptRow.document_id == source_document_id,
                    ConceptRow.processing_run_id == processing_run_id,
                    ConceptRow.semantic_id.in_(semantic_ids),
                )
            )
            for row in result.scalars().all():
                if row.semantic_id in concept_rows_by_semantic:
                    raise ValueError("exact ProcessingRun has duplicate Concept semantic versions")
                concept_rows_by_semantic[row.semantic_id] = row

        source_ids_by_target: dict[str, set[UUID]] = {}
        for node, _parent_id in self._walk_structure(root):
            source_ids_by_target[node.stable_key] = set(node.source_node_ids)
        for block in content_blocks:
            source_ids_by_target[block.stable_key] = set(block.source_node_ids)

        concept_storage_ids = {row.id for row in concept_rows_by_semantic.values()}
        concept_relationships_by_pair: dict[tuple[UUID, UUID], list[ConceptRelationshipRow]] = {}
        if concept_storage_ids:
            result = await self._session.execute(
                select(ConceptRelationshipRow).where(
                    ConceptRelationshipRow.document_id == source_document_id,
                    ConceptRelationshipRow.processing_run_id == processing_run_id,
                    ConceptRelationshipRow.relation_type == RelationType.PREREQUISITE.value,
                    ConceptRelationshipRow.source_concept_id.in_(concept_storage_ids),
                    ConceptRelationshipRow.target_concept_id.in_(concept_storage_ids),
                )
            )
            for row in result.scalars().all():
                concept_relationships_by_pair.setdefault(
                    (row.source_concept_id, row.target_concept_id), []
                ).append(row)

        for relationship in relationships:
            for evidence in relationship.evidence:
                claim = evidence.claim
                if isinstance(claim, CoversConceptEvidenceClaim):
                    concept_row = concept_rows_by_semantic.get(claim.concept_semantic_id)
                    target_source_ids = (
                        source_ids_by_target.get(relationship.book_target.stable_key)
                        if relationship.book_target is not None
                        else None
                    )
                    if concept_row is None:
                        if relationship.status != BookSemanticRelationshipStatus.UNRESOLVED:
                            raise ValueError(
                                "resolved Concept coverage requires its exact persisted Concept version"
                            )
                        continue
                    if relationship.concept is None or (
                        relationship.concept.storage_id is not None
                        and relationship.concept.storage_id != concept_row.id
                    ):
                        raise ValueError(
                            "Concept coverage evidence is not bound to its exact version"
                        )
                    concept_source_ids = {
                        UUID(str(value)) for value in (concept_row.source_node_ids_json or [])
                    }
                    if target_source_ids is not None:
                        expected_sources = concept_source_ids & target_source_ids
                        if set(evidence.source_node_ids) != expected_sources:
                            raise ValueError(
                                "Concept coverage evidence anchors do not match the exact Concept version/target overlap"
                            )
                elif isinstance(claim, ConceptPrerequisiteEvidenceClaim):
                    prerequisite = concept_rows_by_semantic.get(
                        claim.prerequisite_concept_semantic_id
                    )
                    dependent = concept_rows_by_semantic.get(claim.dependent_concept_semantic_id)
                    pair_rows = (
                        concept_relationships_by_pair.get((prerequisite.id, dependent.id), [])
                        if prerequisite is not None and dependent is not None
                        else []
                    )
                    if len(pair_rows) > 1:
                        raise ValueError("run-scoped Concept prerequisite evidence is ambiguous")
                    if not pair_rows:
                        if (
                            relationship.status != BookSemanticRelationshipStatus.UNRESOLVED
                            or evidence.source_node_ids
                        ):
                            raise ValueError(
                                "Concept prerequisite evidence has no matching run-scoped ConceptRelationship"
                            )
                        continue
                    metadata = pair_rows[0].metadata_json or {}
                    raw_source_ids = metadata.get("evidence_source_node_ids", [])
                    try:
                        persisted_source_ids = {UUID(str(value)) for value in raw_source_ids}
                    except (TypeError, ValueError) as error:
                        raise ValueError(
                            "persisted ConceptRelationship evidence source IDs are malformed"
                        ) from error
                    if set(evidence.source_node_ids) != persisted_source_ids:
                        raise ValueError(
                            "Concept prerequisite evidence anchors do not match the exact run-scoped ConceptRelationship"
                        )

    # ------------------------------------------------------------------
    # Shelf associations
    # ------------------------------------------------------------------

    async def propagate_shelf_links(
        self, primary_doc_id: UUID, seen_ids: set[UUID]
    ) -> tuple[int, int]:
        """Link secondary docs to every shelf the primary doc is on.

        Many-to-many: the primary may be on multiple shelves; each secondary
        is linked to all of them.  No-op when there are no secondaries or the
        primary has no shelf links.  Returns ``(secondaries, shelves)``.
        Caller owns the transaction (no commit here).
        """
        if len(seen_ids) <= 1:
            return 0, 0
        shelf_rows = (
            (
                await self._session.execute(
                    select(BookShelfDocumentRow.book_shelf_id).where(
                        BookShelfDocumentRow.document_id == primary_doc_id
                    )
                )
            )
            .scalars()
            .all()
        )
        shelf_ids: list[UUID] = list(dict.fromkeys(shelf_rows))
        if not shelf_ids:
            return 0, 0
        secondaries: list[UUID] = [sid for sid in seen_ids if sid != primary_doc_id]
        if not secondaries:
            return 0, 0
        existing = set(
            (
                await self._session.execute(
                    select(
                        BookShelfDocumentRow.book_shelf_id,
                        BookShelfDocumentRow.document_id,
                    ).where(
                        BookShelfDocumentRow.book_shelf_id.in_(shelf_ids),
                        BookShelfDocumentRow.document_id.in_(secondaries),
                    )
                )
            ).all()
        )
        to_add = [
            BookShelfDocumentRow(book_shelf_id=sid, document_id=did)
            for sid in shelf_ids
            for did in secondaries
            if (sid, did) not in existing
        ]
        if to_add:
            self._session.add_all(to_add)
            _LOG.info(
                "Propagated %d secondary doc(s) to %d shelf(s) for primary %s",
                len(secondaries),
                len(shelf_ids),
                primary_doc_id,
            )
        return len(secondaries), len(shelf_ids)

    async def _find_book_row(
        self, document_id: UUID, *, for_update: bool = False
    ) -> BookRow | None:
        stmt = select(BookRow).where(BookRow.document_id == document_id)
        if for_update:
            stmt = stmt.with_for_update()
        result = await self._session.execute(stmt)
        return result.scalars().first()

    async def _lock_document_row(self, document_id: UUID) -> None:
        result = await self._session.execute(
            select(CanonicalDocumentRow.id)
            .where(CanonicalDocumentRow.id == document_id)
            .with_for_update()
        )
        if result.scalar_one_or_none() is None:
            raise ValueError(f"document {document_id} does not exist")

    async def _find_book_shelf_id(self, document_id: UUID) -> UUID | None:
        stmt = select(BookShelfDocumentRow.book_shelf_id).where(
            BookShelfDocumentRow.document_id == document_id
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()
