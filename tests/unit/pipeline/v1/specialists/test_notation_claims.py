from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from learning_platform.pipeline.v1.specialists import (
    NotationClaimStageInput,
    NotationClaimStageResult,
    register_notation_claim_stage,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    build_source_observation_index,
)
from learning_platform.pipeline.v1.specialists.notation_candidates import (
    build_notation_candidate_set,
)
from learning_platform.pipeline.v1.specialists.notation_relationships import (
    build_notation_relationship_graph,
)
from learning_platform.pipeline.v1.specialists.page_layout import build_page_layout_map
from learning_platform.pipeline.v1.specialists.registry import (
    SpecialistRegistry,
    SpecialistRunner,
)
from .test_notation_relationships import _captured_map, _document_with_owners


def test_notation_claim_stage_runs_through_v1_registry_and_preserves_accounting(
    tmp_path: Path,
) -> None:
    archive, spatial_map = _captured_map(tmp_path)
    source_index = build_source_observation_index(archive)
    document = _document_with_owners(archive, one_owner=True)
    layout_map = build_page_layout_map(spatial_map)
    relationship_graph = build_notation_relationship_graph(
        spatial_map, document, layout_map=layout_map
    )
    candidate_set = build_notation_candidate_set(spatial_map, relationship_graph)
    assert candidate_set.candidates

    registry = SpecialistRegistry()
    register_notation_claim_stage(registry)
    result = SpecialistRunner(registry).run(
        "notation_claims",
        NotationClaimStageInput(
            archive=archive,
            source_index=source_index,
            candidate_set=candidate_set,
        ),
    )

    assert isinstance(result, NotationClaimStageResult)
    assert result.archive_id == archive.archive_id
    assert result.source_index_sha256 == source_index.index_sha256
    assert result.candidate_set_id == candidate_set.candidate_set_id
    assert result.page_number == candidate_set.page_number
    assert len(result.claim_set.claims) == len(candidate_set.candidates)
    assert len({str(item.claim_id) for item in result.claim_set.claims}) == len(result.claim_set.claims)
    result.evidence_index.verify_binding(archive, source_index)
    assert result.terminal_dispositions == candidate_set.terminal_dispositions
    assert result.source_text_observation_ids == candidate_set.source_text_observation_ids
    assert result.unconsumed_observation_ids == candidate_set.unconsumed_observation_ids
    assert result.page_facet_coverage == tuple(
        item for item in source_index.coverage
        if item.scope_kind == "document" or item.page_number == candidate_set.page_number
    )

    assert result.tokenized_source_observation_ids
    assert set(result.tokenized_source_observation_ids).isdisjoint(
        result.unconsumed_observation_ids
    )
    assert (
        set(result.tokenized_source_observation_ids)
        | set(result.unconsumed_observation_ids)
    ) == set(result.source_text_observation_ids)
    assert all(
        item.scope_kind == "document"
        or item.page_number == result.page_number
        for item in result.page_facet_coverage
    )
    restored = NotationClaimStageResult.model_validate_json(result.model_dump_json())
    assert restored == result

    duplicate_coverage = result.model_dump(mode="python")
    duplicate_coverage["page_facet_coverage"] = (
        *duplicate_coverage["page_facet_coverage"],
        duplicate_coverage["page_facet_coverage"][0],
    )
    with pytest.raises(ValidationError, match="duplicate scope entries"):
        NotationClaimStageResult.model_validate(duplicate_coverage)



def test_notation_claim_stage_rejects_untyped_inputs() -> None:
    registry = SpecialistRegistry()
    register_notation_claim_stage(registry)
    try:
        SpecialistRunner(registry).run("notation_claims", object())
    except TypeError as error:
        assert "NotationClaimStageInput" in str(error)
    else:
        raise AssertionError("notation P3 stage must reject untyped inputs")
