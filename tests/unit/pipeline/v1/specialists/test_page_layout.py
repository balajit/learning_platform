from __future__ import annotations

from uuid import uuid4

import pytest

from learning_platform.models.v1.document import (
    CanonicalDocument,
    DocumentElement,
    ElementType,
    PageGeometry,
    ReadingOrder,
    SpatialBounds,
    TableCellPayload,
    TablePayload,
    TableRowPayload,
)
from learning_platform.pipeline.v1.specialists.tables.contracts import (
    TableEdgeSupport,
    TablePageResult,
    TableRegionComponent,
    TableTopologyAlternative,
)
from learning_platform.pipeline.v1.specialists.tables.page_layout_adapter import (
    build_table_page_layout_references,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    EvidenceLocation,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    NotationObservationLocator,
    PageFrameEvidence,
    PageSpatialMap,
    SpatialObservation,
    SpatialObservationKind,
)
from learning_platform.pipeline.v1.specialists.page_layout import (
    PageLayoutMap,
    build_page_layout_map,
)

_ARCHIVE_ID = "a" * 64
_INDEX_ID = "b" * 64
_TEXT_BLOCK_ID = "c" * 64
_TEXT_SPAN_ID = "d" * 64
_TEXT_CHARACTER_ID = "e" * 64
_IMAGE_ID = "f" * 64
_IMAGE2_ID = "2" * 64
_TRACE_ID = "1" * 64
_RESOURCE_ID = "3" * 64
_DRAWING_ID = "4" * 64
_DRAWING_COMPONENT_ID = "5" * 64


def _observation(
    observation_id: str,
    *,
    kind: SpatialObservationKind,
    source_id: str | None,
    source_order: tuple[int, ...] = (),
    nested_path: tuple[str | int, ...] = (),
    bounds: tuple[float, float, float, float] | None = None,
    coordinate_space: str | None = None,
) -> SpatialObservation:
    return SpatialObservation(
        observation_id=observation_id,
        page_number=1,
        kind=kind,
        locator=NotationObservationLocator(
            p2_identity_key=(
                ("source", source_id)
                if source_id is not None
                else ("facet", "page", "1", "texttrace")
            ),
            evidence_location=EvidenceLocation(
                section="mapper_input",
                path="/fixture/observations",
                role="identity",
            ),
            nested_path=nested_path,
        ),
        source_address_id=source_id,
        source_order=source_order,
        text=(
            "x"
            if kind in {"text_span", "text_character", "text_trace_character"}
            else None
        ),
        bounds=bounds,
        coordinate_space=coordinate_space,
    )


def _spatial_map() -> PageSpatialMap:
    coordinate_space = "mupdf-top-left-y-down-unrotated"
    return PageSpatialMap(
        archive_id=_ARCHIVE_ID,
        source_index_sha256=_INDEX_ID,
        capture_profile_id="test",
        capture_profile_version="1",
        page_number=1,
        page_status="captured",
        page_geometry=PageGeometry(
            width=300,
            height=200,
            coordinate_space=coordinate_space,
        ),
        page_frame=PageFrameEvidence(
            page_rect_displayed=(0, 0, 300, 200),
            page_rect_coordinate_space="mupdf-top-left-y-down-displayed",
            media_box_pdf=(0, 0, 300, 200),
            media_box_coordinate_space="pdf-bottom-left-y-up",
            crop_box_pdf=(0, 0, 300, 200),
            crop_box_coordinate_space="pdf-bottom-left-y-up",
            rotation_degrees=0,
            text_coordinate_space=coordinate_space,
        ),
        observations=(
            _observation(
                _TEXT_BLOCK_ID,
                kind="text_block",
                source_id="source-block",
                source_order=(0,),
                bounds=(10, 10, 100, 60),
                coordinate_space=coordinate_space,
            ),
            _observation(
                _TEXT_SPAN_ID,
                kind="text_span",
                source_id="source-span",
                source_order=(0, 0, 0),
                bounds=(10, 10, 60, 25),
                coordinate_space=coordinate_space,
            ),
            _observation(
                _TEXT_CHARACTER_ID,
                kind="text_character",
                source_id="source-span",
                source_order=(0, 0, 0, 0),
                nested_path=("chars", 0),
                bounds=(10, 10, 20, 25),
                coordinate_space=coordinate_space,
            ),
            _observation(
                _IMAGE_ID,
                kind="image_occurrence",
                source_id="source-image",
                source_order=(0,),
                bounds=(80, 20, 120, 80),
                coordinate_space=coordinate_space,
            ),
            _observation(
                _IMAGE2_ID,
                kind="image_occurrence",
                source_id="source-image-2",
                source_order=(1,),
                bounds=(30, 30, 40, 40),
                coordinate_space=coordinate_space,
            ),
            _observation(
                _DRAWING_ID,
                kind="drawing",
                source_id="source-drawing",
                source_order=(0,),
                bounds=(150, 10, 180, 40),
                coordinate_space=coordinate_space,
            ),
            _observation(
                _DRAWING_COMPONENT_ID,
                kind="drawing_component",
                source_id="source-drawing",
                source_order=(0, 0),
                nested_path=("items", 0),
            ),
            _observation(
                _TRACE_ID,
                kind="text_trace_character",
                source_id=None,
                source_order=(0, 0),
                nested_path=(0, "chars", 0),
                bounds=(10, 10, 20, 25),
                coordinate_space=coordinate_space,
            ),
            _observation(
                _RESOURCE_ID,
                kind="image_resource",
                source_id="source-image-resource",
                source_order=(2,),
            ),
        ),
    )


