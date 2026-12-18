from __future__ import annotations

import pytest

from learning_platform.pipeline.v1.specialists.notation_candidates import NotationCandidate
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
                "end": 1,
                "terminal_kind": None,
                "attributes": {},
                "token_ids": ["token"],
                "alternatives": [
                    {
                        "production_id": "sd05.content.expression.v1",
                        "child_node_ids": [],
                        "attributes": {"family": "algebra"},
                    }
                ],
            },
        ),
        "grammar_root_node_id": "root",
        "grammar_root_node_ids": ("root",),
        "grammar_projection_outcome": "limited",
        "grammar_projection_limit_name": "max_parse_alternatives",
        "grammar_projection_limit_value": 64,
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
            grammar_partial_token_ids=("token",),
        )


def test_partial_root_is_not_promoted_to_complete_grammar_evidence() -> None:
    candidate = _candidate(
        outcome="partially_recognized",
        grammar_evidence_token_ids=(),
        grammar_root_node_id=None,
        grammar_root_node_ids=("root",),
        grammar_partial_root_node_ids=("root",),
        grammar_partial_token_ids=("token",),
        grammar_projection_outcome="complete",
    )

    assert candidate.grammar_root_node_id is None
    assert candidate.grammar_partial_root_node_ids == ("root",)
    assert candidate.grammar_partial_token_ids == ("token",)
    assert candidate.grammar_evidence_token_ids == ()
