"""Trace-to-RAWDICT correspondence remains explicit and ambiguity-aware."""

from learning_platform.prototypes.equations.models import (
    BlockObservation,
    CharacterObservation,
    LineObservation,
    PageObservation,
    SpanObservation,
    TextTraceCharacter,
    TextTraceObservation,
)
from learning_platform.prototypes.equations.reconstruction_models import GlyphBox
from learning_platform.prototypes.equations.spatial_graph import build_page_spatial_map


def _span(index: int, value: str, bbox: tuple[float, float, float, float]) -> SpanObservation:
    character = CharacterObservation(
        index=0, value=value, bbox=bbox, origin=(bbox[0], bbox[3])
    )
    return SpanObservation(
        index=index, text=value, bbox=bbox, origin=(bbox[0], bbox[3]),
        font="TestFont", size=12.0, characters=(character,),
    )


def test_trace_to_glyph_correspondence_matches_and_preserves_ambiguity() -> None:
    duplicate_box = (10.0, 20.0, 18.0, 32.0)
    unique_box = (40.0, 20.0, 48.0, 32.0)
    page = PageObservation(
        page_index=0, width=100, height=100, rotation=0,
        text_unsorted="xxy", text_sorted="xxy", span_stream_text="xxy",
        character_stream_text="xxy",
        blocks=(BlockObservation(
            index=0, block_type=0,
            lines=(LineObservation(
                index=0, bbox=(10, 20, 48, 32),
                spans=(
                    _span(0, "x", duplicate_box),
                    _span(1, "x", duplicate_box),
                    _span(2, "y", unique_box),
                ),
            ),),
        ),),
        text_traces=(TextTraceObservation(
            index=0, font="TestFont", size=12.0, sequence_number=1,
            character_count=3, text="xyz",
            characters=(
                TextTraceCharacter(value="x", glyph_id=41, origin=(10, 32), bbox=duplicate_box),
                TextTraceCharacter(value="y", glyph_id=42, origin=(40, 32), bbox=unique_box),
                TextTraceCharacter(value="z", glyph_id=43, origin=(70, 32), bbox=(70, 20, 78, 32)),
            ),
        ),),
        word_count_unsorted=1, word_count_sorted=1, character_count=3,
    )
    glyphs = (
        GlyphBox(value="x", bbox=duplicate_box, origin=(10, 32), font="TestFont",
            font_size=12.0, block_index=0, line_index=0, span_index=0, character_index=0),
        GlyphBox(value="x", bbox=duplicate_box, origin=(10, 32), font="TestFont",
            font_size=12.0, block_index=0, line_index=0, span_index=1, character_index=0),
        GlyphBox(value="y", bbox=unique_box, origin=(40, 32), font="TestFont",
            font_size=12.0, block_index=0, line_index=0, span_index=2, character_index=0),
    )

    spatial_map = build_page_spatial_map(page, glyphs, ())
    correspondence = {
        item.trace_node_id: item for item in spatial_map.trace_glyph_correspondences
    }

    ambiguous = correspondence["p0:t0:c0"]
    assert ambiguous.status == "ambiguous"
    assert set(ambiguous.candidate_glyph_node_ids) == {"p0:g0", "p0:g1"}
    matched = correspondence["p0:t0:c1"]
    assert matched.status == "matched"
    assert matched.matched_glyph_node_id == "p0:g2"
    unmatched = correspondence["p0:t0:c2"]
    assert unmatched.status == "unmatched"
    assert unmatched.matched_glyph_node_id is None

    # The two observation channels remain separate; correspondence is an
    # explicit relation, not destructive node merging or glyph-ID equality.
    assert {node.node_id for node in spatial_map.nodes if node.kind == "glyph"} >= {
        "p0:g0", "p0:g1", "p0:g2"
    }
    assert {node.node_id for node in spatial_map.nodes if node.kind == "text_trace"} >= {
        "p0:t0:c0", "p0:t0:c1", "p0:t0:c2"
    }


def test_trace_correspondence_does_not_assign_one_rawdict_glyph_twice() -> None:
    bbox = (20.0, 30.0, 28.0, 42.0)
    page = PageObservation(
        page_index=0, width=100, height=100, rotation=0,
        text_unsorted="a", text_sorted="a", span_stream_text="a",
        character_stream_text="a",
        blocks=(BlockObservation(
            index=0, block_type=0,
            lines=(LineObservation(
                index=0, bbox=bbox, spans=(_span(0, "a", bbox),),
            ),),
        ),),
        text_traces=(
            TextTraceObservation(
                index=0, font="TestFont", size=12.0, sequence_number=1,
                character_count=1, text="a",
                characters=(TextTraceCharacter(
                    value="a", glyph_id=10, origin=(20, 42), bbox=bbox,
                ),),
            ),
            TextTraceObservation(
                index=1, font="TestFont", size=12.0, sequence_number=2,
                character_count=1, text="a",
                characters=(TextTraceCharacter(
                    value="a", glyph_id=11, origin=(20, 42), bbox=bbox,
                ),),
            ),
        ),
        word_count_unsorted=1, word_count_sorted=1, character_count=1,
    )
    glyph = GlyphBox(
        value="a", bbox=bbox, origin=(20, 42), font="TestFont",
        font_size=12.0, block_index=0, line_index=0, span_index=0,
        character_index=0,
    )

    correspondences = build_page_spatial_map(page, (glyph,), ()).trace_glyph_correspondences

    assert len(correspondences) == 2
    assert {item.status for item in correspondences} == {"ambiguous"}
    assert all(item.matched_glyph_node_id is None for item in correspondences)
    assert all(item.candidate_glyph_node_ids == ("p0:g0",) for item in correspondences)
