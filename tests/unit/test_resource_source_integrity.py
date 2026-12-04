"""Boundary tests for Resource verified-source processing paths."""

from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from learning_platform.pipeline.document import runner, structure
from learning_platform.pipeline.pagewise import images


def test_archive_binding_reads_verified_copy_after_logical_source_replacement(tmp_path):
    logical_source = tmp_path / "logical.pdf"
    execution_source = tmp_path / "execution.pdf"
    original = b"%PDF-1.7\nverified bytes"
    replacement = b"%PDF-1.7\nreplacement bytes"
    logical_source.write_bytes(original)
    execution_source.write_bytes(original)
    logical_source.write_bytes(replacement)

    binding, _archive = structure._archive_binding(
        str(logical_source),
        uuid4(),
        [],
        [],
        source_read_path=str(execution_source),
    )

    assert binding is not None
    assert binding.source_sha256 == hashlib.sha256(original).hexdigest()
    assert binding.source_sha256 != hashlib.sha256(replacement).hexdigest()


@pytest.mark.asyncio
async def test_resource_attachment_requires_verified_execution_path(tmp_path):
    with pytest.raises(ValueError, match="requires a verified source read path"):
        await structure.attach_resource(
            object(),
            uuid4(),
            uuid4(),
            [],
            str(tmp_path / "logical.pdf"),
            source_read_path=None,
        )


@pytest.mark.parametrize("execution_path", ["missing.pdf", "directory"])
@pytest.mark.asyncio
async def test_resource_attachment_rejects_invalid_verified_execution_path(
    tmp_path, execution_path
):
    path = tmp_path / execution_path
    if execution_path == "directory":
        path.mkdir()
    with pytest.raises(ValueError, match="requires a verified source read path"):
        await structure.attach_resource(
            object(),
            uuid4(),
            uuid4(),
            [],
            str(tmp_path / "logical.pdf"),
            source_read_path=str(path),
        )


@pytest.mark.asyncio
async def test_pipeline_outer_cleanup_preserves_processing_exception(monkeypatch):
    async def _fail_impl(*_args, private_copy_holder, **_kwargs):
        private_copy_holder["path"] = "/private/verified-copy.pdf"
        raise RuntimeError("primary processing failure")

    cleaned = []

    def _cleanup(path):
        cleaned.append(path)

    monkeypatch.setattr(runner, "_run_pipeline_impl", _fail_impl)
    monkeypatch.setattr(runner, "_cleanup_private_copy", _cleanup)

    with pytest.raises(RuntimeError, match="primary processing failure"):
        await runner.run_pipeline(uuid4(), "/logical/source.pdf", object())

    assert cleaned == ["/private/verified-copy.pdf"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "failure_message",
    [
        "source copy creation failed",
        "source read failed",
        "source write failed",
        "digest mismatch",
        "prescan failed",
        "page processing failed",
        "attachment failed",
        "commit failed",
    ],
)
async def test_runner_preserves_primary_failure_at_each_processing_boundary(
    tmp_path, monkeypatch, failure_message
):
    private_copy = tmp_path / "private-copy.pdf"

    async def _fail_impl(*_args, private_copy_holder, **_kwargs):
        private_copy.write_bytes(b"verified execution bytes")
        private_copy_holder["path"] = str(private_copy)
        raise RuntimeError(failure_message)

    monkeypatch.setattr(runner, "_run_pipeline_impl", _fail_impl)

    with pytest.raises(RuntimeError, match=failure_message):
        await runner.run_pipeline(uuid4(), "/logical/source.pdf", object())

    assert not private_copy.exists()


@pytest.mark.asyncio
async def test_cleanup_failure_does_not_replace_primary_runner_failure(
    tmp_path, monkeypatch
):
    private_copy = tmp_path / "private-copy.pdf"

    async def _fail_impl(*_args, private_copy_holder, **_kwargs):
        private_copy.write_bytes(b"verified execution bytes")
        private_copy_holder["path"] = str(private_copy)
        raise RuntimeError("primary runner failure")

    def _fail_unlink(_path):
        raise OSError("cleanup unavailable")

    monkeypatch.setattr(runner, "_run_pipeline_impl", _fail_impl)
    monkeypatch.setattr(runner.os, "unlink", _fail_unlink)

    with pytest.raises(RuntimeError, match="primary runner failure"):
        await runner.run_pipeline(uuid4(), "/logical/source.pdf", object())