def _unanchored_partial_text_map() -> PageSpatialMap:
    base = _spatial_map()
    observations = tuple(
        item.model_copy(update={"bounds": None})
        if item.observation_id == _TEXT_BLOCK_ID
        else item
        for item in base.observations[:3]
    )
    return PageSpatialMap(
        archive_id=base.archive_id,
        source_index_sha256=base.source_index_sha256,
        capture_profile_id=base.capture_profile_id,
        capture_profile_version=base.capture_profile_version,
        page_number=base.page_number,
        page_status=base.page_status,
        page_geometry=base.page_geometry,
        page_frame=base.page_frame,
        observations=observations,
    )


def _two_column_map(*, include_spanning: bool = False) -> PageSpatialMap:
    coordinate_space = "mupdf-top-left-y-down-unrotated"
    observations = [
        _observation(
            "a1" * 32, kind="text_block", source_id="left-top",
            source_order=(0,), bounds=(20, 20, 120, 60),
            coordinate_space=coordinate_space,
        ),
        _observation(
            "a2" * 32, kind="text_block", source_id="left-bottom",
            source_order=(1,), bounds=(20, 80, 120, 120),
            coordinate_space=coordinate_space,
        ),
        _observation(
            "a3" * 32, kind="text_block", source_id="right-top",
            source_order=(2,), bounds=(180, 20, 280, 60),
            coordinate_space=coordinate_space,
        ),
        _observation(
            "a4" * 32, kind="text_block", source_id="right-bottom",
            source_order=(3,), bounds=(180, 80, 280, 120),
            coordinate_space=coordinate_space,
        ),
    ]
    if include_spanning:
        observations.append(_observation(
            "a5" * 32, kind="text_block", source_id="full-width-heading",
            source_order=(4,), bounds=(20, 65, 280, 75),
            coordinate_space=coordinate_space,
        ))
    observations = [
        item.model_copy(update={
            "attributes": {"line_geometry": [{"direction": [1.0, 0.0]}]},
        })
        for item in observations
    ]
    base = _spatial_map()
    return PageSpatialMap(
        archive_id=base.archive_id,
        source_index_sha256=base.source_index_sha256,
        capture_profile_id=base.capture_profile_id,
        capture_profile_version=base.capture_profile_version,
        page_number=base.page_number,
        page_status=base.page_status,
        page_geometry=base.page_geometry,
        page_frame=base.page_frame,
        observations=tuple(observations),
    )


