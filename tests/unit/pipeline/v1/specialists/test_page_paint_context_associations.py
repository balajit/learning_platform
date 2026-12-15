from __future__ import annotations

from pathlib import Path

from learning_platform.models.v1.document import PageGeometry
from learning_platform.pipeline.v1.admission import ProcessingLimits, admit_source
from learning_platform.pipeline.v1.capture.archive import load_capture_archive
from learning_platform.pipeline.v1.capture.coordinator import capture_pdf_to_archive
from learning_platform.pipeline.v1.capture.pymupdf.profile import create_pymupdf_capture_profile
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    EvidenceLocation,
    FacetCoverage,
    build_source_observation_index,
)
from learning_platform.pipeline.v1.specialists.notation_evidence import (
    NotationObservationLocator,
    PageSpatialMap,
    SpatialObservation,
    build_page_spatial_map,
)
from learning_platform.pipeline.v1.specialists.page_paint_context_associations import (
    PaintEventContextAssociation,
    build_page_paint_context_association_map,
)


def _page_map(
    *,
    events: list[dict[str, object]],
    records: list[dict[str, object]],
    drawings_status: str = "observed",
    bboxlog_status: str = "observed",
) -> PageSpatialMap:
    observations: list[SpatialObservation] = []
    for index, event in enumerate(events):
        observations.append(SpatialObservation(
            observation_id=f"{index + 1:064x}",
            page_number=1,
            kind="bboxlog_event",
            locator=NotationObservationLocator(
                p2_identity_key=("facet", "page", "1", "bboxlog"),
                evidence_location=EvidenceLocation(
                    section="page_observations", path="/0/bboxlog", role="identity"
                ),
                nested_path=(index,),
            ),
            source_order=(index,),
            bounds=event.get("bounds"),  # type: ignore[arg-type]
            attributes={
                **{key: value for key, value in event.items() if key != "bounds"},
                "paint_sequence": index,
            },
        ))

    for index, record in enumerate(records):
        source_id = f"source-drawing-{index}"
        context = record["type"] in {"clip", "group"}
        observations.append(SpatialObservation(
            observation_id=f"{100 + index:064x}",
            page_number=1,
            kind="drawing_context" if context else "drawing",
            locator=NotationObservationLocator(
                p2_identity_key=("source", source_id),
                evidence_location=EvidenceLocation(
                    section="mapper_input",
                    path=f"/pages/0/native_objects/{index}",
                    role="identity",
                ),
                nested_path=("payload",) if context else (),
            ),
            source_address_id=source_id,
            source_order=(index,),
            attributes={key: value for key, value in record.items() if key != "bounds"},
        ))

    return PageSpatialMap(
        archive_id="a" * 64,
        source_index_sha256="b" * 64,
        capture_profile_id="pymupdf-native",
        capture_profile_version="6",
        page_number=1,
        page_status="captured",
        page_geometry=PageGeometry(
            width=300, height=200, rotation=0,
            coordinate_space="mupdf-top-left-y-down-unrotated",
        ),
        facet_coverage=(
            FacetCoverage(
                scope_kind="page", page_number=1, facet_name="drawings",
                profile_policy="optional", status=drawings_status,  # type: ignore[arg-type]
            ),
            FacetCoverage(
                scope_kind="page", page_number=1, facet_name="bboxlog",
                profile_policy="optional", status=bboxlog_status,  # type: ignore[arg-type]
            ),
        ),
        observations=tuple(observations),
    )


def test_context_association_obeys_nested_and_terminating_scope_levels() -> None:
    page = _page_map(
        events=[
            {"event_type": "fill-path", "bounds": (1, 1, 5, 5)},
            {"event_type": "fill-path", "bounds": (2, 2, 6, 6)},
            {"event_type": "stroke-path", "bounds": (3, 3, 7, 7)},
            {"event_type": "fill-path", "bounds": (4, 4, 8, 8)},
            {"event_type": "fill-path", "bounds": (5, 5, 9, 9)},
            {"event_type": "fill-text", "bounds": (10, 10, 20, 20)},
            {"event_type": "fill-image", "bounds": (20, 20, 30, 30)},
            {"event_type": "fill-shade", "bounds": (30, 30, 40, 40)},
        ],
        records=[
            {"type": "clip", "level": 0},
            {"type": "f", "level": 1, "seqno": 0},
            {"type": "clip", "level": 0},
            {"type": "group", "level": 1},
            {"type": "clip", "level": 2},
            {"type": "f", "level": 3, "seqno": 1},
            {"type": "s", "level": 2, "seqno": 2},
            {"type": "f", "level": 1, "seqno": 3},
            {"type": "f", "level": 0, "seqno": 4},
        ],
    )

    result = build_page_paint_context_association_map(page)

    assert result.status == "associations_emitted"
    by_sequence = {item.paint_sequence: item for item in result.associations}
    assert [item.context_kind for item in by_sequence[0].contexts] == ["clip"]
    assert [item.hierarchy_level for item in by_sequence[0].contexts] == [0]
    assert [item.context_kind for item in by_sequence[1].contexts] == [
        "clip", "group", "clip",
    ]
    assert [item.hierarchy_level for item in by_sequence[1].contexts] == [0, 1, 2]
    assert [item.context_kind for item in by_sequence[2].contexts] == ["clip", "group"]
    assert [item.hierarchy_level for item in by_sequence[2].contexts] == [0, 1]
    assert [item.context_kind for item in by_sequence[3].contexts] == ["clip"]
    assert [item.hierarchy_level for item in by_sequence[3].contexts] == [0]
    assert by_sequence[4].contexts == ()

    # The second level-0 clip replaces the first level-0 clip of the same kind.
    assert (
        by_sequence[0].contexts[0].observation_id
        != by_sequence[1].contexts[0].observation_id
    )
    assert all(
        item.locator.nested_path == ("payload",)
        and item.locator.p2_identity_key[0] == "source"
        for association in result.associations
        for item in association.contexts
    )

    unresolved = {item.event_type: item.reason for item in result.unresolved_events}
    assert unresolved == {
        "fill-text": "non_vector_paint_event",
        "fill-image": "non_vector_paint_event",
        "fill-shade": "non_vector_paint_event",
    }


