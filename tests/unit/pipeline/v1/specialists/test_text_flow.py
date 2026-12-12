from learning_platform.models.v1.document import SourceAddress
from learning_platform.pipeline.v1.mapper.pdfmapperpmp_to_cd_mapper import (
    CapturedTextBlock,
    CapturedTextSpan,
)
from learning_platform.pipeline.v1.specialists.text_flow import (
    _layout_list_span_ids,
    compose_text_lines,
)


def _span(block: int, line: int, span: int, text: str, x0: float, y0: float):
    return CapturedTextSpan(
        source_address=SourceAddress(
            provider="pymupdf", document_id="doc", page_number=1,
            element_type="text_span", native_position=(block, line, span),
            stable_id=f"span-{block}-{line}-{span}",
        ),
        text=text, bounds=(x0, y0, x0 + max(4.0, len(text) * 4.0), y0 + 10.0),
    )


def _block(spans, line_geometry):
    return CapturedTextBlock(
        source_address=SourceAddress(
            provider="pymupdf", document_id="doc", page_number=1,
            element_type="text_block", native_position=(0,), stable_id="block-0",
        ),
        spans=spans, line_geometry=line_geometry,
    )


def test_wraps_adjacent_lines_into_one_candidate_when_geometry_supports_it():
    block = _block(
        [_span(0, 0, 0, "A paragraph begins", 20, 20),
         _span(0, 1, 0, "and continues here.", 20, 32)],
        [
            {"line_index": 0, "bounds": [20, 20, 110, 30], "direction": [1, 0], "writing_mode": 0},
            {"line_index": 1, "bounds": [20, 32, 110, 42], "direction": [1, 0], "writing_mode": 0},
        ],
    )
    groups = compose_text_lines(block)
    assert len(groups) == 1
    assert groups[0].line_indices == (0, 1)
    assert groups[0].grouping_status == "multi_line_candidate"
    assert groups[0].span_ids == ("span-0-0-0", "span-0-1-0")
    assert len(groups[0].boundary_decisions) == 1
    assert groups[0].boundary_decisions[0].decision == "join_candidate"
    assert groups[0].boundary_decisions[0].previous_line_index == 0
    assert groups[0].boundary_decisions[0].current_line_index == 1


def test_large_vertical_gap_splits_paragraph_candidates():
    block = _block(
        [_span(0, 0, 0, "First paragraph.", 20, 20),
         _span(0, 1, 0, "Second paragraph.", 20, 60)],
        [
            {"line_index": 0, "bounds": [20, 20, 100, 30], "direction": [1, 0], "writing_mode": 0},
            {"line_index": 1, "bounds": [20, 60, 100, 70], "direction": [1, 0], "writing_mode": 0},
        ],
    )
    groups = compose_text_lines(block)
    assert len(groups) == 2
    assert all(item.grouping_status == "single_line_flow_unit" for item in groups)
    assert groups[1].boundary_decisions[0].decision == "preserve_separate_flow_units"
    assert "vertical line gap" in groups[1].boundary_decisions[0].reason


def test_indent_change_and_rotated_direction_prevent_cross_line_merge():
    indented = _block(
        [_span(0, 0, 0, "Body line", 20, 20), _span(0, 1, 0, "Indented line", 40, 32)],
        [
            {"line_index": 0, "bounds": [20, 20, 100, 30], "direction": [1, 0], "writing_mode": 0},
            {"line_index": 1, "bounds": [40, 32, 120, 42], "direction": [1, 0], "writing_mode": 0},
        ],
    )
    rotated = _block(
        [_span(0, 0, 0, "Horizontal", 20, 20), _span(0, 1, 0, "Vertical", 20, 32)],
        [
            {"line_index": 0, "bounds": [20, 20, 100, 30], "direction": [1, 0], "writing_mode": 0},
            {"line_index": 1, "bounds": [20, 32, 30, 100], "direction": [0, 1], "writing_mode": 1},
        ],
    )
    assert len(compose_text_lines(indented)) == 2
    assert len(compose_text_lines(rotated)) == 2


def test_missing_geometry_does_not_cause_proximity_based_merge():
    spans = [
        _span(0, 0, 0, "One", 20, 20).model_copy(update={"bounds": None}),
        _span(0, 1, 0, "Two", 20, 32).model_copy(update={"bounds": None}),
    ]
    block = _block(
        spans,
        [
            {"line_index": 0, "bounds": None, "direction": [1, 0], "writing_mode": 0},
            {"line_index": 1, "bounds": None, "direction": [1, 0], "writing_mode": 0},
        ],
    )
    groups = compose_text_lines(block)
    assert len(groups) == 2
    assert groups[1].boundary_reason == "line geometry unavailable; preserve separate flow units"


