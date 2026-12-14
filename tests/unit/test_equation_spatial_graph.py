"""Tests for page-wide spatial maps and global symbol-layout resolution."""

from __future__ import annotations

from learning_platform.prototypes.equations.layout_reconstructor import GeometryReconstructor
from learning_platform.prototypes.equations.models import (
    BlockObservation,
    CharacterObservation,
    DrawingObservation,
    LineObservation,
    PageObservation,
    SpanObservation,
    TextTraceCharacter,
    TextTraceObservation,
)
from learning_platform.prototypes.equations.reconstruction_models import GlyphBox, LayoutRelation
from learning_platform.prototypes.equations.spatial_graph import build_page_spatial_map, resolve_layout_graph


def _span(text: str, x: float, y: float, *, size: float = 12.0) -> SpanObservation:
    characters = tuple(
        CharacterObservation(
            index=index,
            value=value,
            bbox=(x + index * 8, y, x + index * 8 + 7, y + 12),
            origin=(x + index * 8, y + 12),
        )
        for index, value in enumerate(text)
    )
    return SpanObservation(
        index=0,
        text=text,
        bbox=(x, y, x + len(text) * 8, y + 12),
        origin=(x, y + 12),
        font="Test",
        size=size,
        characters=characters,
    )


def _page() -> PageObservation:
    return PageObservation(
        page_index=0,
        width=240,
        height=160,
        rotation=0,
        text_unsorted="x y z",
        text_sorted="x y z",
        span_stream_text="xyz",
        character_stream_text="xyz",
        blocks=(
            BlockObservation(
                index=0,
                block_type=0,
                lines=(
                    LineObservation(
                        index=0,
                        bbox=(20, 20, 70, 32),
                        spans=(_span("xyz", 20, 20),),
                    ),
                    LineObservation(
                        index=1,
                        bbox=(20, 55, 70, 67),
                        spans=(_span("abc", 20, 55),),
                    ),
                ),
            ),
            BlockObservation(
                index=1,
                block_type=0,
                lines=(
                    LineObservation(
                        index=0,
                        bbox=(120, 20, 150, 32),
                        spans=(_span("uv", 120, 20),),
                    ),
                ),
            ),
        ),
        drawings=(
            DrawingObservation(
                index=0,
                bbox=(18, 40, 55, 41),
                item_count=1,
                width=0.5,
            ),
        ),
        word_count_unsorted=3,
        word_count_sorted=3,
        character_count=8,
    )


def test_spatial_map_keeps_page_inventory_and_overlapping_region_hypotheses() -> None:
    result = GeometryReconstructor().reconstruct("page-map", _page())
    spatial_map = result.spatial_map

    assert spatial_map is not None
    assert spatial_map.coordinate_system == "pymupdf-top-left-y-down-points"
    assert len([node for node in spatial_map.nodes if node.kind == "glyph"]) == 8
    assert any(node.kind == "drawing" for node in spatial_map.nodes)
    assert any(region.kind == "page" for region in spatial_map.regions)
    assert any(region.kind == "block" for region in spatial_map.regions)
    assert any(region.kind == "line" for region in spatial_map.regions)
    assert all(
        set(region.node_ids).issubset({node.node_id for node in spatial_map.nodes})
        for region in spatial_map.regions
    )


