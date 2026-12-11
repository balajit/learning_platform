"""Regression tests for the PyMuPDF extraction adapter's identity/archive contracts."""

from dataclasses import asdict
import json

from scripts import pymupdf_layout_wrapper_latest as adapter


def _raw_item(
    observation_id: str,
    *,
    bbox=(0.0, 0.0, 100.0, 100.0),
    api="page.find_tables",
    metadata=None,
):
    return adapter.RawItem(
        observation_id=observation_id,
        uuid=f"uuid-{observation_id}",
        source_identity=observation_id,
        pymupdf_api=api,
        pymupdf_type="table" if "cell" not in api else "table_cell",
        extraction_mode="native_table_finder",
        ocr_requested=False,
        ocr_provenance="native_only_api",
        observed_bbox=bbox,
        normalized_bbox=bbox,
        api_sequence=1,
        geometry_content_fingerprint="fingerprint",
        raw_metadata=metadata or {},
    )


def _extract_cells(cells, extracted):
    return adapter.PyMuPDFRawGridWrapper._extract_table_cells(
        cells_2d=cells,
        extract_2d=extracted,
        table_bbox=(0.0, 0.0, 100.0, 100.0),
        parent_table_obs_id="parent",
        cell_api="page.find_tables.table_cell",
        extraction_mode="native_table_finder",
        ocr_requested=False,
        ocr_provenance="native_only_api",
        document_version="a" * 64,
        pymupdf_version="test-version",
        page_num=1,
        source_prefix="table_finder:0",
        page_w=100.0,
        page_h=100.0,
        snap_tol=2.0,
        containment_eps=1e-4,
    )


def test_observation_ids_are_scoped_to_schema_pymupdf_and_document(monkeypatch):
    base = adapter.make_deterministic_ids("a" * 64, "1.0", 1, "block:0")
    other_pdf = adapter.make_deterministic_ids("b" * 64, "1.0", 1, "block:0")
    other_pymupdf = adapter.make_deterministic_ids("a" * 64, "2.0", 1, "block:0")
    monkeypatch.setattr(adapter, "SCHEMA_VERSION", "next-schema")
    other_schema = adapter.make_deterministic_ids("a" * 64, "1.0", 1, "block:0")

    assert len(base[0]) > 64
    assert len({base[0], other_pdf[0], other_pymupdf[0], other_schema[0]}) == 4
    assert len({base[1], other_pdf[1], other_pymupdf[1], other_schema[1]}) == 4


def test_json_safe_normalizes_py_objects_bytes_and_non_finite_numbers():
    value = adapter._json_safe(
        {"rect": (1, 2, 3, 4), "bytes": b"raw", "not_a_number": float("nan")}
    )

    assert value == {"rect": [1, 2, 3, 4], "bytes": "raw", "not_a_number": None}
    json.dumps(value, allow_nan=False)


def test_empty_extraction_row_is_reported_as_alignment_mismatch():
    cells, _spatial, status, warning, stats = _extract_cells(
        [[(1, 1, 40, 20), (40, 1, 80, 20)]],
        [[]],
    )

    assert len(cells) == 2
    assert status == "alignment_mismatch"
    assert "extract cols (0) != cell cols (2)" in warning
    assert all(cell.text == "" for cell in cells)
    assert stats == {"non_empty_cell_count": 0, "empty_cell_count": 2}


def test_missing_extract_array_is_reported_as_geometry_only():
    cells, _spatial, status, warning, _stats = _extract_cells(
        [[(1, 1, 40, 20)]],
        [],
    )

    assert len(cells) == 1
    assert status == "geometry_only_text_unavailable"
    assert "extract_2d text array is empty" in warning


def test_table_cell_ownership_edge_is_geometrically_validated():
    parent = _raw_item("parent", bbox=(0, 0, 5, 5))
    cell = _raw_item(
        "cell",
        bbox=(10, 10, 20, 20),
        api="page.find_tables.table_cell",
        metadata={"parent_table_observation_id": "parent"},
    )

    edges = adapter.PyMuPDFRawGridWrapper._build_parent_cell_edges(
        parent_obs_id="parent",
        parent_api=parent.pymupdf_api,
        parent_bbox=parent.observed_bbox,
        cell_items=[cell],
        iou_threshold=0.35,
        containment_threshold=0.85,
    )

    assert edges == []
    assert cell.raw_metadata["parent_table_observation_id"] == "parent"


def test_parent_cell_pair_is_not_duplicated_in_cross_api_graph():
    parent = _raw_item("parent", bbox=(0, 0, 100, 100))
    cell = _raw_item(
        "cell",
        bbox=(10, 10, 20, 20),
        api="page.find_tables.table_cell",
        metadata={"parent_table_observation_id": "parent"},
    )

    edges = adapter.PyMuPDFRawGridWrapper._build_observation_edges(
        all_items=[parent, cell],
        document_version="a" * 64,
        page_num=1,
        page_w=100,
        page_h=100,
        iou_threshold=0.35,
        duplicate_iou_threshold=0.75,
        containment_threshold=0.85,
    )

    assert edges == []


def test_edge_ids_are_content_addressed_and_stable():
    edge_a = adapter.make_edge_id("source", "target", "contains")
    edge_b = adapter.make_edge_id("source", "target", "contains")
    edge_other_relation = adapter.make_edge_id("source", "target", "overlaps")

    assert edge_a == edge_b
    assert edge_a != edge_other_relation
    assert edge_a.startswith("edge:")


def test_missing_requested_to_json_page_is_partial_not_success():
    class FakeDocument:
        def to_json(self, *, pages, use_ocr):
            return json.dumps({"pages": [{"page_number": 1, "boxes": []}]})

    _by_page, diagnostic = adapter.PyMuPDFRawGridWrapper()._get_to_json_by_page(
        FakeDocument(),
        selected=[0, 1],
        layout_capability={"applied_at_worker_boundary": True},
    )

    assert diagnostic.status == "partial"
    assert diagnostic.partial_result is True
    assert "missing requested pages" in diagnostic.error


def test_asdict_deep_copies_nested_mutable_metadata():
    item = _raw_item("item", metadata={"nested": {"values": [1]}})
    serialized = asdict(item)
    serialized["raw_metadata"]["nested"]["values"].append(2)

    assert item.raw_metadata["nested"]["values"] == [1]
