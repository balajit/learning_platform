"""Repository for learning units."""

from __future__ import annotations

from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import TypeAdapter
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from learning_platform.infrastructure.persistence.models.document import (
    CanonicalDocumentRow,
    DocumentRevisionRow,
)
from learning_platform.infrastructure.persistence.models.learning_unit import (
    LearningUnitChildRow,
    LearningUnitNodeRow,
    LearningUnitPrerequisiteRow,
    LearningUnitRow,
)
from learning_platform.infrastructure.persistence.models.objective import (
    LearningObjectiveRow,
    LearningUnitObjectiveRow,
)
from learning_platform.infrastructure.persistence.repositories.base import BaseRepository
from learning_platform.models.learning_unit import (
    Difficulty,
    LearningUnit,
    NodeRef,
    UnitType,
)

_NODE_REF_LIST_ADAPTER: TypeAdapter[list[NodeRef]] = TypeAdapter(list[NodeRef])


class LearningUnitRepository(BaseRepository[LearningUnitRow]):
    """Persists and retrieves ``LearningUnit`` instances."""

    model_class = LearningUnitRow

    def __init__(self, session: AsyncSession) -> None:
        super().__init__(session)

    async def save_unit(self, unit: LearningUnit, document_id: UUID) -> UUID:
        """Serialize and persist a ``LearningUnit``.  Returns its ID."""
        row = LearningUnitRow(
            id=unit.id,
            document_id=document_id,
            unit_type=unit.unit_type.value,
            title=unit.title,
            description=unit.description,
            difficulty=unit.difficulty.value,
            estimated_study_time_minutes=unit.estimated_study_time_minutes,
            parent_id=unit.parent_id,
            learning_objectives_json=unit.learning_objectives,
            content_references_json=[r.model_dump(mode="json") for r in unit.content_references],
            definitions_json=[r.model_dump(mode="json") for r in unit.definitions],
            examples_json=[r.model_dump(mode="json") for r in unit.examples],
            figures_json=[r.model_dump(mode="json") for r in unit.figures],
            tables_json=[r.model_dump(mode="json") for r in unit.tables],
            equations_json=[r.model_dump(mode="json") for r in unit.equations],
            exercises_json=[r.model_dump(mode="json") for r in unit.exercises],
            source_node_ids_json=[str(uid) for uid in unit.source_node_ids],
            children_ids_json=[str(uid) for uid in unit.children_ids],
            prerequisite_ids_json=[str(uid) for uid in unit.prerequisite_ids],
            metadata_json=unit.metadata,
        )
        await self.save(row)
        return row.id

    async def save_all_units(self, units: list[LearningUnit], document_id: UUID) -> list[UUID]:
        """Bulk persist learning units."""
        self._validate_graph(units)
        rows = [
            LearningUnitRow(
                id=u.id,
                document_id=document_id,
                unit_type=u.unit_type.value,
                title=u.title,
                description=u.description,
                difficulty=u.difficulty.value,
                estimated_study_time_minutes=u.estimated_study_time_minutes,
                parent_id=u.parent_id,
                learning_objectives_json=u.learning_objectives,
                content_references_json=[r.model_dump(mode="json") for r in u.content_references],
                definitions_json=[r.model_dump(mode="json") for r in u.definitions],
                examples_json=[r.model_dump(mode="json") for r in u.examples],
                figures_json=[r.model_dump(mode="json") for r in u.figures],
                tables_json=[r.model_dump(mode="json") for r in u.tables],
                equations_json=[r.model_dump(mode="json") for r in u.equations],
                exercises_json=[r.model_dump(mode="json") for r in u.exercises],
                source_node_ids_json=[str(uid) for uid in u.source_node_ids],
                children_ids_json=[str(uid) for uid in u.children_ids],
                prerequisite_ids_json=[str(uid) for uid in u.prerequisite_ids],
                metadata_json=u.metadata,
            )
            for u in units
        ]
        await self.save_all(rows)
        revision_id = await self._revision_for_document(document_id)
        if revision_id is not None:
            await self._save_associations(units, revision_id)
            await self._save_objectives(units, revision_id)
        return [r.id for r in rows]

    async def _save_objectives(self, units: list[LearningUnit], revision_id: UUID) -> None:
        objective_rows: dict[UUID, LearningObjectiveRow] = {}
        associations: list[LearningUnitObjectiveRow] = []
        for unit in units:
            seen_objectives: set[UUID] = set()
            for statement in unit.learning_objectives:
                normalized = statement.strip()
                if not normalized:
                    continue
                objective_id = uuid5(NAMESPACE_URL, f"lp-objective:{revision_id}:{normalized}")
                if objective_id in seen_objectives:
                    continue
                seen_objectives.add(objective_id)
                objective_rows.setdefault(
                    objective_id,
                    LearningObjectiveRow(
                        id=objective_id,
                        revision_id=revision_id,
                        statement=normalized,
                        status="draft",
                        origin="pipeline",
                    ),
                )
                associations.append(
                    LearningUnitObjectiveRow(
                        unit_id=unit.id,
                        objective_id=objective_id,
                        display_order=len(seen_objectives) - 1,
                    )
                )
        if objective_rows:
            self._session.add_all(list(objective_rows.values()))
            self._session.add_all(associations)

    async def _revision_for_document(self, document_id: UUID) -> UUID | None:
        document = await self._session.get(CanonicalDocumentRow, document_id)
        if document is not None and document.active_revision_id is not None:
            return document.active_revision_id
        return await self._session.scalar(
            select(DocumentRevisionRow.id)
            .where(DocumentRevisionRow.document_id == document_id)
            .order_by(DocumentRevisionRow.revision_no.desc())
            .limit(1)
        )

    async def _save_associations(
        self, units: list[LearningUnit], revision_id: UUID
    ) -> None:
        unit_ids = [unit.id for unit in units]
        await self._session.execute(
            delete(LearningUnitChildRow).where(LearningUnitChildRow.parent_unit_id.in_(unit_ids))
        )
        await self._session.execute(
            delete(LearningUnitNodeRow).where(LearningUnitNodeRow.unit_id.in_(unit_ids))
        )
        await self._session.execute(
            delete(LearningUnitPrerequisiteRow).where(LearningUnitPrerequisiteRow.unit_id.in_(unit_ids))
        )
        unit_set = set(unit_ids)
        children: list[LearningUnitChildRow] = []
        nodes: list[LearningUnitNodeRow] = []
        prerequisites: list[LearningUnitPrerequisiteRow] = []
        for unit in units:
            for order, child_id in enumerate(unit.children_ids):
                if child_id in unit_set:
                    children.append(
                        LearningUnitChildRow(
                            parent_unit_id=unit.id, child_unit_id=child_id, display_order=order
                        )
                    )
            for order, node_id in enumerate(unit.source_node_ids):
                nodes.append(
                    LearningUnitNodeRow(
                        unit_id=unit.id,
                        revision_id=revision_id,
                        node_id=node_id,
                        display_order=order,
                    )
                )
            for prerequisite_id in unit.prerequisite_ids:
                if prerequisite_id in unit_set:
                    prerequisites.append(
                        LearningUnitPrerequisiteRow(
                            unit_id=unit.id, prerequisite_unit_id=prerequisite_id
                        )
                    )
        self._session.add_all([*children, *nodes, *prerequisites])

    @staticmethod
    def _validate_graph(units: list[LearningUnit]) -> None:
        by_id = {unit.id: unit for unit in units}
        for unit in units:
            if unit.parent_id == unit.id:
                raise ValueError("LearningUnit cannot parent itself")
            if unit.parent_id is not None and unit.parent_id not in by_id:
                raise ValueError("LearningUnit parent must belong to the same document revision")
            if any(child_id == unit.id for child_id in unit.children_ids):
                raise ValueError("LearningUnit cannot contain itself")
            if any(prerequisite_id == unit.id for prerequisite_id in unit.prerequisite_ids):
                raise ValueError("LearningUnit cannot require itself")
        adjacency = {unit.id: set(unit.prerequisite_ids) & by_id.keys() for unit in units}
        visiting: set[UUID] = set()
        visited: set[UUID] = set()

        def visit(unit_id: UUID) -> None:
            if unit_id in visiting:
                raise ValueError("LearningUnit prerequisite graph contains a cycle")
            if unit_id in visited:
                return
            visiting.add(unit_id)
            for prerequisite_id in adjacency[unit_id]:
                visit(prerequisite_id)
            visiting.remove(unit_id)
            visited.add(unit_id)

        for unit_id in adjacency:
            visit(unit_id)

    async def find_by_document(self, document_id: UUID) -> list[LearningUnit]:
        """Return all learning units for a given document."""
        stmt = select(LearningUnitRow).where(LearningUnitRow.document_id == document_id)
        result = await self._session.execute(stmt)
        return [self._to_domain(r) for r in result.scalars().all()]

    async def find_by_type(self, document_id: UUID, unit_type: UnitType) -> list[LearningUnit]:
        """Return learning units filtered by type."""
        stmt = select(LearningUnitRow).where(
            LearningUnitRow.document_id == document_id,
            LearningUnitRow.unit_type == unit_type.value,
        )
        result = await self._session.execute(stmt)
        return [self._to_domain(r) for r in result.scalars().all()]

    async def delete_by_document(self, document_id: UUID) -> int:
        """Delete all learning units for a document."""
        from sqlalchemy import delete

        stmt = delete(LearningUnitRow).where(LearningUnitRow.document_id == document_id)
        result = await self._session.execute(stmt)
        return result.rowcount  # type: ignore[return-value]

    @staticmethod
    def _to_domain(row: LearningUnitRow) -> LearningUnit:
        """Reconstruct a ``LearningUnit`` from a persisted row."""
        return LearningUnit(
            id=row.id,
            unit_type=UnitType(row.unit_type),
            title=row.title,
            description=row.description,
            difficulty=Difficulty(row.difficulty),
            estimated_study_time_minutes=row.estimated_study_time_minutes,
            parent_id=row.parent_id,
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
