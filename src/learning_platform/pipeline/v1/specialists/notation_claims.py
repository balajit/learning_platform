"""P3 material claims for source-addressed M2 notation recognition candidates."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Literal, cast
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.contracts.claim_contracts import (
    ClaimAlternative,
    ClaimAlternativeSetSemantics,
    ClaimAssessment,
    ClaimDispositionDetail,
    ClaimEvidenceReference,
    ClaimMethod,
    ClaimObjectValue,
    ClaimPayload,
    ClaimScope,
    ClaimSet,
    EvidenceClass,
    MaterialClaim,
    claim_value_from_python,
)
from learning_platform.pipeline.v1.integrity import (
    ClaimEvidenceIndex,
    build_claim_evidence_index,
    source_observation_id,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    FacetCoverage,
    SourceObservationEntry,
    SourceObservationIndex,
)
from learning_platform.pipeline.v1.specialists.notation_candidates import (
    NotationCandidate,
    NotationCandidateSet,
    NotationTerminalDisposition,
    NotationToken,
)
from learning_platform.pipeline.v1.specialists.registry import (
    SpecialistDescriptor,
    SpecialistRegistry,
)

_NAMESPACE = UUID("6dba4db6-53bd-5d31-97d7-cd03db4a3c12")


def _page_facet_coverage_digest(coverage: tuple[FacetCoverage, ...]) -> str:
    payload = [item.model_dump(mode="json") for item in coverage]
    canonical = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _claim_id(archive_id: str, page_number: int, candidate_id: str) -> UUID:
    digest = hashlib.sha256(
        "\\x1f".join((archive_id, str(page_number), candidate_id)).encode("utf-8")
    ).hexdigest()
    return uuid5(_NAMESPACE, f"p4-notation-recognition-v1:{digest}")


def _alternative_id(candidate_id: str, alternative: dict[str, object]) -> str:
    payload = json.dumps(
        alternative, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(candidate_id.encode("ascii") + b"\\x1f" + payload).hexdigest()


def _source_entry(
    source_index: SourceObservationIndex,
    source_address_id: str,
    expected_page_number: int,
) -> SourceObservationEntry:
    matches = [
        item for item in source_index.entries
        if item.reference_kind == "source_address"
        and item.source_address is not None
        and item.source_address.stable_id == source_address_id
    ]
    if len(matches) != 1:
        raise ValueError(
            f"P2 must resolve exactly one source-address entry for {source_address_id}"
        )
    if matches[0].page_number != expected_page_number:
        raise ValueError("notation source address crosses the candidate page boundary")
    return matches[0]


def _evidence(
    archive: CaptureArchive,
    entry: SourceObservationEntry,
    reference_id: str,
    evidence_class: EvidenceClass = "direct_source_observation",
) -> ClaimEvidenceReference:
    return ClaimEvidenceReference(
        reference_id=reference_id,
        source_kind="archive_observation",
        evidence_class=evidence_class,
        source_observation_id=source_observation_id(archive.archive_id, entry),
    )


def _candidate_evidence(
    *,
    archive: CaptureArchive,
    source_index: SourceObservationIndex,
    candidate: NotationCandidate,
    tokens_by_id: dict[str, NotationToken],
    suffix: str,
) -> tuple[ClaimEvidenceReference, ...]:
    address_ids = sorted({
        address_id
        for token_id in candidate.token_ids
        for address_id in tokens_by_id[token_id].source_address_ids
    })
    if not address_ids:
        raise ValueError("notation claim requires at least one source-address reference")
    return tuple(
        _evidence(
            archive,
            _source_entry(source_index, address_id, candidate.page_number),
            f"p4:notation:{candidate.candidate_id}:{suffix}:{address_id}",
        )
        for address_id in address_ids
    )


def _claim_for_candidate(
    *,
    archive: CaptureArchive,
    source_index: SourceObservationIndex,
    candidate_set: NotationCandidateSet,
    candidate: NotationCandidate,
) -> MaterialClaim:
    tokens_by_id = {item.token_id: item for item in candidate_set.tokens}
    evidence = _candidate_evidence(
        archive=archive,
        source_index=source_index,
        candidate=candidate,
        tokens_by_id=tokens_by_id,
        suffix="source",
    )
    alternative_claims: list[ClaimAlternative] = []
    if candidate.outcome == "ambiguous":
        for index, alternative in enumerate(candidate.parse_alternatives):
            alternative_token_ids = tuple(
                str(item) for item in cast("list[str]", alternative.get("token_ids", []))
            )
            alternative_address_ids = sorted({
                address_id
                for token_id in alternative_token_ids
                for address_id in tokens_by_id[token_id].source_address_ids
            })
            alternative_evidence = tuple(
                _evidence(
                    archive,
                    _source_entry(source_index, address_id, candidate.page_number),
                    f"p4:notation:{candidate.candidate_id}:alternative:{index}:{address_id}",
                )
                for address_id in alternative_address_ids
            )
            if not alternative_evidence:
                raise ValueError("notation parse alternative has no source-address evidence")
            alternative_claims.append(ClaimAlternative(
                alternative_id=_alternative_id(candidate.candidate_id, alternative),
                payload=ClaimPayload(
                    subject=claim_value_from_python({
                        "candidate_id": candidate.candidate_id,
                        "parse_profile": alternative.get("profile_id"),
                    }),
                    predicate="notation_parse_alternative",
                    object=claim_value_from_python(alternative),
                ),
                rationale=(
                    "This is one bounded lexical/convention parse of the same source token "
                    "region. It is preserved without selecting mathematical meaning."
                ),
                supporting_evidence=alternative_evidence,
            ))

    configuration = claim_value_from_python({
        "candidate_rule_version": candidate.rule_version,
        "grammar_version": candidate.grammar_version,
        "convention_profile_version": candidate.convention_profile_version,
        "parser_version": candidate.parser_version,
        "materializer_version": candidate.materializer_version,
        "manifest_version": candidate.manifest_version,
        "admission_registry_version": candidate.admission_registry_version,
        "rhs_role_map_version": candidate.rhs_role_map_version,
        "grammar_steps": candidate.grammar_steps,
        "grammar_limit_events": [
            {
                "stage": item.stage,
                "limit_name": item.limit_name,
                "limit_value": item.limit_value,
                "attempted_count": item.attempted_count,
                "scope_id": item.scope_id,
                "last_examined_key": list(item.last_examined_key or ()),
                "reason": item.reason,
            }
            for item in candidate.grammar_limit_events
        ],
        "failure_code": candidate.failure_code,
        "structural_prerequisites": list(candidate.structural_prerequisites),
        "family_labels": list(candidate.family_labels),
        "grammar_production_ids": list(candidate.grammar_production_ids),
        "parse_forest_node_ids": [
            item.node_id for item in candidate.parse_forest_nodes
        ],
    })
    if not isinstance(configuration, ClaimObjectValue):
        raise TypeError("notation claim method configuration must be an object")

    disposition_detail = None
    if candidate.outcome in {
        "insufficient_evidence", "unsupported", "resource_limit_exceeded",
        "unavailable", "excluded_by_scope", "failed",
    }:
        disposition = "abstained"
        assessment_level = "UNRESOLVED"
        reason_code = {
            "insufficient_evidence": "notation_insufficient_evidence",
            "unsupported": "notation_unsupported_construct",
            "resource_limit_exceeded": "notation_resource_limit_exceeded",
            "unavailable": "notation_evidence_unavailable",
            "excluded_by_scope": "notation_excluded_by_scope",
            "failed": "notation_candidate_failed",
        }[candidate.outcome]
        disposition_detail = ClaimDispositionDetail(
            reason_code=reason_code,
            explanation="M2 did not establish a complete supported notation parse.",
            required_evidence=(
                candidate.structural_prerequisites
                or candidate.diagnostics
            ),
            next_action=None,
        )
    elif candidate.outcome == "recognized":
        disposition = "accepted_with_qualification"
        assessment_level = "TENTATIVE"
    elif candidate.outcome == "ambiguous":
        disposition = "alternatives_preserved"
        assessment_level = "UNRESOLVED"
    else:
        disposition = "review_required"
        assessment_level = "UNRESOLVED"

    return MaterialClaim(
        claim_id=_claim_id(
            archive.archive_id, candidate.page_number, candidate.candidate_id
        ),
        claim_type="notation_syntax_recognition",
        owner="p4.notation_recognition",
        scope=ClaimScope(
            scope_kind="region",
            document_id=f"sha256:{archive.manifest.source_identity.sha256}",
            page_number=candidate.page_number,
            target_id=candidate.candidate_id,
        ),
        payload=ClaimPayload(
            subject=claim_value_from_python({
                "candidate_id": candidate.candidate_id,
                "owner_path": [
                    item.model_dump(mode="json") for item in candidate.owner_path
                ],
            }),
            predicate="source_backed_notation_syntax_candidate",
            object=claim_value_from_python({
                "outcome": candidate.outcome,
                "failure_code": candidate.failure_code,
                "family_labels": list(candidate.family_labels),
                "grammar_production_ids": list(candidate.grammar_production_ids),
                "parse_forest_nodes": [
            item.model_dump(mode="json") for item in candidate.parse_forest_nodes
        ],
                "grammar_evidence_token_ids": list(candidate.grammar_evidence_token_ids),
                "unconsumed_token_ids": list(candidate.unconsumed_token_ids),
                "structural_prerequisites": list(candidate.structural_prerequisites),
            }),
        ),
        supporting_evidence=evidence,
        alternatives=tuple(alternative_claims),
        alternative_set=(
            ClaimAlternativeSetSemantics(
                relationship="exclusive",
                is_exhaustive=False,
            )
            if alternative_claims else None
        ),
        method=ClaimMethod.from_configuration(
            method_id="p4.notation.syntax_recognition",
            algorithm="bounded-compositional-sd05-parser",
            version=candidate.parser_version,
            configuration=configuration,
        ),
        assessment=ClaimAssessment(
            level=assessment_level,
            rationale=(
                "The claim concerns source-backed syntax only; it does not establish "
                "mathematical meaning, correctness, or a graphical component role."
            ),
        ),
        disposition=disposition,
        disposition_detail=disposition_detail,
    )


def build_notation_claims(
    *,
    archive: CaptureArchive,
    source_index: SourceObservationIndex,
    candidate_set: NotationCandidateSet,
) -> tuple[ClaimSet, ClaimEvidenceIndex]:
    """Build P3 claims for all M2 candidates and bind them to the exact P2 index."""
    if candidate_set.archive_id != archive.archive_id:
        raise ValueError("notation candidate set belongs to another capture archive")
    if candidate_set.source_index_sha256 != source_index.index_sha256:
        raise ValueError("notation candidate set belongs to another P2 source index")
    if source_index.archive_id != archive.archive_id:
        raise ValueError("P2 source index belongs to another capture archive")

    claims = tuple(sorted(
        (
            _claim_for_candidate(
                archive=archive,
                source_index=source_index,
                candidate_set=candidate_set,
                candidate=candidate,
            )
            for candidate in candidate_set.candidates
        ),
        key=lambda item: str(item.claim_id),
    ))
    claim_set = ClaimSet(claims=claims)
    evidence_index = build_claim_evidence_index(archive, source_index, claim_set)
    evidence_index.verify_binding(archive, source_index)
    return claim_set, evidence_index


@dataclass(frozen=True, slots=True)
class NotationClaimStageInput:
    """Shared immutable P1/P2/M2 inputs consumed by the P3 notation stage."""

    archive: CaptureArchive
    source_index: SourceObservationIndex
    candidate_set: NotationCandidateSet


class NotationClaimStageResult(BaseModel):
    """Serializable P3 output with verifiable page/facet and source-token accounting."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    archive_id: str = Field(min_length=64, max_length=64)
    source_index_sha256: str = Field(min_length=64, max_length=64)
    candidate_set_id: str = Field(min_length=64, max_length=64)
    page_number: int = Field(ge=1)
    claim_set: ClaimSet
    evidence_index: ClaimEvidenceIndex
    terminal_dispositions: tuple[NotationTerminalDisposition, ...]
    source_text_observation_ids: tuple[str, ...]
    tokenized_source_observation_ids: tuple[str, ...]
    unconsumed_observation_ids: tuple[str, ...]
    page_facet_coverage: tuple[FacetCoverage, ...]
    page_facet_coverage_sha256: str = Field(min_length=64, max_length=64)

    @model_validator(mode="after")
    def validate_stage_result(self) -> NotationClaimStageResult:
        if self.evidence_index.archive_id != self.archive_id:
            raise ValueError("P3 evidence index belongs to another capture archive")
        if self.evidence_index.source_observation_index_sha256 != self.source_index_sha256:
            raise ValueError("P3 evidence index belongs to another source-observation index")

        claim_ids = [str(item.claim_id) for item in self.claim_set.claims]
        if len(claim_ids) != len(set(claim_ids)):
            raise ValueError("P3 notation stage contains duplicate claim identities")
        terminal_ids = [item.terminal_unit_id for item in self.terminal_dispositions]
        if len(terminal_ids) != len(set(terminal_ids)):
            raise ValueError("P3 notation stage contains duplicate terminal units")
        if len(claim_ids) != len(terminal_ids):
            raise ValueError("P3 notation stage must emit one claim per terminal candidate")
        tokenized_ids = set(self.tokenized_source_observation_ids)
        source_ids = set(self.source_text_observation_ids)
        unconsumed_ids = set(self.unconsumed_observation_ids)
        if len(tokenized_ids) != len(self.tokenized_source_observation_ids):
            raise ValueError("P3 tokenized source observation IDs must be unique")
        if len(source_ids) != len(self.source_text_observation_ids):
            raise ValueError("P3 source text observation inventory must be unique")
        if len(unconsumed_ids) != len(self.unconsumed_observation_ids):
            raise ValueError("P3 unconsumed source observation IDs must be unique")
        if tokenized_ids.intersection(unconsumed_ids):
            raise ValueError("P3 tokenized and unconsumed source observations must be disjoint")
        if tokenized_ids.union(unconsumed_ids) != source_ids:
            raise ValueError("P3 tokenized and unconsumed observations must exactly cover source text")
        if any(
            not set(item.source_observation_ids).issubset(tokenized_ids)
            for item in self.terminal_dispositions
        ):
            raise ValueError("P3 terminal disposition references an unknown tokenized observation")

        facet_keys = [
            (item.scope_kind, item.page_number, item.facet_name)
            for item in self.page_facet_coverage
        ]
        if len(facet_keys) != len(set(facet_keys)):
            raise ValueError("P3 page/facet coverage contains duplicate scope entries")
        if any(
            item.scope_kind == "page" and item.page_number != self.page_number
            for item in self.page_facet_coverage
        ):
            raise ValueError("P3 page/facet coverage crosses the candidate page boundary")
        expected_coverage_digest = _page_facet_coverage_digest(self.page_facet_coverage)
        if self.page_facet_coverage_sha256 != expected_coverage_digest:
            raise ValueError("P3 page/facet coverage digest does not match its contents")
        return self