def test_private_copy_cleanup_failure_is_logged_and_suppressed(tmp_path, monkeypatch, caplog):
    private_copy = tmp_path / "private-copy.pdf"
    private_copy.write_bytes(b"private")

    def _fail_unlink(_path):
        raise OSError("cleanup unavailable")

    monkeypatch.setattr(runner.os, "unlink", _fail_unlink)
    runner._cleanup_private_copy(str(private_copy))

    assert "Unable to remove private Resource processing copy" in caplog.text


@pytest.mark.asyncio
async def test_figure_image_reader_uses_verified_execution_copy(tmp_path, monkeypatch):
    import pymupdf

    logical_source = tmp_path / "logical.pdf"
    execution_source = tmp_path / "execution.pdf"
    replacement_source = tmp_path / "replacement.pdf"
    for path, color in (
        (execution_source, 64),
        (replacement_source, 192),
    ):
        document = pymupdf.open()
        page = document.new_page()
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8), False)
        pixmap.clear_with(color)
        page.insert_image(pymupdf.Rect(10, 10, 30, 30), pixmap=pixmap)
        document.save(path)
        document.close()
    logical_source.write_bytes(execution_source.read_bytes())
    logical_source.write_bytes(replacement_source.read_bytes())

    class _FigureNode:
        def __init__(self):
            self.bbox = SimpleNamespace(x=10, y=10, width=20, height=20)
            self.page = 1
            self.content = SimpleNamespace(image_base64=None, format=None)

        @classmethod
        def model_validate(cls, _entry):
            return cls()

    class _ImageRepository:
        def __init__(self, _session):
            pass

        async def save_for_snapshot(self, *_args):
            return 1

    opened = []
    original_open = pymupdf.open

    def _open(path=None, *args, **kwargs):
        if path is not None:
            opened.append(str(path))
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(pymupdf, "open", _open)
    monkeypatch.setattr("learning_platform.models.document.DocumentNode", _FigureNode)
    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.document_image.DocumentImageRepository",
        _ImageRepository,
    )

    result = await images.persist_figure_images(
        object(),
        uuid4(),
        str(execution_source),
        [SimpleNamespace(nodes_json=[{"content": {"type": "figure"}}])],
        processing_run_id=uuid4(),
        source_snapshot_id=uuid4(),
        strict_source_reads=True,
    )

    assert result == 1
    assert str(execution_source) in opened
    assert str(logical_source) not in opened


@pytest.mark.asyncio
async def test_resource_pipeline_keeps_verified_copy_after_logical_source_mutation(
    tmp_path, monkeypatch
):
    import pymupdf

    logical_source = tmp_path / "logical.pdf"
    original_source = tmp_path / "original.pdf"
    def _pdf_bytes(text: str) -> bytes:
        document = pymupdf.open()
        page = document.new_page()
        page.insert_text((72, 72), text)
        payload = document.tobytes()
        document.close()
        return payload

    original = _pdf_bytes("verified-resource-source")
    replacement = _pdf_bytes("mutated-logical-source")
    original_source.write_bytes(original)
    logical_source.write_bytes(original)

    resource_id = uuid4()
    organization_id = uuid4()
    document_id = uuid4()
    process_id = uuid4()
    run_id = uuid4()
    receipt_id = uuid4()

    process = SimpleNamespace(
        id=process_id,
        abs_path=str(logical_source),
        document_id=document_id,
        processing_run_id=run_id,
        resource_id=resource_id,
        organization_id=organization_id,
        resource_operation="initial_process",
        idempotency_key_sha256="1" * 64,
        request_fingerprint_sha256="2" * 64,
    )
    run = SimpleNamespace(
        document_id=document_id,
        provenance_json={
            "operation_type": "learning_resource",
            "document_process_id": str(process_id),
            "resource_id": str(resource_id),
            "organization_id": str(organization_id),
            "resource_operation": "initial_process",
            "source_integrity": {
                "policy": "receipt_sha256",
                "receipt_id": str(receipt_id),
                "expected_sha256": hashlib.sha256(original).hexdigest(),
            },
        },
    )
    receipt = SimpleNamespace(
        id=receipt_id,
        resource_id=resource_id,
        organization_id=organization_id,
        document_id=document_id,
        content_sha256=hashlib.sha256(original).hexdigest(),
    )

    class _Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def get(self, model, key):
            name = model.__name__
            if name == "DocumentProcessRow":
                return process
            if name == "DocumentProcessingRunRow":
                return run
            if name == "ResourceSourceUploadRow":
                return receipt
            return None

        async def commit(self):
            return None

    observed = {}

    async def _prescan(_session, _process_id, execution_path, **_kwargs):
        observed["execution_path"] = execution_path
        observed["bytes_before_mutation"] = Path(execution_path).read_bytes()
        logical_source.write_bytes(replacement)
        with pymupdf.open(execution_path) as document:
            observed["verified_page_count"] = document.page_count
        return []

    monkeypatch.setattr(runner, "prescan_and_plan", _prescan, raising=False)
    monkeypatch.setattr(
        "learning_platform.pipeline.pagewise.worker.prescan_and_plan", _prescan
    )

    result = await runner.run_pipeline(process_id, str(logical_source), _Session)

    assert result["units_total"] == 0
    assert observed["bytes_before_mutation"] == original
    assert logical_source.read_bytes() == replacement
    assert process.document_id == document_id
    assert process.abs_path == str(logical_source)
    assert run.document_id == document_id