def test_context_association_abstains_when_capture_facets_are_incomplete() -> None:
    page = _page_map(
        events=[{"event_type": "fill-path", "bounds": (0, 0, 10, 10)}],
        records=[
            {"type": "clip", "level": 0},
            {"type": "f", "level": 1, "seqno": 0},
        ],
        drawings_status="partial",
    )

    result = build_page_paint_context_association_map(page)

    assert result.status == "abstained"
    assert result.associations == ()
    assert result.abstention_reasons == ("drawings_or_bboxlog_capture_incomplete",)
    assert result.unresolved_events[0].reason == "capture_incomplete"


def test_context_association_keeps_ambiguous_or_unmatched_path_events_unresolved() -> None:
    page = _page_map(
        events=[
            {"event_type": "fill-path", "bounds": (0, 0, 10, 10)},
            {"event_type": "stroke-path", "bounds": (0, 0, 10, 10)},
            {"event_type": "fill-path", "bounds": (0, 0, 10, 10)},
        ],
        records=[
            {"type": "f", "level": 0, "seqno": 0},
            {"type": "fs", "level": 0, "seqno": 1},
            {"type": "s", "level": 0, "seqno": 0},
        ],
    )

    result = build_page_paint_context_association_map(page)

    assert result.associations == ()
    assert {item.paint_sequence: item.reason for item in result.unresolved_events} == {
        0: "ambiguous_drawing_record",
        1: "unsupported_drawing_record_type",
        2: "no_matching_drawing_record",
    }


def _stream(dictionary: bytes, data: bytes) -> bytes:
    return (
        b"<< " + dictionary + b" /Length " + str(len(data)).encode("ascii")
        + b" >>\nstream\n" + data + b"\nendstream"
    )


def _write_generated_hierarchy_pdf(path: Path) -> None:
    page_stream = b"""q
10 10 120 120 re W n
15 15 100 100 re W n
q
20 20 80 80 re W n
30 30 10 10 re f
Q
40 40 10 10 re f
Q
50 50 10 10 re f
q
100 10 60 60 re W n
110 20 10 10 re f
Q
/Outer Do
BT /F1 12 Tf 10 170 Td (mixed text event) Tj ET
q 10 0 0 10 180 20 cm /Im1 Do Q
/Sh1 sh
"""
    outer_group = b"""q
20 20 100 100 re W n
30 30 20 20 re f
/Inner Do
Q
"""
    inner_group = b"""q
40 40 40 40 re W n
45 45 10 10 re f
Q
"""
    image_data = b"\xff\x00\x00"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] "
        b"/Resources << /Font << /F1 5 0 R >> "
        b"/XObject << /Outer 6 0 R /Im1 8 0 R >> "
        b"/Shading << /Sh1 9 0 R >> >> /Contents 4 0 R >>",
        _stream(b"", page_stream),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        _stream(
            b"/Type /XObject /Subtype /Form /FormType 1 /BBox [0 0 300 200] "
            b"/Group << /S /Transparency /I true /K false >> "
            b"/Resources << /XObject << /Inner 7 0 R >> >>",
            outer_group,
        ),
        _stream(
            b"/Type /XObject /Subtype /Form /FormType 1 /BBox [0 0 300 200] "
            b"/Group << /S /Transparency /I true /K false >> /Resources << >>",
            inner_group,
        ),
        _stream(
            b"/Type /XObject /Subtype /Image /Width 1 /Height 1 "
            b"/ColorSpace /DeviceRGB /BitsPerComponent 8",
            image_data,
        ),
        b"<< /ShadingType 2 /ColorSpace /DeviceRGB /Coords [0 0 100 100] "
        b"/Function << /FunctionType 2 /Domain [0 1] /C0 [0 0 0] "
        b"/C1 [1 1 1] /N 1 >> /Extend [true true] >>",
    ]

    output = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode("ascii"))
        output.extend(body)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    path.write_bytes(output)