def run_notation_claim_stage(inputs: object) -> NotationClaimStageResult:
    """Execute P3 notation claims through the existing V1 specialist runner contract."""
    if not isinstance(inputs, NotationClaimStageInput):
        raise TypeError("notation_claims requires NotationClaimStageInput")
    claim_set, evidence_index = build_notation_claims(
        archive=inputs.archive,
        source_index=inputs.source_index,
        candidate_set=inputs.candidate_set,
    )
    expected_claim_ids = {
        str(item.claim_id) for item in claim_set.claims
    }
    if len(expected_claim_ids) != len(inputs.candidate_set.candidates):
        raise ValueError("P3 notation claims must account for every M2 candidate exactly once")
    page_coverage = tuple(sorted(
        (
            item for item in inputs.source_index.coverage
            if item.scope_kind == "document"
            or item.page_number == inputs.candidate_set.page_number
        ),
        key=lambda item: (item.scope_kind, item.page_number or 0, item.facet_name),
    ))
    tokenized_source_observation_ids = tuple(sorted({
        source_id
        for token in inputs.candidate_set.tokens
        for source_id in token.source_observation_ids
    }))
    return NotationClaimStageResult(
        archive_id=inputs.archive.archive_id,
        source_index_sha256=inputs.source_index.index_sha256,
        candidate_set_id=inputs.candidate_set.candidate_set_id,
        page_number=inputs.candidate_set.page_number,
        claim_set=claim_set,
        evidence_index=evidence_index,
        terminal_dispositions=inputs.candidate_set.terminal_dispositions,
        source_text_observation_ids=inputs.candidate_set.source_text_observation_ids,
        tokenized_source_observation_ids=tokenized_source_observation_ids,
        unconsumed_observation_ids=inputs.candidate_set.unconsumed_observation_ids,
        page_facet_coverage=page_coverage,
        page_facet_coverage_sha256=_page_facet_coverage_digest(page_coverage),
    )


def register_notation_claim_stage(registry: SpecialistRegistry) -> None:
    """Register the P3 notation hand-off without creating another document owner."""
    registry.register(SpecialistDescriptor(
        specialist_id="notation_claims",
        version="1.0",
        execute=run_notation_claim_stage,
    ))
