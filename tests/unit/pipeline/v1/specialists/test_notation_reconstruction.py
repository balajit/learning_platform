from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from learning_platform.models.v1.document import ElementType, EquationPayload
from learning_platform.pipeline.v1.specialists.notation_candidates import (
    build_notation_candidate_set,
)
from learning_platform.pipeline.v1.specialists.notation_reconstruction import (
    _make_artifact,
    equation_payload_from_notation_artifact,
    reconstruct_notation_jointly,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    build_notation_relationship_graph,
)
from learning_platform.pipeline.v1.specialists.notation_resolver import (
    resolve_notation_candidates,
)
from learning_platform.pipeline.v1.specialists.page_layout import build_page_layout_map
from tests.unit.pipeline.v1.specialists.test_notation_relationships import (
    _capture_spatial_map,
    _captured_map,
    _document_with_owners,
    _retype_single_owner,
)


def _physics_script_pdf(path: Path) -> None:
    document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document.new_page(width=420, height=160)
    page.insert_htmlbox(
        pymupdf.Rect(24, 24, 390, 100),
        "<p style='font-size:18pt; margin:0'>v<sup>2</sup> = u<sup>2</sup> + 2as</p>",
    )
    document.save(path)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.


def _reconstruct(archive, spatial_map, document):
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)
    result = reconstruct_notation_jointly(
        spatial_map, graph, candidate_set, resolution
    )
    return graph, candidate_set, resolution, result


def test_joint_reconstruction_emits_source_addressed_typed_equation_artifacts(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _retype_single_owner(
        _document_with_owners(archive, one_owner=True),
        ElementType.EQUATION,
    )

    graph, candidate_set, resolution, result = _reconstruct(
        archive, spatial_map, document
    )

    assert result.artifacts
    assert result.archive_id == archive.archive_id
    assert result.source_index_sha256 == spatial_map.source_index_sha256
    assert result.relationship_graph_id == graph.graph_id
    assert result.candidate_set_id == candidate_set.candidate_set_id
    assert result.resolution_id == resolution.resolution_id
    observation_ids = {item.observation_id for item in spatial_map.observations}
    for artifact in result.artifacts:
        assert artifact.owner_path[-1].element_type == "equation"
        assert artifact.source_references
        assert all(
            item.source_observation_id in observation_ids
            and item.p2_identity_key
            and item.archive_path
            and item.source_range is not None
            for item in artifact.source_references
        )
        payload = equation_payload_from_notation_artifact(
            artifact, display=True, label="source equation"
        )
        restored = EquationPayload.model_validate_json(payload.model_dump_json())
        assert restored.notation_artifact == artifact
        assert restored.display is True
        assert restored.label == "source equation"

    # The additive payload field must not break pre-artifact canonical documents.
    legacy_payload = EquationPayload.model_validate({
        "type": "equation",
        "plain_text": "x = 1",
    })
    assert legacy_payload.notation_artifact is None

    repeated = reconstruct_notation_jointly(
        spatial_map, graph, candidate_set, resolution
    )
    assert repeated.reconstruction_id == result.reconstruction_id
    assert repeated.artifacts == result.artifacts


def test_joint_reconstruction_keeps_unqualified_v_squared_geometry_unresolved(
    tmp_path: Path,
) -> None:
    source = tmp_path / "v-squared-relation.pdf"
    _physics_script_pdf(source)
    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _retype_single_owner(
        _document_with_owners(archive, one_owner=True),
        ElementType.EQUATION,
    )

    graph, candidate_set, resolution, result = _reconstruct(
        archive, spatial_map, document
    )

    script_tokens = [
        item for item in candidate_set.tokens if item.script_position_evidence_ids
    ]
    assert len(script_tokens) >= 2
    assert all(
        item.script_position_measurement_status == "unqualified"
        for item in script_tokens
    )
    assert graph.script_positions
    assert all(
        item.measurement_uncertainty_status == "unavailable"
        and item.position_classification_status == "unqualified"
        for item in graph.script_positions
    )

    # Generic relation parsing remains available, but the physics template must
    # not be emitted from raw displacement without qualified script evidence.
    assert any(
        "sd05.relation.binary.v1" in alternative.get("production_ids", [])
        for candidate in candidate_set.candidates
        for alternative in candidate.parse_alternatives
    )
    assert not any(
        "sd05.physics_style.v_squared_relation.v1"
        in candidate.grammar_production_ids
        for candidate in candidate_set.candidates
    )

    assert resolution.script_attachment_candidates
    assert result.geometry_seeded_parse_requests
    gated_interpretations = [
        interpretation
        for artifact in result.artifacts
        for interpretation in artifact.interpretations
        if any(
            constraint.kind == "script_position"
            for constraint in interpretation.constraints
        )
    ]
    assert gated_interpretations
    assert all(
        interpretation.status == "insufficient_evidence"
        and any(
            constraint.kind == "script_position"
            and constraint.disposition == "unknown"
            for constraint in interpretation.constraints
        )
        and any(
            constraint.kind == "geometry_attachment"
            and constraint.disposition == "unknown"
            for constraint in interpretation.constraints
        )
        for interpretation in gated_interpretations
    )

    # A base+script subparse is supporting geometry evidence, not a second
    # whole-equation interpretation. Verify the artifact is unchanged when
    # that strict-subrange request is supplied to its materializer.
    pair = next(
        (
            (candidate, request)
            for candidate in candidate_set.candidates
            for request in result.geometry_seeded_parse_requests
            if set(request.token_ids) < set(candidate.token_ids)
            and candidate.owner_path == request.owner_path
        ),
        None,
    )
    assert pair is not None
    candidate, request = pair
    without_request = _make_artifact(
        candidate,
        spatial_map=spatial_map,
        candidate_set=candidate_set,
        resolution_result=resolution,
        extra_requests=(),
    )
    with_subrange_request = _make_artifact(
        candidate,
        spatial_map=spatial_map,
        candidate_set=candidate_set,
        resolution_result=resolution,
        extra_requests=(request,),
    )
    assert with_subrange_request.interpretations == without_request.interpretations
