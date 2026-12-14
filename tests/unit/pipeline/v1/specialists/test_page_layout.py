from __future__ import annotations

import pytest

from learning_platform.models.v1.document import PageGeometry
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
    LayoutDisposition,
    PageLayoutMap,
    PageLayoutReview,
    ReviewedPageColumn,
    ReviewedPageRegion,
    apply_page_layout_review,
    build_page_layout_map,
    qualify_page_layout_scope,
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
                bounds=(155, 15, 165, 25),
                coordinate_space=coordinate_space,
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


def _review(
    layout_map: PageLayoutMap,
    *,
    disposition: LayoutDisposition = "supported_region_map",
    split_columns: bool = False,
) -> PageLayoutReview:
    observation_ids = tuple(
        item.observation_id for item in layout_map.observation_accounting
    )
    visual_id = "source-visual-review:page-1"
    region_observation_ids = tuple(
        item for item in observation_ids if item != _RESOURCE_ID
    )
    region = ReviewedPageRegion(
        region_id="region-main",
        region_role="content",
        component_observation_ids=region_observation_ids,
        disposition="supported",
        evidence_ids=(visual_id,),
    )
    if split_columns:
        columns = (
            ReviewedPageColumn(
                column_id="column-left",
                region_ids=("region-main",),
                component_observation_ids=(
                    _TEXT_CHARACTER_ID, _TEXT_BLOCK_ID, _TEXT_SPAN_ID, _TRACE_ID,
                    _DRAWING_ID, _DRAWING_COMPONENT_ID
                ),
                disposition="supported",
                evidence_ids=(visual_id,),
            ),
            ReviewedPageColumn(
                column_id="column-right",
                region_ids=("region-main",),
                component_observation_ids=(_IMAGE_ID, _IMAGE2_ID),
                disposition="supported",
                evidence_ids=(visual_id,),
            ),
        )
    else:
        columns = (
            ReviewedPageColumn(
                column_id="column-main",
                region_ids=("region-main",),
                component_observation_ids=region_observation_ids,
                disposition="supported",
                evidence_ids=(visual_id,),
            ),
        )
    return PageLayoutReview(
        review_id="review-1",
        page_layout_id=layout_map.page_layout_id,
        archive_id=layout_map.archive_id,
        source_index_sha256=layout_map.source_index_sha256,
        page_number=layout_map.page_number,
        source_visual_evidence_id=visual_id,
        disposition=disposition,
        regions=(region,),
        columns=columns,
        excluded_observation_ids=(_RESOURCE_ID,),
        disposition_reason=(
            "fixture review is intentionally partial"
            if disposition != "supported_region_map" else None
        ),
        exclusion_reason="resource inventory is not a visible page placement",
    )


def test_page_layout_map_is_deterministic_and_accounts_for_observations() -> None:
    spatial_map = _spatial_map()

    result = build_page_layout_map(spatial_map)
    repeated = build_page_layout_map(spatial_map)

    assert result == repeated
    assert result.page_layout_id == repeated.page_layout_id
    assert result.disposition == "insufficient_evidence"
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
    drawing_region = next(
        item for item in result.region_candidates
        if item.anchor_observation_id == _DRAWING_ID
    )
    assert set(drawing_region.component_observation_ids) == {
        _DRAWING_ID, _DRAWING_COMPONENT_ID,
    }
    assert result.spatial_relationships
    assert any(
        item.relationship_kind == "bounds_contains"
        for item in result.spatial_relationships
    )
    trace_accounting = next(
        item for item in result.observation_accounting
        if item.observation_id == _TRACE_ID
    )
    assert trace_accounting.disposition == "unassigned"
    assert not trace_accounting.region_candidate_ids
    resource_accounting = next(
        item for item in result.observation_accounting
        if item.observation_id == _RESOURCE_ID
    )
    assert resource_accounting.disposition == "unassigned"
    assert not resource_accounting.region_candidate_ids
    assert result.review is None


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


def test_supported_review_requires_archived_page_frame_evidence() -> None:
    spatial_map = _spatial_map().model_copy(update={"page_frame": None})
    layout_map = build_page_layout_map(spatial_map)

    with pytest.raises(ValueError, match="requires complete archived page-frame facts"):
        apply_page_layout_review(layout_map, _review(layout_map))