def _overlapping_single_column_map() -> PageSpatialMap:
    coordinate_space = "mupdf-top-left-y-down-unrotated"
    base = _spatial_map()
    observations = (
        _observation(
            "c1" * 32, kind="text_block", source_id="overlap-top",
            source_order=(0,), bounds=(30, 20, 150, 75),
            coordinate_space=coordinate_space,
        ),
        _observation(
            "c2" * 32, kind="text_block", source_id="overlap-bottom",
            source_order=(1,), bounds=(30, 60, 150, 110),
            coordinate_space=coordinate_space,
        ),
    )
    observations = tuple(
        item.model_copy(update={
            "attributes": {"line_geometry": [{"direction": [1.0, 0.0]}]},
        })
        for item in observations
    )
    return PageSpatialMap(
        archive_id=base.archive_id,
        source_index_sha256=base.source_index_sha256,
        capture_profile_id=base.capture_profile_id,
        capture_profile_version=base.capture_profile_version,
        page_number=base.page_number,
        page_status=base.page_status,
        page_geometry=base.page_geometry,
        page_frame=base.page_frame,
        observations=observations,
    )


def _stacked_image_map() -> PageSpatialMap:
    coordinate_space = "mupdf-top-left-y-down-unrotated"
    base = _spatial_map()
    observations = tuple(
        _observation(
            f"b{index}" * 32,
            kind="image_occurrence",
            source_id=f"image-{index}",
            source_order=(index,),
            bounds=(40, y0, 260, y1),
            coordinate_space=coordinate_space,
        )
        for index, (y0, y1) in enumerate(((10, 45), (60, 95), (110, 145)))
    )
    return PageSpatialMap(
        archive_id=base.archive_id,
        source_index_sha256=base.source_index_sha256,
        capture_profile_id=base.capture_profile_id,
        capture_profile_version=base.capture_profile_version,
        page_number=base.page_number,
        page_status=base.page_status,
        page_geometry=base.page_geometry,
        page_frame=base.page_frame,
        observations=observations,
    )


def test_page_layout_map_is_deterministic_and_accounts_for_observations() -> None:
    spatial_map = _spatial_map()

    result = build_page_layout_map(spatial_map)
    repeated = build_page_layout_map(spatial_map)

    assert result == repeated
    assert result.page_layout_id == repeated.page_layout_id
    assert result.disposition == "partial"
    assert len(result.observation_accounting) == len(spatial_map.observations)
    assert len(result.region_candidates) == 4
    text_region = next(
        item for item in result.region_candidates
        if item.anchor_observation_id == _TEXT_BLOCK_ID
    )
    assert set(text_region.component_observation_ids) == {
        _TEXT_BLOCK_ID, _TEXT_SPAN_ID, _TEXT_CHARACTER_ID,
    }
    assert text_region.envelope_bounds == (10.0, 10.0, 100.0, 60.0)
    spatial_elements = {
        item.observation_id: item for item in result.spatial_elements
    }
    assert spatial_elements[_TEXT_BLOCK_ID].source_address_id == "source-block"
    assert spatial_elements[_TEXT_BLOCK_ID].locator.p2_identity_key == (
        "source", "source-block",
    )
    assert spatial_elements[_TEXT_BLOCK_ID].region_candidate_ids == (
        text_region.candidate_id,
    )
    assert spatial_elements[_TEXT_SPAN_ID].region_candidate_ids == (
        text_region.candidate_id,
    )
    assert spatial_elements[_TEXT_CHARACTER_ID].region_candidate_ids == (
        text_region.candidate_id,
    )
    assert spatial_elements[_TRACE_ID].source_address_id is None
    assert spatial_elements[_TRACE_ID].locator.nested_path == (0, "chars", 0)
    assert spatial_elements[_TRACE_ID].region_candidate_ids == ()
    drawing_region = next(
        item for item in result.region_candidates
        if item.anchor_observation_id == _DRAWING_ID
    )
    assert set(drawing_region.component_observation_ids) == {
        _DRAWING_ID, _DRAWING_COMPONENT_ID,
    }
    assert drawing_region.geometry_disposition == "partial"
    assert drawing_region.envelope_bounds == (150.0, 10.0, 180.0, 40.0)
    relationship_kinds = {
        item.relationship_kind for item in result.spatial_relationships
    }
    assert {"bounds_intersection", "bounds_contains"} <= relationship_kinds
    trace_accounting = next(
        item for item in result.observation_accounting
        if item.observation_id == _TRACE_ID
    )
    assert trace_accounting.disposition == "unassigned"
    resource_accounting = next(
        item for item in result.observation_accounting
        if item.observation_id == _RESOURCE_ID
    )
    assert resource_accounting.disposition == "unassigned"
    assert not hasattr(result, "review")


