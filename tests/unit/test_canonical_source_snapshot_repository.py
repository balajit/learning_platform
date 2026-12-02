"""SQLite coverage for append-only canonical source and image persistence."""

from __future__ import annotations

import hashlib
import io
import uuid
from unittest.mock import AsyncMock

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from learning_platform.infrastructure.persistence.models import Base
from learning_platform.infrastructure.persistence.models.document import CanonicalDocumentRow
from learning_platform.infrastructure.persistence.models.document_image import DocumentImageRow
from learning_platform.infrastructure.persistence.models.processing_run import (
    DocumentCurrentRunRow,
    DocumentProcessingRunArtifactRow,
    DocumentProcessingRunRow,
)
from learning_platform.infrastructure.persistence.repositories.document import DocumentRepository
from learning_platform.infrastructure.persistence.repositories.document_image import (
    DocumentImageRepository,
)
from learning_platform.models.book import AssetReferenceStatus, BookAssetReference
from learning_platform.models.document import CanonicalDocument, DocumentNode, Figure


@pytest.fixture
async def session_factory():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    yield factory
    await engine.dispose()


async def _seed_document_and_runs(
    session: AsyncSession, doc_id: uuid.UUID, run_ids: list[uuid.UUID]
) -> None:
    session.add(
        CanonicalDocumentRow(
            id=doc_id,
            source="projection.pdf",
            title="Current projection",
            metadata_json={"title": "Current projection"},
            nodes_json=[],
        )
    )
    await session.flush()
    for sequence, run_id in enumerate(run_ids, start=1):
        session.add(
            DocumentProcessingRunRow(
                id=run_id,
                document_id=doc_id,
                run_sequence=sequence,
                status="completed",
                expected_current_run_id=None,
                input_digest=None,
                source_digest=None,
                source_archive_id=None,
                provenance_json={},
                detail_json={},
            )
        )
    await session.flush()


def _figure_document(node_id: uuid.UUID, *, title: str, image: bytes) -> CanonicalDocument:
    node = DocumentNode(
        id=node_id,
        content=Figure(caption_text=title, format="PNG", image_base64=image),
    )
    return CanonicalDocument(source=f"{title}.pdf", title=title, nodes=[node])


@pytest.mark.asyncio
async def test_runs_keep_images_separate_and_reconstruct_historical_snapshots(
    session_factory,
) -> None:
    doc_id = uuid.uuid4()
    run_one, run_two = uuid.uuid4(), uuid.uuid4()
    reused_node_id = uuid.uuid4()
    old_bytes, first_bytes, second_bytes = b"legacy-image", b"run-one-image", b"run-two-image"

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [run_one, run_two])
        document_repo = DocumentRepository(session)
        image_repo = DocumentImageRepository(session)

        # A legacy row shares the node ID, but must never satisfy run-scoped reads.
        await image_repo.save_for_document(
            doc_id, [_figure_document(reused_node_id, title="legacy", image=old_bytes).nodes[0]]
        )
        first_doc = _figure_document(reused_node_id, title="First run", image=first_bytes)
        second_doc = _figure_document(reused_node_id, title="Second run", image=second_bytes)
        first_snapshot = await document_repo.stage_source_snapshot(
            doc_id, run_one, first_doc, source_archive_id="archive-one", source_type="pdf"
        )
        second_snapshot = await document_repo.stage_source_snapshot(
            doc_id, run_two, second_doc, source_archive_id="archive-two", source_type="pdf"
        )

        assert first_snapshot.source_digest != second_snapshot.source_digest
        assert len(first_snapshot.source_digest) == 64
        assert first_snapshot.source_archive_id == "archive-one"
        assert second_snapshot.source_archive_id == "archive-two"
        assert await image_repo.save_for_snapshot(
            doc_id, run_one, first_snapshot.id, first_doc.nodes
        ) == 1
        assert await image_repo.save_for_snapshot(
            doc_id, run_two, second_snapshot.id, second_doc.nodes
        ) == 1

        loaded_first = await document_repo.load_source_snapshot_by_run(doc_id, run_one)
        loaded_second = await document_repo.load_source_snapshot(second_snapshot.id)
        assert loaded_first is not None and loaded_first.title == "First run"
        assert loaded_second is not None and loaded_second.title == "Second run"
        assert "image_base64" not in first_snapshot.nodes_json[0]["content"]
        assert loaded_first.nodes[0].content.image_base64 is None

        first_nodes = loaded_first.nodes
        second_nodes = loaded_second.nodes
        first_hydrated, first_verified_ids = await image_repo.hydrate_run_images_with_inventory(
            doc_id, run_one, first_nodes
        )
        assert first_hydrated == 1
        assert first_verified_ids == frozenset({reused_node_id})
        hydrated_count, verified_node_ids = (
            await image_repo.hydrate_snapshot_images_with_inventory(
                second_snapshot.id, second_nodes
            )
        )
        assert hydrated_count == 1
        assert verified_node_ids == frozenset({reused_node_id})
        assert first_nodes[0].content.image_base64 == first_bytes
        assert second_nodes[0].content.image_base64 == second_bytes

        image_rows = (
            await session.execute(
                select(DocumentImageRow).where(DocumentImageRow.node_id == reused_node_id)
            )
        ).scalars().all()
        assert len(image_rows) == 3


