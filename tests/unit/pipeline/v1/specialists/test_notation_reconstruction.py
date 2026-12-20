from __future__ import annotations

from pathlib import Path

import pymupdf

from learning_platform.models.v1.document import ElementType, EquationPayload
from learning_platform.models.v1.notation import (
    NotationArtifact,
    NotationSourceRange,
    NotationSourceReference,
)
from learning_platform.pipeline.v1.specialists.notation_candidates import (
    TOKEN_RULE_VERSION,
    build_notation_candidate_set,
)
from learning_platform.pipeline.v1.specialists.notation_reconstruction import (
    JointNotationReconstructionResult,
    _make_artifact,
    _node_tree,
    equation_payload_from_notation_artifact,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    build_notation_relationship_graph,
)
from learning_platform.pipeline.v1.specialists.notation_resolver import (
    NotationResolutionResult,
)
from learning_platform.pipeline.v1.specialists.page_layout import build_page_layout_map
from tests.unit.pipeline.v1.specialists.test_notation_relationships import (
    _capture_spatial_map,
    _captured_map,
    _document_with_owners,
    _policy_inputs,
    _retype_single_owner,
    reconstruct_notation_jointly,
    resolve_notation_candidates,
)


def _reconstruct(spatial_map, document):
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
    paragraph_document = _document_with_owners(archive, one_owner=True)
    original_source_address_ids = {
        address.stable_id
        for node in paragraph_document.nodes
        if node.type is ElementType.TEXT_SEGMENT
        for address in node.source_addresses
    }
    document = _retype_single_owner(
        paragraph_document,
        ElementType.EQUATION,
        display_equation=True,
    )
    equation_owner = next(
        node for node in document.nodes if node.type is ElementType.EQUATION
    )
    assert equation_owner.child_ids == []
    assert {
        address.stable_id for address in equation_owner.source_addresses
    } == original_source_address_ids

    graph, candidate_set, resolution, result = _reconstruct(
        spatial_map, document
    )

    assert result.artifacts
    assert result.archive_id == archive.archive_id
    assert result.source_index_sha256 == spatial_map.source_index_sha256
    assert result.relationship_graph_id == graph.graph_id
    assert result.candidate_set_id == candidate_set.candidate_set_id
    assert result.resolution_id == resolution.resolution_id
    assert result.policy_context_digest == resolution.policy_context_digest
    assert result.policy_manifest_sha256 == resolution.policy_manifest_sha256
    assert result.effective_policy_digests == resolution.effective_policy_digests
    observation_ids = {item.observation_id for item in spatial_map.observations}
    for artifact in result.artifacts:
        assert artifact.owner_path[-1].element_type == "equation"
        assert artifact.source_references
        assert all(
            item.source_observation_id in observation_ids
            and item.p2_identity_key
            and item.archive_path
            and (
                item.source_range is None
                or item.source_address_id == item.source_range.source_address_id
            )
            for item in artifact.source_references
        )
        assert artifact.producer_versions["token"] == TOKEN_RULE_VERSION
        assert any(
            interpretation.grammar_production_ids
            for interpretation in artifact.interpretations
        )
        assert artifact.joint_graph is not None
        assert artifact.joint_graph.verify_identity()
        assert any(node.kind == "source_token" for node in artifact.joint_graph.nodes)
        assert any(node.kind == "grammar_root" for node in artifact.joint_graph.nodes)
        payload = equation_payload_from_notation_artifact(
            artifact, display=True, label="source equation"
        )
        restored = EquationPayload.model_validate_json(payload.model_dump_json())
        assert restored.notation_artifact == artifact
        assert restored.display is True
        assert restored.label == "source equation"
        legacy_artifact_payload = artifact.model_dump(mode="json")
        legacy_artifact_payload.pop("joint_graph", None)
        legacy_artifact_payload.pop("geometry_parse_roots", None)
        legacy_artifact_payload["schema_version"] = "notation-artifact-1.0"
        legacy_artifact = NotationArtifact.model_validate(legacy_artifact_payload)
        assert legacy_artifact.joint_graph is None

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


