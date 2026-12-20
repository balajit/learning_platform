from __future__ import annotations

import pytest
from pydantic import ValidationError

from learning_platform.pipeline.v1.specialists.notation_candidates import (
    NotationCandidate,
    NotationCandidateSet,
    NotationLexicalAlternative,
    NotationTerminalDisposition,
    NotationToken,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import NotationOwnerReference


def _candidate(**overrides: object) -> NotationCandidate:
    values: dict[str, object] = {
        "candidate_id": "a" * 64,
        "page_number": 1,
        "owner_path": (
            NotationOwnerReference(element_id="owner", element_type="equation"),
        ),
        "token_ids": ("token",),
        "source_observation_ids": ("observation",),
        "outcome": "recognized",
        "grammar_production_ids": ("sd05.content.expression.v1",),
        "grammar_evidence_token_ids": ("token",),
        "parse_alternatives": (),
        "parse_forest_nodes": (
            {
                "node_id": "root",
                "kind": "Content",
                "start": 0,
                "end": 4,
                "terminal_kind": None,
                "attributes": {},
                "token_ids": ["token"],
                "alternatives": [
                    {
                        "production_id": "sd05.content.expression.v1",
                        "child_node_ids": [],
                        "attributes": {
                            "profile_id": "standard",
                            "node_kind": "expression",
                            "family": "algebra",
                        },
                    }
                ],
            },
        ),
        "grammar_root_node_id": "root",
        "grammar_root_node_ids": ("root",),
        "grammar_projection_outcome": "limited",
        "partial_projection_limit_exceeded": True,
        "grammar_limit_events": ({
            "stage": "public_projection",
            "limit_name": "max_parse_alternatives",
            "limit_value": 64,
            "attempted_count": 65,
            "scope_id": "root",
            "last_examined_key": ("root", "token"),
            "reason": "PUBLIC_ALTERNATIVE_LIMIT",
        },),
        "family_labels": ("algebra",),
    }
    values.update(overrides)
    return NotationCandidate.model_validate(values)


def test_complete_packed_root_can_recognize_without_materialized_ast() -> None:
    candidate = _candidate()

    assert candidate.outcome == "recognized"
    assert candidate.grammar_root_node_id == "root"
    assert candidate.parse_alternatives == ()
    assert candidate.grammar_projection_outcome == "limited"


def test_source_coverage_categories_must_be_disjoint() -> None:
    with pytest.raises(ValueError, match="must be disjoint"):
        _candidate(
            unconsumed_token_ids=("token",),
        )


def test_partial_root_is_not_promoted_to_complete_grammar_evidence() -> None:
    candidate = _candidate(
        outcome="partially_recognized",
        grammar_evidence_token_ids=(),
        grammar_root_node_id=None,
        grammar_root_node_ids=("root",),
        grammar_partial_root_node_ids=("root",),
        grammar_partial_token_ids=("token",),
        parse_alternatives=({"root_node_id": "root", "token_ids": ["token"]},),
        grammar_projection_outcome="complete",
        partial_projection_limit_exceeded=False,
        grammar_limit_events=(),
    )

    assert candidate.grammar_root_node_id is None
    assert candidate.grammar_partial_root_node_ids == ("root",)
    assert candidate.grammar_partial_token_ids == ("token",)
    assert candidate.grammar_evidence_token_ids == ()


def test_candidate_set_round_trip_preserves_immutable_source_addressed_forest() -> None:
    token_id = "b" * 64
    observation_id = "c" * 64
    candidate = _candidate(
        token_ids=(token_id,),
        source_observation_ids=(observation_id,),
        grammar_evidence_token_ids=(token_id,),
        parse_forest_nodes=(
            {
                "node_id": "root",
                "kind": "Content",
                "start": 0,
                "end": 1,
                "terminal_kind": None,
                "attributes": {},
                "token_ids": [token_id],
                "alternatives": [
                    {
                        "production_id": "sd05.content.expression.v1",
                        "child_node_ids": ["terminal"],
                        "attributes": {
                            "profile_id": "standard",
                            "node_kind": "expression",
                            "family": "algebra",
                        },
                    }
                ],
            },
            {
                "node_id": "terminal",
                "kind": "@identifier",
                "start": 0,
                "end": 2,
                "terminal_kind": "identifier",
                "attributes": {
                    "lexical_subspan": "0:2",
                    "source_order": "0,0,0,0",
                    "text": "Na",
                },
                "token_ids": [token_id],
                "alternatives": [],
            },
        ),
    )
    token = NotationToken(
        token_id=token_id,
        page_number=1,
        owner_path=candidate.owner_path,
        source_address_ids=("span-address",),
        source_observation_ids=(observation_id,),
        source_order_start=(0, 0, 0, 0),
        source_order_end=(0, 0, 0, 0),
        source_range_address_id="span-address",
        source_range_start=0,
        source_range_end=4,
        text="NaCl",
        alternatives=(
            NotationLexicalAlternative(
                kind="chemical_symbol_sequence_candidate",
                rule_id="test.chemical-symbol-sequence",
            ),
        ),
    )
    terminal = NotationTerminalDisposition(
        terminal_unit_id=candidate.candidate_id,
        disposition="recognized",
        token_ids=(token_id,),
        source_observation_ids=(observation_id,),
        reason="complete packed root covers the source token",
    )
    candidate_set = NotationCandidateSet(
        candidate_set_id="d" * 64,
        archive_id="e" * 64,
        source_index_sha256="f" * 64,
        relationship_graph_id="1" * 64,
        page_number=1,
        tokens=(token,),
        candidates=(candidate,),
        terminal_dispositions=(terminal,),
        source_text_observation_ids=(observation_id,),
    )

    restored = NotationCandidateSet.model_validate_json(
        candidate_set.model_dump_json()
    )

    assert restored == candidate_set
    restored_terminal = next(
        node for node in restored.candidates[0].parse_forest_nodes
        if node.node_id == "terminal"
    )
    assert restored_terminal.start == 0
    assert restored_terminal.end == 2
    assert dict(restored_terminal.attributes) == {
        "lexical_subspan": "0:2",
        "source_order": "0,0,0,0",
        "text": "Na",
    }
    root = next(
        node for node in restored.candidates[0].parse_forest_nodes
        if node.node_id == "root"
    )
    assert dict(root.alternatives[0].attributes) == {
        "profile_id": "standard",
        "node_kind": "expression",
        "family": "algebra",
    }
    with pytest.raises(ValidationError):
        restored_terminal.attributes = ()