def test_unqualified_observation_geometry_is_preserved_without_spatial_use() -> None:
    base = _spatial_map()
    unqualified_id = "d1" * 32
    unqualified = _observation(
        unqualified_id,
        kind="bboxlog_event",
        source_id=None,
        source_order=(0,),
        nested_path=(0,),
        bounds=(5, 5, 15, 15),
    )
    spatial_map = base.model_copy(update={
        "observations": (*base.observations, unqualified),
    })

    layout_map = build_page_layout_map(spatial_map)

    element = next(
        item for item in layout_map.spatial_elements
        if item.observation_id == unqualified_id
    )
    assert element.bounds == (5.0, 5.0, 15.0, 15.0)
    assert element.coordinate_space is None
    assert element.region_candidate_ids == ()
    accounting = next(
        item for item in layout_map.observation_accounting
        if item.observation_id == unqualified_id
    )
    assert accounting.disposition == "unassigned"


def test_partial_region_without_anchor_bounds_is_not_used_for_traversal() -> None:
    layout_map = build_page_layout_map(_unanchored_partial_text_map())

    assert len(layout_map.region_candidates) == 1
    region = layout_map.region_candidates[0]
    assert region.geometry_disposition == "partial"
    assert region.component_bounds
    assert region.envelope_bounds is None
    assert layout_map.traversal.disposition == "unresolved"
    assert layout_map.traversal.unresolved_region_candidate_ids == (
        region.candidate_id,
    )


def test_region_geometry_disposition_distinguishes_unavailable_and_conflicting() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    by_anchor = {
        item.anchor_observation_id: item for item in layout_map.region_candidates
    }

    assert by_anchor[_TEXT_BLOCK_ID].geometry_disposition == "complete"
    assert by_anchor[_DRAWING_ID].geometry_disposition == "partial"
    assert by_anchor[_IMAGE_ID].geometry_disposition == "complete"



@pytest.mark.parametrize(
    ("touching_bounds", "expected_overlap_y"),
    [
        ((100.0, 30.0, 110.0, 40.0), 10.0),
        ((100.0, 60.0, 110.0, 70.0), 0.0),
    ],
)
def test_page_layout_touch_measurements_distinguish_edge_from_corner_contact(
    touching_bounds: tuple[float, float, float, float],
    expected_overlap_y: float,
) -> None:
    spatial_map = _spatial_map()
    observations = tuple(
        item.model_copy(update={"bounds": touching_bounds})
        if item.observation_id == _IMAGE2_ID
        else item
        for item in spatial_map.observations
    )
    layout_map = build_page_layout_map(
        spatial_map.model_copy(update={"observations": observations})
    )

    touch = next(
        item for item in layout_map.spatial_relationships
        if item.relationship_kind == "bounds_touch"
        and {item.source_component_observation_id, item.target_component_observation_id}
        == {_TEXT_BLOCK_ID, _IMAGE2_ID}
    )
    assert touch.overlap_x == 0.0
    assert touch.overlap_y == pytest.approx(expected_overlap_y)


def test_spatial_element_region_memberships_must_match_region_components() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    target = next(
        item for item in layout_map.spatial_elements
        if item.observation_id == _TEXT_BLOCK_ID
    )
    tampered_element = target.model_copy(update={"region_candidate_ids": ()})
    tampered = layout_map.model_copy(update={
        "spatial_elements": tuple(
            tampered_element if item.observation_id == _TEXT_BLOCK_ID else item
            for item in layout_map.spatial_elements
        )
    })

    with pytest.raises(ValueError, match="region memberships differ"):
        PageLayoutMap.model_validate(tampered.model_dump(mode="python"))


