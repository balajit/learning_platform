from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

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
    _rhs_positions_for_exact_roles,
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
    # Unqualified geometry cannot manufacture a grammar production or parent
    # RHS request. The source and neutral geometry evidence remain available.
    geometry_roots = [
        root
        for artifact in result.artifacts
        for root in artifact.geometry_parse_roots
    ]
    assert geometry_roots == []
    script_component_requests = [
        request for request in result.geometry_seeded_parse_requests
        if request.geometry_kind == "script_attachment_candidate"
        and request.component_role in {"base", "script"}
    ]
    assert script_component_requests
    assert all(
        request.outcome == "unavailable"
        and request.reason == "exact accepted grammar-root parent and RHS role are unavailable"
        for request in script_component_requests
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

def test_geometry_first_fraction_bar_cannot_authorize_unparented_operand_parses(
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

    # A geometry-only fraction has no exact grammar production/RHS parent. Its
    # source-backed geometry remains visible, but it cannot self-authorize
    # numerator or denominator grammar parses.
    fraction_requests = [
        item for item in result.geometry_seeded_parse_requests
        if item.geometry_kind == "fraction_bar_candidate"
    ]
    assert {item.component_role for item in fraction_requests} == {
        "numerator", "denominator",
    }
    assert all(item.outcome == "unavailable" for item in fraction_requests)
    assert all(
        item.reason == "exact accepted grammar-root parent and RHS role are unavailable"
        for item in fraction_requests
    )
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
    assert roots == []


def test_unicode_script_grammar_root_projects_through_g08_and_authorizes_rhs_parses(
    tmp_path: Path,
) -> None:
    source = tmp_path / "unicode-script-root.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=240, height=160)
    page.insert_text((32, 64), "x²", fontsize=18)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph, candidate_set, resolution, result = _reconstruct(spatial_map, document)

    grammar_script_roots = [
        item for item in resolution.structure_hypotheses
        if item.origin_kind == "grammar_root"
        and item.root_production_id == "sd05.expression.script_attachment.postfix_list.v1"
    ]
    assert grammar_script_roots
    ownership_by_id = {
        item.hypothesis_id: item for item in resolution.ownership_validations
    }
    assert all(
        ownership_by_id[item.hypothesis_id].disposition == "valid"
        for item in grammar_script_roots
    )

    component_requests = [
        item for item in result.geometry_seeded_parse_requests
        if item.component_role in {"base", "script"}
        and item.parent_production_id == "sd05.expression.script_attachment.postfix_list.v1"
    ]
    assert {item.component_role for item in component_requests} == {"base", "script"}
    assert all(item.outcome == "parsed" for item in component_requests)
    assert all(
        item.admission_context == "geometry_component"
        and item.parent_hypothesis_id
        and item.parent_rhs_index == (0 if item.component_role == "base" else 1)
        for item in component_requests
    )
    assert all(
        alternative.get("admission_context") == "geometry_component"
        and alternative.get("parent_hypothesis_id") == item.parent_hypothesis_id
        and alternative.get("parent_rhs_index") == item.parent_rhs_index
        for item in component_requests
        for alternative in item.parse_alternatives
    )
    assert candidate_set.candidates


@pytest.mark.parametrize(
    ("case_name", "source_text", "root_production_id", "prime_multiplicities"),
    (
        ("single", "A′", "notation.prime.postfix.v1", (1,)),
        ("double_glyph", "A″", "notation.prime.postfix.v1", (2,)),
        ("triple_glyph", "A‴", "notation.prime.postfix.v1", (3,)),
        ("repeated_tokens", "A′′", "notation.prime.postfix.v1", (1, 1)),
        (
            "repeated_codepoints_one_token", "A′′",
            "notation.prime.postfix.v1", (2,),
        ),
        (
            "power_after_prime", "A′²",
            "notation.expression.script_attachment.after_prime.v1", (1,),
        ),
        ("subscript_before_prime", "Aᵢ′", "notation.prime.postfix.v1", (1,)),
        (
            "subscript_after_prime", "A′_i",
            "notation.expression.script_attachment.after_prime.v1", (1,),
        ),
        (
            "prime_function", "f′(x)",
            "notation.function.application.prime.v1", (1,),
        ),
    ),
)
def test_prime_candidates_keep_source_ownership_through_reconstruction(
    tmp_path: Path,
    case_name: str,
    source_text: str,
    root_production_id: str,
    prime_multiplicities: tuple[int, ...],
) -> None:
    source = tmp_path / f"prime-notation-{case_name}.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=240, height=160)
    if case_name == "repeated_tokens":
        page.insert_text((32, 64), "A", fontname="korea", fontsize=18)
        page.insert_text((46, 64), "′", fontname="korea", fontsize=18)
        page.insert_text((53, 64), "′", fontname="china-s", fontsize=18)
    else:
        page.insert_text((32, 64), source_text, fontname="korea", fontsize=18)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph, candidate_set, resolution, result = _reconstruct(spatial_map, document)

    prime_tokens = [
        item for item in candidate_set.tokens
        if any(alternative.kind == "prime_candidate" for alternative in item.alternatives)
    ]
    assert prime_tokens, [
        (item.text, tuple(alternative.kind for alternative in item.alternatives))
        for item in candidate_set.tokens
    ]
    if case_name == "repeated_codepoints_one_token":
        assert len(prime_tokens) == 1
        assert len(prime_tokens[0].source_observation_ids) == 2
    if case_name == "repeated_tokens":
        assert len(prime_tokens) == 2
    prime_token_ids = {item.token_id for item in prime_tokens}
    prime_observation_ids = {
        observation_id for item in prime_tokens
        for observation_id in item.source_observation_ids
    }
    assert prime_observation_ids
    prime_candidates = [
        item for item in candidate_set.candidates
        if "notation.prime.postfix.v1" in item.grammar_production_ids
    ]
    assert prime_candidates

    target_candidates = [
        item for item in candidate_set.candidates
        if root_production_id in item.grammar_production_ids
    ]
    assert target_candidates

    prime_roots = [
        item for item in resolution.structure_hypotheses
        if item.origin_kind == "grammar_root"
        and item.root_production_id == "notation.prime.postfix.v1"
    ]
    assert prime_roots
    ownership_by_id = {
        item.hypothesis_id: item for item in resolution.ownership_validations
    }
    assert all(
        ownership_by_id[item.hypothesis_id].disposition == "valid"
        for item in prime_roots
    ), [
        [
            (violation.code, violation.component_role, violation.reference_id)
            for violation in ownership_by_id[item.hypothesis_id].violations
        ]
        for item in prime_roots
        if ownership_by_id[item.hypothesis_id].disposition != "valid"
    ]
    target_roots = [
        item for item in resolution.structure_hypotheses
        if item.origin_kind == "grammar_root"
        and item.root_production_id == root_production_id
    ]
    assert target_roots
    assert all(
        ownership_by_id[item.hypothesis_id].disposition == "valid"
        for item in target_roots
    )
    assert any(
        set(item.recursive_source_token_ids)
        == {token.token_id for token in candidate_set.tokens}
        for item in target_roots
    )
    assert all(
        len(item.recursive_source_token_ids)
        == len(set(item.recursive_source_token_ids))
        for item in target_roots
    )
    observed_multiplicity_by_observation: dict[tuple[str, str], int] = {}
    observations_by_id = {item.observation_id: item for item in spatial_map.observations}
    for root in prime_roots:
        for marker in root.marker_role_references:
            if marker.role != "prime_marker" or marker.source_token_id is None:
                continue
            observation = observations_by_id[marker.source_observation_id]
            assert observation.text is not None
            assert marker.source_text_codepoint_range == (0, len(observation.text))
            assert marker.prime_multiplicity is not None
            marker_key = (marker.source_token_id, marker.source_observation_id)
            prior_multiplicity = observed_multiplicity_by_observation.setdefault(
                marker_key, marker.prime_multiplicity
            )
            assert prior_multiplicity == marker.prime_multiplicity
    observed_multiplicities = {
        token_id: sum(
            multiplicity
            for (marker_token_id, _observation_id), multiplicity
            in observed_multiplicity_by_observation.items()
            if marker_token_id == token_id
        )
        for token_id in prime_token_ids
        if any(
            marker_token_id == token_id
            for marker_token_id, _observation_id in observed_multiplicity_by_observation
        )
    }
    assert sorted(observed_multiplicities.values()) == sorted(prime_multiplicities)
    for root in prime_roots:
        markers = [
            item for item in root.marker_role_references
            if item.role == "prime_marker"
        ]
        assert markers
        assert all(
            item.consuming
            and item.source_token_id in prime_token_ids
            and item.source_observation_id in prime_observation_ids
            for item in markers
        )
        assert len({item.source_token_id for item in markers}) == 1
        assert [item.source_observation_id for item in markers] == sorted(
            (item.source_observation_id for item in markers),
            key=lambda observation_id: observations_by_id[observation_id].source_order,
        )
        assert "derivative" not in " ".join(root.grammar_production_ids)
    if case_name == "repeated_codepoints_one_token":
        token_root = next(
            root for root in prime_roots
            if {item.source_token_id for item in root.marker_role_references}
            == prime_token_ids
        )
        assert len(token_root.marker_role_references) == 2
        assert len({item.source_token_id for item in token_root.marker_role_references}) == 1
        assert {
            item.prime_multiplicity for item in token_root.marker_role_references
        } == {1}

    assert result.archive_id == archive.archive_id
    assert result.relationship_graph_id == graph.graph_id
    assert result.candidate_set_id == candidate_set.candidate_set_id
    assert result.resolution_id == resolution.resolution_id
    assert any(
        "notation.prime.postfix.v1" in interpretation.grammar_production_ids
        for artifact in result.artifacts
        for interpretation in artifact.interpretations
    )
    assert all(
        "derivative" not in production_id
        for artifact in result.artifacts
        for interpretation in artifact.interpretations
        for production_id in interpretation.grammar_production_ids
    )


def test_prime_root_projection_rejects_unregistered_ids_and_role_maps() -> None:
    prime_roles = (
        ("child", "prime_base", "role_only_projection", "prime_base"),
        ("marker", "prime_marker", None, None),
    )
    script_roles = (
        ("child", "script_base", "child_hypothesis", "script_base"),
        ("child", "script_operand_list", "child_hypothesis", "script_operand_list"),
    )
    function_roles = (
        ("child", "function_name", "child_hypothesis", "function_name"),
        ("marker", "delimiter_open", None, None),
        ("child", "function_argument_list", "child_hypothesis", "function_argument_list"),
        ("marker", "delimiter_close", None, None),
    )

    assert _rhs_positions_for_exact_roles(
        "notation.prime.postfix.v1", prime_roles
    ) == {"prime_base": 0, "prime_marker": 1}
    assert _rhs_positions_for_exact_roles(
        "notation.expression.script_attachment.after_prime.v1", script_roles
    ) == {"script_base": 0, "script_operand_list": 1}
    assert _rhs_positions_for_exact_roles(
        "notation.function.application.prime.v1", function_roles
    ) == {
        "function_name": 0,
        "delimiter_open": 1,
        "function_argument_list": 2,
        "delimiter_close": 3,
    }
    assert _rhs_positions_for_exact_roles(
        "notation.prime.postfix.unapproved.v1", prime_roles
    ) is None
    assert _rhs_positions_for_exact_roles(
        "notation.prime.postfix.v1",
        (
            ("child", "script_base", "role_only_projection", "prime_base"),
            ("marker", "prime_marker", None, None),
        ),
    ) is None
    assert _rhs_positions_for_exact_roles(
        "notation.prime.postfix.v1",
        (
            ("child", "prime_base", "child_hypothesis", "prime_base"),
            ("marker", "prime_marker", None, None),
        ),
    ) is None


@pytest.mark.parametrize(
    ("case_name", "source_text", "expect_prime"),
    (
        ("equation_context", "f' = x", True),
        ("quoted_prose", "The letter 'A' is quoted.", False),
    ),
)
def test_ascii_apostrophe_promotion_requires_mathematical_context(
    tmp_path: Path,
    case_name: str,
    source_text: str,
    expect_prime: bool,
) -> None:
    source = tmp_path / f"apostrophe-context-{case_name}.pdf"
    source_document = pymupdf.open()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    page = source_document.new_page(width=320, height=160)
    page.insert_text((32, 64), source_text, fontname="korea", fontsize=18)
    source_document.save(source)  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.
    source_document.close()  # type: ignore[no-untyped-call]  # PyMuPDF API typing gap.

    archive, spatial_map = _capture_spatial_map(source, tmp_path)
    document = _document_with_owners(archive, one_owner=True)
    graph, candidate_set, resolution, result = _reconstruct(spatial_map, document)
    apostrophe_tokens = [
        item for item in candidate_set.tokens if item.text == "'"
    ]
    assert apostrophe_tokens
    prime_tokens = [
        item for item in apostrophe_tokens
        if any(alt.kind == "prime_candidate" for alt in item.alternatives)
    ]
    prime_candidates = [
        item for item in candidate_set.candidates
        if "notation.prime.postfix.v1" in item.grammar_production_ids
    ]
    prime_roots = [
        item for item in resolution.structure_hypotheses
        if item.root_production_id == "notation.prime.postfix.v1"
    ]
    assert bool(prime_tokens) is expect_prime
    assert bool(prime_candidates) is expect_prime
    assert bool(prime_roots) is expect_prime
    if expect_prime:
        assert result.archive_id == archive.archive_id
        assert any(
            "notation.prime.postfix.v1" in interpretation.grammar_production_ids
            for artifact in result.artifacts
            for interpretation in artifact.interpretations
        )
        assert all(
            "derivative" not in production_id
            for root in prime_roots
            for production_id in root.grammar_production_ids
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