@pytest.mark.parametrize("frame_variant", ("rotated", "crop_offset"))
def test_rotated_or_crop_offset_pages_require_transform_evidence(
    frame_variant: str,
) -> None:
    spatial_map = _spatial_map()
    page_frame = spatial_map.page_frame
    page_geometry = spatial_map.page_geometry
    assert page_frame is not None
    assert page_geometry is not None
    if frame_variant == "rotated":
        page_frame = page_frame.model_copy(update={"rotation_degrees": 90})
        page_geometry = page_geometry.model_copy(update={"rotation": 90})
    else:
        page_frame = page_frame.model_copy(
            update={"crop_box_pdf": (10, 0, 290, 200)}
        )
        page_geometry = page_geometry.model_copy(update={"width": 280})
    modified_map = spatial_map.model_copy(
        update={"page_frame": page_frame, "page_geometry": page_geometry}
    )
    layout_map = build_page_layout_map(modified_map)

    with pytest.raises(ValueError, match="require a captured transform chain"):
        apply_page_layout_review(layout_map, _review(layout_map))


@pytest.mark.parametrize(
    "pair",
    (
        (_TEXT_CHARACTER_ID, _TEXT_CHARACTER_ID),
        ("9" * 64, _IMAGE_ID),
        (_TEXT_CHARACTER_ID, "8" * 64),
    ),
)
def test_scope_pairs_must_reference_distinct_page_observations(
    pair: tuple[str, str],
) -> None:
    layout_map = build_page_layout_map(_spatial_map())

    with pytest.raises(ValueError, match="two distinct observations"):
        qualify_page_layout_scope(layout_map, (pair,))


def test_structural_review_without_trusted_artifact_does_not_qualify_scope() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    review = _review(layout_map)
    reviewed = apply_page_layout_review(layout_map, review)

    evidence = qualify_page_layout_scope(
        reviewed, ((_TEXT_CHARACTER_ID, _IMAGE_ID),)
    )

    assert reviewed.review == review
    assert reviewed.review is not None
    assert not evidence.region_membership_established
    assert not evidence.column_membership_established
    assert not evidence.region_evidence_ids
    assert not evidence.column_evidence_ids
    assert evidence.review_digest is not None
    assert evidence.review_trust_status == "unverified"


def test_different_columns_do_not_qualify_cross_column_pairs() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    reviewed = apply_page_layout_review(
        layout_map, _review(layout_map, split_columns=True)
    )

    evidence = qualify_page_layout_scope(
        reviewed, ((_TEXT_CHARACTER_ID, _IMAGE_ID),)
    )

    assert not evidence.region_membership_established
    assert not evidence.column_membership_established
    assert not evidence.region_evidence_ids
    assert not evidence.column_evidence_ids
    assert evidence.review_digest is not None


def test_column_membership_must_match_region_components() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    review = _review(layout_map)
    invalid_column = review.columns[0].model_copy(
        update={"region_ids": ("region-does-not-contain-these-components",)}
    )
    invalid_review = review.model_copy(update={"columns": (invalid_column,)})

    with pytest.raises(ValueError, match="unknown page region"):
        apply_page_layout_review(layout_map, invalid_review)


def test_unreviewed_or_partial_layout_never_qualifies_scope() -> None:
    layout_map = build_page_layout_map(_spatial_map())

    unreviewed = qualify_page_layout_scope(
        layout_map, ((_TEXT_CHARACTER_ID, _IMAGE_ID),)
    )
    partial_map = apply_page_layout_review(
        layout_map, _review(layout_map, disposition="partial_region_map")
    )
    partial = qualify_page_layout_scope(
        partial_map, ((_TEXT_CHARACTER_ID, _IMAGE_ID),)
    )

    assert not unreviewed.region_membership_established
    assert not unreviewed.column_membership_established
    assert unreviewed.review_trust_status == "not_provided"
    assert not partial.region_membership_established
    assert not partial.column_membership_established
    assert partial.review_trust_status == "unverified"


