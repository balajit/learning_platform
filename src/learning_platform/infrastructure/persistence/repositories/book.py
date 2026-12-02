"""Repository for persisting and loading revisioned semantic Books."""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import UTC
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
    BookSourceDispositionOwnerRow,
    BookSourceDispositionRow,
    BookStructuralCandidateRow,
    BookStructureNodeRow,
)
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
)
from learning_platform.models.book import (
    BookContentBlock,
    BookContentReference,
    BookContentRelationship,
    BookLearningUnitMapping,
    BookRevision,
    BookRevisionManifest,
    BookSourceDisposition,
    BookSourceLocation,
    BookStructuralCandidate,
    BookStructureNode,
    BookValidationReport,
    SourceLocation,
)

_LOG = logging.getLogger(__name__)
_BOOK_CONTENT_RELATIONSHIPS_KEY = "__book_content_relationships"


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
        document_id = revision.manifest.source_document_id
        await self._lock_document_row(document_id)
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

        fingerprint = revision.revision_fingerprint.lower()
        existing_result = await self._session.execute(
            select(BookRevisionRow).where(
                BookRevisionRow.book_id == revision.book_id,
                func.lower(BookRevisionRow.revision_fingerprint) == fingerprint,
            )
        )
        existing = existing_result.scalars().first()
        if existing is not None:
            return await self._load_revision(existing)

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
            self._session.add_all(
                [
                    self._structure_row(node, revision.id, parent_id)
                    for node, parent_id in structure_nodes[1:]
                ]
            )
            await self._session.flush()

        content_ids = {block.stable_key: block.id for block in revision.content_blocks}
        content_rows = [self._content_row(block, revision.id) for block in revision.content_blocks]
        candidate_rows = [
            self._candidate_row(candidate, revision.id)
            for candidate in revision.structural_candidates
        ]
        disposition_rows = [
            self._disposition_row(disposition, revision.id)
            for disposition in revision.source_dispositions
        ]
        self._session.add_all([*content_rows, *candidate_rows, *disposition_rows])
        await self._session.flush()

        reference_rows: list[BookContentReferenceRow] = []
        for node, _ in structure_nodes:
            reference_rows.extend(
                BookContentReferenceRow(
                    id=reference.id,
                    book_revision_id=revision.id,
                    structure_node_id=node.id,
                    content_block_id=content_ids[reference.content_block_key],
                    order=reference.order,
                    shared_content_evidence=reference.shared_content_evidence,
                )
                for reference in node.content_references
            )
        lineage_rows = self._lineage_rows(revision)
        disposition_ids = {item.source_node_id: item.id for item in revision.source_dispositions}
        owner_rows = [
            BookSourceDispositionOwnerRow(
                book_revision_id=revision.id,
                source_disposition_id=disposition_ids[disposition.source_node_id],
                structure_node_id=structure_ids[structure_key],
                order=owner_order,
            )
            for disposition in revision.source_dispositions
            for owner_order, structure_key in enumerate(disposition.owning_structure_keys)
        ]
        mapping_rows = [
            self._mapping_row(mapping, revision.id, structure_ids, content_ids)
            for mapping in revision.learning_unit_mappings
        ]
        self._session.add_all([*reference_rows, *lineage_rows, *owner_rows, *mapping_rows])
        await self._session.flush()
        return revision.model_copy(update={"is_current": False})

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
        if (
            artifact is None
            or pointer is None
            or pointer.processing_run_id != processing_run_id
        ):
            raise ValueError("ProcessingRun must be the document's published current run")

        if artifact.book_id is None and artifact.book_revision_id is None:
            book = await self._session.scalar(
                select(BookRow).where(BookRow.document_id == artifact.document_id)
            )
            if book is None:
                return
            current_rows = (
                await self._session.execute(
                    select(BookRevisionRow).where(
                        BookRevisionRow.book_id == book.id,
                        BookRevisionRow.is_current.is_(True),
                    )
                )
            ).scalars().all()
            for row in current_rows:
                row.is_current = False
            if current_rows:
                await self._session.flush()
            return

        selected = await self._find_revision_row_for_artifact(artifact)
        if selected is None:
            raise ValueError("Published ProcessingRun must select a Book revision")

        current_rows = (
            await self._session.execute(
                select(BookRevisionRow).where(
                    BookRevisionRow.book_id == selected.book_id,
                    BookRevisionRow.is_current.is_(True),
                )
            )
        ).scalars().all()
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
        revision_id = row.id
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
                        BookContentRelationship.model_validate(item)
                        for item in relationship_data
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

        document_result = await self._session.execute(
            select(BookRow.document_id).where(BookRow.id == row.book_id)
        )
        document_id = document_result.scalar_one_or_none()
        if document_id is None:
            raise ValueError(f"revision {revision_id} references a missing Book row")
        created_at = row.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=UTC)
        manifest = BookRevisionManifest(
            source_document_id=document_id,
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
    def _lineage_rows(revision: BookRevision) -> list[BookContentSourceLineageRow]:
        lineage_rows: list[BookContentSourceLineageRow] = []
        for block in revision.content_blocks:
            location_by_source = {
                location.source_node_id: location.location.model_dump(mode="json")
                for location in block.source_locations
            }
            for source_order, source_id in enumerate(block.source_node_ids):
                lineage_rows.append(
                    BookContentSourceLineageRow(
                        book_revision_id=revision.id,
                        content_block_id=block.id,
                        source_node_id=source_id,
                        source_order=source_order,
                        source_location_json=location_by_source.get(source_id),
                        transformation_lineage_json=list(block.transformation_lineage),
                    )
                )
        return lineage_rows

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