@pytest.mark.asyncio
async def test_snapshot_stage_is_idempotent_rejects_conflicts_and_leaves_projection_untouched(
    session_factory,
) -> None:
    doc_id, run_id, node_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [run_id])
        repo = DocumentRepository(session)
        original = _figure_document(node_id, title="Staged title", image=b"image")
        staged = await repo.stage_source_snapshot(
            doc_id, run_id, original, source_archive_id="archive-1", source_type="pdf"
        )
        duplicate = await repo.stage_source_snapshot(
            doc_id, run_id, original, source_archive_id="archive-1", source_type="pdf"
        )
        assert duplicate.id == staged.id

        with pytest.raises(ValueError, match="different content"):
            await repo.stage_source_snapshot(
                doc_id,
                run_id,
                _figure_document(node_id, title="Conflicting title", image=b"image"),
                source_archive_id="archive-1",
                source_type="pdf",
            )

        projection = await session.get(CanonicalDocumentRow, doc_id)
        assert projection is not None
        assert projection.title == "Current projection"
        assert projection.source == "projection.pdf"

        image_repo = DocumentImageRepository(session)
        assert await image_repo.save_for_snapshot(doc_id, run_id, staged.id, original.nodes) == 1
        assert await image_repo.save_for_snapshot(doc_id, run_id, staged.id, original.nodes) == 0
        with pytest.raises(ValueError, match="different image"):
            await image_repo.save_for_snapshot(
                doc_id,
                run_id,
                staged.id,
                [_figure_document(node_id, title="Staged title", image=b"changed").nodes[0]],
            )


@pytest.mark.asyncio
async def test_find_document_uses_snapshot_selected_by_current_run_artifact(session_factory) -> None:
    doc_id = uuid.uuid4()
    old_run, current_run = uuid.uuid4(), uuid.uuid4()
    node_id = uuid.uuid4()

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [old_run, current_run])
        repo = DocumentRepository(session)
        old_snapshot = await repo.stage_source_snapshot(
            doc_id,
            old_run,
            _figure_document(node_id, title="Old run", image=b"old"),
            source_type="pdf",
        )
        current_snapshot = await repo.stage_source_snapshot(
            doc_id,
            current_run,
            _figure_document(node_id, title="Published run", image=b"current"),
            source_type="pdf",
        )
        current = await session.get(DocumentProcessingRunRow, current_run)
        assert current is not None
        current.status = "published"
        session.add(
            DocumentCurrentRunRow(document_id=doc_id, processing_run_id=current_run)
        )
        session.add(
            DocumentProcessingRunArtifactRow(
                id=uuid.uuid4(),
                document_id=doc_id,
                processing_run_id=current_run,
                canonical_source_snapshot_id=current_snapshot.id,
            )
        )
        session.add(
            DocumentProcessingRunArtifactRow(
                id=uuid.uuid4(),
                document_id=doc_id,
                processing_run_id=old_run,
                canonical_source_snapshot_id=old_snapshot.id,
            )
        )
        await session.flush()

        loaded = await repo.find_document(doc_id)
        assert loaded is not None
        assert loaded.title == "Published run"
        assert loaded.source == "Published run.pdf"