def test_spatial_graph_retains_los_and_blocked_non_los_candidates() -> None:
    page = PageObservation(
        page_index=0,
        width=100,
        height=60,
        rotation=0,
        text_unsorted="xyz",
        text_sorted="xyz",
        span_stream_text="xyz",
        character_stream_text="xyz",
        blocks=(
            BlockObservation(
                index=0,
                block_type=0,
                lines=(
                    LineObservation(
                        index=0,
                        bbox=(10, 20, 40, 32),
                        spans=(
                            SpanObservation(
                                index=0,
                                text="xyz",
                                font="Test",
                                size=12,
                                characters=(
                                    CharacterObservation(
                                        index=0, value="x", bbox=(10, 20, 15, 32),
                                        origin=(10, 32),
                                    ),
                                    CharacterObservation(
                                        index=1, value="y", bbox=(17, 20, 22, 32),
                                        origin=(17, 32),
                                    ),
                                    CharacterObservation(
                                        index=2, value="z", bbox=(24, 20, 29, 32),
                                        origin=(24, 32),
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            ),
        ),
        word_count_unsorted=1,
        word_count_sorted=1,
        character_count=3,
    )
    result = GeometryReconstructor().reconstruct("los", page)
    edges = result.spatial_map.candidate_edges

    assert any(edge.channel == "los" for edge in edges)
    assert any(
        edge.channel == "non_los"
        and any(item.startswith("occluded-by:") for item in edge.evidence)
        for edge in edges
    )


def test_global_resolver_preserves_tied_conflicting_parses() -> None:
    relations = (
        LayoutRelation(
            relation="fraction",
            anchor_glyph_indices=(),
            operand_groups=(("numerator", (0, 1)), ("denominator", (2,))),
            evidence=("candidate-a",),
            confidence=0.8,
        ),
        LayoutRelation(
            relation="fraction",
            anchor_glyph_indices=(),
            operand_groups=(("numerator", (0,)), ("denominator", (1, 3))),
            evidence=("candidate-b",),
            confidence=0.8,
        ),
    )

    resolved = resolve_layout_graph(relations)

    assert resolved.selected_relation_indices == ()
    assert resolved.unresolved_relation_indices == (0, 1)
    assert {item.relation_indices for item in resolved.alternatives} == {(0,), (1,)}
    assert resolved.slt_nodes == ()


def test_global_resolver_allows_nested_structures_and_builds_slt() -> None:
    relations = (
        LayoutRelation(
            relation="fraction",
            anchor_glyph_indices=(),
            operand_groups=(("numerator", (0, 1, 2)), ("denominator", (3, 4))),
            evidence=("outer-fraction",),
            confidence=0.7,
        ),
        LayoutRelation(
            relation="radical",
            anchor_glyph_indices=(1,),
            operand_groups=(("radicand", (2,)),),
            evidence=("nested-radical",),
            confidence=0.6,
        ),
    )

    resolved = resolve_layout_graph(relations)

    assert resolved.selected_relation_indices == (0, 1)
    assert resolved.unresolved_relation_indices == ()
    assert len(resolved.slt_nodes) == 2
    parent = next(node for node in resolved.slt_nodes if node.relation == "fraction")
    child = next(node for node in resolved.slt_nodes if node.relation == "radical")
    assert child.node_id in parent.child_node_ids
    assert resolved.slt_root_node_ids == (parent.node_id,)


def test_global_resolver_abstains_on_incomplete_operand_groups() -> None:
    relation = LayoutRelation(
        relation="fraction",
        anchor_glyph_indices=(),
        operand_groups=(("numerator", (0,)), ("denominator", ())),
        evidence=("incomplete",),
        confidence=0.9,
    )

    resolved = resolve_layout_graph((relation,))

    assert resolved.selected_relation_indices == ()
    assert resolved.unresolved_relation_indices == (0,)
    assert any("empty-required-operand" in item for item in resolved.diagnostics)


def _fraction(numerator: tuple[int, ...], denominator: tuple[int, ...], confidence: float = 0.5, group: str | None = None) -> LayoutRelation:
    return LayoutRelation(
        relation="fraction",
        anchor_glyph_indices=(),
        operand_groups=(("numerator", numerator), ("denominator", denominator)),
        evidence=("test",),
        confidence=confidence,
        candidate_group_id=group,
    )


def test_duplicate_relation_hypotheses_emit_one_slt_node() -> None:
    resolved = resolve_layout_graph((_fraction((0,), (1,)), _fraction((0,), (1,), 0.8)))
    assert resolved.selected_relation_indices == (1,)
    assert resolved.duplicate_relation_groups == ((0, 1),)
    assert len(resolved.slt_nodes) == 1


def test_nested_child_must_fit_inside_one_parent_operand_role() -> None:
    parent = _fraction((0, 1, 2), (3, 4), 0.9)
    child = LayoutRelation(
        relation="radical",
        anchor_glyph_indices=(1,),
        operand_groups=(("radicand", (3,)),),
        evidence=("cross-role",),
        confidence=0.8,
    )
    resolved = resolve_layout_graph((parent, child))
    assert resolved.selected_relation_indices == (0,)
    assert resolved.unresolved_relation_indices == (1,)
    assert len(resolved.slt_nodes) == 1
    assert resolved.slt_root_node_ids == ("slt-relation-0",)


def test_global_alternatives_combine_independent_conflict_components() -> None:
    relations = (
        _fraction((0,), (1, 2), 0.5, "bar-a"),
        _fraction((0, 2), (1,), 0.5, "bar-a"),
        _fraction((3,), (4, 5), 0.5, "bar-b"),
        _fraction((3, 5), (4,), 0.5, "bar-b"),
    )
    resolved = resolve_layout_graph(relations)
    assert resolved.selected_relation_indices == ()
    assert {item.relation_indices for item in resolved.alternatives} == {
        (0, 2), (0, 3), (1, 2), (1, 3)
    }
    assert resolved.alternatives_complete


def test_confidence_prefers_stronger_candidate_to_two_weak_alternatives() -> None:
    relations = (
        _fraction((0,), (1,), 0.99),
        _fraction((0, 2), (1,), 0.10),
        _fraction((0,), (1, 2), 0.10),
    )
    resolved = resolve_layout_graph(relations)
    assert resolved.selected_relation_indices == (0,)


def test_same_detector_group_conflicts_even_without_shared_glyphs() -> None:
    resolved = resolve_layout_graph((
        _fraction((0,), (1,), 0.6, "bar"),
        _fraction((2,), (3,), 0.6, "bar"),
    ))
    assert resolved.selected_relation_indices == ()
    assert {item.relation_indices for item in resolved.alternatives} == {(0,), (1,)}


def test_text_trace_characters_are_first_class_spatial_nodes() -> None:
    page = _page().model_copy(update={
        "text_traces": (
            TextTraceObservation(
                index=7, font="TraceFont", size=11.0, sequence_number=42,
                writing_mode=0, bidi_level=0, direction=(1.0, 0.0),
                character_count=2, text="xy",
                characters=(
                    TextTraceCharacter(value="x", glyph_id=120, origin=(20, 32), bbox=(20, 20, 27, 32)),
                    TextTraceCharacter(value="y", glyph_id=121, origin=(28, 32), bbox=None),
                ),
            ),
        )
    })
    spatial_map = build_page_spatial_map(page, (), ())
    trace_nodes = [node for node in spatial_map.nodes if node.kind == "text_trace"]
    assert len(trace_nodes) == 2
    assert trace_nodes[0].node_id == "p0:t7:c0"
    assert trace_nodes[0].glyph_id == 120
    assert trace_nodes[0].font == "TraceFont"
    assert trace_nodes[0].font_size == 11.0
    assert trace_nodes[0].trace_text == "xy"
    assert trace_nodes[0].trace_character_count == 2
    assert trace_nodes[0].sequence_number == 42
    assert trace_nodes[1].bbox is None
    assert trace_nodes[1].value == "y"
    assert any(region.kind == "text_trace" for region in spatial_map.regions)


def test_resolver_consumes_relation_tagged_spatial_edges() -> None:
    page = _page()
    glyphs = GeometryReconstructor().reconstruct("graph-input", page).glyphs
    relation = _fraction((0,), (1,))
    spatial_map = build_page_spatial_map(page, glyphs, (relation,))
    assert any(edge.relation == "structural_candidate" for edge in spatial_map.candidate_edges)
    assert resolve_layout_graph((relation,), spatial_map=spatial_map).selected_relation_indices == (0,)

    disconnected_map = spatial_map.model_copy(update={"candidate_edges": ()})
    disconnected = resolve_layout_graph((relation,), spatial_map=disconnected_map)
    assert disconnected.selected_relation_indices == ()
    assert disconnected.unresolved_relation_indices == (0,)
    assert any("spatial-graph-ownership-disconnected" in item for item in disconnected.diagnostics)


def test_equal_distance_fraction_rows_are_preserved_as_alternatives() -> None:
    page = PageObservation(
        page_index=0,
        width=100,
        height=60,
        rotation=0,
        text_unsorted="abc",
        text_sorted="abc",
        span_stream_text="abc",
        character_stream_text="abc",
        blocks=(
            BlockObservation(
                index=0, block_type=0,
                lines=(LineObservation(index=0, bbox=(20, 8, 27, 20), spans=(_span("a", 20, 8),)),),
            ),
            BlockObservation(
                index=1, block_type=0,
                lines=(LineObservation(index=0, bbox=(40, 8, 47, 20), spans=(_span("b", 40, 8),)),),
            ),
            BlockObservation(
                index=2, block_type=0,
                lines=(LineObservation(index=0, bbox=(20, 30, 27, 42), spans=(_span("c", 20, 30),)),),
            ),
        ),
        drawings=(DrawingObservation(index=0, bbox=(15, 25, 60, 26), item_count=1, width=0.5),),
        word_count_unsorted=3,
        word_count_sorted=3,
        character_count=3,
    )
    reconstruction = GeometryReconstructor().reconstruct("equal-row-tie", page)
    assert len(reconstruction.relations) == 2
    assert {relation.candidate_group_id for relation in reconstruction.relations} == {
        "fraction-bar:0"
    }
    assert reconstruction.graph_resolution is not None
    assert reconstruction.graph_resolution.selected_relation_indices == ()
    assert {
        alternative.relation_indices
        for alternative in reconstruction.graph_resolution.alternatives
    } == {(0,), (1,)}