def test_page_layout_traversal_bounds_must_match_region_geometry() -> None:
    layout_map = build_page_layout_map(_two_column_map())
    first_entry = layout_map.traversal.entries[0]
    changed_entry = first_entry.model_copy(update={
        "bounds": (
            first_entry.bounds[0] + 1,
            first_entry.bounds[1],
            first_entry.bounds[2],
            first_entry.bounds[3],
        ),
    })
    changed_traversal = layout_map.traversal.model_copy(update={
        "entries": (changed_entry, *layout_map.traversal.entries[1:]),
    })
    tampered = layout_map.model_copy(update={"traversal": changed_traversal})

    with pytest.raises(ValueError, match="bounds differ from the region envelope"):
        PageLayoutMap.model_validate(tampered.model_dump(mode="python"))


def test_page_layout_identity_covers_the_complete_geometry_payload() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    tampered = layout_map.model_copy(
        update={
            "page_geometry": PageGeometry(
                width=301,
                height=200,
                coordinate_space="mupdf-top-left-y-down-unrotated",
            )
        }
    )

    with pytest.raises(ValueError, match="identity differs from its archived evidence"):
        PageLayoutMap.model_validate(tampered.model_dump(mode="python"))


def test_unavailable_page_observations_produce_an_explicit_empty_layout_map() -> None:
    spatial_map = PageSpatialMap(
        archive_id=_ARCHIVE_ID,
        source_index_sha256=_INDEX_ID,
        capture_profile_id="test",
        capture_profile_version="1",
        page_number=1,
        page_status="unavailable",
        page_geometry=None,
        observations=(),
    )

    result = build_page_layout_map(spatial_map)

    assert result.disposition == "observation_unavailable"
    assert not result.region_candidates
    assert not result.spatial_relationships
    assert not result.observation_accounting
    assert result.traversal.disposition == "observation_unavailable"


def test_page_layout_relationship_limit_fails_without_partial_map() -> None:
    with pytest.raises(ValueError, match="no partial map was returned"):
        build_page_layout_map(_spatial_map(), max_spatial_relationships=1)


def test_page_layout_comparison_limit_fails_without_partial_map() -> None:
    with pytest.raises(ValueError, match="comparison limit exceeded; no partial map"):
        build_page_layout_map(_spatial_map(), max_spatial_comparisons=1)


def test_page_layout_derives_two_column_traversal_from_aligned_text_regions() -> None:
    layout_map = build_page_layout_map(_two_column_map())

    assert len(layout_map.column_candidates) == 2
    assert layout_map.traversal.disposition == "ordered"
    candidates_by_id = {
        item.candidate_id: item for item in layout_map.region_candidates
    }
    traversed_anchors = [
        candidates_by_id[item.region_candidate_id].anchor_observation_id
        for item in layout_map.traversal.entries
    ]
    assert traversed_anchors == [
        "a1" * 32,
        "a2" * 32,
        "a3" * 32,
        "a4" * 32,
    ]
    assert layout_map.disposition == "constructed"


def test_page_layout_orders_negative_x_aligned_columns_from_line_direction() -> None:
    spatial_map = _two_column_map()
    observations = tuple(
        item.model_copy(update={
            "attributes": {"line_geometry": [{"direction": [-1.0, 0.0]}]},
        })
        if item.kind == "text_block"
        else item
        for item in spatial_map.observations
    )
    negative_x_map = spatial_map.model_copy(update={"observations": observations})

    layout_map = build_page_layout_map(negative_x_map)

    assert len(layout_map.column_candidates) == 2
    assert all(
        item.alignment_basis == "shared_right_edge"
        for item in layout_map.column_candidates
    )
    candidates_by_id = {
        item.candidate_id: item for item in layout_map.region_candidates
    }
    traversed_anchors = [
        candidates_by_id[item.region_candidate_id].anchor_observation_id
        for item in layout_map.traversal.entries
    ]
    assert traversed_anchors == [
        "a3" * 32,
        "a4" * 32,
        "a1" * 32,
        "a2" * 32,
    ]
    assert layout_map.traversal.disposition == "ordered"


def test_page_layout_preserves_spanning_regions_between_column_bands() -> None:
    layout_map = build_page_layout_map(_two_column_map(include_spanning=True))

    assert len(layout_map.column_candidates) == 2
    assert layout_map.traversal.disposition == "ordered"
    candidates_by_id = {
        item.candidate_id: item for item in layout_map.region_candidates
    }
    traversed_anchors = [
        candidates_by_id[item.region_candidate_id].anchor_observation_id
        for item in layout_map.traversal.entries
    ]
    assert traversed_anchors == [
        "a1" * 32,
        "a3" * 32,
        "a5" * 32,
        "a2" * 32,
        "a4" * 32,
    ]
    assert layout_map.traversal.entries[2].ordering_basis == "spanning_band"