@pytest.mark.asyncio
async def test_find_document_does_not_fall_back_when_current_artifact_snapshot_is_dangling(
    session_factory,
) -> None:
    doc_id, run_id = uuid.uuid4(), uuid.uuid4()

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [run_id])
        run = await session.get(DocumentProcessingRunRow, run_id)
        assert run is not None
        run.status = "published"
        session.add(DocumentCurrentRunRow(document_id=doc_id, processing_run_id=run_id))
        session.add(
            DocumentProcessingRunArtifactRow(
                id=uuid.uuid4(),
                document_id=doc_id,
                processing_run_id=run_id,
                canonical_source_snapshot_id=uuid.uuid4(),
            )
        )
        await session.flush()

        with pytest.raises(ValueError, match="invalid canonical source snapshot"):
            await DocumentRepository(session).find_document(doc_id)


@pytest.mark.asyncio
async def test_find_document_uses_legacy_projection_only_without_run_history(session_factory) -> None:
    doc_id = uuid.uuid4()

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [])
        loaded = await DocumentRepository(session).find_document(doc_id)
        assert loaded is not None
        assert loaded.title == "Current projection"


@pytest.mark.asyncio
async def test_find_document_does_not_fall_back_when_run_history_has_no_pointer(
    session_factory,
) -> None:
    doc_id = uuid.uuid4()

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [uuid.uuid4()])
        with pytest.raises(ValueError, match="no current-run pointer"):
            await DocumentRepository(session).find_document(doc_id)


@pytest.mark.asyncio
async def test_current_image_lookup_uses_current_snapshot_for_reused_node_id(
    session_factory, monkeypatch
) -> None:
    doc_id = uuid.uuid4()
    old_run, current_run = uuid.uuid4(), uuid.uuid4()
    node_id = uuid.uuid4()

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [old_run, current_run])
        document_repo = DocumentRepository(session)
        image_repo = DocumentImageRepository(session)
        old_doc = _figure_document(node_id, title="Old", image=b"old-run-bytes")
        current_doc = _figure_document(node_id, title="Current", image=b"current-run-bytes")
        old_snapshot = await document_repo.stage_source_snapshot(
            doc_id, old_run, old_doc, source_type="pdf"
        )
        current_snapshot = await document_repo.stage_source_snapshot(
            doc_id, current_run, current_doc, source_type="pdf"
        )
        await image_repo.save_for_snapshot(doc_id, old_run, old_snapshot.id, old_doc.nodes)
        await image_repo.save_for_snapshot(
            doc_id, current_run, current_snapshot.id, current_doc.nodes
        )

        run = await session.get(DocumentProcessingRunRow, current_run)
        assert run is not None
        run.status = "published"
        session.add(DocumentCurrentRunRow(document_id=doc_id, processing_run_id=current_run))
        session.add(
            DocumentProcessingRunArtifactRow(
                id=uuid.uuid4(),
                document_id=doc_id,
                processing_run_id=current_run,
                canonical_source_snapshot_id=current_snapshot.id,
            )
        )
        await session.flush()

        image = await image_repo.find_current_by_node_id(doc_id, node_id)
        assert image is not None
        assert image.image_data == b"current-run-bytes"
        assert image.source_snapshot_id == current_snapshot.id

        from learning_platform.api.routes import documents_read

        monkeypatch.setattr(
            documents_read, "authorize_persisted_document_owner", AsyncMock()
        )
        response = await documents_read.get_node_image(
            doc_id, node_id, session=session, user={}
        )
        assert response.body == b"current-run-bytes"


@pytest.mark.asyncio
async def test_current_image_lookup_does_not_fall_back_without_pointer_when_runs_exist(
    session_factory,
) -> None:
    doc_id, run_id, node_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [run_id])
        image_repo = DocumentImageRepository(session)
        await image_repo.save_for_document(
            doc_id, [_figure_document(node_id, title="Legacy", image=b"legacy-bytes").nodes[0]]
        )

        with pytest.raises(ValueError, match="no current-run pointer"):
            await image_repo.find_current_by_node_id(doc_id, node_id)