def test_unresolved_observation_is_preserved_and_blocks_scope() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    review = _review(layout_map)
    region = review.regions[0].model_copy(
        update={
            "component_observation_ids": tuple(
                item for item in review.regions[0].component_observation_ids
                if item != _TRACE_ID
            )
        }
    )
    column = review.columns[0].model_copy(
        update={
            "component_observation_ids": tuple(
                item for item in review.columns[0].component_observation_ids
                if item != _TRACE_ID
            )
        }
    )
    partial_review = review.model_copy(
        update={
            "disposition": "partial_region_map",
            "regions": (region,),
            "columns": (column,),
            "unresolved_observation_ids": (_TRACE_ID,),
            "unresolved_reason": "text-trace character cannot be assigned confidently",
            "disposition_reason": "one observation remains unresolved",
        }
    )
    reviewed = apply_page_layout_review(layout_map, partial_review)

    evidence = qualify_page_layout_scope(
        reviewed, ((_TEXT_CHARACTER_ID, _IMAGE_ID),)
    )

    assert reviewed.review is not None
    assert reviewed.review.unresolved_observation_ids == (_TRACE_ID,)
    assert not evidence.region_membership_established
    assert not evidence.column_membership_established


def test_conflicting_region_alternatives_are_preserved_without_qualification() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    review = _review(layout_map)
    primary = review.regions[0].model_copy(
        update={
            "disposition": "conflicting",
            "reason": "source evidence supports two incompatible extents",
            "alternative_group_id": "region-choice-1",
        }
    )
    alternative = review.regions[0].model_copy(
        update={
            "region_id": "region-alternative",
            "region_role": "sidebar",
            "disposition": "candidate",
            "reason": "plausible sidebar interpretation remains unverified",
            "alternative_group_id": "region-choice-1",
        }
    )
    conflicting_review = review.model_copy(
        update={
            "disposition": "conflicting_region_map",
            "disposition_reason": "two region interpretations remain viable",
            "regions": (primary, alternative),
            "columns": (),
        }
    )
    reviewed = apply_page_layout_review(layout_map, conflicting_review)

    evidence = qualify_page_layout_scope(
        reviewed, ((_TEXT_CHARACTER_ID, _IMAGE_ID),)
    )

    assert reviewed.review is not None
    assert len(reviewed.review.regions) == 2
    assert {
        item.alternative_group_id for item in reviewed.review.regions
    } == {"region-choice-1"}
    assert not evidence.region_membership_established
    assert not evidence.column_membership_established


def test_review_rejects_cyclic_nested_region_membership() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    review = _review(layout_map)
    first = review.regions[0].model_copy(
        update={"parent_region_ids": ("region-child",)}
    )
    second = review.regions[0].model_copy(
        update={
            "region_id": "region-child",
            "parent_region_ids": ("region-main",),
        }
    )
    cyclic_review = review.model_copy(
        update={
            "disposition": "partial_region_map",
            "disposition_reason": "fixture contains an invalid nested region cycle",
            "regions": (first, second),
            "columns": (),
        }
    )

    with pytest.raises(ValueError, match="contains a cycle"):
        apply_page_layout_review(layout_map, cyclic_review)


def test_supported_page_columns_must_have_disjoint_observation_membership() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    review = _review(layout_map, split_columns=True)
    first_column, second_column = review.columns
    overlapping_column = second_column.model_copy(
        update={
            "component_observation_ids": (
                *second_column.component_observation_ids,
                first_column.component_observation_ids[0],
            )
        }
    )
    overlapping_review = review.model_copy(
        update={"columns": (first_column, overlapping_column)}
    )

    with pytest.raises(ValueError, match="multiple columns"):
        apply_page_layout_review(layout_map, overlapping_review)


def test_review_must_account_for_exact_page_observation_inventory() -> None:
    layout_map = build_page_layout_map(_spatial_map())
    review = _review(layout_map).model_copy(
        update={
            "unresolved_observation_ids": ("9" * 64,),
            "unresolved_reason": "unknown observation reference in test fixture",
            "disposition_reason": "fixture contains an invalid unresolved reference",
            "disposition": "partial_region_map",
        }
    )

    with pytest.raises(ValueError, match="unknown observation"):
        apply_page_layout_review(layout_map, review)


def test_page_layout_relationship_limit_fails_without_partial_map() -> None:
    with pytest.raises(ValueError, match="no partial map was returned"):
        build_page_layout_map(_spatial_map(), max_spatial_relationships=1)



def test_page_layout_comparison_limit_fails_without_partial_map() -> None:
    with pytest.raises(ValueError, match="comparison limit exceeded; no partial map"):
        build_page_layout_map(_spatial_map(), max_spatial_comparisons=1)
