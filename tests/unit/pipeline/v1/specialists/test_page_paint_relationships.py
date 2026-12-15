from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from learning_platform.models.v1.document import PageGeometry
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import (
    create_pymupdf_capture_profile,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    EvidenceLocation,
    build_source_observation_index,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    NotationObservationLocator,
    PageSpatialMap,
    SpatialObservation,
    build_page_spatial_map,
)
from learning_platform.pipeline.v1.specialists.page_paint_relationships import (
    build_page_paint_relationship_map,
)


def _page_map(
    events: list[dict[str, object]],
    *,
    profile_version: str = "6",
    page_status: str = "captured",
) -> PageSpatialMap:
    observations = []
    for index, event in enumerate(events):
        observations.append(
            SpatialObservation(
                observation_id=f"{index + 1:064x}",
                page_number=1,
                kind="bboxlog_event",
                locator=NotationObservationLocator(
                    p2_identity_key=("facet", "page", "1", "bboxlog"),
                    evidence_location=EvidenceLocation(
                        section="page_observations",
                        path="/0/bboxlog",
                        role="identity",
                    ),
                    nested_path=(index,),
                ),
                source_order=(index,),
                bounds=event.get("bounds"),  # type: ignore[arg-type]
                attributes={
                    key: value for key, value in event.items() if key != "bounds"
                },
            )
        )
    return PageSpatialMap(
        archive_id="a" * 64,
        source_index_sha256="b" * 64,
        capture_profile_id="pymupdf-native",
        capture_profile_version=profile_version,
        page_number=1,
        page_status=page_status,  # type: ignore[arg-type]
        page_geometry=(
            PageGeometry(
                width=300,
                height=200,
                rotation=0,
                coordinate_space="mupdf-top-left-y-down-unrotated",
            )
            if page_status == "captured" else None
        ),
        observations=tuple(observations),
    )


def test_paint_overlap_candidates_preserve_sequence_layers_and_p2_locators() -> None:
    page = _page_map([
        {
            "event_type": "fill-path",
            "paint_sequence": 0,
            "layer": 1,
            "bounds": (0.0, 0.0, 10.0, 10.0),
        },
        {
            "event_type": "fill-text",
            "paint_sequence": 1,
            "layer": 1,
            "bounds": (5.0, 5.0, 15.0, 15.0),
        },
        {
            "event_type": "fill-image",
            "paint_sequence": 2,
            "layer": 2,
            "bounds": (20.0, 20.0, 30.0, 30.0),
        },
        {
            "event_type": "fill-shade",
            "paint_sequence": 3,
            "layer": 2,
            "bounds": (2.0, 2.0, 8.0, 8.0),
        },
    ])

    result = build_page_paint_relationship_map(page)

    assert result.status == "candidates_emitted"
    assert result.comparison_count == 3
    assert len(result.candidates) == 3
    path_text = next(
        item for item in result.candidates
        if item.earlier_paint_sequence == 0 and item.later_paint_sequence == 1
    )
    assert path_text.earlier_event_type == "fill-path"
    assert path_text.later_event_type == "fill-text"
    assert path_text.intersection_bounds == (5.0, 5.0, 10.0, 10.0)
    assert path_text.intersection_area == 25.0
    assert path_text.layer_relation == "same"
    assert path_text.earlier_locator.p2_identity_key == ("facet", "page", "1", "bboxlog")
    assert path_text.earlier_locator.nested_path == (0,)
    assert path_text.later_locator.nested_path == (1,)
    assert path_text.clip_group_association_status == "not_attempted"
    assert path_text.render_adjudication_status == "not_performed"

    cross_layer = next(
        item for item in result.candidates
        if item.earlier_paint_sequence == 0 and item.later_paint_sequence == 3
    )
    assert cross_layer.earlier_event_type == "fill-path"
    assert cross_layer.later_event_type == "fill-shade"
    assert cross_layer.layer_relation == "different"


def test_paint_overlap_map_is_deterministic_and_round_trips() -> None:
    page = _page_map([
        {
            "event_type": "fill-path",
            "paint_sequence": 0,
            "bounds": (0.0, 0.0, 10.0, 10.0),
        },
        {
            "event_type": "stroke-path",
            "paint_sequence": 1,
            "bounds": (2.0, 2.0, 8.0, 8.0),
        },
    ])

    first = build_page_paint_relationship_map(page)
    second = build_page_paint_relationship_map(page)

    assert first == second
    assert first.candidates[0].layer_relation == "unavailable"
    assert type(first).model_validate_json(first.model_dump_json()) == first