def test_page_layout_does_not_compare_regions_across_coordinate_spaces() -> None:
    spatial_map = _two_column_map()
    observations = list(spatial_map.observations)
    observations[-1] = observations[-1].model_copy(
        update={"coordinate_space": "another-coordinate-frame"}
    )
    mixed_map = spatial_map.model_copy(update={"observations": tuple(observations)})

    layout_map = build_page_layout_map(mixed_map)

    assert layout_map.traversal.disposition == "unresolved"
    assert not layout_map.traversal.entries
    assert set(layout_map.traversal.unresolved_region_candidate_ids) == {
        item.candidate_id for item in layout_map.region_candidates
    }


def test_page_layout_abstains_on_mixed_horizontal_and_vertical_text() -> None:
    spatial_map = _two_column_map()
    observations = tuple(
        item.model_copy(update={
            "attributes": {
                "line_geometry": [{"direction": [0.0, 1.0]}],
            },
        })
        if item.kind == "text_block" and item.source_order == (3,)
        else item
        for item in spatial_map.observations
    )
    mixed_map = spatial_map.model_copy(update={"observations": observations})

    layout_map = build_page_layout_map(mixed_map)

    assert not layout_map.column_candidates
    assert layout_map.traversal.disposition == "unresolved"
    assert not layout_map.traversal.entries


def test_page_layout_abstains_when_column_direction_is_not_captured() -> None:
    spatial_map = _two_column_map()
    observations = tuple(
        item.model_copy(update={"attributes": {}})
        for item in spatial_map.observations
    )
    no_direction_map = spatial_map.model_copy(
        update={"observations": observations}
    )

    layout_map = build_page_layout_map(no_direction_map)

    assert not layout_map.column_candidates
    assert layout_map.traversal.disposition == "unresolved"
    assert not layout_map.traversal.entries


def test_page_layout_abstains_when_writing_direction_is_vertical() -> None:
    spatial_map = _two_column_map()
    observations = tuple(
        item.model_copy(update={
            "attributes": {
                "line_geometry": [{"direction": [0.0, 1.0]}],
            },
        })
        if item.kind == "text_block"
        else item
        for item in spatial_map.observations
    )
    vertical_map = spatial_map.model_copy(update={"observations": observations})

    layout_map = build_page_layout_map(vertical_map)

    assert not layout_map.column_candidates
    assert layout_map.traversal.disposition == "unresolved"
    assert not layout_map.traversal.entries
    assert set(layout_map.traversal.unresolved_region_candidate_ids) == {
        item.candidate_id for item in layout_map.region_candidates
    }


def test_page_layout_orders_vertically_stacked_image_regions() -> None:
    layout_map = build_page_layout_map(_stacked_image_map())

    assert not layout_map.column_candidates
    assert layout_map.traversal.disposition == "ordered"
    assert [
        item.region_candidate_id for item in layout_map.traversal.entries
    ] == [
        item.candidate_id for item in sorted(
            layout_map.region_candidates,
            key=lambda item: item.envelope_bounds[1] if item.envelope_bounds else 0.0,
        )
    ]
    assert all(
        item.ordering_basis == "vertical_flow"
        for item in layout_map.traversal.entries
    )
    assert layout_map.disposition == "constructed"



def test_page_layout_does_not_order_overlapping_regions_in_one_column() -> None:
    layout_map = build_page_layout_map(_overlapping_single_column_map())

    assert len(layout_map.column_candidates) == 1
    assert layout_map.traversal.disposition == "unresolved"
    assert not layout_map.traversal.entries
    assert set(layout_map.traversal.unresolved_region_candidate_ids) == {
        item.candidate_id for item in layout_map.region_candidates
    }
    assert layout_map.disposition == "partial"


