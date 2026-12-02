"""SQLite coverage for append-only LearningUnit versions and run selections."""

from __future__ import annotations

from uuid import UUID, uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.learning_unit import LearningUnitRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
    DocumentProcessingRunRow,
    DocumentProcessingRunUnitRow,
    LearningUnitIdentityRow,
    LearningUnitLineageRow,
)
from learning_platform.infrastructure.persistence.repositories.learning_unit import (
    LearningUnitRepository,
)
from learning_platform.models.learning_unit import (
    LearningUnit,
    LearningUnitLineage,
    LearningUnitLineageEvidence,
    LearningUnitLineageRelation,
    LearningUnitVersion,
    UnitType,
)


def _version(
    run_id: UUID,
    *,
    unit_id: UUID,
    version_id: UUID,
    description: str,
    parent_id: UUID | None = None,
) -> LearningUnitVersion:
    return LearningUnitVersion(
        version_id=version_id,
        processing_run_id=run_id,
        unit=LearningUnit(
            id=unit_id,
            unit_type=UnitType.LESSON,
            title="Repeated title",
            description=description,
            parent_id=parent_id,
        ),
    )


@pytest.mark.asyncio
async def test_two_runs_retain_versions_and_exact_selection_without_title_or_order_continuity() -> (
    None
):
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(connection, _connection_record) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    tables = [
        CanonicalDocumentRow.__table__,
        DocumentProcessingRunRow.__table__,
        DocumentCurrentRunRow.__table__,
        LearningUnitIdentityRow.__table__,
        LearningUnitRow.__table__,
        LearningUnitLineageRow.__table__,
        DocumentProcessingRunUnitRow.__table__,
    ]
    try:
        async with engine.begin() as connection:
            await connection.run_sync(
                lambda sync_connection: Base.metadata.create_all(sync_connection, tables=tables)
            )

        document_id, run1_id, run2_id = uuid4(), uuid4(), uuid4()
        candidate_a, candidate_b = uuid4(), uuid4()
        candidate_a2 = uuid4()
        version_a1, version_b1 = uuid4(), uuid4()
        version_a2, version_b2 = uuid4(), uuid4()

        async with AsyncSession(engine, expire_on_commit=False) as session:
            session.add(
                CanonicalDocumentRow(id=document_id, source="synthetic", title="Synthetic")
            )
            session.add_all(
                [
                    DocumentProcessingRunRow(
                        id=run1_id,
                        document_id=document_id,
                        run_sequence=1,
                        status="completed",
                        provenance_json={},
                        detail_json={},
                    ),
                    DocumentProcessingRunRow(
                        id=run2_id,
                        document_id=document_id,
                        run_sequence=2,
                        status="completed",
                        expected_current_run_id=run1_id,
                        provenance_json={},
                        detail_json={},
                    ),
                ]
            )
            await session.flush()

            repository = LearningUnitRepository(session)
            first = await repository.save_run_units(
                [
                    _version(
                        run1_id,
                        unit_id=candidate_b,
                        version_id=version_b1,
                        description="First version B",
                        parent_id=candidate_a,
                    ),
                    _version(
                        run1_id,
                        unit_id=candidate_a,
                        version_id=version_a1,
                        description="First version A",
                    ),
                ],
                document_id,
                run1_id,
            )
            first_by_version = {version.version_id: version for version in first.current_versions}
            first_a = first_by_version[version_a1]
            first_b = first_by_version[version_b1]
            assert first_a.identity_id == candidate_a
            assert first_b.identity_id == candidate_b

            current_b = _version(
                run2_id,
                unit_id=candidate_b,
                version_id=version_b2,
                description="Second version B",
                parent_id=candidate_a2,
            )
            current_a = _version(
                run2_id,
                unit_id=candidate_a2,
                version_id=version_a2,
                description="First version A",
            )
            evidence = LearningUnitLineageEvidence(
                source_node_ids=(),
                description="Synthetic repository test decision",
                provenance="unit-test",
            )
            second = await repository.save_run_units(
                [current_b, current_a],  # Deliberately reverse the prior input order.
                document_id,
                run2_id,
                lineage=[
                    LearningUnitLineage(
                        relation=LearningUnitLineageRelation.UNCHANGED,
                        predecessor_identity_id=first_a.identity_id,
                        successor_identity_id=first_a.identity_id,
                        predecessor_version_id=version_a1,
                        successor_version_id=version_a2,
                        evidence=evidence,
                    ),
                    LearningUnitLineage(
                        relation=LearningUnitLineageRelation.UNRESOLVED,
                        predecessor_identity_id=first_b.identity_id,
                        successor_identity_id=candidate_b,
                        predecessor_version_id=version_b1,
                        successor_version_id=version_b2,
                        evidence=evidence,
                    ),
                ],
            )

            replay_version_ids = {
                version.version_id: uuid4() for version in second.current_versions
            }
            replay_versions = [
                LearningUnitVersion(
                    version_id=replay_version_ids[version.version_id],
                    processing_run_id=run2_id,
                    unit=version.unit.model_copy(update={"version_id": None}),
                )
                for version in second.current_versions
            ]
            replay_lineage = [
                relation.model_copy(
                    update={
                        "successor_version_id": (
                            replay_version_ids[relation.successor_version_id]
                            if relation.successor_version_id is not None
                            else None
                        )
                    }
                )
                for relation in second.lineage
            ]
            replay = await repository.save_run_units(
                replay_versions,
                document_id,
                run2_id,
                lineage=replay_lineage,
            )
            assert {version.version_id for version in replay.current_versions} == {
                version_a2,
                version_b2,
            }
            assert {
                (relation.relation, relation.successor_version_id, relation.decision_id)
                for relation in replay.lineage
            } == {
                (relation.relation, relation.successor_version_id, relation.decision_id)
                for relation in second.lineage
            }
            assert len(replay.lineage) == len(second.lineage)
            replay_selections = (
                (
                    await session.execute(
                        select(DocumentProcessingRunUnitRow).where(
                            DocumentProcessingRunUnitRow.processing_run_id == run2_id
                        )
                    )
                )
                .scalars()
                .all()
            )
            replay_lineage_rows = (
                (
                    await session.execute(
                        select(LearningUnitLineageRow).where(
                            LearningUnitLineageRow.processing_run_id == run2_id
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert len(replay_selections) == len(second.current_versions)
            assert len(replay_lineage_rows) == len(second.lineage)

            conflict_id_by_version = {
                version.version_id: uuid4() for version in second.current_versions
            }
            conflict_versions = [
                LearningUnitVersion(
                    version_id=conflict_id_by_version[version.version_id],
                    processing_run_id=run2_id,
                    unit=version.unit.model_copy(
                        update={
                            "version_id": None,
                            "description": (
                                "Conflicting replay"
                                if version.version_id == version_b2
                                else version.unit.description
                            ),
                        }
                    ),
                )
                for version in second.current_versions
            ]
            conflict_lineage = [
                relation.model_copy(
                    update={
                        "successor_version_id": (
                            conflict_id_by_version[relation.successor_version_id]
                            if relation.successor_version_id is not None
                            else None
                        )
                    }
                )
                for relation in second.lineage
            ]
            with pytest.raises(ValueError, match="Conflicting LearningUnit replay"):
                await repository.save_run_units(
                    conflict_versions,
                    document_id,
                    run2_id,
                    lineage=conflict_lineage,
                )

            retained_after_conflict = await repository.find_by_run(run2_id)
            assert {unit.version_id: unit.description for unit in retained_after_conflict} == {
                version_a2: "First version A",
                version_b2: "Second version B",
            }
            assert len(
                (
                    await session.execute(
                        select(DocumentProcessingRunUnitRow).where(
                            DocumentProcessingRunUnitRow.processing_run_id == run2_id
                        )
                    )
                )
                .scalars()
                .all()
            ) == len(replay_selections)
            assert len(
                (
                    await session.execute(
                        select(LearningUnitLineageRow).where(
                            LearningUnitLineageRow.processing_run_id == run2_id
                        )
                    )
                )
                .scalars()
                .all()
            ) == len(replay_lineage_rows)
            session.add(DocumentCurrentRunRow(document_id=document_id, processing_run_id=run2_id))
            await session.flush()

            second_by_version = {
                version.version_id: version for version in second.current_versions
            }
            assert second_by_version[version_a2].identity_id == first_a.identity_id
            assert second_by_version[version_b2].identity_id != first_b.identity_id
            assert second_by_version[version_b2].identity_id != candidate_b
            assert second_by_version[version_b2].unit.parent_id == first_a.identity_id
            unresolved = next(
                relation
                for relation in second.lineage
                if relation.successor_version_id == version_b2
            )
            assert unresolved.relation == LearningUnitLineageRelation.UNRESOLVED
            assert unresolved.predecessor_identity_id == first_b.identity_id
            assert unresolved.successor_identity_id == second_by_version[version_b2].identity_id

            stored_child_versions = (
                (
                    await session.execute(
                        select(LearningUnitRow).where(
                            LearningUnitRow.id.in_([version_b1, version_b2])
                        )
                    )
                )
                .scalars()
                .all()
            )
            assert {row.id: row.parent_id for row in stored_child_versions} == {
                version_b1: version_a1,
                version_b2: version_a2,
            }

            historical = await repository.find_by_run(run1_id)
            assert {unit.version_id for unit in historical} == {version_a1, version_b1}
            historical_by_version = {unit.version_id: unit for unit in historical}
            assert historical_by_version[version_a1].id == first_a.identity_id
            assert historical_by_version[version_b1].id == first_b.identity_id
            assert historical_by_version[version_a1].description == "First version A"
            assert historical_by_version[version_b1].description == "First version B"
            assert historical_by_version[version_b1].parent_id == first_a.identity_id
            assert all(unit.title == "Repeated title" for unit in historical)

            selected_current = await repository.find_by_run(run2_id)
            assert {unit.version_id for unit in selected_current} == {version_a2, version_b2}
            selected_current_by_version = {unit.version_id: unit for unit in selected_current}
            assert selected_current_by_version[version_a2].id == first_a.identity_id
            assert (
                selected_current_by_version[version_b2].id
                == second_by_version[version_b2].identity_id
            )
            assert {
                unit.version_id for unit in await repository.find_by_document(document_id)
            } == {
                version_a2,
                version_b2,
            }
            current_pointer = await session.get(DocumentCurrentRunRow, document_id)
            assert current_pointer is not None
            await session.delete(current_pointer)
            await session.flush()
            assert await repository.find_by_document(document_id) == []

            for run_id, expected_version_ids in (
                (run1_id, {version_a1, version_b1}),
                (run2_id, {version_a2, version_b2}),
            ):
                selection_rows = (
                    (
                        await session.execute(
                            select(DocumentProcessingRunUnitRow).where(
                                DocumentProcessingRunUnitRow.processing_run_id == run_id
                            )
                        )
                    )
                    .scalars()
                    .all()
                )
                assert {row.learning_unit_version_id for row in selection_rows} == (
                    expected_version_ids
                )
            lineage_rows = (await session.execute(select(LearningUnitLineageRow))).scalars().all()
            assert {row.relation_type for row in lineage_rows} == {"UNCHANGED", "UNRESOLVED"}
            assert all(
                row.evidence_json["description"] == evidence.description for row in lineage_rows
            )
            unresolved_row = next(row for row in lineage_rows if row.relation_type == "UNRESOLVED")
            assert unresolved_row.predecessor_identity_id == first_b.identity_id
            assert (
                unresolved_row.successor_identity_id == second_by_version[version_b2].identity_id
            )
            assert unresolved_row.successor_unit_version_id == version_b2

            with pytest.raises(RuntimeError, match="retained"):
                await repository.delete_by_document(document_id)
            assert len(await repository.find_by_run(run1_id)) == 2
    finally:
        await engine.dispose()
