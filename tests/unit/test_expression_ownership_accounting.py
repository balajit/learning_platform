from __future__ import annotations

from learning_platform.prototypes.equations.reconstruction_compare import compare_structures
from learning_platform.prototypes.equations.reconstruction_models import (
    GeometryReconstruction,
    GlyphBox,
    LayoutRelation,
    SourceExpressionNode,
)


def _glyph(value: str, index: int) -> GlyphBox:
    return GlyphBox(
        value=value,
        bbox=(float(index * 10), 10.0, float(index * 10 + 8), 20.0),
        block_index=0,
        line_index=0,
        span_index=0,
        character_index=index,
    )


def _fraction(node_id: str, numerator: SourceExpressionNode, denominator: SourceExpressionNode) -> SourceExpressionNode:
    return SourceExpressionNode(
        node_id=node_id,
        kind="fraction",
        value="frac",
        children=(numerator, denominator),
        source_start=0,
        source_end=10,
    )


def _leaf(node_id: str, value: str, kind: str = "symbol") -> SourceExpressionNode:
    return SourceExpressionNode(
        node_id=node_id,
        kind=kind,
        value=value,
        source_start=0,
        source_end=1,
    )


def test_ownership_accounting_reports_unassigned_multiply_and_incorrect_glyphs() -> None:
    source = _fraction("f0", _leaf("n", "x"), _leaf("d", "y"))
    geometry = GeometryReconstruction(
        entry_id="ownership-audit",
        page_index=0,
        glyphs=tuple(_glyph(value, index) for index, value in enumerate("xyz?")),
        candidates=(),
        relations=(
            LayoutRelation(
                relation="fraction",
                anchor_glyph_indices=(),
                operand_groups=(("numerator", (0, 2)), ("denominator", (0, 1))),
                evidence=("test-fixture",),
                confidence=1.0,
            ),
        ),
    )

    result = compare_structures("ownership-audit", source, geometry)

    assert result.ownership_accounting_complete is True
    assert result.glyph_count == result.accounted_glyph_count == 4
    assert result.unassigned_glyph_indices == (3,)
    assert result.multiply_assigned_glyph_indices == (0,)
    assert set(result.incorrectly_assigned_glyph_indices) == {0, 2}
    assert result.glyph_ownership[0].is_multiply_assigned
    assert result.glyph_ownership[0].is_incorrectly_assigned
    assert result.glyph_ownership[3].disposition == "unassigned"


def test_nested_relationships_have_source_and_observed_containment_and_type_metrics() -> None:
    inner = _fraction("inner", _leaf("inner-n", "x"), _leaf("inner-d", "y"))
    outer_numerator = SourceExpressionNode(
        node_id="outer-n",
        kind="group",
        children=(inner,),
        source_start=0,
        source_end=4,
    )
    source = _fraction("outer", outer_numerator, _leaf("outer-d", "z"))

    geometry = GeometryReconstruction(
        entry_id="nested-fractions",
        page_index=0,
        glyphs=tuple(_glyph(value, index) for index, value in enumerate("xyz")),
        candidates=(),
        relations=(
            LayoutRelation(
                relation="fraction",
                anchor_glyph_indices=(),
                operand_groups=(("numerator", (0, 1)), ("denominator", (2,))),
                evidence=("outer-region",),
                confidence=1.0,
            ),
            LayoutRelation(
                relation="fraction",
                anchor_glyph_indices=(),
                operand_groups=(("numerator", (0,)), ("denominator", (1,))),
                evidence=("inner-region",),
                confidence=1.0,
            ),
        ),
    )

    result = compare_structures("nested-fractions", source, geometry)

    source_edges = [edge for edge in result.containment_edges if edge.layer == "source"]
    observed_edges = [edge for edge in result.containment_edges if edge.layer == "observed"]
    assert any(edge.parent_id == "fraction:outer" and edge.child_id == "fraction:inner" for edge in source_edges)
    assert any(edge.parent_id == "layout:0" and edge.child_id == "layout:1" for edge in observed_edges)
    assert result.multiply_assigned_glyph_indices == ()
    assert result.matched_containment_edges == ("fraction:outer->fraction:inner",)
    assert result.missing_containment_edges == ()
    assert result.extra_containment_edges == ()
    assert result.containment_status == "exact"
    assert result.status == "relationship_match"
    fraction_metrics = next(item for item in result.relation_type_metrics if item.relation == "fraction")
    assert fraction_metrics.expected_relationship_count == 2
    assert fraction_metrics.scorable_expected_relationship_count == 2
    assert fraction_metrics.unscorable_expected_relationship_count == 0
    assert fraction_metrics.observed_relationship_count == 2
    assert fraction_metrics.scorable_observed_relationship_count == 2
    assert fraction_metrics.precision == 1.0
    assert fraction_metrics.recall == 1.0
    assert fraction_metrics.token_precision == 1.0
    assert fraction_metrics.token_recall == 1.0
    assert result.ownership_accounting_complete is True


    broken_geometry = geometry.model_copy(update={
        "relations": (
            LayoutRelation(
                relation="fraction",
                anchor_glyph_indices=(),
                operand_groups=(("numerator", (0,)), ("denominator", (2,))),
                evidence=("outer-region-missing-child-glyph",),
                confidence=0.5,
            ),
            geometry.relations[1],
        )
    })
    broken_result = compare_structures("nested-fractions-broken", source, broken_geometry)
    assert broken_result.missing_containment_edges == ("fraction:outer->fraction:inner",)
    assert broken_result.containment_status == "mismatch"
    assert broken_result.status == "partial_relationship_match"