@pytest.mark.parametrize(
    ("profile_version", "page_status", "expected_reason"),
    [
        ("5", "captured", "capture_profile_v6_required"),
        ("6", "failed", "page_not_captured"),
    ],
)
def test_paint_overlap_map_abstains_without_qualified_capture(
    profile_version: str,
    page_status: str,
    expected_reason: str,
) -> None:
    page = _page_map(
        [{
            "event_type": "fill-path",
            "paint_sequence": 0,
            "bounds": (0.0, 0.0, 10.0, 10.0),
        }],
        profile_version=profile_version,
        page_status=page_status,
    )

    result = build_page_paint_relationship_map(page)

    assert result.status == "abstained"
    assert result.abstention_reasons == (expected_reason,)
    assert result.candidates == ()


def test_paint_overlap_map_tracks_unresolved_events_without_inventing_bounds() -> None:
    page = _page_map([
        {
            "event_type": "fill-path",
            "paint_sequence": 0,
            "bounds": (0.0, 0.0, 10.0, 10.0),
        },
        {
            "event_type": "fill-shade",
            "paint_sequence": 1,
            "bounds": None,
        },
    ])

    result = build_page_paint_relationship_map(page)

    assert result.status == "no_overlap_candidates"
    assert result.candidates == ()
    assert result.unresolved_event_ids == (f"{2:064x}",)


def test_paint_overlap_comparison_budget_fails_without_partial_map() -> None:
    page = _page_map([
        {
            "event_type": "fill-path",
            "paint_sequence": 0,
            "bounds": (0.0, 0.0, 20.0, 20.0),
        },
        {
            "event_type": "fill-path",
            "paint_sequence": 1,
            "bounds": (1.0, 1.0, 19.0, 19.0),
        },
        {
            "event_type": "fill-text",
            "paint_sequence": 2,
            "bounds": (2.0, 2.0, 18.0, 18.0),
        },
    ])

    with pytest.raises(ValueError, match="comparison budget exceeded"):
        build_page_paint_relationship_map(page, max_geometry_comparisons=1)


def test_paint_overlap_candidates_use_captured_archive_and_exact_p2_event_locators(
    tmp_path: Path,
) -> None:
    source = tmp_path / "paint-overlap.pdf"
    document = pymupdf.open()
    page = document.new_page(width=300, height=180)
    page.draw_rect(
        pymupdf.Rect(30, 30, 130, 100),
        color=(0.0, 0.0, 0.0),
        fill=(0.8, 0.2, 0.2),
    )
    page.insert_text(
        (45, 65), "overlapping text", fontsize=14, color=(0.0, 0.0, 0.0)
    )
    page.draw_rect(
        pymupdf.Rect(80, 60, 170, 125),
        color=None,
        fill=(0.2, 0.2, 0.8),
    )
    document.save(source)
    document.close()

    limits = ProcessingLimits(
        max_source_bytes=5_000_000,
        max_pages=2,
        max_text_bytes=100_000,
        max_drawings_per_page=500,
        max_image_bytes=2_000_000,
        max_image_width=4000,
        max_image_height=4000,
        max_image_pixels=8_000_000,
        max_page_seconds=60.0,
        max_worker_rss_bytes=512_000_000,
        max_document_seconds=120.0,
        max_document_worker_rss_bytes=1_000_000_000,
        max_total_rss_bytes=4_000_000_000,
        max_workers=1,
        max_queue_depth=1,
        max_temp_storage_bytes=10_000_000,
        max_retries=0,
        page_chunk_size=1,
    )
    admitted = admit_source(
        source,
        staging_directory=tmp_path / "admitted",
        limits=limits,
    )
    capture = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "archive",
    )
    archive = load_capture_archive(capture.archive_path)
    source_index = build_source_observation_index(archive)
    spatial_map = build_page_spatial_map(archive, source_index, 1)

    result = build_page_paint_relationship_map(spatial_map)

    assert spatial_map.capture_profile_version == "6"
    assert result.status == "candidates_emitted"
    assert result.candidates
    indexed_keys = {entry.identity_key for entry in source_index.entries}
    assert all(
        candidate.earlier_locator.p2_identity_key in indexed_keys
        and candidate.later_locator.p2_identity_key in indexed_keys
        for candidate in result.candidates
    )
    assert all(
        candidate.later_paint_sequence > candidate.earlier_paint_sequence
        and candidate.intersection_area > 0
        and candidate.clip_group_association_status == "not_attempted"
        and candidate.render_adjudication_status == "not_performed"
        for candidate in result.candidates
    )


def test_paint_overlap_excludes_exact_edge_contact() -> None:
    page = _page_map([
        {
            "event_type": "fill-path",
            "paint_sequence": 0,
            "bounds": (0.0, 0.0, 10.0, 10.0),
        },
        {
            "event_type": "fill-path",
            "paint_sequence": 1,
            "bounds": (10.0, 0.0, 20.0, 10.0),
        },
    ])

    result = build_page_paint_relationship_map(page)

    assert result.status == "no_overlap_candidates"
    assert result.candidates == ()
