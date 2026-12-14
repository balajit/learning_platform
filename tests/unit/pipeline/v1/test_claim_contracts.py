"""Behavioral qualification for immutable P3 claims and archive evidence binding."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

import pytest
from pydantic import ValidationError

from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.contracts import (
    ClaimAdjudication,
    ClaimAlternative,
    ClaimAlternativeSetSemantics,
    ClaimAssessment,
    ClaimAssessmentLevel,
    ClaimDependency,
    ClaimDisposition,
    ClaimDispositionDetail,
    ClaimEvidenceReference,
    ClaimMethod,
    ClaimObjectValue,
    ClaimOutputReference,
    ClaimPayload,
    ClaimScope,
    ClaimSet,
    CorrelationBasis,
    EvidenceCorrelationGroup,
    ExternalEvidenceSource,
    MaterialClaim,
    ReviewArtifactReference,
    claim_value_from_python,
)
from learning_platform.pipeline.v1.integrity import (
    build_claim_evidence_index,
    build_claim_review_packet,
    source_observation_id,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationEntry,
    SourceObservationIndex,
    build_source_observation_index,
)

# Reuse the established P1/P2 archive fixture rather than inventing a P3-only
# archive shape. The fixture is a sealed CaptureArchive accepted by the real P2
# index builder and reverse resolver.
from tests.unit.pipeline.v1.test_source_observation_index import _archive

_DOCUMENT_ID = "sha256:" + "a" * 64
_EMPTY_CONFIGURATION = ClaimObjectValue(kind="object", fields=())


def _archive_and_index() -> tuple[CaptureArchive, SourceObservationIndex]:
    archive = _archive(asset_payload=None)
    return archive, build_source_observation_index(archive)


def _reference(
    reference_id: str,
    observation_id: str,
    *,
    group_id: str | None = None,
    ungrouped: bool = False,
) -> ClaimEvidenceReference:
    if ungrouped and group_id is not None:
        raise ValueError("ungrouped evidence cannot have a group ID")
    return ClaimEvidenceReference(
        reference_id=reference_id,
        source_kind="archive_observation",
        evidence_class="direct_source_observation",
        independence_group_id=(
            None if ungrouped else
            group_id if group_id is not None else f"observation:{observation_id}"
        ),
        source_observation_id=observation_id,
    )


def _claim(
    claim_id: UUID,
    supporting_evidence: tuple[ClaimEvidenceReference, ...],
    *,
    counter_evidence: tuple[ClaimEvidenceReference, ...] = (),
    alternatives: tuple[ClaimAlternative, ...] = (),
    alternative_set: ClaimAlternativeSetSemantics | None = None,
    dependencies: tuple[ClaimDependency, ...] = (),
    assessment_level: ClaimAssessmentLevel = "TENTATIVE",
    disposition: ClaimDisposition = "accepted_with_qualification",
    disposition_detail: ClaimDispositionDetail | None = None,
    scope_kind: Literal["source", "page", "region", "node", "relation", "document"] = "page",
    page_number: int | None = 1,
    source_observation_id_value: str | None = None,
    document_id: str = _DOCUMENT_ID,
    correlation_basis: CorrelationBasis = "same_source_observation",
) -> MaterialClaim:
    all_references = (
        *supporting_evidence,
        *counter_evidence,
        *(
            reference
            for alternative in alternatives
            for reference in (
                *alternative.supporting_evidence,
                *alternative.counter_evidence,
            )
        ),
    )
    references_by_group: dict[str, list[str]] = {}
    for evidence_reference in all_references:
        group_id = evidence_reference.independence_group_id
        if group_id is None:
            continue
        references_by_group.setdefault(
            group_id, []
        ).append(evidence_reference.reference_id)

    if alternatives and alternative_set is None:
        alternative_set = ClaimAlternativeSetSemantics(
            relationship="exclusive",
            is_exhaustive=False,
        )

    references_by_id = {
        item.reference_id: item for item in all_references
    }
    correlation_groups = tuple(
        EvidenceCorrelationGroup(
            group_id=group_id,
            basis=(
                "same_external_source"
                if all(
                    references_by_id[item].source_kind == "external_source"
                    for item in reference_ids
                )
                else "other"
                if all(
                    references_by_id[item].source_kind == "human_adjudication"
                    for item in reference_ids
                )
                else "same_source_observation"
                if len(reference_ids) == 1
                else correlation_basis
            ),
            evidence_reference_ids=tuple(sorted(reference_ids)),
        )
        for group_id, reference_ids in sorted(references_by_group.items())
    )
    return MaterialClaim(
        claim_id=claim_id,
        claim_type="page_structure",
        owner="text-specialist",
        scope=ClaimScope(
            scope_kind=scope_kind,
            document_id=document_id,
            page_number=page_number,
            source_observation_id=source_observation_id_value,
        ),
        payload=ClaimPayload(
            subject=claim_value_from_python({"page": page_number or 1}),
            predicate="has_interpretation",
            object=claim_value_from_python({"kind": "instructional_content"}),
        ),
        supporting_evidence=supporting_evidence,
        counter_evidence=counter_evidence,
        alternatives=alternatives,
        alternative_set=alternative_set,
        evidence_correlation_groups=correlation_groups,
        method=ClaimMethod.from_configuration(
            method_id="fixture-method",
            algorithm="geometry-and-source-assessment",
            version="1",
            configuration=_EMPTY_CONFIGURATION,
        ),
        dependencies=dependencies,
        assessment=ClaimAssessment(
            level=assessment_level,
            rationale="Deterministic contract fixture.",
        ),
        disposition=disposition,
        disposition_detail=disposition_detail,
    )


def _entry_for_stable_id(
    source_index: SourceObservationIndex,
    stable_id: str,
) -> SourceObservationEntry:
    return next(
        item for item in source_index.entries
        if item.source_address is not None
        and item.source_address.stable_id == stable_id
    )


def test_all_six_claim_assessment_dispositions_survive_claim_set_reload() -> None:
    alternative = ClaimAlternative(
        alternative_id="alternative:preserved-layout",
        payload=ClaimPayload(
            subject=claim_value_from_python("page-1"),
            predicate="has_layout",
            object=claim_value_from_python("two_columns"),
        ),
        rationale="The observed layout supports this candidate interpretation.",
        supporting_evidence=(
            _reference("evidence:alternative-preserved", "5" * 64),
        ),
        assessment="UNRESOLVED",
    )
    claims = (
        _claim(
            UUID("00000000-0000-0000-0000-000000000040"),
            (_reference("evidence:accepted", "1" * 64),),
            assessment_level="ESTABLISHED",
            disposition="accepted",
        ),
        _claim(
            UUID("00000000-0000-0000-0000-000000000041"),
            (_reference("evidence:qualified", "2" * 64),),
            assessment_level="TENTATIVE",
            disposition="accepted_with_qualification",
        ),
        _claim(
            UUID("00000000-0000-0000-0000-000000000042"),
            (
                _reference("evidence:alternatives-primary", "3" * 64),
            ),
            alternatives=(alternative,),
            assessment_level="UNRESOLVED",
            disposition="alternatives_preserved",
        ),
        _claim(
            UUID("00000000-0000-0000-0000-000000000043"),
            (),
            assessment_level="UNRESOLVED",
            disposition="abstained",
            disposition_detail=ClaimDispositionDetail(
                reason_code="ambiguous_structure",
                explanation="The available evidence does not distinguish the candidate structures.",
                required_evidence=("independent visual evidence",),
            ),
        ),
        _claim(
            UUID("00000000-0000-0000-0000-000000000044"),
            (_reference("evidence:review-required", "4" * 64),),
            assessment_level="CONFLICTING",
            disposition="review_required",
        ),
        _claim(
            UUID("00000000-0000-0000-0000-000000000045"),
            (),
            assessment_level="UNASSESSED",
            disposition="unavailable",
            disposition_detail=ClaimDispositionDetail(
                reason_code="required_observation_unavailable",
                explanation="The required observation was not available in the sealed archive.",
                next_action="Capture the missing source modality under an approved profile.",
            ),
        ),
    )
    claim_set = ClaimSet(claims=claims)

    reloaded = ClaimSet.model_validate_json(claim_set.model_dump_json())

    assert reloaded == claim_set
    assert {claim.disposition for claim in reloaded.claims} == {
        "accepted",
        "accepted_with_qualification",
        "alternatives_preserved",
        "abstained",
        "review_required",
        "unavailable",
    }


def test_assessment_and_disposition_rationales_cannot_be_blank() -> None:
    with pytest.raises(ValidationError, match="assessment rationale cannot be blank"):
        ClaimAssessment(level="TENTATIVE", rationale="   ")

    with pytest.raises(ValidationError, match="disposition reason_code cannot be blank"):
        ClaimDispositionDetail(reason_code="   ", explanation="A reason is required.")

    with pytest.raises(ValidationError, match="disposition explanation cannot be blank"):
        ClaimDispositionDetail(reason_code="source_missing", explanation="   ")


def test_alternatives_and_human_adjudications_require_inspected_evidence() -> None:
    with pytest.raises(ValidationError, match="alternative must cite evidence"):
        ClaimAlternative(
            alternative_id="alternative:unsupported",
            payload=ClaimPayload(
                subject=claim_value_from_python("page-1"),
                predicate="has_layout",
                object=claim_value_from_python("two_columns"),
            ),
            rationale="A candidate interpretation without source support.",
        )

    with pytest.raises(ValidationError, match="adjudication must cite evidence"):
        ClaimAdjudication(
            adjudication_id=UUID("00000000-0000-0000-0000-000000000046"),
            claim_id=UUID("00000000-0000-0000-0000-000000000047"),
            version=1,
            reviewer_id="reviewer",
            disposition="accepted",
            rationale="The claim was reviewed.",
            evidence=(),
            recorded_at=datetime(2026, 12, 11, 13, 30, tzinfo=timezone.utc),
        )


def test_claim_payload_is_recursively_immutable_and_round_trips() -> None:
    nested_value = claim_value_from_python(
        {
            "layout": {
                "columns": [1, 2],
                "role": "body",
            }
        }
    )
    assert nested_value.kind == "object"
    nested_layout = nested_value.fields[0].value
    assert nested_layout.kind == "object"
    nested_columns = next(
        item.value for item in nested_layout.fields if item.name == "columns"
    )
    assert nested_columns.kind == "sequence"
    assert tuple(item.value for item in nested_columns.items) == (1, 2)

    with pytest.raises(ValidationError):
        nested_value.fields[0].name = "changed"
    with pytest.raises(ValidationError):
        nested_columns.items[0].value = 99
    with pytest.raises(ValueError, match="non-finite"):
        claim_value_from_python(float("nan"))

    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    observation_id = source_observation_id(archive.archive_id, text_entry)
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000001"),
        (_reference("evidence:text", observation_id),),
    )
    claim_set = ClaimSet(claims=(claim,))

    reloaded = ClaimSet.model_validate_json(claim_set.model_dump_json())
    assert reloaded == claim_set
    assert (
        reloaded.claims[0].method.configuration_sha256
        == claim.method.configuration_sha256
    )


def test_p3_evidence_index_resolves_exact_p2_archive_locations_without_copying_payloads() -> None:
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    observation_id = source_observation_id(archive.archive_id, text_entry)
    evidence_reference = _reference("evidence:text-span", observation_id)
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000002"),
        (evidence_reference,),
    )
    claim_set = ClaimSet(claims=(claim,))

    evidence_index = build_claim_evidence_index(archive, source_index, claim_set)
    location = evidence_index.entries[0]

    assert location.identity_key == text_entry.identity_key
    assert location.evidence_locations == text_entry.evidence_locations
    assert not hasattr(location, "payload")
    assert evidence_index.archive_id == archive.archive_id
    assert evidence_index.source_observation_index_sha256 == source_index.index_sha256

    resolved_values = evidence_index.resolve_reference(
        archive, source_index, evidence_reference
    )
    raw_span = next(
        value for value in resolved_values
        if isinstance(value, dict) and value.get("chars")
    )
    assert raw_span["text"] == "source text"

    reloaded_index = type(evidence_index).model_validate_json(
        evidence_index.model_dump_json()
    )
    assert reloaded_index == evidence_index
    reloaded_index.verify_binding(archive, source_index)


def test_p3_evidence_index_batch_resolves_multiple_archive_references() -> None:
    archive, source_index = _archive_and_index()
    block_entry = _entry_for_stable_id(source_index, "block-0")
    span_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    evidence_references = (
        _reference(
            "evidence:batch-block",
            source_observation_id(archive.archive_id, block_entry),
        ),
        _reference(
            "evidence:batch-span",
            source_observation_id(archive.archive_id, span_entry),
        ),
    )
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000049"),
        evidence_references,
    )
    evidence_index = build_claim_evidence_index(
        archive, source_index, ClaimSet(claims=(claim,))
    )

    resolved_by_reference_id = evidence_index.resolve_archive_references(
        archive, source_index, evidence_references
    )

    assert set(resolved_by_reference_id) == {
        "evidence:batch-block",
        "evidence:batch-span",
    }
    resolved_span = next(
        value
        for value in resolved_by_reference_id["evidence:batch-span"]
        if isinstance(value, dict) and value.get("chars")
    )
    assert resolved_span["text"] == "source text"
    assert resolved_by_reference_id["evidence:batch-block"]


def test_p3_evidence_index_rejects_dangling_and_out_of_scope_observations() -> None:
    archive, source_index = _archive_and_index()
    dangling_reference = _reference("evidence:dangling", "f" * 64)
    dangling_claim = _claim(
        UUID("00000000-0000-0000-0000-000000000003"),
        (dangling_reference,),
    )

    with pytest.raises(ValueError, match="does not resolve in P2 inventory"):
        build_claim_evidence_index(
            archive, source_index, ClaimSet(claims=(dangling_claim,))
        )

    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    observation_id = source_observation_id(archive.archive_id, text_entry)
    wrong_page_claim = _claim(
        UUID("00000000-0000-0000-0000-000000000004"),
        (_reference("evidence:wrong-page", observation_id),),
        page_number=2,
    )

    with pytest.raises(ValueError, match="another page"):
        build_claim_evidence_index(
            archive, source_index, ClaimSet(claims=(wrong_page_claim,))
        )


def test_p3_evidence_index_rejects_page_bound_region_with_foreign_page_evidence() -> None:
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000039"),
        (
            _reference(
                "evidence:foreign-region-page",
                source_observation_id(archive.archive_id, text_entry),
            ),
        ),
    )
    claim_data = claim.model_dump(mode="python")
    claim_data["scope"] = ClaimScope(
        scope_kind="region",
        document_id=_DOCUMENT_ID,
        page_number=2,
        target_id="region:page-2",
    )
    region_claim = MaterialClaim.model_validate(claim_data)

    with pytest.raises(ValueError, match="page-bound claim cites supporting evidence from another page"):
        build_claim_evidence_index(
            archive, source_index, ClaimSet(claims=(region_claim,))
        )


def test_p3_evidence_index_is_bound_to_the_exact_archive_and_p2_index() -> None:
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    observation_id = source_observation_id(archive.archive_id, text_entry)
    evidence_reference = _reference("evidence:bound", observation_id)
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000005"),
        (evidence_reference,),
    )
    evidence_index = build_claim_evidence_index(
        archive, source_index, ClaimSet(claims=(claim,))
    )

    other_archive = _archive(runtime_version="1.27.0", asset_payload=None)
    other_source_index = build_source_observation_index(other_archive)
    with pytest.raises(ValueError, match="different capture archive"):
        evidence_index.verify_binding(other_archive, other_source_index)

    mismatched_index_digest = source_index.model_copy(
        update={"index_sha256": "0" * 64}
    )
    with pytest.raises(ValueError, match="different P2 observation index"):
        evidence_index.verify_binding(archive, mismatched_index_digest)

    altered_evidence_index = evidence_index.model_copy(
        update={"index_sha256": "0" * 64}
    )
    with pytest.raises(ValueError, match="digest does not match its contents"):
        altered_evidence_index.verify_binding(archive, source_index)
    with pytest.raises(ValueError, match="digest does not match its contents"):
        altered_evidence_index.resolve_reference(
            archive, source_index, evidence_reference
        )
    with pytest.raises(ValueError, match="digest does not match its contents"):
        altered_evidence_index.resolve_archive_references(
            archive, source_index, (evidence_reference,)
        )


def test_correlated_pymupdf_observations_count_as_one_independent_support_group() -> None:
    archive, source_index = _archive_and_index()
    block_entry = _entry_for_stable_id(source_index, "block-0")
    span_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    correlation_group_id = "capture:page-1:text-page"
    references = (
        _reference(
            "evidence:block-view",
            source_observation_id(archive.archive_id, block_entry),
            group_id=correlation_group_id,
        ),
        _reference(
            "evidence:span-view",
            source_observation_id(archive.archive_id, span_entry),
            group_id=correlation_group_id,
        ),
    )
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000006"),
        references,
        correlation_basis="same_text_page",
    )

    assert claim.independent_support_count == 1
    assert claim.independent_support_group_ids == (correlation_group_id,)


def test_ungrouped_evidence_remains_valid_but_is_not_counted_as_independent() -> None:
    observation_id = "f" * 64
    reference = _reference(
        "evidence:ungrouped-text",
        observation_id,
        ungrouped=True,
    )
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000039"),
        (reference,),
    )

    assert claim.supporting_evidence == (reference,)
    assert claim.evidence_correlation_groups == ()
    assert claim.independent_support_group_ids == ()
    assert claim.independent_support_count == 0
    assert claim.all_evidence_references[0].source_observation_id == observation_id


def test_partial_correlation_groups_leave_other_supporting_evidence_ungrouped() -> None:
    group_id = "capture:verified-text-page"
    references = (
        _reference(
            "evidence:grouped-block",
            "a" * 64,
            group_id=group_id,
        ),
        _reference(
            "evidence:grouped-span",
            "b" * 64,
            group_id=group_id,
        ),
        _reference(
            "evidence:ungrouped-source",
            "c" * 64,
            ungrouped=True,
        ),
    )
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000040"),
        references,
        correlation_basis="same_text_page",
    )

    assert len(claim.evidence_correlation_groups) == 1
    assert claim.evidence_correlation_groups[0].evidence_reference_ids == (
        "evidence:grouped-block", "evidence:grouped-span",
    )
    assert claim.independent_support_count == 1
    assert set(item.reference_id for item in claim.all_evidence_references) == {
        item.reference_id for item in references
    }
    assert claim.all_evidence_references[2].independence_group_id is None


def test_ungrouped_evidence_does_not_strengthen_a_dependent_claim() -> None:
    root_id = UUID("00000000-0000-0000-0000-000000000041")
    dependent_id = UUID("00000000-0000-0000-0000-000000000042")
    root_claim = _claim(
        root_id,
        (_reference("evidence:root-claim", "a" * 64),),
        assessment_level="TENTATIVE",
    )
    dependent_claim = _claim(
        dependent_id,
        (
            _reference(
                "evidence:ungrouped-dependent",
                "b" * 64,
                ungrouped=True,
            ),
        ),
        dependencies=(ClaimDependency(claim_id=root_id, relationship="supports"),),
        assessment_level="ESTABLISHED",
    )

    assert dependent_claim.independent_support_count == 0
    with pytest.raises(ValidationError, match="cannot exceed its supporting dependencies"):
        ClaimSet(claims=(root_claim, dependent_claim))


def test_claim_rejects_inconsistent_declared_correlation_membership() -> None:
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000043"),
        (_reference("evidence:group-member", "c" * 64),),
    )
    payload = claim.model_dump(mode="python")
    payload["supporting_evidence"] = (
        claim.supporting_evidence[0].model_copy(update={"independence_group_id": None}),
    )

    with pytest.raises(ValidationError, match="independence group differs from its group record"):
        MaterialClaim.model_validate(payload)


def test_claim_rejects_correlation_group_members_not_in_the_claim() -> None:
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000044"),
        (_reference("evidence:declared-member", "d" * 64),),
    )
    payload = claim.model_dump(mode="python")
    payload["evidence_correlation_groups"] = (
        claim.evidence_correlation_groups[0].model_copy(update={
            "evidence_reference_ids": ("evidence:not-in-claim",),
        }),
    )

    with pytest.raises(ValidationError, match="only claim evidence references"):
        MaterialClaim.model_validate(payload)


def test_claim_rejects_references_assigned_to_multiple_correlation_groups() -> None:
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000045"),
        (_reference("evidence:double-member", "e" * 64),),
    )
    group = claim.evidence_correlation_groups[0]
    payload = claim.model_dump(mode="python")
    payload["evidence_correlation_groups"] = (
        group,
        group.model_copy(update={"group_id": "observation:second-group"}),
    )

    with pytest.raises(ValidationError, match="cannot belong to multiple correlation groups"):
        MaterialClaim.model_validate(payload)


def test_same_source_observation_cannot_be_declared_independent_within_or_across_claims() -> None:
    observation_id = "1" * 64
    with pytest.raises(ValidationError, match="same source observation"):
        _claim(
            UUID("00000000-0000-0000-0000-000000000007"),
            (
                _reference("evidence:first-view", observation_id, group_id="view:first"),
                _reference("evidence:second-view", observation_id, group_id="view:second"),
            ),
        )

    first_claim = _claim(
        UUID("00000000-0000-0000-0000-000000000008"),
        (_reference("evidence:claim-a", observation_id, group_id="shared:first"),),
    )
    second_claim = _claim(
        UUID("00000000-0000-0000-0000-000000000009"),
        (_reference("evidence:claim-b", observation_id, group_id="shared:second"),),
    )
    with pytest.raises(ValidationError, match="same evidence source"):
        ClaimSet(claims=(first_claim, second_claim))

    ungrouped_first = _claim(
        UUID("00000000-0000-0000-0000-000000000046"),
        (_reference("evidence:ungrouped-claim-a", observation_id, ungrouped=True),),
    )
    ungrouped_second = _claim(
        UUID("00000000-0000-0000-0000-000000000047"),
        (_reference("evidence:ungrouped-claim-b", observation_id, ungrouped=True),),
    )
    ungrouped_set = ClaimSet(claims=(ungrouped_first, ungrouped_second))
    assert all(item.independent_support_count == 0 for item in ungrouped_set.claims)


def test_claim_set_rejects_dependency_cycles_and_unjustified_strengthening() -> None:
    first_id = UUID("00000000-0000-0000-0000-000000000010")
    second_id = UUID("00000000-0000-0000-0000-000000000011")
    first_observation = "2" * 64
    second_observation = "3" * 64

    first_claim = _claim(
        first_id,
        (_reference("evidence:cycle-a", first_observation),),
        dependencies=(ClaimDependency(claim_id=second_id, relationship="supports"),),
    )
    second_claim = _claim(
        second_id,
        (_reference("evidence:cycle-b", second_observation),),
        dependencies=(ClaimDependency(claim_id=first_id, relationship="supports"),),
    )
    with pytest.raises(ValidationError, match="acyclic"):
        ClaimSet(claims=(first_claim, second_claim))

    weak_claim = _claim(
        first_id,
        (_reference("evidence:weak", first_observation, group_id="inherited"),),
        assessment_level="UNRESOLVED",
        disposition="review_required",
    )
    stronger_claim = _claim(
        second_id,
        (_reference("evidence:strong", first_observation, group_id="inherited"),),
        dependencies=(ClaimDependency(claim_id=first_id, relationship="supports"),),
        assessment_level="ESTABLISHED",
    )
    with pytest.raises(ValidationError, match="cannot exceed its supporting dependencies"):
        ClaimSet(claims=(weak_claim, stronger_claim))

    independently_supported_claim = _claim(
        second_id,
        (
            _reference("evidence:inherited", first_observation, group_id="inherited"),
            _reference("evidence:independent", second_observation, group_id="independent"),
        ),
        dependencies=(ClaimDependency(claim_id=first_id, relationship="supports"),),
        assessment_level="ESTABLISHED",
    )
    qualified_set = ClaimSet(claims=(weak_claim, independently_supported_claim))
    assert len(qualified_set.claims) == 2


@pytest.mark.parametrize(
    ("assessment_level", "disposition"),
    (
        ("TENTATIVE", "accepted"),
        ("UNRESOLVED", "accepted"),
        ("UNRESOLVED", "accepted_with_qualification"),
        ("CONFLICTING", "accepted"),
        ("CONFLICTING", "accepted_with_qualification"),
        ("UNASSESSED", "accepted"),
        ("UNASSESSED", "accepted_with_qualification"),
    ),
)
def test_claim_disposition_cannot_overstate_its_assessment(
    assessment_level: ClaimAssessmentLevel,
    disposition: ClaimDisposition,
) -> None:
    with pytest.raises(ValidationError, match="assessment level"):
        _claim(
            UUID("00000000-0000-0000-0000-000000000035"),
            (_reference("evidence:assessment-disposition", "a" * 64),),
            assessment_level=assessment_level,
            disposition=disposition,
        )


def test_established_claim_cannot_be_abstained() -> None:
    with pytest.raises(ValidationError, match="ESTABLISHED claims cannot be abstained"):
        _claim(
            UUID("00000000-0000-0000-0000-000000000048"),
            (_reference("evidence:established-abstention", "b" * 64),),
            assessment_level="ESTABLISHED",
            disposition="abstained",
            disposition_detail=ClaimDispositionDetail(
                reason_code="insufficient_source_evidence",
                explanation="The claim was incorrectly marked established and abstained.",
            ),
        )


@pytest.mark.parametrize(
    "assessment_level",
    (
        "ESTABLISHED",
        "STRONGLY_SUPPORTED",
        "TENTATIVE",
        "UNRESOLVED",
        "CONFLICTING",
        "UNASSESSED",
    ),
)
def test_claim_assessment_disposition_matrix_accepts_and_rejects_contract_pairs(
    assessment_level: ClaimAssessmentLevel,
) -> None:
    all_dispositions: tuple[ClaimDisposition, ...] = (
        "accepted",
        "accepted_with_qualification",
        "alternatives_preserved",
        "abstained",
        "review_required",
        "unavailable",
    )
    accepted_dispositions = {
        "ESTABLISHED": {
            "accepted",
            "accepted_with_qualification",
            "alternatives_preserved",
            "review_required",
            "unavailable",
        },
        "STRONGLY_SUPPORTED": set(all_dispositions),
        "TENTATIVE": {
            "accepted_with_qualification",
            "alternatives_preserved",
            "abstained",
            "review_required",
            "unavailable",
        },
        "UNRESOLVED": {
            "alternatives_preserved",
            "abstained",
            "review_required",
            "unavailable",
        },
        "CONFLICTING": {
            "alternatives_preserved",
            "abstained",
            "review_required",
            "unavailable",
        },
        "UNASSESSED": {
            "alternatives_preserved",
            "abstained",
            "review_required",
            "unavailable",
        },
    }[assessment_level]

    for disposition_index, disposition in enumerate(all_dispositions):
        alternatives: tuple[ClaimAlternative, ...] = ()
        alternative_set = None
        if disposition == "alternatives_preserved":
            alternatives = (
                ClaimAlternative(
                    alternative_id="alternative:matrix",
                    payload=ClaimPayload(
                        subject=claim_value_from_python("page-1"),
                        predicate="has_layout",
                        object=claim_value_from_python("two_columns"),
                    ),
                    rationale="A competing interpretation remains viable.",
                    supporting_evidence=(
                        _reference("evidence:matrix-alternative", "c" * 64),
                    ),
                ),
            )
            alternative_set = ClaimAlternativeSetSemantics(
                relationship="exclusive",
                is_exhaustive=False,
            )

        disposition_detail = None
        supporting_evidence = (
            _reference("evidence:matrix-primary", "d" * 64),
        )
        if disposition == "abstained":
            supporting_evidence = ()
            disposition_detail = ClaimDispositionDetail(
                reason_code="insufficient_source_evidence",
                explanation="The available evidence does not support a singular assertion.",
            )
        elif disposition == "unavailable":
            supporting_evidence = ()
            disposition_detail = ClaimDispositionDetail(
                reason_code="required_observation_unavailable",
                explanation="The required source observation is unavailable.",
                next_action="Capture the missing source observation.",
            )

        claim_arguments = {
            "alternatives": alternatives,
            "alternative_set": alternative_set,
            "assessment_level": assessment_level,
            "disposition": disposition,
            "disposition_detail": disposition_detail,
        }
        if disposition in accepted_dispositions:
            claim = _claim(
                UUID(int=1000 + disposition_index),
                supporting_evidence,
                **claim_arguments,
            )
            assert claim.assessment.level == assessment_level
            assert claim.disposition == disposition
        else:
            with pytest.raises(ValidationError):
                _claim(
                    UUID(int=1000 + disposition_index),
                    supporting_evidence,
                    **claim_arguments,
                )


def test_claim_set_does_not_count_transitive_support_evidence_as_independent() -> None:
    root_claim_id = UUID("00000000-0000-0000-0000-000000000036")
    intermediate_claim_id = UUID("00000000-0000-0000-0000-000000000037")
    dependent_claim_id = UUID("00000000-0000-0000-0000-000000000038")

    root_evidence = _reference(
        "evidence:root-basis",
        "a" * 64,
        group_id="capture:root-basis",
    )
    intermediate_evidence = _reference(
        "evidence:intermediate-basis",
        "b" * 64,
        group_id="capture:intermediate-basis",
    )
    root_claim = _claim(
        root_claim_id,
        (root_evidence,),
        assessment_level="TENTATIVE",
    )
    intermediate_claim = _claim(
        intermediate_claim_id,
        (intermediate_evidence,),
        dependencies=(
            ClaimDependency(claim_id=root_claim_id, relationship="supports"),
        ),
        assessment_level="TENTATIVE",
    )
    dependent_reusing_ancestor_evidence = _claim(
        dependent_claim_id,
        (root_evidence.model_copy(update={"reference_id": "evidence:dependent-reuses-root"}),),
        dependencies=(
            ClaimDependency(claim_id=intermediate_claim_id, relationship="supports"),
        ),
        assessment_level="ESTABLISHED",
    )

    with pytest.raises(ValidationError, match="cannot exceed its supporting dependencies"):
        ClaimSet(
            claims=(
                root_claim,
                intermediate_claim,
                dependent_reusing_ancestor_evidence,
            )
        )

    independent_dependent_claim = _claim(
        dependent_claim_id,
        (
            _reference(
                "evidence:independent-dependent-basis",
                "c" * 64,
                group_id="capture:independent-dependent-basis",
            ),
        ),
        dependencies=(
            ClaimDependency(claim_id=intermediate_claim_id, relationship="supports"),
        ),
        assessment_level="ESTABLISHED",
    )
    qualified_claim_set = ClaimSet(
        claims=(root_claim, intermediate_claim, independent_dependent_claim)
    )
    assert len(qualified_claim_set.claims) == 3


def test_uncertainty_propagates_only_through_material_support_dependencies() -> None:
    root_id = UUID("00000000-0000-0000-0000-000000000012")
    dependent_id = UUID("00000000-0000-0000-0000-000000000013")
    downstream_id = UUID("00000000-0000-0000-0000-000000000014")
    unrelated_id = UUID("00000000-0000-0000-0000-000000000015")
    constrained_id = UUID("00000000-0000-0000-0000-000000000030")

    root_claim = _claim(
        root_id,
        (_reference("evidence:root", "4" * 64),),
    )
    dependent_claim = _claim(
        dependent_id,
        (_reference("evidence:dependent", "5" * 64),),
        dependencies=(ClaimDependency(claim_id=root_id, relationship="supports"),),
    )
    downstream_claim = _claim(
        downstream_id,
        (_reference("evidence:downstream", "6" * 64),),
        dependencies=(ClaimDependency(claim_id=dependent_id, relationship="supports"),),
    )
    unrelated_claim = _claim(
        unrelated_id,
        (_reference("evidence:unrelated", "7" * 64),),
        dependencies=(ClaimDependency(claim_id=root_id, relationship="contextualizes"),),
    )
    constrained_claim = _claim(
        constrained_id,
        (_reference("evidence:constrained", "8" * 64),),
        dependencies=(ClaimDependency(claim_id=root_id, relationship="constrains"),),
    )
    claim_set = ClaimSet(
        claims=(
            root_claim,
            dependent_claim,
            downstream_claim,
            unrelated_claim,
            constrained_claim,
        )
    )

    impacts = claim_set.propagate_uncertainty(
        root_id,
        reason="The source role was not established.",
    )

    assert {item.claim_id for item in impacts} == {
        root_id,
        dependent_id,
        downstream_id,
        constrained_id,
    }
    assert all(item.assessment_level == "UNRESOLVED" for item in impacts)
    assert all(item.caused_by_claim_id == root_id for item in impacts)
    assert claim_set.claims[0].assessment.level == "TENTATIVE"


@pytest.mark.parametrize(
    ("relationship", "is_exhaustive"),
    (
        ("exclusive", False),
        ("exclusive", True),
        ("non_exclusive", False),
        ("non_exclusive", True),
    ),
)
def test_alternative_set_semantics_matrix_survives_claim_set_reload(
    relationship: Literal["exclusive", "non_exclusive"],
    is_exhaustive: bool,
) -> None:
    alternative = ClaimAlternative(
        alternative_id="alternative:semantics-matrix",
        payload=ClaimPayload(
            subject=claim_value_from_python("page-1"),
            predicate="has_layout",
            object=claim_value_from_python("two_columns"),
        ),
        rationale="This candidate is supported by the captured block geometry.",
        supporting_evidence=(
            _reference("evidence:semantics-alternative", "e" * 64),
        ),
        assessment="TENTATIVE",
    )
    semantics = ClaimAlternativeSetSemantics(
        relationship=relationship,
        is_exhaustive=is_exhaustive,
    )
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000053"),
        (_reference("evidence:semantics-primary", "f" * 64),),
        alternatives=(alternative,),
        alternative_set=semantics,
        disposition="alternatives_preserved",
        assessment_level="UNRESOLVED",
    )

    claim_set = ClaimSet(claims=(claim,))
    reloaded = ClaimSet.model_validate_json(claim_set.model_dump_json())

    assert reloaded == claim_set
    assert reloaded.claims[0].alternative_set == semantics


def test_alternatives_counter_evidence_and_output_lineage_survive_reload() -> None:
    archive, source_index = _archive_and_index()
    stable_ids = ("page-1", "block-0", "span-0-0-0", "resource-0")
    source_entries = {
        stable_id: _entry_for_stable_id(source_index, stable_id)
        for stable_id in stable_ids
    }
    references = {
        stable_id: _reference(
            f"evidence:{stable_id}",
            source_observation_id(archive.archive_id, entry),
        )
        for stable_id, entry in source_entries.items()
    }
    alternative = ClaimAlternative(
        alternative_id="alternative:two-column",
        payload=ClaimPayload(
            subject=claim_value_from_python("page-1"),
            predicate="has_layout",
            object=claim_value_from_python("two_columns"),
        ),
        supporting_evidence=(references["block-0"],),
        counter_evidence=(references["resource-0"],),
        rationale="The block geometry supports a two-column interpretation, while the image resource does not resolve the grouping.",
        assessment="CONFLICTING",
    )
    claim_without_output = _claim(
        UUID("00000000-0000-0000-0000-000000000016"),
        (references["span-0-0-0"],),
        counter_evidence=(references["page-1"],),
        alternatives=(alternative,),
    )
    claim_data = claim_without_output.model_dump(mode="python")
    claim_data["canonical_outputs"] = (
        ClaimOutputReference(
            output_id="derived:paragraph-1",
            parent_lineage=("origin:text-block-1", "origin:text-span-1"),
        ),
    )
    claim = MaterialClaim.model_validate(claim_data)
    claim_set = ClaimSet(claims=(claim,))

    reloaded = ClaimSet.model_validate_json(claim_set.model_dump_json())
    assert reloaded == claim_set
    assert reloaded.claims[0].alternatives[0].assessment == "CONFLICTING"
    assert reloaded.claims[0].alternatives[0].rationale.startswith(
        "The block geometry"
    )
    assert reloaded.claims[0].alternative_set == ClaimAlternativeSetSemantics(
        relationship="exclusive",
        is_exhaustive=False,
    )
    assert len(reloaded.claims[0].counter_evidence) == 1
    assert reloaded.claims[0].canonical_outputs[0].parent_lineage == (
        "origin:text-block-1",
        "origin:text-span-1",
    )

    evidence_index = build_claim_evidence_index(archive, source_index, claim_set)
    assert len(evidence_index.entries) == 4


def test_abstention_is_explicit_and_does_not_require_invented_evidence() -> None:
    abstained_claim = _claim(
        UUID("00000000-0000-0000-0000-000000000017"),
        (),
        assessment_level="UNRESOLVED",
        disposition="abstained",
        disposition_detail=ClaimDispositionDetail(
            reason_code="insufficient_source_evidence",
            explanation="The candidate structure cannot be distinguished from the available observations.",
            required_evidence=("independent visual evidence",),
        ),
    )
    claim_set = ClaimSet(claims=(abstained_claim,))

    reloaded = ClaimSet.model_validate_json(claim_set.model_dump_json())
    assert reloaded.claims[0].disposition == "abstained"
    assert reloaded.claims[0].disposition_detail == abstained_claim.disposition_detail


def test_human_adjudications_are_append_only_versioned_and_consumable_by_dependents() -> None:
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    block_entry = _entry_for_stable_id(source_index, "block-0")
    source_claim_id = UUID("00000000-0000-0000-0000-000000000018")
    dependent_claim_id = UUID("00000000-0000-0000-0000-000000000019")
    first_adjudication_id = UUID("00000000-0000-0000-0000-000000000020")
    second_adjudication_id = UUID("00000000-0000-0000-0000-000000000021")

    reviewed_alternative = ClaimAlternative(
        alternative_id="alternative:reviewed-role",
        payload=ClaimPayload(
            subject=claim_value_from_python("page-1"),
            predicate="has_role",
            object=claim_value_from_python("instructional_content"),
        ),
        supporting_evidence=(
            _reference(
                "evidence:reviewed-alternative",
                source_observation_id(archive.archive_id, block_entry),
            ),
        ),
        rationale="The block-level observation supports this interpretation.",
        assessment="TENTATIVE",
    )
    source_claim = _claim(
        source_claim_id,
        (
            _reference(
                "evidence:reviewed-claim",
                source_observation_id(archive.archive_id, text_entry),
            ),
        ),
        alternatives=(reviewed_alternative,),
        disposition="review_required",
    )
    first_adjudication = ClaimAdjudication(
        adjudication_id=first_adjudication_id,
        claim_id=source_claim_id,
        version=1,
        reviewer_id="reviewer-1",
        disposition="alternatives_preserved",
        rationale="The source remains ambiguous.",
        evidence=(
            _reference(
                "evidence:review-first",
                source_observation_id(archive.archive_id, text_entry),
            ),
        ),
        recorded_at=datetime(2026, 12, 11, 12, 0, tzinfo=timezone.utc),
    )
    second_adjudication = ClaimAdjudication(
        adjudication_id=second_adjudication_id,
        claim_id=source_claim_id,
        version=2,
        reviewer_id="reviewer-2",
        disposition="accepted",
        rationale="The source crop resolves the alternative in favor of this interpretation.",
        evidence=(
            _reference(
                "evidence:review-second",
                source_observation_id(archive.archive_id, block_entry),
            ),
        ),
        selected_alternative_id="alternative:reviewed-role",
        recorded_at=datetime(2026, 12, 11, 12, 5, tzinfo=timezone.utc),
        supersedes_adjudication_id=first_adjudication_id,
    )
    review_reference = ClaimEvidenceReference(
        reference_id="evidence:human-adjudication",
        source_kind="human_adjudication",
        evidence_class="human_review",
        independence_group_id="declared:review:source-claim",
        adjudication_id=second_adjudication_id,
    )
    dependent_claim = _claim(
        dependent_claim_id,
        (
            _reference(
                "evidence:dependent-page",
                source_observation_id(archive.archive_id, block_entry),
            ),
            review_reference,
        ),
        dependencies=(
            ClaimDependency(claim_id=source_claim_id, relationship="contextualizes"),
        ),
    )
    claim_set = ClaimSet(
        claims=(source_claim, dependent_claim),
        adjudications=(first_adjudication, second_adjudication),
    )

    assert claim_set.effective_disposition(source_claim_id) == "accepted"
    assert claim_set.effective_selected_alternative_id(source_claim_id) == (
        "alternative:reviewed-role"
    )
    reloaded = ClaimSet.model_validate_json(claim_set.model_dump_json())
    assert reloaded == claim_set
    assert reloaded.effective_disposition(source_claim_id) == "accepted"
    assert reloaded.effective_selected_alternative_id(source_claim_id) == (
        "alternative:reviewed-role"
    )
    evidence_index = build_claim_evidence_index(archive, source_index, claim_set)
    assert {
        item.evidence_reference_id for item in evidence_index.entries
    } == {
        "evidence:reviewed-claim",
        "evidence:reviewed-alternative",
        "evidence:dependent-page",
        "evidence:review-first",
        "evidence:review-second",
    }


def test_external_evidence_must_be_declared_and_is_not_fetched_implicitly() -> None:
    external_source = ExternalEvidenceSource(
        external_source_id="official-specification",
        uri="https://example.org/specification",
        title="Published specification",
        publisher="Example Standards Body",
    )
    external_reference = ClaimEvidenceReference(
        reference_id="evidence:external-spec",
        source_kind="external_source",
        evidence_class="external_evidence",
        independence_group_id="external:specification",
        external_source_id=external_source.external_source_id,
        external_locator="section-4",
    )
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000022"),
        (
            _reference(
                "evidence:external-context",
                source_observation_id(archive.archive_id, text_entry),
            ),
            external_reference,
        ),
        correlation_basis="same_external_source",
    )

    claim_set = ClaimSet(
        claims=(claim,),
        external_sources=(external_source,),
    )
    evidence_index = build_claim_evidence_index(archive, source_index, claim_set)

    assert len(evidence_index.entries) == 1
    assert evidence_index.entries[0].evidence_reference_id == "evidence:external-context"
    with pytest.raises(ValidationError, match="does not resolve to a declared source"):
        ClaimSet(claims=(claim,))


def test_bounded_review_packet_contains_source_locators_alternatives_and_dependents() -> None:
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    block_entry = _entry_for_stable_id(source_index, "block-0")
    source_claim_id = UUID("00000000-0000-0000-0000-000000000023")
    dependent_claim_id = UUID("00000000-0000-0000-0000-000000000024")
    source_reference = _reference(
        "evidence:review-packet-source",
        source_observation_id(archive.archive_id, text_entry),
    )
    alternative_reference = _reference(
        "evidence:review-packet-alternative",
        source_observation_id(archive.archive_id, block_entry),
    )
    alternative = ClaimAlternative(
        alternative_id="alternative:paragraph",
        payload=ClaimPayload(
            subject=claim_value_from_python("page-1"),
            predicate="contains",
            object=claim_value_from_python("paragraph"),
        ),
        supporting_evidence=(alternative_reference,),
        rationale="The block is consistent with a paragraph grouping.",
        assessment="TENTATIVE",
    )
    source_claim = _claim(
        source_claim_id,
        (source_reference,),
        alternatives=(alternative,),
        disposition="review_required",
    )
    dependent_claim = _claim(
        dependent_claim_id,
        (_reference(
            "evidence:dependent-review",
            source_observation_id(
                archive.archive_id,
                _entry_for_stable_id(source_index, "page-1"),
            ),
        ),),
        dependencies=(
            ClaimDependency(claim_id=source_claim_id, relationship="supports"),
        ),
    )
    downstream_claim_id = UUID("00000000-0000-0000-0000-000000000029")
    downstream_claim = _claim(
        downstream_claim_id,
        (
            _reference(
                "evidence:review-packet-downstream",
                source_observation_id(
                    archive.archive_id,
                    _entry_for_stable_id(source_index, "page-1"),
                ),
            ),
        ),
        dependencies=(
            ClaimDependency(claim_id=dependent_claim_id, relationship="supports"),
        ),
    )
    constrained_claim_id = UUID("00000000-0000-0000-0000-000000000035")
    constrained_claim = _claim(
        constrained_claim_id,
        (
            _reference(
                "evidence:review-packet-constrained",
                source_observation_id(
                    archive.archive_id,
                    _entry_for_stable_id(source_index, "page-1"),
                ),
            ),
        ),
        dependencies=(
            ClaimDependency(claim_id=source_claim_id, relationship="constrains"),
        ),
    )
    contextual_claim_id = UUID("00000000-0000-0000-0000-000000000036")
    contextual_claim = _claim(
        contextual_claim_id,
        (
            _reference(
                "evidence:review-packet-contextual",
                source_observation_id(
                    archive.archive_id,
                    _entry_for_stable_id(source_index, "page-1"),
                ),
            ),
        ),
        dependencies=(
            ClaimDependency(claim_id=source_claim_id, relationship="contextualizes"),
        ),
    )
    claim_set = ClaimSet(
        claims=(
            source_claim,
            dependent_claim,
            downstream_claim,
            constrained_claim,
            contextual_claim,
        )
    )
    evidence_index = build_claim_evidence_index(archive, source_index, claim_set)
    crop_reference = ReviewArtifactReference(
        artifact_id="review-crop:page-1",
        sha256="9" * 64,
        media_type="image/png",
        page_number=1,
    )

    packet = build_claim_review_packet(
        archive,
        source_index,
        claim_set,
        evidence_index,
        source_claim_id,
        packet_id=UUID("00000000-0000-0000-0000-000000000025"),
        crop_render_references=(crop_reference,),
        evidence_summary="The page-level grouping remains ambiguous.",
        required_decision="select_alternative",
        created_at=datetime(2026, 12, 11, 13, 0, tzinfo=timezone.utc),
    )

    assert packet.archive_id == archive.archive_id
    assert packet.claim_evidence_index_sha256 == evidence_index.index_sha256
    assert packet.source_observation_ids == tuple(sorted((
        source_reference.source_observation_id or "",
        alternative_reference.source_observation_id or "",
    )))
    assert packet.alternative_ids == ("alternative:paragraph",)
    assert packet.affected_dependent_claim_ids == tuple(
        sorted(
            (dependent_claim_id, downstream_claim_id, constrained_claim_id),
            key=str,
        )
    )
    assert contextual_claim_id not in packet.affected_dependent_claim_ids
    assert packet.crop_render_references == (crop_reference,)
    assert type(packet).model_validate_json(packet.model_dump_json()) == packet


def test_source_scoped_review_crop_matches_the_bound_observation_page() -> None:
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    observation_id = source_observation_id(archive.archive_id, text_entry)
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000050"),
        (_reference("evidence:source-scoped-review", observation_id),),
        scope_kind="source",
        page_number=None,
        source_observation_id_value=observation_id,
        disposition="review_required",
    )
    claim_set = ClaimSet(claims=(claim,))
    evidence_index = build_claim_evidence_index(archive, source_index, claim_set)
    crop_reference = ReviewArtifactReference(
        artifact_id="review-crop:source-page",
        sha256="8" * 64,
        media_type="image/png",
        page_number=1,
    )

    packet = build_claim_review_packet(
        archive,
        source_index,
        claim_set,
        evidence_index,
        claim.claim_id,
        packet_id=UUID("00000000-0000-0000-0000-000000000051"),
        crop_render_references=(crop_reference,),
        evidence_summary="The source-scoped interpretation requires review.",
        required_decision="confirm_claim",
        created_at=datetime(2026, 12, 11, 13, 20, tzinfo=timezone.utc),
    )

    assert packet.crop_render_references == (crop_reference,)
    foreign_page_crop = crop_reference.model_copy(
        update={"artifact_id": "review-crop:foreign-page", "page_number": 2}
    )
    with pytest.raises(ValueError, match="match the claim's physical page"):
        build_claim_review_packet(
            archive,
            source_index,
            claim_set,
            evidence_index,
            claim.claim_id,
            packet_id=UUID("00000000-0000-0000-0000-000000000052"),
            crop_render_references=(foreign_page_crop,),
            evidence_summary="The crop is from another physical page.",
            required_decision="confirm_claim",
            created_at=datetime(2026, 12, 11, 13, 21, tzinfo=timezone.utc),
        )


def test_source_scoped_review_crop_fails_closed_without_a_physical_page() -> None:
    archive, source_index = _archive_and_index()
    metadata_entry = _entry_for_stable_id(source_index, "document-metadata")
    assert metadata_entry.scope_kind == "document"
    assert metadata_entry.page_number is None
    observation_id = source_observation_id(archive.archive_id, metadata_entry)
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000054"),
        (_reference("evidence:source-without-page", observation_id),),
        scope_kind="source",
        page_number=None,
        source_observation_id_value=observation_id,
        disposition="review_required",
    )
    claim_set = ClaimSet(claims=(claim,))
    evidence_index = build_claim_evidence_index(archive, source_index, claim_set)
    crop_reference = ReviewArtifactReference(
        artifact_id="review-crop:unknown-physical-page",
        sha256="7" * 64,
        media_type="image/png",
        page_number=1,
    )

    with pytest.raises(ValueError, match="one known physical page"):
        build_claim_review_packet(
            archive,
            source_index,
            claim_set,
            evidence_index,
            claim.claim_id,
            packet_id=UUID("00000000-0000-0000-0000-000000000055"),
            crop_render_references=(crop_reference,),
            evidence_summary="The source observation has no unique physical page.",
            required_decision="confirm_claim",
            created_at=datetime(2026, 12, 11, 13, 22, tzinfo=timezone.utc),
        )


def test_review_packet_builder_rejects_claims_already_adjudicated_as_accepted() -> None:
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    claim_id = UUID("00000000-0000-0000-0000-000000000026")
    adjudication_id = UUID("00000000-0000-0000-0000-000000000027")
    claim = _claim(
        claim_id,
        (_reference(
            "evidence:accepted-review",
            source_observation_id(archive.archive_id, text_entry),
        ),),
        disposition="review_required",
    )
    adjudication = ClaimAdjudication(
        adjudication_id=adjudication_id,
        claim_id=claim_id,
        version=1,
        reviewer_id="reviewer",
        disposition="accepted",
        rationale="The source evidence resolves the claim.",
        evidence=(
            _reference(
                "evidence:accepted-review-record",
                source_observation_id(archive.archive_id, text_entry),
            ),
        ),
        recorded_at=datetime(2026, 12, 11, 13, 5, tzinfo=timezone.utc),
    )
    claim_set = ClaimSet(claims=(claim,), adjudications=(adjudication,))
    evidence_index = build_claim_evidence_index(archive, source_index, claim_set)

    with pytest.raises(ValueError, match="unresolved or actionable"):
        build_claim_review_packet(
            archive,
            source_index,
            claim_set,
            evidence_index,
            claim_id,
            packet_id=UUID("00000000-0000-0000-0000-000000000028"),
            evidence_summary="Already accepted.",
            required_decision="confirm_claim",
            created_at=datetime(2026, 12, 11, 13, 6, tzinfo=timezone.utc),
        )



def test_claim_evidence_index_rejects_document_identity_outside_the_archive() -> None:
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000031"),
        (
            _reference(
                "evidence:foreign-document",
                source_observation_id(archive.archive_id, text_entry),
            ),
        ),
        document_id="sha256:" + "b" * 64,
    )

    with pytest.raises(ValueError, match="differs from the archive source identity"):
        build_claim_evidence_index(archive, source_index, ClaimSet(claims=(claim,)))


def test_unavailable_claims_require_a_next_action() -> None:
    with pytest.raises(ValidationError, match="unavailable claims require a next action"):
        _claim(
            UUID("00000000-0000-0000-0000-000000000032"),
            (),
            disposition="unavailable",
            disposition_detail=ClaimDispositionDetail(
                reason_code="source_modality_unavailable",
                explanation="The required source observation could not be obtained.",
            ),
        )


def test_adjudication_cannot_select_an_alternative_from_another_claim() -> None:
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000033"),
        (_reference("evidence:alternative-owner", source_observation_id(archive.archive_id, text_entry)),),
    )
    adjudication = ClaimAdjudication(
        adjudication_id=UUID("00000000-0000-0000-0000-000000000034"),
        claim_id=claim.claim_id,
        version=1,
        reviewer_id="reviewer",
        disposition="accepted",
        rationale="An invalid alternative was selected.",
        evidence=(
            _reference(
                "evidence:invalid-alternative-review",
                source_observation_id(archive.archive_id, text_entry),
            ),
        ),
        selected_alternative_id="alternative:from-another-claim",
        recorded_at=datetime(2026, 12, 11, 13, 10, tzinfo=timezone.utc),
    )

    with pytest.raises(ValidationError, match="does not belong to its claim"):
        ClaimSet(claims=(claim,), adjudications=(adjudication,))



@pytest.mark.parametrize("correlation_basis", ["same_layout_analysis", "same_render"])
def test_page_correlation_requires_a_p2_indexed_evidence_family(
    correlation_basis: Literal["same_layout_analysis", "same_render"],
) -> None:
    archive, source_index = _archive_and_index()
    text_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    block_entry = _entry_for_stable_id(source_index, "block-0")
    shared_group_id = "declared:shared-page-analysis"
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000037"),
        (
            _reference(
                "evidence:page-analysis-text",
                source_observation_id(archive.archive_id, text_entry),
                group_id=shared_group_id,
            ),
            _reference(
                "evidence:page-analysis-block",
                source_observation_id(archive.archive_id, block_entry),
                group_id=shared_group_id,
            ),
        ),
        correlation_basis=correlation_basis,
    )

    with pytest.raises(
        ValueError,
        match="not supported by the current P1/P2 observation inventory",
    ):
        build_claim_evidence_index(
            archive,
            source_index,
            ClaimSet(claims=(claim,)),
        )



@pytest.mark.parametrize("diagnostic_family", ["texttrace", "bboxlog"])
def test_same_text_page_group_rejects_separate_diagnostic_api_observations(
    diagnostic_family: Literal["texttrace", "bboxlog"],
) -> None:
    archive, source_index = _archive_and_index()
    span_entry = _entry_for_stable_id(source_index, "span-0-0-0")
    diagnostic_entry = next(
        item for item in source_index.entries if item.family == diagnostic_family
    )
    shared_group_id = "declared:one-textpage-call"
    claim = _claim(
        UUID("00000000-0000-0000-0000-000000000038"),
        (
            _reference(
                "evidence:rawdict-span",
                source_observation_id(archive.archive_id, span_entry),
                group_id=shared_group_id,
            ),
            _reference(
                "evidence:diagnostic-facet",
                source_observation_id(archive.archive_id, diagnostic_entry),
                group_id=shared_group_id,
            ),
        ),
        correlation_basis="same_text_page",
    )

    with pytest.raises(
        ValueError,
        match="same_text_page groups may contain only rawdict-derived text observations",
    ):
        build_claim_evidence_index(
            archive,
            source_index,
            ClaimSet(claims=(claim,)),
        )