@pytest.mark.asyncio
async def test_resource_multi_unit_orchestration_passes_execution_copy_to_readers_and_attachment(
    tmp_path, monkeypatch
):
    import pymupdf

    logical_source = tmp_path / "logical.pdf"
    original_document = pymupdf.open()
    original_document.new_page().insert_text((72, 72), "verified multi-unit source")
    original = original_document.tobytes()
    original_document.close()
    logical_source.write_bytes(original)
    replacement = tmp_path / "replacement.pdf"
    replacement_document = pymupdf.open()
    replacement_document.new_page().insert_text((72, 72), "mutated logical source")
    replacement.write_bytes(replacement_document.tobytes())
    replacement_document.close()

    resource_id = uuid4()
    organization_id = uuid4()
    document_id = uuid4()
    process_id = uuid4()
    run_id = uuid4()
    receipt_id = uuid4()
    process = SimpleNamespace(
        id=process_id,
        abs_path=str(logical_source),
        document_id=document_id,
        processing_run_id=run_id,
        resource_id=resource_id,
        organization_id=organization_id,
        resource_operation="initial_process",
        idempotency_key_sha256="1" * 64,
        request_fingerprint_sha256="2" * 64,
    )
    run = SimpleNamespace(
        document_id=document_id,
        provenance_json={
            "operation_type": "learning_resource",
            "document_process_id": str(process_id),
            "resource_id": str(resource_id),
            "organization_id": str(organization_id),
            "resource_operation": "initial_process",
            "source_integrity": {
                "policy": "receipt_sha256",
                "receipt_id": str(receipt_id),
                "expected_sha256": hashlib.sha256(original).hexdigest(),
            },
        },
    )
    receipt = SimpleNamespace(
        id=receipt_id,
        resource_id=resource_id,
        organization_id=organization_id,
        document_id=document_id,
        content_sha256=hashlib.sha256(original).hexdigest(),
    )

    class _Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def get(self, model, _key):
            name = model.__name__
            return {
                "DocumentProcessRow": process,
                "DocumentProcessingRunRow": run,
                "ResourceSourceUploadRow": receipt,
            }.get(name)

        async def commit(self):
            return None

    class _Unit:
        def __init__(self, seq):
            self.id = uuid4()
            self.seq = seq
            self.status = "pending"
            self.page_start = seq
            self.page_end = seq

    class _Pages:
        def __init__(self, _session):
            pass

    class _Statuses:
        def __init__(self, _session):
            pass

        async def set_status(self, *_args, **_kwargs):
            return None

    class _Units:
        def __init__(self, _session):
            pass

        async def mark_status(self, *_args, **_kwargs):
            return None

    units = [_Unit(1), _Unit(2)]
    observed = {"page_paths": [], "attachment_paths": []}

    async def _prescan(_session, _process_id, execution_path, **_kwargs):
        with pymupdf.open(execution_path) as document:
            assert document.page_count == 1
        logical_source.write_bytes(replacement.read_bytes())
        return units

    async def _process_pages(_session, _pages, _process_id, unit, execution_path, **_kwargs):
        observed["page_paths"].append(execution_path)
        with pymupdf.open(execution_path) as document:
            assert document[0].get_text().strip() == "verified multi-unit source"
        return [SimpleNamespace(page_no=unit.page_start, findings=[])]

    async def _attach(
        _session, _process_id, _document_id, _layouts, logical_path, **kwargs
    ):
        execution_path = kwargs["source_read_path"]
        observed["attachment_paths"].append((logical_path, execution_path))
        with pymupdf.open(execution_path) as document:
            assert document[0].get_text().strip() == "verified multi-unit source"
        return 1

    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.document_units.DocumentPageRepository",
        _Pages,
    )
    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.document_units.UnitStageStatusRepository",
        _Statuses,
    )
    monkeypatch.setattr(
        "learning_platform.infrastructure.persistence.repositories.document_units.DocumentUnitRepository",
        _Units,
    )
    monkeypatch.setattr("learning_platform.pipeline.pagewise.worker.prescan_and_plan", _prescan)
    monkeypatch.setattr(runner, "_process_unit_pages", _process_pages)
    monkeypatch.setattr("learning_platform.pipeline.document.structure.attach_resource", _attach)

    await runner.run_pipeline(process_id, str(logical_source), _Session)

    assert len(observed["page_paths"]) == 2
    assert len(observed["attachment_paths"]) == 1
    logical_path, execution_path = observed["attachment_paths"][0]
    assert logical_path == str(logical_source)
    assert execution_path != logical_path
    assert logical_source.read_bytes() == replacement.read_bytes()


