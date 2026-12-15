from __future__ import annotations

import pytest

from learning_platform.models.v1.document import PageGeometry
from learning_platform.pipeline.v1.inventory.source_observation_index import EvidenceLocation
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    NotationObservationLocator,
    PageSpatialMap,
    SpatialObservation,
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
                    p2_identity_key=("facet", "bboxlog"),
                    evidence_location=EvidenceLocation(
                        section="page_observations",
                        path="/bboxlog",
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
    assert path_text.earlier_locator.p2_identity_key == ("facet", "bboxlog")
    assert path_text.earlier_locator.nested_path == (0,)
    assert path_text.later_locator.nested_path == (1,)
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