def test_unowned_drawing_evidence_and_binding_reason_survive_reconstruction_serialization(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    source_observations = tuple(
        item for item in spatial_map.observations
        if item.kind in {"drawing", "drawing_context", "drawing_component"}
    )
    assert source_observations

    graph, _candidate_set, _resolution, result = _reconstruct(
        spatial_map, document
    )
    expected_ids = {
        item.observation_id for item in source_observations
        if item.source_address_id is not None
    }
    expected_bindings = tuple(
        item for item in graph.drawing_owner_bindings
        if set(item.observation_ids).intersection(expected_ids)
    )
    assert expected_bindings
    assert all(
        item.status == "unbound"
        and item.reason_code == "canonical_source_address_missing"
        and not item.owner_path
        for item in expected_bindings
    )
    assert expected_ids.issubset({
        observation_id
        for item in result.drawing_owner_bindings
        for observation_id in item.observation_ids
    })

    restored = JointNotationReconstructionResult.model_validate_json(
        result.model_dump_json()
    )
    assert restored.drawing_owner_bindings == graph.drawing_owner_bindings
    assert {
        item.observation_id for item in source_observations
    } == {
        item.observation_id for item in spatial_map.observations
        if item.kind in {"drawing", "drawing_context", "drawing_component"}
    }


def test_joint_reconstruction_keeps_unqualified_v_squared_geometry_unresolved(
    tmp_path: Path,
) -> None:
    source = tmp_path / "v-squared-relation.pdf"
    document_source = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document_source.new_page(width=420, height=160)
    page.insert_htmlbox(
        pymupdf.Rect(24, 24, 390, 100),
        "<p style='font-size:18pt; margin:0'>v<sup>2</sup> = u<sup>2</sup> + 2as</p>",
    )
    document_source.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document_source.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)

    graph, candidate_set, resolution, result = _reconstruct(
        spatial_map, document
    )

    script_candidate_token_ids = {
        token_id
        for attachment in resolution.script_attachment_candidates
        for token_id in attachment.script_token_ids
    }
    assert len(script_candidate_token_ids) >= 2
    script_tokens = [
        item for item in candidate_set.tokens
        if item.token_id in script_candidate_token_ids
    ]
    assert {item.token_id for item in script_tokens} == script_candidate_token_ids
    assert {"2", "v", "u"}.issubset({item.text for item in script_tokens})
    assert all(
        item.script_position_evidence_ids
        and item.script_position_measurement_status == "unqualified"
        for item in script_tokens
    )
    measured_non_script_token_ids = {
        item.token_id
        for item in candidate_set.tokens
        if item.script_position_evidence_ids
        and not item.text.isspace()
        and item.token_id not in script_candidate_token_ids
    }
    assert not measured_non_script_token_ids
    assert all(
        item.vertical_role is None
        for item in resolution.script_attachment_candidates
        if item.vertical_role_basis == "geometry_only"
    )
    assert graph.script_positions
    assert all(
        item.measurement_uncertainty_status == "unavailable"
        and item.position_classification_status == "unqualified"
        for item in graph.script_positions
    )

    # Equality glyphs use the equation production, but the physics template must
    # not be emitted from raw displacement without qualified script evidence.
    assert any(
        "sd05.equation.equality.v1" in alternative.get("production_ids", [])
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
    assert any(
        request.geometry_kind in {
            "page_geometry_candidate", "owner_relationship_candidate", "row_hypothesis",
        }
        for request in result.geometry_seeded_parse_requests
    )
    # Geometry-seeded SPPF roots are retained in the typed artifact, not only
    # in the transient reconstruction result.
    geometry_roots = [
        root
        for artifact in result.artifacts
        for root in artifact.geometry_parse_roots
    ]
    assert geometry_roots
    requests_by_id = {
        request.request_id: request
        for request in result.geometry_seeded_parse_requests
    }
    assert all(root.request_id in requests_by_id for root in geometry_roots)
    graph_root_ids = {
        root_id
        for artifact in result.artifacts
        if artifact.joint_graph is not None
        for node in artifact.joint_graph.nodes
        if node.kind == "grammar_root"
        for root_id in node.grammar_root_node_ids
    }
    assert all(root.grammar_root_node_id in graph_root_ids for root in geometry_roots)
    assert all(
        root.parser_forest_root_id not in graph_root_ids
        for root in geometry_roots
        if root.parser_forest_root_id is not None
    )
    assert all(
        set(root.source_token_ids).issubset(
            set(requests_by_id[root.request_id].token_ids)
        )
        for root in geometry_roots
    )
    assert all(
        request.component_role in {
            "source", "target", "base", "script", "numerator", "denominator",
            "row_member", "attachment", "component", "evidence",
        }
        for request in result.geometry_seeded_parse_requests
    )
    assert any(
        node.kind == "geometry_candidate"
        for artifact in result.artifacts
        if artifact.joint_graph is not None
        for node in artifact.joint_graph.nodes
    )
    assert any(
        edge.kind == "geometry_parse_overlap" and edge.disposition == "unknown"
        for artifact in result.artifacts
        if artifact.joint_graph is not None
        for edge in artifact.joint_graph.edges
    )
    assert not any(
        node.kind == "resolved_structure" and node.geometry_kind == "script_attachment"
        for artifact in result.artifacts
        if artifact.joint_graph is not None
        for node in artifact.joint_graph.nodes
    )
    overlapping_interpretations = [
        interpretation
        for artifact in result.artifacts
        for interpretation in artifact.interpretations
        if set(interpretation.source_token_ids).intersection(
            script_candidate_token_ids
        )
        and "sd05.equation.equality.v1" in interpretation.grammar_production_ids
    ]
    assert overlapping_interpretations
    assert all(
        interpretation.status == "insufficient_evidence"
        and any(
            constraint.kind == "script_position"
            and constraint.disposition == "unknown"
            and script_candidate_token_ids.intersection(
                constraint.evidence_ids
            )
            for constraint in interpretation.constraints
        )
        and any(
            constraint.kind == "geometry_attachment"
            and constraint.disposition == "unknown"
            for constraint in interpretation.constraints
        )
        and not any(
            constraint.kind in {"script_position", "geometry_attachment"}
            and constraint.disposition == "satisfied"
            for constraint in interpretation.constraints
        )
        for interpretation in overlapping_interpretations
    )
    # Position measurements on baseline characters remain source evidence,
    # but they must not be cited as unresolved script-position evidence.
    assert all(
        not any(
            constraint.kind == "script_position"
            and constraint.disposition == "unknown"
            and measured_non_script_token_ids.intersection(
                constraint.evidence_ids
            )
            for constraint in interpretation.constraints
        )
        for artifact in result.artifacts
        for interpretation in artifact.interpretations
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
        relationship_graph=graph,
        resolution_result=resolution,
        extra_requests=(),
        unprocessed_candidate_ids=result.unprocessed_geometry_candidate_ids,
    )
    with_subrange_request = _make_artifact(
        candidate,
        spatial_map=spatial_map,
        candidate_set=candidate_set,
        relationship_graph=graph,
        resolution_result=resolution,
        extra_requests=(request,),
        unprocessed_candidate_ids=result.unprocessed_geometry_candidate_ids,
    )
    assert with_subrange_request.interpretations == without_request.interpretations

def test_geometry_first_fraction_bar_seeds_operand_parses_and_typed_roots(
    tmp_path: Path,
) -> None:
    source = tmp_path / "geometry-seeded-fraction.pdf"
    document_source = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = document_source.new_page(width=240, height=160)
    page.insert_text((110, 48), "3", fontsize=12)
    page.insert_text((110, 92), "4", fontsize=12)
    page.draw_line((104, 65), (122, 65), color=(0, 0, 0), width=0.8)
    document_source.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    document_source.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(
        archive, one_owner=True, bind_drawings=True
    )
    layout_map = build_page_layout_map(spatial_map)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    # Deliberately provide no resolver-selected structures or script candidates.
    # This proves the bar/operand parse requests originate from neutral geometry
    # and source tokens, not from an already accepted fraction.
    policy_context, policy_manifest = _policy_inputs(spatial_map, graph)
    empty_resolution = NotationResolutionResult(
        resolution_id="0" * 64,
        archive_id=archive.archive_id,
        source_index_sha256=spatial_map.source_index_sha256,
        page_number=spatial_map.page_number,
        relationship_graph_id=graph.graph_id,
        candidate_set_id=candidate_set.candidate_set_id,
        policy_context_digest=policy_context.context_digest,
        policy_manifest_sha256=policy_manifest.manifest_sha256,
    )
    result = reconstruct_notation_jointly(
        spatial_map, graph, candidate_set, empty_resolution
    )

    # The operands are independent lexical candidates; the geometry bar itself
    # seeds their bounded parser intervals without requiring a complete fraction
    # parse or an accepted fraction structure.
    fraction_requests = [
        item for item in result.geometry_seeded_parse_requests
        if item.geometry_kind == "fraction_bar_candidate"
    ]
    assert {item.component_role for item in fraction_requests} == {
        "numerator", "denominator",
    }
    assert all(item.outcome == "parsed" for item in fraction_requests)
    assert all(
        item.geometry_candidate_id
        and any(
            edge.relationship_kind == "cross_line_projection_overlap"
            and edge.source_observation_id in item.source_observation_ids
            for edge in graph.candidates
        )
        for item in fraction_requests
    )
    assert all(
        set(item.token_ids).issubset({token.token_id for token in candidate_set.tokens})
        for item in fraction_requests
    )

    roots = [
        root
        for artifact in result.artifacts
        for root in artifact.geometry_parse_roots
        if root.geometry_kind == "fraction_bar_candidate"
    ]
    assert roots
    assert {root.component_role for root in roots} == {
        "numerator", "denominator",
    }
    assert all(
        len(root.grammar_root_node_id) == 64
        and root.parser_forest_root_id
        and root.grammar_root_node_id != root.parser_forest_root_id
        for root in roots
    )
    assert all(
        root.request_id in {item.request_id for item in fraction_requests}
        for root in roots
    )
    graph_root_ids = {
        root_id
        for artifact in result.artifacts
        if artifact.joint_graph is not None
        for node in artifact.joint_graph.nodes
        if node.kind == "grammar_root"
        for root_id in node.grammar_root_node_ids
    }
    assert all(root.grammar_root_node_id in graph_root_ids for root in roots)
    assert all(
        root.parser_forest_root_id not in graph_root_ids
        for root in roots
        if root.parser_forest_root_id is not None
    )


def test_joint_graph_projects_fraction_direct_ownership_and_marker_roles(
    tmp_path: Path,
) -> None:
    source = tmp_path / "fraction-ownership-projection.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=240, height=160)
    page.insert_text((110, 48), "3", fontsize=12)
    page.insert_text((110, 92), "4", fontsize=12)
    page.draw_line((104, 65), (122, 65), color=(0, 0, 0), width=0.8)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True, bind_drawings=True)
    graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=build_page_layout_map(spatial_map)
    )
    candidate_set = build_notation_candidate_set(spatial_map, graph)
    resolution = resolve_notation_candidates(spatial_map, graph, candidate_set)
    assert len(resolution.structures) == 1
    assert resolution.structures[0].structure_kind == "fraction"
    reconstruction = reconstruct_notation_jointly(
        spatial_map, graph, candidate_set, resolution
    )

    joint_graphs = [
        artifact.joint_graph for artifact in reconstruction.artifacts
        if artifact.joint_graph is not None
    ]
    assert joint_graphs
    joint_graph = next(
        item for item in joint_graphs
        if any(node.kind == "structure_hypothesis" for node in item.nodes)
    )
    assert joint_graph.verify_identity()
    hypothesis_nodes = [
        item for item in joint_graph.nodes
        if item.kind == "structure_hypothesis"
    ]
    assert len(hypothesis_nodes) == 1
    hypothesis_node = hypothesis_nodes[0]
    assert hypothesis_node.status == "accepted"
    token_nodes = {item.node_id: item for item in joint_graph.nodes if item.kind == "source_token"}
    owned_edges = [
        item for item in joint_graph.edges
        if item.kind == "direct_component_role"
        and item.source_node_id == hypothesis_node.node_id
    ]
    assert len(owned_edges) == 2
    assert all(token_nodes[item.target_node_id].kind == "source_token" for item in owned_edges)
    assert all("fraction_" in item.reason for item in owned_edges)
    marker_edges = [
        item for item in joint_graph.edges
        if item.kind == "marker_attachment"
        and item.source_node_id == hypothesis_node.node_id
    ]
    assert len(marker_edges) == 1
    marker_node = next(
        item for item in joint_graph.nodes
        if item.node_id == marker_edges[0].target_node_id
    )
    assert marker_node.kind == "geometry_candidate"
    assert marker_node.geometry_kind == "marker:fraction_bar"
    assert not any(item.kind == "recursive_containment" for item in joint_graph.edges)
    assert type(joint_graph).model_validate_json(joint_graph.model_dump_json()) == joint_graph