def test_unpositioned_character_observations_are_preserved_and_accounted() -> None:
    from learning_platform.prototypes.equations.layout_reconstructor import GeometryReconstructor
    from learning_platform.prototypes.equations.models import (
        BlockObservation,
        CharacterObservation,
        LineObservation,
        PageObservation,
        SpanObservation,
    )

    character = CharacterObservation(index=0, value="?", bbox=None, origin=None)
    span = SpanObservation(
        index=0,
        text="?",
        bbox=None,
        origin=None,
        font="Unknown",
        size=12.0,
        characters=(character,),
    )
    page = PageObservation(
        page_index=0,
        width=100,
        height=100,
        rotation=0,
        text_unsorted="?",
        text_sorted="?",
        span_stream_text="?",
        character_stream_text="?",
        blocks=(BlockObservation(index=0, block_type=0, lines=(
            LineObservation(index=0, bbox=None, spans=(span,)),
        )),),
        word_count_unsorted=1,
        word_count_sorted=1,
        character_count=1,
    )
    geometry = GeometryReconstructor().reconstruct("unpositioned", page)
    source = SourceExpressionNode(
        node_id="root",
        kind="sequence",
        source_start=0,
        source_end=1,
    )

    result = compare_structures("unpositioned", source, geometry)

    assert len(geometry.glyphs) == 1
    assert geometry.reader_character_observation_count == 1
    assert geometry.input_character_observation_count == 1
    assert geometry.preserved_character_observation_count == 1
    assert geometry.observation_accounting_complete is True
    assert geometry.glyphs[0].value == "?"
    assert geometry.glyphs[0].bbox is None
    assert result.ownership_accounting_complete is True
    assert result.end_to_end_glyph_accounting_complete is True
    assert result.unassigned_glyph_indices == (0,)


def test_unscorable_source_operand_does_not_create_false_assignment_or_relation_metrics() -> None:
    source = _fraction(
        "unsupported-fraction",
        _leaf("unknown", "unknown-command", kind="command"),
        _leaf("denominator", "y"),
    )
    geometry = GeometryReconstruction(
        entry_id="unsupported-fraction",
        page_index=0,
        glyphs=(_glyph("?", 0), _glyph("y", 1)),
        candidates=(),
        relations=(
            LayoutRelation(
                relation="fraction",
                anchor_glyph_indices=(),
                operand_groups=(("numerator", (0,)), ("denominator", (1,))),
                evidence=("test-fixture",),
                confidence=1.0,
            ),
        ),
    )

    result = compare_structures("unsupported-fraction", source, geometry)
    metrics = next(item for item in result.relation_type_metrics if item.relation == "fraction")

    assert metrics.expected_relationship_count == 1
    assert metrics.scorable_expected_relationship_count == 0
    assert metrics.unscorable_expected_relationship_count == 1
    assert metrics.precision is None
    assert metrics.recall is None
    assert result.incorrectly_assigned_glyph_indices == ()


def test_extra_observed_relation_reduces_per_type_precision_and_is_reported() -> None:
    source = _fraction("expected", _leaf("n", "x"), _leaf("d", "y"))
    geometry = GeometryReconstruction(
        entry_id="extra-relation",
        page_index=0,
        glyphs=tuple(_glyph(value, index) for index, value in enumerate("xyz")),
        candidates=(),
        relations=(
            LayoutRelation(
                relation="fraction",
                anchor_glyph_indices=(),
                operand_groups=(("numerator", (0,)), ("denominator", (1,))),
                evidence=("correct-relation",),
                confidence=1.0,
            ),
            LayoutRelation(
                relation="fraction",
                anchor_glyph_indices=(),
                operand_groups=(("numerator", (2,)), ("denominator", ())),
                evidence=("extra-relation",),
                confidence=0.5,
            ),
        ),
    )

    result = compare_structures("extra-relation", source, geometry)
    metrics = next(item for item in result.relation_type_metrics if item.relation == "fraction")

    assert result.extra_observed_relationship_count == 1
    assert metrics.expected_relationship_count == 1
    assert metrics.observed_relationship_count == 2
    assert metrics.exact_relationship_count == 1
    assert metrics.precision == 0.5
    assert metrics.recall == 1.0
    assert metrics.token_precision == 2 / 3
    assert result.incorrectly_assigned_glyph_indices == (2,)
