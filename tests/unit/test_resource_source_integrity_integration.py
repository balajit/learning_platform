"""Database-backed Resource verified-source extraction/attachment integration."""

from __future__ import annotations

import hashlib
import json
import statistics
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


def _resource_pdf(text: str, image_level: int) -> bytes:
    import pymupdf

    document = pymupdf.open()
    page = document.new_page(width=612, height=792)
    page.insert_text((72, 78), "Chapter 1: Verified Source", fontsize=20)
    page.insert_textbox(
        pymupdf.Rect(72, 120, 520, 330),
        text,
        fontsize=12,
        lineheight=1.4,
    )
    pixmap = pymupdf.Pixmap(
        pymupdf.csRGB, pymupdf.IRect(0, 0, 32, 32), False
    )
    pixmap.clear_with(image_level)
    page.insert_image(pymupdf.Rect(72, 390, 232, 550), pixmap=pixmap)
    payload = document.tobytes()
    document.close()
    return payload


@pytest.mark.asyncio
async def test_resource_pipeline_extracts_and_attaches_only_verified_pdf_bytes(
    tmp_path, monkeypatch
):
    """Exercise real PyMuPDF extraction and real DB-backed Resource attachment."""
    import builtins
    import io

    import pymupdf

    from learning_platform.core.source_identity import document_id_for_path
    from learning_platform.infrastructure.persistence.models import Base
    from learning_platform.infrastructure.persistence.models.document import (
        CanonicalDocumentRow,
    )
    from learning_platform.infrastructure.persistence.models.document_image import (
        DocumentImageRow,
    )
    from learning_platform.infrastructure.persistence.models.document_process import (
        DocumentProcessRow,
    )
    from learning_platform.infrastructure.persistence.models.document_units import (
        DocumentPageRow,
    )
    from learning_platform.infrastructure.persistence.models.learning_resource import (
        LearningResourceRow,
        ResourceRevisionRow,
        ResourceSourceUploadRow,
    )
    from learning_platform.infrastructure.persistence.models.organization import (
        OrganizationRow,
    )
    from learning_platform.infrastructure.persistence.models.principal import PrincipalRow
    from learning_platform.infrastructure.persistence.models.processing_run import (
        CanonicalSourceSnapshotRow,
        DocumentCurrentRunRow,
        DocumentProcessingRunRow,
    )
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.learning_resource import (
        LearningResourceRepository,
    )
    from learning_platform.pipeline.document import runner, structure
    from learning_platform.pipeline.document.models import Block, BlockKind
    from learning_platform.pipeline.pagewise import deep_capture, worker

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")

    @event.listens_for(engine.sync_engine, "connect")
    def _enable_foreign_keys(connection, _record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )

    logical_source = (tmp_path / "resource-source.pdf").resolve()
    original = _resource_pdf(
        "This verified lesson explains canonical source evidence. "
        "It describes extraction, provenance, and durable learning content. "
        "The same source bytes must be used for every downstream PDF reader.",
        32,
    )
    replacement = _resource_pdf(
        "REPLACEMENT SOURCE MUST NEVER BE EXTRACTED OR ATTACHED. "
        "This text belongs to a different PDF and must not appear in the snapshot.",
        224,
    )
    logical_source.write_bytes(original)
    expected_sha256 = hashlib.sha256(original).hexdigest()

    organization_id = uuid4()
    principal_id = uuid4()
    receipt_id = uuid4()
    document_id = document_id_for_path(str(logical_source))
    owner_sub = "resource-integrity-test-actor"

    try:
        async with session_factory() as session:
            session.add_all(
                [
                    OrganizationRow(
                        id=organization_id,
                        slug=f"resource-integrity-{organization_id.hex[:10]}",
                        name="Resource Integrity Test",
                        status="active",
                    ),
                    PrincipalRow(id=principal_id, status="active"),
                    CanonicalDocumentRow(
                        id=document_id,
                        source=str(logical_source),
                        title=logical_source.name,
                        owner_sub=owner_sub,
                        metadata_json={},
                        nodes_json=[],
                    ),
                ]
            )
            await session.flush()

            resources = LearningResourceRepository(session)
            resource = await resources.create(
                owner_sub=owner_sub,
                title="Verified-source integration resource",
                organization_id=organization_id,
                created_by_principal_id=principal_id,
            )
            resource_id = resource.id
            await resources.attach_document_for_organization(
                resource_id, organization_id, document_id
            )

            session.add(
                ResourceSourceUploadRow(
                    id=receipt_id,
                    resource_id=resource_id,
                    organization_id=organization_id,
                    document_id=document_id,
                    upload_id=uuid4(),
                    idempotency_key_sha256="1" * 64,
                    content_sha256=expected_sha256,
                    filename=logical_source.name,
                    media_type="application/pdf",
                    created_by_principal_id=principal_id,
                )
            )
            await session.flush()

            request_fingerprint = hashlib.sha256(
                json.dumps(
                    {
                        "operation": "initial_process",
                        "document_id": str(document_id),
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                ).encode("utf-8")
            ).hexdigest()
            process = await DocumentProcessRepository(session).create_entry(
                source=str(logical_source),
                abs_path=str(logical_source),
                document_id=document_id,
                resource_id=resource_id,
                organization_id=organization_id,
                resource_operation="initial_process",
                idempotency_key_sha256="2" * 64,
                request_fingerprint_sha256=request_fingerprint,
                provenance_json={
                    "operation_type": "learning_resource",
                    "resource_operation": "initial_process",
                    "resource_id": str(resource_id),
                    "organization_id": str(organization_id),
                    "initiating_principal_id": str(principal_id),
                    "initiating_issuer": "https://identity.example.test",
                    "initiating_subject": owner_sub,
                    "source_integrity": {
                        "policy": "receipt_sha256",
                        "receipt_id": str(receipt_id),
                        "expected_sha256": expected_sha256,
                    },
                },
            )
            await DocumentProcessRepository(session).mark_processing(process)
            process_id = process.id
            run_id = process.processing_run_id
            assert run_id is not None
            await session.commit()

        real_prescan = worker.prescan_and_plan
        prescan_observation = {}

        async def _prescan_then_replace(session, process_id, execution_path, **kwargs):
            assert Path(execution_path).read_bytes() == original
            prescan_observation["execution_path"] = str(
                Path(execution_path).resolve()
            )
            units = await real_prescan(
                session, process_id, execution_path, **kwargs
            )
            prescan_observation["unit_count"] = len(units)
            # The logical path changes after verification and after real prescan.
            logical_source.write_bytes(replacement)
            return units

        monkeypatch.setattr(worker, "prescan_and_plan", _prescan_then_replace)

        # Observe every PyMuPDF open that names a source file. The Resource
        # runner may open the verified execution copy repeatedly, but it must
        # never reopen the mutable logical source or any other PDF path.
        opened_pdf_paths = []
        real_pymupdf_open = pymupdf.open

        def _recording_pymupdf_open(*args, **kwargs):
            filename = args[0] if args else kwargs.get("filename")
            if isinstance(filename, (str, Path)):
                opened_pdf_paths.append(str(Path(filename).resolve()))
            return real_pymupdf_open(*args, **kwargs)

        monkeypatch.setattr(pymupdf, "open", _recording_pymupdf_open)

        # Also observe Python-level reads of PDF paths (for example the
        # archive source digest), not just PyMuPDF opens. The one permitted
        # read of the logical source is the initial receipt-verification copy.
        python_pdf_read_paths = []
        real_builtin_open = builtins.open
        real_io_open = io.open

        def _record_python_pdf_read(real_open):
            def _open(file, *args, **kwargs):
                mode = args[0] if args else kwargs.get("mode", "r")
                if (
                    isinstance(file, (str, Path))
                    and str(file).lower().endswith(".pdf")
                    and "r" in mode
                    and not any(flag in mode for flag in ("w", "a", "x"))
                ):
                    python_pdf_read_paths.append(str(Path(file).resolve()))
                return real_open(file, *args, **kwargs)

            return _open

        monkeypatch.setattr(
            builtins, "open", _record_python_pdf_read(real_builtin_open)
        )
        monkeypatch.setattr(io, "open", _record_python_pdf_read(real_io_open))

        # extract_page_layout is the alternate single-document extraction
        # entry point. Resource jobs must stay on the run-scoped pagewise path,
        # where the verified execution copy is propagated explicitly.
        alternate_reader_calls = []

        def _unexpected_alternate_reader(*args, **kwargs):
            alternate_reader_calls.append((args, kwargs))
            raise AssertionError(
                "Resource run_pipeline must not invoke extract_page_layout"
            )

        monkeypatch.setattr(runner, "extract_page_layout", _unexpected_alternate_reader)

        # deep_capture is a separate legacy/optional pipeline reader. Make
        # accidental invocation observable even if its caller catches errors.
        deep_capture_calls = []

        async def _unexpected_deep_capture(*args, **kwargs):
            deep_capture_calls.append((args, kwargs))
            raise AssertionError(
                "Resource run_pipeline must not invoke deep_capture_unit"
            )

        monkeypatch.setattr(
            deep_capture, "deep_capture_unit", _unexpected_deep_capture
        )

        deep_capture_batch_calls = []

        def _unexpected_deep_capture_batch(*args, **kwargs):
            deep_capture_batch_calls.append((args, kwargs))
            raise AssertionError(
                "Resource run_pipeline must not invoke deep_capture._run_batch"
            )

        monkeypatch.setattr(
            deep_capture, "_run_batch", _unexpected_deep_capture_batch
        )

        legacy_reader_calls = []

        async def _unexpected_legacy_scan(*args, **kwargs):
            legacy_reader_calls.append(("scan_unit_pages", args, kwargs))
            raise AssertionError(
                "Resource run_pipeline must not invoke the legacy scan_unit_pages path"
            )

        def _unexpected_legacy_extract(*args, **kwargs):
            legacy_reader_calls.append(("_extract_unit_nodes", args, kwargs))
            raise AssertionError(
                "Resource run_pipeline must not invoke the legacy _extract_unit_nodes path"
            )

        monkeypatch.setattr(worker, "scan_unit_pages", _unexpected_legacy_scan)
        monkeypatch.setattr(worker, "_extract_unit_nodes", _unexpected_legacy_extract)

        real_process_unit_pages = runner._process_unit_pages
        extraction_observation = {}

        async def _extract_and_add_image_node(
            session, page_repo, process_id, unit, execution_path, **kwargs
        ):
            layouts = await real_process_unit_pages(
                session,
                page_repo,
                process_id,
                unit,
                execution_path,
                **kwargs,
            )
            assert layouts
            extracted_text = " ".join(
                span.text
                for layout in layouts
                for column in layout.columns
                for block in column.blocks
                for line in block.lines
                for span in line.spans
            )
            extraction_observation["text"] = extracted_text
            assert "verified lesson" in extracted_text.lower()
            assert "replacement source" not in extracted_text.lower()

            # Ensure the actual attachment's figure-image reader is exercised
            # against the PDF's real embedded image and its verified execution copy.
            layout = layouts[0]
            assert layout.columns
            image_bbox = (72, 390, 232, 550)
            has_image_figure = any(
                block.kind == BlockKind.FIGURE
                and block.art_image
                and block.bbox[0] <= image_bbox[0]
                and block.bbox[1] <= image_bbox[1]
                and block.bbox[2] >= image_bbox[2]
                and block.bbox[3] >= image_bbox[3]
                for column in layout.columns
                for block in column.blocks
            )
            if not has_image_figure:
                layout.columns[0].blocks.append(
                    Block(
                        kind=BlockKind.FIGURE,
                        bbox=image_bbox,
                        art_image=True,
                    )
                )
            return layouts

        monkeypatch.setattr(
            runner, "_process_unit_pages", _extract_and_add_image_node
        )

        result = await runner.run_pipeline(
            process_id, str(logical_source), session_factory
        )

        assert prescan_observation["unit_count"] >= 1
        assert opened_pdf_paths, "Resource processing did not exercise observable PDF readers"
        assert set(opened_pdf_paths) == {prescan_observation["execution_path"]}, (
            "A Resource PDF reader opened a path other than the verified execution copy: "
            f"{opened_pdf_paths!r}"
        )
        logical_path = str(logical_source.resolve())
        execution_path = prescan_observation["execution_path"]
        assert python_pdf_read_paths.count(logical_path) == 1, (
            "The mutable logical PDF must be read exactly once for receipt verification, "
            f"not by downstream readers: {python_pdf_read_paths!r}"
        )
        assert set(python_pdf_read_paths) <= {logical_path, execution_path}, (
            "A Python-level PDF reader opened an unexpected source path: "
            f"{python_pdf_read_paths!r}"
        )
        assert execution_path in python_pdf_read_paths, (
            "Expected archive source-digest reading from the verified execution copy"
        )
        assert not alternate_reader_calls, (
            "The Resource run_pipeline path unexpectedly invoked extract_page_layout"
        )
        assert not deep_capture_calls, (
            "The Resource run_pipeline path unexpectedly invoked deep_capture_unit"
        )
        assert not deep_capture_batch_calls, (
            "The Resource run_pipeline path unexpectedly invoked deep_capture._run_batch"
        )
        assert not legacy_reader_calls, (
            "The Resource run_pipeline path unexpectedly invoked a legacy pagewise reader: "
            f"{legacy_reader_calls!r}"
        )
        assert result["units_total"] >= 1
        assert result["units_failed"] == 0
        assert result["attached"] == 1
        assert logical_source.read_bytes() == replacement
        assert "verified lesson" in extraction_observation["text"].lower()
        assert "replacement source" not in extraction_observation["text"].lower()

        async with session_factory() as session:
            process = await session.get(DocumentProcessRow, process_id)
            run = await session.get(DocumentProcessingRunRow, run_id)
            resource = await session.get(LearningResourceRow, resource_id)
            pointer = await session.get(DocumentCurrentRunRow, document_id)
            snapshot = await session.scalar(
                select(CanonicalSourceSnapshotRow).where(
                    CanonicalSourceSnapshotRow.document_id == document_id,
                    CanonicalSourceSnapshotRow.processing_run_id == run_id,
                )
            )
            revision = await session.scalar(
                select(ResourceRevisionRow).where(
                    ResourceRevisionRow.resource_id == resource_id,
                    ResourceRevisionRow.processing_run_id == run_id,
                )
            )
            page_rows = list(
                (
                    await session.scalars(
                        select(DocumentPageRow).where(
                            DocumentPageRow.process_id == process_id
                        )
                    )
                ).all()
            )
            image_rows = list(
                (
                    await session.scalars(
                        select(DocumentImageRow).where(
                            DocumentImageRow.document_id == document_id,
                            DocumentImageRow.processing_run_id == run_id,
                        )
                    )
                ).all()
            )

            assert process is not None
            assert process.document_id == document_id
            assert process.abs_path == str(logical_source)
            assert process.resource_id == resource_id
            assert run is not None and run.status == "published"
            assert run.document_id == document_id
            assert resource is not None and resource.document_id == document_id
            assert pointer is not None and pointer.processing_run_id == run_id
            assert snapshot is not None
            assert snapshot.source == str(logical_source)
            assert snapshot.source_archive_id
            archive = structure.load_extraction_archive(
                structure._archive_path(str(logical_source), snapshot.source_archive_id)
            )
            assert archive.manifest.source_sha256 == expected_sha256
            assert revision is not None
            assert revision.canonical_source_snapshot_id == snapshot.id
            assert page_rows
            assert any(
                "verified lesson" in json.dumps(row.nodes_json).lower()
                for row in page_rows
            )
            assert all(
                "replacement source" not in json.dumps(row.nodes_json).lower()
                for row in page_rows
            )

            extraction_binding = snapshot.metadata_json["extraction"]
            assert extraction_binding["source_sha256"] == expected_sha256
            assert extraction_binding["source_sha256"] != hashlib.sha256(
                replacement
            ).hexdigest()
            assert image_rows
            for image_row in image_rows:
                assert image_row.source_snapshot_id == snapshot.id
                rendered = pymupdf.Pixmap(bytes(image_row.image_data))
                channel_mean = statistics.mean(rendered.samples)
                assert channel_mean < 120, (
                    "Persisted figure pixels came from the replacement PDF, "
                    "not the verified execution copy"
                )
    finally:
        await engine.dispose()