def _table_alternative(candidate_id: str, component_id: str) -> TableTopologyAlternative:
    return TableTopologyAlternative(
        candidate_id=candidate_id,
        attempt_id=candidate_id.rsplit(":table:", 1)[0],
        attempt_family="baseline",
        table_index=0,
        region=TableRegionComponent(
            component_id=component_id,
            page_number=1,
            bounds=(20.0, 80.0, 180.0, 150.0),
            coordinate_space="mupdf-top-left-y-down-unrotated",
            local_rotation_degrees=0.0,
            edge_support=tuple(
                TableEdgeSupport(edge=edge, status="supported", reason="fixture")
                for edge in ("top", "right", "bottom", "left")
            ),
        ),
        rows=(),
    )


def test_page_layout_links_selected_table_to_existing_canonical_element() -> None:
    selected_candidate_id = "attempt-selected:table:0"
    alternative_candidate_id = "attempt-alternative:table:0"
    selected_component_id = "selected-table-component"
    alternative_component_id = "alternative-table-component"
    canonical_table_id = uuid4()
    canonical_row_id = uuid4()
    canonical_cell_id = uuid4()
    table_result = TablePageResult(
        page_number=1,
        status="completed",
        attempt_collection_id="facet:page:1:tables",
        alternatives=(
            _table_alternative(selected_candidate_id, selected_component_id),
            _table_alternative(alternative_candidate_id, alternative_component_id),
        ),
        selected_candidate_ids=(selected_candidate_id,),
        composition_applied=True,
    )
    table_payload = TablePayload(
        candidate_id=selected_candidate_id,
        region_components=((20.0, 80.0, 180.0, 150.0),),
        region_component_ids=(selected_component_id,),
        region_component_rotations=(0.0,),
        coordinate_space="mupdf-top-left-y-down-unrotated",
    )
    canonical_document = CanonicalDocument(
        document_id="fixture-document",
        roots=[canonical_table_id],
        nodes=[
            DocumentElement(
                id=canonical_table_id,
                type=ElementType.TABLE,
                page_number=1,
                child_ids=[canonical_row_id],
                payload=table_payload,
            ),
            DocumentElement(
                id=canonical_row_id,
                type=ElementType.TABLE_ROW,
                parent_id=canonical_table_id,
                page_number=1,
                child_ids=[canonical_cell_id],
                payload=TableRowPayload(row_index=0),
            ),
            DocumentElement(
                id=canonical_cell_id,
                type=ElementType.TABLE_CELL,
                parent_id=canonical_row_id,
                page_number=1,
                bounds=SpatialBounds(
                    x0=20.0, y0=80.0, x1=100.0, y1=115.0,
                    coordinate_space="mupdf-top-left-y-down-unrotated",
                ),
                payload=TableCellPayload(
                    row_index=0, column_index=0, slot_id="slot-0-0",
                ),
            ),
        ],
        reading_order=ReadingOrder(root_ids=[canonical_table_id]),
    )

    table_references = build_table_page_layout_references(table_result, canonical_document)
    layout_map = build_page_layout_map(
        _spatial_map(),
        canonical_region_references=table_references,
    )

    references = {
        item.candidate_id: item
        for item in layout_map.canonical_region_references
        if item.region_family == "table"
    }
    assert references[selected_candidate_id].canonical_element_id == str(canonical_table_id)
    assert references[selected_candidate_id].disposition == "active"
    assert references[selected_candidate_id].source_collection_identity == "facet:page:1:tables"
    assert references[selected_candidate_id].source_group_id == "attempt-selected"
    assert references[selected_candidate_id].source_item_index == 0
    assert references[alternative_candidate_id].canonical_element_id is None
    assert references[alternative_candidate_id].disposition == "alternative_not_selected"
    cell_reference = next(
        item for item in layout_map.canonical_region_references
        if item.region_family == "table_cell"
    )
    assert cell_reference.canonical_element_id == str(canonical_cell_id)
    assert cell_reference.canonical_parent_element_id == str(canonical_row_id)
    assert cell_reference.component_id == "slot-0-0"
    assert canonical_document.nodes[0].parent_id is None
    assert canonical_document.nodes[0].child_ids == [canonical_row_id]
    assert canonical_document.nodes[1].parent_id == canonical_table_id
    assert canonical_document.nodes[1].child_ids == [canonical_cell_id]
    assert canonical_document.nodes[2].parent_id == canonical_row_id