def test_deep_capture_is_not_reachable_from_resource_runner_source():
    import inspect

    source = inspect.getsource(runner._run_pipeline_impl)
    assert "deep_capture" not in source


def test_verified_copy_creation_failure_propagates_without_copy(monkeypatch):
    def _fail_mkstemp(**_kwargs):
        raise OSError("mkstemp failed")

    monkeypatch.setattr(runner.tempfile, "mkstemp", _fail_mkstemp)
    with pytest.raises(OSError, match="mkstemp failed"):
        runner._create_verified_execution_copy("unused.pdf", "0" * 64)


def test_verified_copy_source_read_failure_cleans_partial_copy(tmp_path, monkeypatch):
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    created = {}

    real_open = Path.open

    class _BrokenReader:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _size=-1):
            raise OSError("source read failed")

    def _open(path, *args, **kwargs):
        if path == source:
            return _BrokenReader()
        return real_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", _open)
    with pytest.raises(OSError, match="source read failed"):
        runner._create_verified_execution_copy(
            str(source), hashlib.sha256(b"source").hexdigest(),
            private_copy_holder=created,
        )
    assert created["path"] is None


def test_verified_copy_destination_write_failure_cleans_partial_copy(
    tmp_path, monkeypatch
):
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    created = {}
    real_fdopen = runner.os.fdopen

    class _BrokenWriter:
        def __init__(self, wrapped):
            self.wrapped = wrapped

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            self.wrapped.close()
            return False

        def write(self, _chunk):
            raise OSError("destination write failed")

    monkeypatch.setattr(
        runner.os, "fdopen", lambda fd, mode: _BrokenWriter(real_fdopen(fd, mode))
    )
    with pytest.raises(OSError, match="destination write failed"):
        runner._create_verified_execution_copy(
            str(source), hashlib.sha256(b"source").hexdigest(),
            private_copy_holder=created,
        )
    assert created["path"] is None


def test_verified_copy_digest_failure_cleans_partial_copy(tmp_path, monkeypatch):
    source = tmp_path / "source.pdf"
    source.write_bytes(b"source")
    created = {}

    expected = hashlib.sha256(b"source").hexdigest()

    class _BrokenDigest:
        def update(self, _chunk):
            raise RuntimeError("digest update failed")

    monkeypatch.setattr(runner.hashlib, "sha256", lambda: _BrokenDigest())
    with pytest.raises(RuntimeError, match="digest update failed"):
        runner._create_verified_execution_copy(
            str(source), expected, private_copy_holder=created
        )
    assert created["path"] is None


def test_verified_copy_digest_mismatch_cleans_partial_copy(tmp_path):
    source = tmp_path / "source.pdf"
    source.write_bytes(b"actual source")
    created = {}
    with pytest.raises(ValueError, match="integrity verification failed"):
        runner._create_verified_execution_copy(
            str(source), "0" * 64, private_copy_holder=created
        )
    assert created["path"] is None