def test_multiple_spans_on_one_line_keep_individual_source_identity_and_sequence():
    block = _block(
        [_span(0, 0, 1, "world", 60, 20), _span(0, 0, 0, "Hello ", 20, 20)],
        [{"line_index": 0, "bounds": [20, 20, 100, 30], "direction": [1, 0], "writing_mode": 0}],
    )
    groups = compose_text_lines(block)
    assert len(groups) == 1
    assert groups[0].span_ids == ("span-0-0-0", "span-0-0-1")


def test_span_native_identity_must_match_containing_block():
    block = _block([_span(1, 0, 0, "foreign", 20, 20)], [])
    try:
        compose_text_lines(block)
    except ValueError as exc:
        assert "different native text block" in str(exc)
    else:
        raise AssertionError("foreign span identity must be rejected")


def test_text_probe_distinguishes_successful_absence_from_capture_failure():
    from types import SimpleNamespace

    from learning_platform.pipeline.v1.specialists.text_flow import TextFlowSpecialist

    specialist = TextFlowSpecialist()
    absent_index = SimpleNamespace(
        entries=[],
        coverage=[SimpleNamespace(
            scope_kind="page", page_number=1, facet_name="text", status="checked_absent",
        )],
    )
    failed_index = SimpleNamespace(
        entries=[],
        coverage=[SimpleNamespace(
            scope_kind="page", page_number=1, facet_name="text", status="capture_failed",
        )],
    )
    unsupported_index = SimpleNamespace(
        entries=[],
        coverage=[SimpleNamespace(
            scope_kind="page", page_number=1, facet_name="text", status="unsupported",
        )],
    )
    assert specialist.probe(absent_index, 1).status == "not_applicable"
    assert specialist.probe(failed_index, 1).status == "unavailable"
    assert specialist.probe(unsupported_index, 1).status == "unsupported"


def test_text_probe_selects_page_when_p2_has_addressable_spans():
    from types import SimpleNamespace

    from learning_platform.pipeline.v1.specialists.text_flow import TextFlowSpecialist

    index = SimpleNamespace(
        entries=[SimpleNamespace(
            reference_kind="source_address",
            source_address=SimpleNamespace(
                page_number=4, element_type="text_span", stable_id="span-4-1",
            ),
        )],
        coverage=[],
    )
    proposal = TextFlowSpecialist().probe(index, 4)
    assert proposal.status == "applicable"
    assert proposal.evidence_source_ids == ("span-4-1",)


def test_skipped_native_line_is_a_hard_paragraph_boundary() -> None:
    block = _block(
        [
            _span(0, 0, 0, "ordinary before", 10, 10),
            _span(0, 2, 0, "ordinary after", 10, 30),
        ],
        [
            {"line_index": 0, "bounds": (10, 10, 100, 20), "direction": (1, 0), "writing_mode": 0},
            {"line_index": 2, "bounds": (10, 30, 100, 40), "direction": (1, 0), "writing_mode": 0},
        ],
    )

    groups = compose_text_lines(block)

    assert len(groups) == 2
    assert all(len(group.line_indices) == 1 for group in groups)
    assert groups[1].boundary_reason == (
        "one or more intervening native lines are owned by another specialist"
    )


def test_layout_list_metadata_without_item_details_defers_the_page() -> None:
    spans = (
        _span(0, 0, 0, "ordinary text", 10, 10),
        _span(0, 1, 0, "another line", 10, 30),
    )

    reserved = _layout_list_span_ids(
        ({"types": ["list"], "page_start": 1, "page_end": 1, "lists": []},),
        1,
        spans,
    )

    assert reserved == {span.source_address.stable_id for span in spans}


def test_layout_list_item_text_fallback_resolves_original_spans() -> None:
    spans = (
        _span(0, 0, 0, "1.", 10, 10),
        _span(0, 0, 1, " A list item", 20, 10),
        _span(0, 1, 0, "ordinary paragraph", 10, 30),
    )

    reserved = _layout_list_span_ids(
        ({
            "types": ["list"],
            "page_start": 1,
            "page_end": 1,
            "lists": [{"items": [{"text": "1. A list item", "page": 1}]}],
        },),
        1,
        spans,
    )

    assert reserved == {"span-0-0-0", "span-0-0-1"}