def test_generated_pdf_nested_clip_group_and_mixed_paint_contexts_round_trip(
    tmp_path: Path,
) -> None:
    source = tmp_path / "nested-paint-contexts.pdf"
    _write_generated_hierarchy_pdf(source)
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
        source, staging_directory=tmp_path / "admitted", limits=limits
    )
    captured = capture_pdf_to_archive(
        admitted,
        profile=create_pymupdf_capture_profile(limits),
        archive_directory=tmp_path / "archive",
    )
    archive = load_capture_archive(captured.archive_path)
    index = build_source_observation_index(archive)
    spatial_map = build_page_spatial_map(archive, index, 1)

    assert spatial_map.capture_profile_version == "6"
    contexts = [
        item for item in spatial_map.observations if item.kind == "drawing_context"
    ]
    assert sum(item.attributes.get("type") == "clip" for item in contexts) >= 2
    assert sum(item.attributes.get("type") == "group" for item in contexts) >= 2

    result = build_page_paint_context_association_map(spatial_map)
    assert result.status == "associations_emitted"
    assert all(
        association.event_locator.p2_identity_key
        == ("facet", "page", "1", "bboxlog")
        and association.event_locator.nested_path == (association.paint_sequence,)
        and association.drawing_locator.p2_identity_key[0] == "source"
        for association in result.associations
    )
    assert all(
        context.locator.nested_path == ("payload",)
        and context.locator.p2_identity_key[0] == "source"
        and context.hierarchy_level < association.drawing_hierarchy_level
        for association in result.associations
        for context in association.contexts
    )
    assert any(
        sum(context.context_kind == "group" for context in association.contexts) >= 2
        for association in result.associations
    )

    ordered_associations = sorted(
        result.associations, key=lambda item: item.paint_sequence
    )
    nested_clip_path = next(
        association
        for association in ordered_associations
        if any(
            context.context_kind == "clip" and context.hierarchy_level >= 1
            for context in association.contexts
        )
    )
    after_nested_clip = next(
        association
        for association in ordered_associations
        if association.paint_sequence > nested_clip_path.paint_sequence
        and any(
            context.context_kind == "clip" and context.hierarchy_level == 0
            for context in association.contexts
        )
        and not any(
            context.context_kind == "clip" and context.hierarchy_level >= 1
            for context in association.contexts
        )
    )
    after_outer_clip = next(
        association
        for association in ordered_associations
        if association.paint_sequence > after_nested_clip.paint_sequence
        and not any(
            context.context_kind == "clip" for context in association.contexts
        )
    )

    # The two level-0 clip records are same-level siblings: only the later one
    # remains active for the path that follows them.
    preceding_level_zero_clips = sorted(
        (
            item for item in contexts
            if item.attributes.get("type") == "clip"
            and item.attributes.get("level") == 0
            and item.source_order < nested_clip_path.drawing_source_order
        ),
        key=lambda item: item.source_order,
    )
    assert len(preceding_level_zero_clips) == 2
    active_level_zero_clips = [
        item for item in nested_clip_path.contexts
        if item.context_kind == "clip" and item.hierarchy_level == 0
    ]
    assert len(active_level_zero_clips) == 1
    assert active_level_zero_clips[0].observation_id == preceding_level_zero_clips[-1].observation_id

    # The inner clip ends at the lower-level path after its q/Q scope closes;
    # the enclosing level-0 clip remains until the outer Q.
    assert any(
        context.context_kind == "clip" and context.hierarchy_level >= 1
        for context in nested_clip_path.contexts
    )
    assert all(
        context.hierarchy_level < 1
        for context in after_nested_clip.contexts
    )
    assert not any(
        context.context_kind == "clip"
        for context in after_outer_clip.contexts
    )

    nested_group_path = next(
        association
        for association in ordered_associations
        if sum(
            context.context_kind == "group"
            for context in association.contexts
        ) >= 2
    )
    assert sum(
        context.context_kind == "group"
        for context in nested_group_path.contexts
    ) >= 2
    assert any(
        item.event_type == "fill-text" and item.reason == "non_vector_paint_event"
        for item in result.unresolved_events
    )
    assert any(
        item.event_type == "fill-image" and item.reason == "non_vector_paint_event"
        for item in result.unresolved_events
    )
    assert any(
        item.event_type == "fill-shade" and item.reason == "non_vector_paint_event"
        for item in result.unresolved_events
    )

    # A path cannot retain two same-kind scopes at the same hierarchy level.
    assert all(
        len({
            (context.context_kind, context.hierarchy_level)
            for context in association.contexts
        }) == len(association.contexts)
        for association in result.associations
    )
    assert type(result).model_validate_json(result.model_dump_json()) == result
