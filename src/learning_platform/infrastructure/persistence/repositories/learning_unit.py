"""Repository for learning units."""

from __future__ import annotations

from collections.abc import Sequence
from uuid import UUID, uuid4

from pydantic import TypeAdapter
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.learning_unit import LearningUnitRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
    DocumentProcessingRunRow,
    DocumentProcessingRunUnitRow,
    LearningUnitIdentityRow,
    LearningUnitLineageRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.models.learning_unit import (
    Difficulty,
    LearningUnit,
    LearningUnitLineage,
    LearningUnitLineageEvidence,
    LearningUnitLineageRelation,
    LearningUnitLineageResolution,
    LearningUnitVersion,
    NodeRef,
    UnitType,
)

_NODE_REF_LIST_ADAPTER: TypeAdapter[list[NodeRef]] = TypeAdapter(list[NodeRef])


class LearningUnitRepository(BaseRepository[LearningUnitRow]):
    """Persists and retrieves ``LearningUnit`` instances."""

    model_class = LearningUnitRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def save_unit(
        self,
        unit: LearningUnit,
        document_id: UUID,
        processing_run_id: UUID | None = None,
    ) -> UUID:
        """Save one version for an explicit run and return its logical identity."""
        saved = await self.save_all_units([unit], document_id, processing_run_id)
        return saved[0]

    async def save_all_units(
        self,
        units: list[LearningUnit],
        document_id: UUID,
        processing_run_id: UUID | None = None,
        *,
        lineage: Sequence[LearningUnitLineage] = (),
    ) -> list[UUID]:
        """Save units as new versions; a run ID is required for every write.

        This compatibility entry point accepts domain units. Callers with
        resolved lineage should use :meth:`save_run_units` to retain the
        resolver's version IDs and receive the resolved identities.
        """
        if processing_run_id is None:
            raise ValueError("processing_run_id is required for append-only LearningUnit writes")
        versions = [
            LearningUnitVersion(
                version_id=unit.version_id or uuid4(),
                processing_run_id=processing_run_id,
                unit=unit,
            )
            for unit in units
        ]
        resolution = await self.save_run_units(
            versions,
            document_id,
            processing_run_id,
            lineage=lineage,
        )
        return [version.identity_id for version in resolution.current_versions]

    async def save_run_units(
        self,
        versions: Sequence[LearningUnitVersion],
        document_id: UUID,
        processing_run_id: UUID,
        *,
        lineage: Sequence[LearningUnitLineage] = (),
    ) -> LearningUnitLineageResolution:
        """Append one run's unit versions, selections, and resolved lineage.

        Version IDs are never updated or deleted. Existing logical identities
        are reused only for successor versions explicitly linked by an
        ``UNCHANGED`` lineage row. An unused proposed identity is retained;
        collisions receive fresh identities regardless of title or position.
        """
        run = await self._session.get(DocumentProcessingRunRow, processing_run_id)
        if run is None or run.document_id != document_id:
            raise ValueError("processing_run_id must identify a run for document_id")
        if any(version.processing_run_id != processing_run_id for version in versions):
            raise ValueError("All LearningUnit versions must belong to processing_run_id")
        if len({version.version_id for version in versions}) != len(versions):
            raise ValueError("LearningUnit versions must have unique version IDs")
        if len({version.identity_id for version in versions}) != len(versions):
            raise ValueError("LearningUnit versions must have unique proposed identities")

        current_by_version = {version.version_id: version for version in versions}
        unchanged_identity_by_successor: dict[UUID, UUID] = {}
        predecessor_identity_by_version: dict[UUID, UUID] = {}
        for relation in lineage:
            if relation.successor_version_id is not None:
                if relation.successor_version_id not in current_by_version:
                    raise ValueError("Lineage references an unknown successor version")
                if relation.successor_identity_id is None:
                    raise ValueError("A successor version must have a successor identity")
            if relation.predecessor_version_id is not None:
                if relation.predecessor_identity_id is None:
                    raise ValueError("A predecessor version must have a predecessor identity")
                existing_predecessor = predecessor_identity_by_version.setdefault(
                    relation.predecessor_version_id, relation.predecessor_identity_id
                )
                if existing_predecessor != relation.predecessor_identity_id:
                    raise ValueError("Lineage assigns conflicting identities to a predecessor")
            if relation.relation == LearningUnitLineageRelation.UNCHANGED:
                if (
                    relation.predecessor_version_id is None
                    or relation.predecessor_identity_id is None
                    or relation.successor_version_id is None
                    or relation.successor_identity_id is None
                ):
                    raise ValueError(
                        "UNCHANGED lineage requires both version and identity endpoints"
                    )
                if relation.successor_identity_id != relation.predecessor_identity_id:
                    raise ValueError("UNCHANGED lineage must resolve to the predecessor identity")
                prior_identity = unchanged_identity_by_successor.setdefault(
                    relation.successor_version_id, relation.predecessor_identity_id
                )
                if prior_identity != relation.predecessor_identity_id:
                    raise ValueError("A successor cannot be unchanged from multiple identities")

        predecessor_version_ids = tuple(predecessor_identity_by_version)
        if predecessor_version_ids:
            predecessor_result = await self._session.execute(
                select(LearningUnitRow).where(
                    LearningUnitRow.document_id == document_id,
                    LearningUnitRow.id.in_(predecessor_version_ids),
                )
            )
            persisted_predecessors = {
                row.id: row.identity_id for row in predecessor_result.scalars().all()
            }
            for predecessor_version_id, identity_id in predecessor_identity_by_version.items():
                if persisted_predecessors.get(predecessor_version_id) != identity_id:
                    raise ValueError("Lineage references an unknown predecessor version identity")

        identity_ids = list(unchanged_identity_by_successor.values())
        if identity_ids:
            identity_result = await self._session.execute(
                select(LearningUnitIdentityRow).where(
                    LearningUnitIdentityRow.id.in_(set(identity_ids))
                )
            )
            persisted_identities = {
                row.id: row.document_id for row in identity_result.scalars().all()
            }
            if any(
                persisted_identities.get(identity_id) != document_id
                for identity_id in identity_ids
            ):
                raise ValueError("UNCHANGED lineage must retain an identity from this document")

        existing_selection_result = await self._session.execute(
            select(DocumentProcessingRunUnitRow, LearningUnitRow)
            .join(
                LearningUnitRow,
                (LearningUnitRow.id == DocumentProcessingRunUnitRow.learning_unit_version_id)
                & (LearningUnitRow.identity_id == DocumentProcessingRunUnitRow.identity_id)
                & (LearningUnitRow.document_id == DocumentProcessingRunUnitRow.document_id),
            )
            .where(
                DocumentProcessingRunUnitRow.document_id == document_id,
                DocumentProcessingRunUnitRow.processing_run_id == processing_run_id,
                LearningUnitRow.processing_run_id == processing_run_id,
            )
        )
        existing_by_identity = {
            selection.identity_id: row for selection, row in existing_selection_result.all()
        }
        if existing_by_identity:
            return await self._return_existing_run_replay(
                versions,
                document_id,
                processing_run_id,
                unchanged_identity_by_successor,
                existing_by_identity,
            )

        proposed_identity_ids = {version.identity_id for version in versions}
        persisted_proposed_ids: set[UUID] = set()
        if proposed_identity_ids:
            persisted_proposed_result = await self._session.execute(
                select(LearningUnitIdentityRow.id).where(
                    LearningUnitIdentityRow.id.in_(proposed_identity_ids)
                )
            )
            persisted_proposed_ids = set(persisted_proposed_result.scalars().all())
        assignments: dict[UUID, UUID] = {}
        assigned_identity_ids = set(identity_ids)
        generated_identity_reservations = (
            set(identity_ids) | proposed_identity_ids | persisted_proposed_ids
        )
        collided_proposed_versions: set[UUID] = set()
        for version in versions:
            unchanged_identity = unchanged_identity_by_successor.get(version.version_id)
            if unchanged_identity is not None:
                assignments[version.version_id] = unchanged_identity
                continue
            proposed_identity_id = version.identity_id
            if (
                proposed_identity_id not in persisted_proposed_ids
                and proposed_identity_id not in assigned_identity_ids
            ):
                assignments[version.version_id] = proposed_identity_id
                assigned_identity_ids.add(proposed_identity_id)
                continue

            collided_proposed_versions.add(version.version_id)
            identity_id = uuid4()
            while (
                identity_id in generated_identity_reservations
                or await self._session.get(LearningUnitIdentityRow, identity_id) is not None
            ):
                identity_id = uuid4()
            assigned_identity_ids.add(identity_id)
            generated_identity_reservations.add(identity_id)
            assignments[version.version_id] = identity_id
        if len(set(assignments.values())) != len(assignments):
            raise ValueError("A run cannot select multiple versions for one logical identity")

        proposed_to_resolved = {
            version.identity_id: assignments[version.version_id] for version in versions
        }
        version_id_by_identity = {
            assignments[version.version_id]: version.version_id for version in versions
        }
        resolved_versions = tuple(
            self._with_resolved_identity(
                version, assignments[version.version_id], proposed_to_resolved
            )
            for version in versions
        )
        resolved_lineage_items = [
            relation.model_copy(
                update={
                    "successor_identity_id": (
                        assignments[relation.successor_version_id]
                        if relation.successor_version_id is not None
                        else None
                    )
                }
            )
            for relation in lineage
        ]
        lineage_successors = {
            relation.successor_version_id
            for relation in resolved_lineage_items
            if relation.successor_version_id is not None
        }
        for version in versions:
            if (
                version.version_id in collided_proposed_versions
                and version.version_id not in lineage_successors
            ):
                resolved_lineage_items.append(
                    LearningUnitLineage(
                        relation=LearningUnitLineageRelation.UNRESOLVED,
                        successor_identity_id=assignments[version.version_id],
                        successor_version_id=version.version_id,
                        evidence=LearningUnitLineageEvidence(
                            source_node_ids=(),
                            description=(
                                "The proposed identity is already registered; no unchanged "
                                "relationship was resolved"
                            ),
                            provenance="learning-unit-repository-identity-collision",
                        ),
                    )
                )
        resolved_lineage = tuple(resolved_lineage_items)

        for version in resolved_versions:
            if (
                version.unit.parent_id is not None
                and version.unit.parent_id not in version_id_by_identity
            ):
                raise ValueError("A unit parent must have a version in the same processing run")

        new_identity_ids = set(assignments.values()) - set(identity_ids)
        self._session.add_all(
            LearningUnitIdentityRow(id=identity_id, document_id=document_id)
            for identity_id in new_identity_ids
        )
        await self._session.flush()
        unit_rows = [
            self._to_row(
                version,
                document_id,
                assignments[version.version_id],
                version_id_by_identity,
            )
            for version in self._topological_versions(resolved_versions)
        ]
        self._session.add_all(unit_rows)
        await self._session.flush()
        self._session.add_all(
            DocumentProcessingRunUnitRow(
                document_id=document_id,
                processing_run_id=processing_run_id,
                identity_id=assignments[version.version_id],
                learning_unit_version_id=version.version_id,
            )
            for version in versions
        )
        self._session.add_all(
            LearningUnitLineageRow(
                processing_run_id=processing_run_id,
                relation_type=relation.relation.value.upper(),
                predecessor_identity_id=relation.predecessor_identity_id,
                predecessor_unit_version_id=relation.predecessor_version_id,
                successor_identity_id=relation.successor_identity_id,
                successor_unit_version_id=relation.successor_version_id,
                evidence_json={
                    "source_node_ids": [
                        str(node_id) for node_id in relation.evidence.source_node_ids
                    ],
                    "description": relation.evidence.description,
                },
                decision_provenance_json={
                    "decision_id": str(relation.decision_id),
                    "provenance": relation.evidence.provenance,
                },
            )
            for relation in resolved_lineage
        )
        await self._session.flush()
        return LearningUnitLineageResolution(
            current_versions=resolved_versions,
            lineage=resolved_lineage,
            identity_assignments=tuple(assignments.items()),
        )

    async def _return_existing_run_replay(
        self,
        versions: Sequence[LearningUnitVersion],
        document_id: UUID,
        processing_run_id: UUID,
        unchanged_identity_by_successor: dict[UUID, UUID],
        selected_by_identity: dict[UUID, LearningUnitRow],
    ) -> LearningUnitLineageResolution:
        """Return retained selections when a run/identity replay is identical."""
        identity_by_version = {
            version.version_id: unchanged_identity_by_successor.get(
                version.version_id, version.identity_id
            )
            for version in versions
        }
        requested_identities = list(identity_by_version.values())
        if len(set(requested_identities)) != len(requested_identities) or set(
            requested_identities
        ) != set(selected_by_identity):
            raise ValueError(
                "Conflicting LearningUnit replay: selected identities differ for this run"
            )

        proposed_to_resolved = {
            version.identity_id: identity_by_version[version.version_id] for version in versions
        }
        version_id_by_identity = {
            identity_id: selected_by_identity[identity_id].id
            for identity_id in requested_identities
        }
        selected_rows: list[LearningUnitRow] = []
        for version in versions:
            identity_id = identity_by_version[version.version_id]
            stored_row = selected_by_identity[identity_id]
            resolved_version = self._with_resolved_identity(
                version, identity_id, proposed_to_resolved
            )
            resolved_version = resolved_version.model_copy(
                update={
                    "version_id": stored_row.id,
                    "unit": resolved_version.unit.model_copy(
                        update={
                            "version_id": stored_row.id,
                            "processing_run_id": processing_run_id,
                        }
                    ),
                }
            )
            expected_row = self._to_row(
                resolved_version,
                document_id,
                identity_id,
                version_id_by_identity,
            )
            for field in (
                "document_id",
                "identity_id",
                "processing_run_id",
                "unit_type",
                "title",
                "description",
                "difficulty",
                "estimated_study_time_minutes",
                "parent_id",
                "learning_objectives_json",
                "content_references_json",
                "definitions_json",
                "examples_json",
                "figures_json",
                "tables_json",
                "equations_json",
                "exercises_json",
                "source_node_ids_json",
                "children_ids_json",
                "prerequisite_ids_json",
                "metadata_json",
            ):
                if getattr(stored_row, field) != getattr(expected_row, field):
                    raise ValueError(
                        "Conflicting LearningUnit replay for identity "
                        f"{identity_id}: {field} differs"
                    )
            selected_rows.append(stored_row)

        domain_units = await self._to_domain_many(selected_rows)
        current_versions = tuple(
            LearningUnitVersion(
                version_id=row.id,
                processing_run_id=processing_run_id,
                unit=unit,
            )
            for row, unit in zip(selected_rows, domain_units, strict=True)
        )
        lineage_result = await self._session.execute(
            select(LearningUnitLineageRow).where(
                LearningUnitLineageRow.processing_run_id == processing_run_id
            )
        )
        persisted_lineage = tuple(
            self._lineage_from_row(row) for row in lineage_result.scalars().all()
        )
        return LearningUnitLineageResolution(
            current_versions=current_versions,
            lineage=persisted_lineage,
            identity_assignments=tuple(
                (version.version_id, version.identity_id) for version in current_versions
            ),
        )

    @staticmethod
    def _lineage_from_row(row: LearningUnitLineageRow) -> LearningUnitLineage:
        provenance = row.decision_provenance_json or {}
        evidence = row.evidence_json or {}
        return LearningUnitLineage(
            relation=LearningUnitLineageRelation(row.relation_type.lower()),
            predecessor_identity_id=row.predecessor_identity_id,
            successor_identity_id=row.successor_identity_id,
            predecessor_version_id=row.predecessor_unit_version_id,
            successor_version_id=row.successor_unit_version_id,
            evidence=LearningUnitLineageEvidence(
                source_node_ids=tuple(
                    UUID(str(node_id)) for node_id in evidence.get("source_node_ids", [])
                ),
                description=str(evidence["description"]),
                provenance=str(provenance["provenance"]),
            ),
            decision_id=UUID(str(provenance["decision_id"])),
        )

    async def find_by_document(self, document_id: UUID) -> list[LearningUnit]:
        """Return the units selected by the document's current-run pointer."""
        stmt = self._current_projection_stmt(document_id)
        result = await self._session.execute(stmt)
        return await self._to_domain_many(result.scalars().all())

    async def find_by_type(self, document_id: UUID, unit_type: UnitType) -> list[LearningUnit]:
        """Return current-run units filtered by type."""
        stmt = self._current_projection_stmt(document_id).where(
            LearningUnitRow.unit_type == unit_type.value
        )
        result = await self._session.execute(stmt)
        return await self._to_domain_many(result.scalars().all())

    async def find_by_run(self, processing_run_id: UUID) -> list[LearningUnit]:
        """Return exactly the versions selected by a specific historical run."""
        stmt = (
            select(LearningUnitRow)
            .join(
                DocumentProcessingRunUnitRow,
                (DocumentProcessingRunUnitRow.learning_unit_version_id == LearningUnitRow.id)
                & (DocumentProcessingRunUnitRow.identity_id == LearningUnitRow.identity_id)
                & (DocumentProcessingRunUnitRow.document_id == LearningUnitRow.document_id),
            )
            .where(
                DocumentProcessingRunUnitRow.processing_run_id == processing_run_id,
                LearningUnitRow.processing_run_id == processing_run_id,
            )
        )
        result = await self._session.execute(stmt)
        return await self._to_domain_many(result.scalars().all())

    async def delete_by_document(self, document_id: UUID) -> int:
        """Reject legacy deletion requests; retained versions are append-only."""
        _ = document_id
        raise RuntimeError("LearningUnit versions are retained; delete_by_document is unsupported")

    @staticmethod
    def _current_projection_stmt(document_id: UUID):
        return (
            select(LearningUnitRow)
            .join(
                DocumentCurrentRunRow,
                DocumentCurrentRunRow.document_id == LearningUnitRow.document_id,
            )
            .join(
                DocumentProcessingRunUnitRow,
                (
                    DocumentProcessingRunUnitRow.processing_run_id
                    == DocumentCurrentRunRow.processing_run_id
                )
                & (DocumentProcessingRunUnitRow.document_id == LearningUnitRow.document_id)
                & (DocumentProcessingRunUnitRow.learning_unit_version_id == LearningUnitRow.id)
                & (DocumentProcessingRunUnitRow.identity_id == LearningUnitRow.identity_id)
                & (LearningUnitRow.processing_run_id == DocumentCurrentRunRow.processing_run_id),
            )
            .where(LearningUnitRow.document_id == document_id)
        )

    @staticmethod
    def _with_resolved_identity(
        version: LearningUnitVersion,
        identity_id: UUID,
        proposed_to_resolved: dict[UUID, UUID],
    ) -> LearningUnitVersion:
        unit = version.unit.model_copy(
            update={
                "id": identity_id,
                "version_id": version.version_id,
                "processing_run_id": version.processing_run_id,
                "parent_id": (
                    proposed_to_resolved.get(version.unit.parent_id, version.unit.parent_id)
                    if version.unit.parent_id is not None
                    else None
                ),
                "children_ids": [
                    proposed_to_resolved.get(child_id, child_id)
                    for child_id in version.unit.children_ids
                ],
                "prerequisite_ids": [
                    proposed_to_resolved.get(prerequisite_id, prerequisite_id)
                    for prerequisite_id in version.unit.prerequisite_ids
                ],
            }
        )
        return version.model_copy(update={"unit": unit})

    @staticmethod
    def _topological_versions(
        versions: Sequence[LearningUnitVersion],
    ) -> list[LearningUnitVersion]:
        """Place each parent version before its children for self-FK inserts."""
        pending = list(versions)
        inserted_identities: set[UUID] = set()
        ordered: list[LearningUnitVersion] = []
        while pending:
            ready = [
                version
                for version in pending
                if version.unit.parent_id is None or version.unit.parent_id in inserted_identities
            ]
            if not ready:
                raise ValueError("LearningUnit parent relationships contain a cycle")
            for version in ready:
                ordered.append(version)
                inserted_identities.add(version.identity_id)
                pending.remove(version)
        return ordered

    @staticmethod
    def _to_row(
        version: LearningUnitVersion,
        document_id: UUID,
        identity_id: UUID,
        version_id_by_identity: dict[UUID, UUID],
    ) -> LearningUnitRow:
        unit = version.unit
        return LearningUnitRow(
            id=version.version_id,
            document_id=document_id,
            identity_id=identity_id,
            processing_run_id=version.processing_run_id,
            unit_type=unit.unit_type.value,
            title=unit.title,
            description=unit.description,
            difficulty=unit.difficulty.value,
            estimated_study_time_minutes=unit.estimated_study_time_minutes,
            parent_id=(
                version_id_by_identity[unit.parent_id] if unit.parent_id is not None else None
            ),
            learning_objectives_json=unit.learning_objectives,
            content_references_json=[
                ref.model_dump(mode="json") for ref in unit.content_references
            ],
            definitions_json=[ref.model_dump(mode="json") for ref in unit.definitions],
            examples_json=[ref.model_dump(mode="json") for ref in unit.examples],
            figures_json=[ref.model_dump(mode="json") for ref in unit.figures],
            tables_json=[ref.model_dump(mode="json") for ref in unit.tables],
            equations_json=[ref.model_dump(mode="json") for ref in unit.equations],
            exercises_json=[ref.model_dump(mode="json") for ref in unit.exercises],
            source_node_ids_json=[str(node_id) for node_id in unit.source_node_ids],
            children_ids_json=[str(child_id) for child_id in unit.children_ids],
            prerequisite_ids_json=[str(item_id) for item_id in unit.prerequisite_ids],
            metadata_json=unit.metadata,
        )

    async def _to_domain_many(self, rows: Sequence[LearningUnitRow]) -> list[LearningUnit]:
        parent_version_ids = {row.parent_id for row in rows if row.parent_id is not None}
        identity_by_version_id: dict[UUID, UUID] = {}
        if parent_version_ids:
            parent_result = await self._session.execute(
                select(LearningUnitRow.id, LearningUnitRow.identity_id).where(
                    LearningUnitRow.id.in_(parent_version_ids)
                )
            )
            identity_by_version_id = dict(parent_result.all())
            if parent_version_ids - identity_by_version_id.keys():
                raise ValueError("A stored LearningUnit parent version could not be resolved")
        return [self._to_domain(row, identity_by_version_id.get(row.parent_id)) for row in rows]

    @staticmethod
    def _to_domain(
        row: LearningUnitRow,
        parent_identity_id: UUID | None = None,
    ) -> LearningUnit:
        """Reconstruct a ``LearningUnit`` from a persisted row."""
        return LearningUnit(
            id=row.identity_id,
            version_id=row.id,
            processing_run_id=row.processing_run_id,
            unit_type=UnitType(row.unit_type),
            title=row.title,
            description=row.description,
            difficulty=Difficulty(row.difficulty),
            estimated_study_time_minutes=row.estimated_study_time_minutes,
            parent_id=parent_identity_id,
            learning_objectives=row.learning_objectives_json or [],
            content_references=_NODE_REF_LIST_ADAPTER.validate_python(
                row.content_references_json or []
            ),
            definitions=_NODE_REF_LIST_ADAPTER.validate_python(row.definitions_json or []),
            examples=_NODE_REF_LIST_ADAPTER.validate_python(row.examples_json or []),
            figures=_NODE_REF_LIST_ADAPTER.validate_python(row.figures_json or []),
            tables=_NODE_REF_LIST_ADAPTER.validate_python(row.tables_json or []),
            equations=_NODE_REF_LIST_ADAPTER.validate_python(row.equations_json or []),
            exercises=_NODE_REF_LIST_ADAPTER.validate_python(row.exercises_json or []),
            source_node_ids=[UUID(uid) for uid in (row.source_node_ids_json or [])],
            children_ids=[UUID(uid) for uid in (row.children_ids_json or [])],
            prerequisite_ids=[UUID(uid) for uid in (row.prerequisite_ids_json or [])],
            metadata=row.metadata_json or {},
        )
