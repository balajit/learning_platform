"""Run-scoped pagewise Book attachment regression tests."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


@pytest.fixture
async def session_factory():
    from learning_platform.infrastructure.persistence.models import Base

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


def _write_pdf(path, text: str) -> str:
    import pymupdf

    document = pymupdf.open()
    page = document.new_page(width=200, height=240)
    page.draw_rect(pymupdf.Rect(20, 20, 120, 120), color=(0, 0, 0), fill=(0.2, 0.4, 0.8))
    page.insert_text((20, 160), text, fontsize=12)
    document.save(path)
    document.close()
    return str(path)


def _layout(text: str):
    from learning_platform.pipeline.document.models import (
        Block,
        BlockKind,
        Column,
        Line,
        PageLayout,
        Span,
    )

    return PageLayout(
        page_no=1,
        width=200,
        height=240,
        columns=[
            Column(
                x0=0,
                x1=200,
                blocks=[
                    Block(
                        kind=BlockKind.HEADING,
                        bbox=(20, 125, 180, 145),
                        lines=[
                            Line(
                                spans=[Span(text="Chapter 1", bbox=(20, 125, 120, 140))],
                                bbox=(20, 125, 120, 140),
                            )
                        ],
                    ),
                    Block(kind=BlockKind.FIGURE, bbox=(20, 20, 120, 120)),
                    Block(
                        kind=BlockKind.PROSE,
                        bbox=(20, 145, 180, 170),
                        lines=[
                            Line(
                                spans=[Span(text=text, bbox=(20, 145, 180, 160))],
                                bbox=(20, 145, 180, 160),
                            )
                        ],
                    ),
                ],
            )
        ],
    )


async def _create_process(session, source: str):
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )

    repository = DocumentProcessRepository(session)
    process = await repository.create_entry(source=source, abs_path=source)
    await repository.mark_processing(process)
    return process


@pytest.mark.asyncio
async def test_pagewise_rerun_retains_source_images_and_unit_versions(
    session_factory, tmp_path
) -> None:
    from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
        BookReadinessAssessmentRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document import (
        DocumentRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_image import (
        DocumentImageRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.learning_unit import (
        LearningUnitRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )
    from learning_platform.pipeline.document.structure import attach_book

    source_path = tmp_path / "pagewise.pdf"
    source = _write_pdf(source_path, "First version")
    async with session_factory() as session:
        first_process = await _create_process(session, source)
        document_id = first_process.document_id
        first_run_id = first_process.processing_run_id
        assert document_id is not None and first_run_id is not None
        assert first_process.id != first_run_id
        assert (
            await attach_book(
                session, first_process.id, document_id, [_layout("First version")], source
            )
            == 1
        )
        await session.commit()

        first_document = await DocumentRepository(session).find_document_by_run(
            document_id, first_run_id
        )
        first_snapshot = await DocumentRepository(session).find_source_snapshot_by_run(
            document_id, first_run_id
        )
        first_images = await DocumentImageRepository(session).find_all_for_run(
            document_id, first_run_id
        )
        first_units = await LearningUnitRepository(session).find_by_run(first_run_id)
        assert first_snapshot is not None
        assert first_images
        assert first_units

        first_process.status = "completed"
        await session.flush()
        await session.commit()

        _write_pdf(source_path, "Second version")
        second_process = await _create_process(session, source)
        second_run_id = second_process.processing_run_id
        assert second_run_id is not None and second_run_id != first_run_id
        assert (
            await attach_book(
                session, second_process.id, document_id, [_layout("Second version")], source
            )
            == 1
        )
        await session.commit()

        run_repository = ProcessingRunRepository(session)
        pointer = await run_repository.find_current_pointer(document_id)
        assert pointer is not None and pointer.processing_run_id == second_run_id
        second_snapshot = await DocumentRepository(session).find_source_snapshot_by_run(
            document_id, second_run_id
        )
        second_artifact = await BookReadinessAssessmentRepository(session).find_run_artifact(
            second_run_id
        )
        assert second_snapshot is not None
        assert second_artifact.processing_run_id == second_run_id
        assert second_artifact.canonical_source_snapshot_id == second_snapshot.id
        assert second_artifact.study_plan_version_id is not None
        assert await DocumentRepository(session).find_document_by_run(document_id, first_run_id)
        assert await DocumentRepository(session).find_document_by_run(document_id, second_run_id)
        assert (
            await DocumentRepository(session).find_source_snapshot_by_run(
                document_id, first_run_id
            )
            == first_snapshot
        )
        assert await DocumentImageRepository(session).find_all_for_snapshot(first_snapshot.id) == (
            first_images
        )
        assert await LearningUnitRepository(session).find_by_run(first_run_id) == first_units
        assert await LearningUnitRepository(session).find_by_run(second_run_id)

        selected_document = await DocumentRepository(session).find_document(document_id)
        assert selected_document is not None
        assert selected_document.nodes != first_document.nodes


@pytest.mark.asyncio
async def test_book_revision_replays_from_persisted_run_inputs(session_factory, tmp_path) -> None:
    from learning_platform.infrastructure.persistence.repositories.book import BookRepository
    from learning_platform.infrastructure.persistence.repositories.book_readiness_assessment import (
        BookReadinessAssessmentRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.concept import ConceptRepository
    from learning_platform.infrastructure.persistence.repositories.document import (
        DocumentRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_image import (
        DocumentImageRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.learning_unit import (
        LearningUnitRepository,
    )
    from learning_platform.models.book import (
        EMPTY_BOOK_ASSEMBLY_CONFIGURATION_DIGEST,
        BookSourceProvenance,
    )
    from learning_platform.pipeline.document.structure import attach_book
    from learning_platform.stages.book_assembler.assembler import BookAssembler

    source_path = tmp_path / "persisted-replay.pdf"
    source = _write_pdf(source_path, "Replay from persisted source")
    async with session_factory() as session:
        process = await _create_process(session, source)
        document_id = process.document_id
        processing_run_id = process.processing_run_id
        assert document_id is not None and processing_run_id is not None

        assert (
            await attach_book(
                session,
                process.id,
                document_id,
                [_layout("Replay from persisted source")],
                source,
            )
            == 1
        )
        await session.commit()

        documents = DocumentRepository(session)
        snapshot = await documents.find_source_snapshot_by_run(document_id, processing_run_id)
        source_document = await documents.load_source_snapshot_by_run(
            document_id, processing_run_id
        )
        units = await LearningUnitRepository(session).find_by_run(processing_run_id)
        concept_map, concept_bindings = await ConceptRepository(
            session
        ).find_by_run_with_version_bindings(document_id, processing_run_id)
        assert snapshot is not None
        assert source_document is not None
        assert units

        artifact = await BookReadinessAssessmentRepository(session).find_run_artifact(
            processing_run_id
        )
        assert artifact is not None and artifact.book_revision_id is not None
        persisted_revision = await BookRepository(session).find_revision_by_id(
            artifact.book_revision_id
        )
        assert persisted_revision is not None

        image_rows = await DocumentImageRepository(session).find_all_for_snapshot(snapshot.id)
        source_path.unlink()
        assert (
            persisted_revision.manifest.configuration_digest
            == EMPTY_BOOK_ASSEMBLY_CONFIGURATION_DIGEST
        )
        with pytest.raises(
            ValueError,
            match="non-empty Book assembly configuration is unsupported for persisted replay",
        ):
            BookAssembler().assemble(
                units,
                source_document,
                configuration={"experimental_option": True},
            )
        replayed_revision = BookAssembler().assemble(
            units,
            source_document,
            revision_number=persisted_revision.revision_number,
            verified_asset_source_node_ids=set(image_rows),
            source_snapshot_id=snapshot.id,
            source_provenance=BookSourceProvenance(
                source_document_id=snapshot.document_id,
                processing_run_id=snapshot.processing_run_id,
                source_snapshot_id=snapshot.id,
                source_snapshot_digest=snapshot.source_digest,
                source_type=snapshot.source_type,
                source_archive_id=snapshot.source_archive_id,
            ),
            concept_map=concept_map,
            concept_version_bindings=concept_bindings,
            processing_run_id=processing_run_id,
        )

        assert replayed_revision.id == persisted_revision.id
        assert replayed_revision.revision_fingerprint == persisted_revision.revision_fingerprint
        assert replayed_revision.manifest.configuration_digest == (
            persisted_revision.manifest.configuration_digest
        )
        assert replayed_revision.canonical_semantic_output() == (
            persisted_revision.canonical_semantic_output()
        )
        assert replayed_revision.canonical_semantic_output_digest() == (
            persisted_revision.canonical_semantic_output_digest()
        )
        assert [item.stable_key for item in replayed_revision.content_blocks] == [
            item.stable_key for item in persisted_revision.content_blocks
        ]
        modified_output = replayed_revision.model_copy(
            update={
                "root": replayed_revision.root.model_copy(
                    update={"title": "Semantically modified title"}
                )
            }
        )
        with pytest.raises(AssertionError):
            assert replayed_revision.canonical_semantic_output_digest() == (
                modified_output.canonical_semantic_output_digest()
            )
        reused_revision = await BookRepository(session).save_revision(replayed_revision)
        assert reused_revision.id == persisted_revision.id


@pytest.mark.asyncio
async def test_pagewise_stale_and_failed_attach_never_publish(session_factory, tmp_path) -> None:
    from unittest.mock import patch

    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )
    from learning_platform.pipeline.document.structure import attach_book

    source = _write_pdf(tmp_path / "stale.pdf", "Candidate")
    async with session_factory() as session:
        first_process = await _create_process(session, source)
        document_id = first_process.document_id
        first_run_id = first_process.processing_run_id
        assert document_id is not None and first_run_id is not None

        # Two candidates intentionally capture the same predecessor pointer.
        first_process.status = "completed"
        await session.flush()
        second_process = await _create_process(session, source)
        second_run_id = second_process.processing_run_id
        assert second_run_id is not None

        assert (
            await attach_book(session, second_process.id, document_id, [_layout("Winner")], source)
            == 1
        )
        await session.commit()

        assert (
            await attach_book(session, first_process.id, document_id, [_layout("Stale")], source)
            == 0
        )
        await session.commit()
        pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)
        assert pointer is not None and pointer.processing_run_id == second_run_id

        second_process.status = "completed"
        await session.flush()
        failed_process = await DocumentProcessRepository(session).create_entry(
            source=source, abs_path=source
        )
        await DocumentProcessRepository(session).mark_processing(failed_process)
        failed_run_id = failed_process.processing_run_id
        assert failed_run_id is not None
        await session.commit()

        with (
            patch(
                "learning_platform.services.book_studyplan_integrity.validate_and_record_book_study_plan",
                side_effect=RuntimeError("simulated readiness failure"),
            ),
            pytest.raises(RuntimeError, match="simulated readiness failure"),
        ):
            await attach_book(
                session,
                failed_process.id,
                document_id,
                [_layout("Failed candidate")],
                source,
            )
        await session.rollback()

        pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)
        assert pointer is not None and pointer.processing_run_id == second_run_id
        assert await ProcessingRunRepository(session).find_run(failed_run_id) is not None


@pytest.mark.asyncio
async def test_pagewise_revision_keeps_raw_source_sha_and_real_archive_id(
    session_factory, tmp_path
) -> None:
    from learning_platform.models.document import CanonicalDocument, DocumentMetadata
    from learning_platform.pipeline.document.extraction import load_extraction_archive
    from learning_platform.pipeline.document.structure import (
        _archive_binding,
        _archive_path,
        _stage_pagewise_run,
        build_pages_and_units,
        layouts_to_nodes,
    )
    from learning_platform.pipeline.document.units import stabilize_unit_ids
    from learning_platform.stages.book_assembler.assembler import BookAssembler

    source = _write_pdf(tmp_path / "source-digest.pdf", "Source digest")
    layout = _layout("Source digest")
    async with session_factory() as session:
        process = await _create_process(session, source)
        document_id = process.document_id
        assert document_id is not None
        extraction, archive = _archive_binding(source, document_id, [], [layout])
        assert extraction is not None and archive is not None

        built = build_pages_and_units(layouts_to_nodes([layout]))
        assert built is not None
        _, units, nodes = built
        stabilize_unit_ids(units, document_id)
        document = CanonicalDocument(
            source=source,
            title="source-digest.pdf",
            metadata=DocumentMetadata(
                title="source-digest.pdf",
                checksum=extraction.source_sha256,
                extraction=extraction,
            ),
            nodes=nodes,
        ).model_copy(update={"id": document_id})

        run_id, snapshot, revision_document, run_units, _process = await _stage_pagewise_run(
            session,
            process.id,
            document_id,
            document,
            units,
            source_archive_id=archive.archive_id,
        )
        persisted_archive = load_extraction_archive(_archive_path(source, archive.archive_id))
        revision = BookAssembler().assemble(run_units, revision_document)

        assert persisted_archive.archive_id == extraction.archive_id == archive.archive_id
        assert snapshot.source_archive_id == archive.archive_id
        assert revision_document.metadata.extraction.source_sha256 == extraction.source_sha256
        assert revision.manifest.source_digest == extraction.source_sha256
        assert snapshot.source_digest != revision.manifest.source_digest
        await session.commit()


@pytest.mark.asyncio
async def test_pagewise_missing_archive_evidence_fails_without_staging_or_publishing(
    session_factory, tmp_path
) -> None:
    from learning_platform.infrastructure.persistence.repositories.document import (
        DocumentRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )
    from learning_platform.models.document import (
        CanonicalDocument,
        DocumentNode,
        ExtractionBinding,
    )
    from learning_platform.models.learning_unit import LearningUnit, NodeRef, UnitType
    from learning_platform.pipeline.document.structure import _stage_pagewise_run, attach_book

    source = _write_pdf(tmp_path / "missing-archive.pdf", "Archived winner")
    async with session_factory() as session:
        current_process = await _create_process(session, source)
        document_id = current_process.document_id
        current_run_id = current_process.processing_run_id
        assert document_id is not None and current_run_id is not None
        assert (
            await attach_book(
                session, current_process.id, document_id, [_layout("Archived winner")], source
            )
            == 1
        )
        await session.commit()

        current_process.status = "completed"
        await session.flush()
        candidate = await _create_process(session, source)
        candidate_run_id = candidate.processing_run_id
        assert candidate_run_id is not None
        await session.commit()

        node = DocumentNode.model_validate(
            {
                "content": {"type": "paragraph", "text": {"runs": [{"text": "candidate"}]}},
                "page": 1,
            }
        )
        candidate_document = CanonicalDocument(
            source=source,
            title="missing-archive.pdf",
            nodes=[node],
        ).model_copy(update={"id": document_id})
        unit = LearningUnit(
            unit_type=UnitType.LESSON,
            title="Candidate lesson",
            content_references=[NodeRef(node_id=node.id)],
            source_node_ids=[node.id],
        )

        with pytest.raises(ValueError, match="real ExtractionBinding.archive_id"):
            await _stage_pagewise_run(
                session,
                candidate.id,
                document_id,
                candidate_document,
                [unit],
            )
        fake_archive_document = candidate_document.model_copy(
            update={
                "metadata": candidate_document.metadata.model_copy(
                    update={
                        "extraction": ExtractionBinding(
                            archive_id="not-persisted",
                            manifest_id="not-persisted-manifest",
                        )
                    }
                )
            }
        )
        with pytest.raises(ValueError, match="persisted, reusable ExtractionArchive"):
            await _stage_pagewise_run(
                session,
                candidate.id,
                document_id,
                fake_archive_document,
                [unit],
            )

        pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)
        assert pointer is not None and pointer.processing_run_id == current_run_id
        assert (
            await DocumentRepository(session).find_source_snapshot_by_run(
                document_id, candidate_run_id
            )
            is None
        )