def test_lexical_subspans_keep_exact_source_text_and_p2_ranges() -> None:
    from types import SimpleNamespace

    token = SimpleNamespace(
        token_id="token-na-cl",
        text="NaCl",
        source_range_address_id="span-address",
        source_range_start=20,
    )
    references = {
        "token-na-cl": tuple(
            NotationSourceReference(
                page_number=1,
                source_address_id="span-address",
                source_observation_id=f"{index + 1:064x}",
                p2_identity_key=("source", "span-address"),
                archive_section="mapper_input",
                archive_path="/pages/0/text_blocks/0/spans/0",
                archive_role="identity",
                nested_path=("blocks", 0, "lines", 0, "spans", 0, "chars", index),
                source_range=NotationSourceRange(
                    source_address_id="span-address", start=20, end=24
                ),
            )
            for index in range(20, 24)
        )
    }
    tokens = {"token-na-cl": token}

    na_root, na_nodes = _node_tree(
        {
            "kind": "chemical_element",
            "token_ids": ["token-na-cl"],
            "attributes": {"lexical_subspan": "0:2"},
        },
        seed="a" * 64,
        tokens_by_id=tokens,
        references_by_token=references,
    )
    cl_root, cl_nodes = _node_tree(
        {
            "kind": "chemical_element",
            "token_ids": ["token-na-cl"],
            "attributes": {"lexical_subspan": "2:4"},
        },
        seed="b" * 64,
        tokens_by_id=tokens,
        references_by_token=references,
    )

    na = next(item for item in na_nodes if item.node_id == na_root)
    cl = next(item for item in cl_nodes if item.node_id == cl_root)
    assert na.source_text == "Na"
    assert cl.source_text == "Cl"
    assert {
        item.source_observation_id for item in na.source_references
    } == {f"{index + 1:064x}" for index in (20, 21)}
    assert {
        item.source_observation_id for item in cl.source_references
    } == {f"{index + 1:064x}" for index in (22, 23)}
    assert all(
        item.source_range == NotationSourceRange(
            source_address_id="span-address", start=20, end=22
        )
        for item in na.source_references
    )
    assert all(
        item.source_range == NotationSourceRange(
            source_address_id="span-address", start=22, end=24
        )
        for item in cl.source_references
    )
