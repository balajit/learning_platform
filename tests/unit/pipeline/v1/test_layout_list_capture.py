"""P1–P2 tests for immutable PyMuPDF layout-list evidence capture."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf

from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.admission.source_admission import AdmittedSource
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.contracts import CaptureProfile
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.document_session import (
    IsolatedDocumentCapture,
    PyMuPDFDocumentSession,
    _capture_layout_lists,
)
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationResolver,
    build_source_observation_index,
)


def _limits() -> ProcessingLimits:
    return ProcessingLimits(
        max_source_bytes=1_000_000,
        max_pages=5,
        max_text_bytes=100_000,
        max_drawings_per_page=100,
        max_image_bytes=100_000,
        max_image_width=2_000,
        max_image_height=2_000,
        max_image_pixels=4_000_000,
        max_page_seconds=30.0,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=60.0,
        max_document_worker_rss_bytes=1_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=5_000_000,
        max_retries=0,
        page_chunk_size=1,
    )


def _make_pdf(path: Path) -> None:
    document = pymupdf.open()
    page = document.new_page(width=300, height=400)
    page.insert_text((40, 60), "A source list item")
    document.save(path)
    document.close()


def _fake_to_chunks(_document: Any, **kwargs: Any) -> "_FakeChunkedDocument":
    assert kwargs == {"use_ocr": False}
    return _FakeChunkedDocument()


class _FakeChunkedDocument:
    diagnostics = {"chunk_count": 1, "page_count": 1}

    def to_dicts(self, *, include_tagged: bool = True) -> list[dict[str, Any]]:
        assert include_tagged is False
        return [
            {
                "id": "c0",
                "text": "THIS CHUNK TEXT MUST NOT BE ARCHIVED HERE",
                "metadata": {
                    "page_start": 1,
                    "page_end": 1,
                    "bboxes": [[1, 30.0, 40.0, 180.0, 55.0]],
                    "types": ["list"],
                    "element_ids": ["p1.b0"],
                    "lists": [
                        {
                            "items": [
                                {
                                    "text": "A source list item",
                                    "page": 1,
                                    "bbox": [30.0, 40.0, 180.0, 55.0],
                                }
                            ],
                            "bboxes": [[1, 30.0, 40.0, 180.0, 55.0]],
                        }
                    ],
                },
            }
        ]


def test_document_session_captures_only_layout_list_metadata(monkeypatch, tmp_path) -> None:
    source_path = tmp_path / "layout-list.pdf"
    _make_pdf(source_path)
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "staging",
        limits=_limits(),
    )
    monkeypatch.setattr(
        pymupdf.Document,
        "to_chunks",
        _fake_to_chunks,
        raising=False,
    )
    profile = create_pymupdf_capture_profile(_limits())

    with PyMuPDFDocumentSession(admitted, profile) as session:
        observations, _native_objects, facets = session.capture_document_facts()

    assert observations["layout_lists"] == [
        {
            "provider_chunk_id": "c0",
            "page_start": 1,
            "page_end": 1,
            "bboxes": [[1, 30.0, 40.0, 180.0, 55.0]],
            "types": ["list"],
            "element_ids": ["p1.b0"],
            "lists": [
                {
                    "items": [
                        {
                            "text": "A source list item",
                            "page": 1,
                            "bbox": [30.0, 40.0, 180.0, 55.0],
                        }
                    ],
                    "bboxes": [[1, 30.0, 40.0, 180.0, 55.0]],
                }
            ],
        }
    ]
    assert "THIS CHUNK TEXT MUST NOT BE ARCHIVED HERE" not in str(observations)
    assert {item.facet: item.status for item in facets}["layout_lists"] == "observed"


def test_layout_list_metadata_is_sealed_and_reverse_resolvable(monkeypatch, tmp_path) -> None:
    source_path = tmp_path / "layout-list-archive.pdf"
    _make_pdf(source_path)
    admitted = admit_source(
        source_path,
        staging_directory=tmp_path / "staging",
        limits=_limits(),
    )
    monkeypatch.setattr(
        pymupdf.Document,
        "to_chunks",
        _fake_to_chunks,
        raising=False,
    )

    def capture_document_in_process(
        source: AdmittedSource,
        profile: CaptureProfile,
        *,
        max_result_bytes: int | None = None,
    ) -> IsolatedDocumentCapture:
        with PyMuPDFDocumentSession(source, profile) as session:
            observations, native_objects, facets = session.capture_document_facts()
            return IsolatedDocumentCapture(
                page_count=session.page_count,
                document_id=session.document_id,
                source_name=session.source_name,
                observations=observations,
                native_objects=native_objects,
                facets=facets,
            )

    monkeypatch.setattr(
        "learning_platform.pipeline.v1.capture.coordinator.capture_document_isolated",
        capture_document_in_process,
    )
    profile = create_pymupdf_capture_profile(_limits())
    result = capture_pdf_to_archive(
        admitted,
        profile=profile,
        archive_directory=tmp_path / "archive",
    )
    loaded = load_capture_archive(result.archive_path)

    assert loaded.evidence.document_observations[0]["layout_lists"][0]["lists"][0]["items"][0]["text"] == (
        "A source list item"
    )
    index = build_source_observation_index(loaded)
    coverage = next(
        item for item in index.coverage
        if item.scope_kind == "document" and item.facet_name == "layout_lists"
    )
    assert coverage.status == "observed"
    entry = next(
        item for item in index.entries
        if item.reference_kind == "facet_collection" and item.facet_name == "layout_lists"
    )
    resolved = SourceObservationResolver().resolve_entry(loaded, index, entry)
    assert resolved[0] == loaded.evidence.document_observations[0]["layout_lists"]
    assert profile.profile_version == "6"
    assert loaded.manifest.profile.profile_version == profile.profile_version
    assert "Document.to_chunks(use_ocr=False) -> Chunk.metadata.lists/types" in (
        loaded.manifest.profile.api_calls
    )
    assert "Page.get_drawings(extended=True)" in loaded.manifest.profile.api_calls
    assert "Page.get_bboxlog(layers=True)" in loaded.manifest.profile.api_calls


class _NoListChunkedDocument:
    diagnostics = {"chunk_count": 1, "page_count": 1}

    def to_dicts(self, *, include_tagged: bool = True) -> list[dict[str, Any]]:
        assert include_tagged is False
        return [{"id": "c0", "metadata": {"types": ["paragraph"], "lists": []}}]


class _IncompleteListChunkedDocument:
    diagnostics = {"chunk_count": 1, "page_count": 1}

    def to_dicts(self, *, include_tagged: bool = True) -> list[dict[str, Any]]:
        assert include_tagged is False
        return [{"id": "c0", "metadata": {"types": ["list"], "lists": "malformed"}}]


class _BrokenChunkedDocument:
    def to_dicts(self, *, include_tagged: bool = True) -> list[dict[str, Any]]:
        raise RuntimeError("simulated layout metadata failure")


def test_layout_list_capture_distinguishes_successful_absence_and_unsupported() -> None:
    records, _diagnostics, outcome = _capture_layout_lists(
        type("DocumentWithoutToChunks", (), {})()
    )
    assert records == []
    assert outcome.status == "unsupported"

    class DocumentWithNoLists:
        def to_chunks(self, **kwargs: Any) -> _NoListChunkedDocument:
            assert kwargs == {"use_ocr": False}
            return _NoListChunkedDocument()

    records, _diagnostics, outcome = _capture_layout_lists(DocumentWithNoLists())
    assert records == []
    assert outcome.status == "checked_absent"


def test_layout_list_capture_preserves_partial_and_failed_outcomes() -> None:
    class DocumentWithIncompleteLists:
        def to_chunks(self, **kwargs: Any) -> _IncompleteListChunkedDocument:
            assert kwargs == {"use_ocr": False}
            return _IncompleteListChunkedDocument()

    records, _diagnostics, outcome = _capture_layout_lists(DocumentWithIncompleteLists())
    assert records == [
        {
            "provider_chunk_id": "c0",
            "page_start": None,
            "page_end": None,
            "bboxes": [],
            "types": ["list"],
            "element_ids": [],
            "lists": [],
        }
    ]
    assert outcome.status == "partial"

    class DocumentWithBrokenLists:
        def to_chunks(self, **kwargs: Any) -> _BrokenChunkedDocument:
            assert kwargs == {"use_ocr": False}
            return _BrokenChunkedDocument()

    records, diagnostics, outcome = _capture_layout_lists(DocumentWithBrokenLists())
    assert records == []
    assert diagnostics == {"error_type": "RuntimeError"}
    assert outcome.status == "capture_failed"