@pytest.mark.asyncio
async def test_current_image_lookup_fails_closed_for_pointer_without_artifact(session_factory) -> None:
    doc_id, run_id, node_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [run_id])
        image_repo = DocumentImageRepository(session)
        await image_repo.save_for_document(
            doc_id, [_figure_document(node_id, title="Legacy", image=b"legacy-bytes").nodes[0]]
        )
        run = await session.get(DocumentProcessingRunRow, run_id)
        assert run is not None
        run.status = "published"
        session.add(DocumentCurrentRunRow(document_id=doc_id, processing_run_id=run_id))
        await session.flush()

        with pytest.raises(ValueError, match="no selected artifact"):
            await image_repo.find_current_by_node_id(doc_id, node_id)


@pytest.mark.asyncio
async def test_current_image_lookup_uses_legacy_image_without_run_history(session_factory) -> None:
    doc_id, node_id = uuid.uuid4(), uuid.uuid4()

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [])
        image_repo = DocumentImageRepository(session)
        await image_repo.save_for_document(
            doc_id, [_figure_document(node_id, title="Legacy", image=b"legacy-bytes").nodes[0]]
        )

        image = await image_repo.find_current_by_node_id(doc_id, node_id)
        assert image is not None
        assert image.image_data == b"legacy-bytes"
        assert image.processing_run_id is None
        assert image.source_snapshot_id is None


@pytest.mark.asyncio
async def test_book_asset_resolves_by_exact_snapshot_and_content_digest(session_factory) -> None:
    from PIL import Image

    doc_id, run_one, run_two, node_id = (uuid.uuid4() for _ in range(4))
    first_buffer, second_buffer = io.BytesIO(), io.BytesIO()
    Image.new("RGB", (2, 2), (255, 0, 0)).save(first_buffer, format="PNG")
    Image.new("RGB", (2, 2), (0, 0, 255)).save(second_buffer, format="PNG")
    first_bytes, second_bytes = first_buffer.getvalue(), second_buffer.getvalue()

    async with session_factory() as session:
        await _seed_document_and_runs(session, doc_id, [run_one, run_two])
        document_repo = DocumentRepository(session)
        image_repo = DocumentImageRepository(session)
        first_document = _figure_document(node_id, title="First", image=first_bytes)
        second_document = _figure_document(node_id, title="Second", image=second_bytes)
        first_snapshot = await document_repo.stage_source_snapshot(
            doc_id, run_one, first_document, source_archive_id="first-archive", source_type="pdf"
        )
        second_snapshot = await document_repo.stage_source_snapshot(
            doc_id, run_two, second_document, source_archive_id="second-archive", source_type="pdf"
        )
        await image_repo.save_for_snapshot(doc_id, run_one, first_snapshot.id, first_document.nodes)
        await image_repo.save_for_snapshot(doc_id, run_two, second_snapshot.id, second_document.nodes)

        digest = hashlib.sha256(first_bytes).hexdigest()
        asset = BookAssetReference(
            asset_id=f"sha256:{digest}",
            source_node_id=node_id,
            source_snapshot_id=first_snapshot.id,
            content_sha256=digest,
            status=AssetReferenceStatus.AVAILABLE,
        )
        resolved = await image_repo.resolve_book_asset(doc_id, asset)
        assert resolved.image_data == first_bytes
        assert resolved.source_snapshot_id == first_snapshot.id

        wrong_digest = hashlib.sha256(b"not-the-stored-image").hexdigest()
        with pytest.raises(ValueError, match="do not match"):
            await image_repo.resolve_book_asset(
                doc_id,
                asset.model_copy(
                    update={
                        "asset_id": f"sha256:{wrong_digest}",
                        "content_sha256": wrong_digest,
                    }
                ),
            )


@pytest.mark.asyncio
async def test_image_route_authorizes_document_before_resolving_storage(monkeypatch) -> None:
    from fastapi import HTTPException

    from learning_platform.api.routes import documents_read

    doc_id, node_id = uuid.uuid4(), uuid.uuid4()
    authorize = AsyncMock(side_effect=HTTPException(status_code=403, detail="Forbidden"))
    storage_lookup = AsyncMock()
    monkeypatch.setattr(documents_read, "authorize_persisted_document_owner", authorize)
    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.document_image."
        "DocumentImageRepository.find_current_by_node_id",
        storage_lookup,
    )

    with pytest.raises(HTTPException) as error:
        await documents_read.get_node_image(doc_id, node_id, session=object(), user={})

    assert error.value.status_code == 403
    authorize.assert_awaited_once()
    storage_lookup.assert_not_awaited()
