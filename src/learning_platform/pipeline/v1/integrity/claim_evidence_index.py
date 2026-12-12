"""Archive-bound P3 evidence index; stores locations, never copied source payloads."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.contracts.claim_contracts import (
    ClaimEvidenceReference,
    ClaimReviewPacket,
    ClaimSet,
    ReviewArtifactReference,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    EvidenceLocation,
    ScopeKind,
    SourceObservationEntry,
    SourceObservationIndex,
    SourceObservationResolver,
)


def source_observation_id(
    archive_id: str,
    entry: SourceObservationEntry,
) -> str:
    """Return a deterministic archive-scoped ID for one P2 observation identity."""
    identity_payload = json.dumps(
        {
            "archive_id": archive_id,
            "identity_key": list(entry.identity_key),
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(identity_payload).hexdigest()


def _source_observation_id_for_key(
    archive_id: str,
    identity_key: tuple[str, ...],
) -> str:
    identity_payload = json.dumps(
        {
            "archive_id": archive_id,
            "identity_key": list(identity_key),
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(identity_payload).hexdigest()


class ClaimEvidenceLocation(BaseModel):
    """P3 reference to the exact P2 identity and archive locations for one claim ref."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    evidence_reference_id: str = Field(min_length=1)
    source_observation_id: str = Field(min_length=64, max_length=64)
    identity_key: tuple[str, ...]
    family: str = Field(min_length=1)
    scope_kind: ScopeKind
    page_number: int | None = Field(default=None, ge=1)
    evidence_locations: tuple[EvidenceLocation, ...]

    @model_validator(mode="after")
    def validate_location(self) -> ClaimEvidenceLocation:
        if not self.identity_key:
            raise ValueError("claim evidence location requires a P2 identity key")
        if not self.evidence_locations:
            raise ValueError("claim evidence location requires archive locations")
        if any(
            character not in "0123456789abcdef"
            for character in self.source_observation_id
        ):
            raise ValueError("source_observation_id must be lowercase hexadecimal")
        return self


def _canonical_index_digest(
    archive_id: str,
    source_observation_index_sha256: str,
    entries: tuple[ClaimEvidenceLocation, ...],
) -> str:
    payload = {
        "archive_id": archive_id,
        "source_observation_index_sha256": source_observation_index_sha256,
        "entries": [
            item.model_dump(mode="json")
            for item in sorted(entries, key=lambda entry: entry.evidence_reference_id)
        ],
    }
    canonical = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class ClaimEvidenceIndex(BaseModel):
    """Immutable mapping from P3 evidence references to verified P2 archive locations.

    The index intentionally contains no raw text, drawing, image, or other provider
    payload. Consumers resolve those values through the P2 resolver on demand.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    schema_version: Literal["1.0"] = "1.0"
    archive_id: str = Field(min_length=64, max_length=64)
    source_observation_index_sha256: str = Field(min_length=64, max_length=64)
    entries: tuple[ClaimEvidenceLocation, ...]
    index_sha256: str = Field(min_length=64, max_length=64)

    @model_validator(mode="after")
    def validate_index(self) -> ClaimEvidenceIndex:
        self._validate_integrity()
        return self

    def _validate_integrity(self) -> None:
        """Recheck construction invariants at every public consumption boundary."""
        reference_ids = [item.evidence_reference_id for item in self.entries]
        if len(reference_ids) != len(set(reference_ids)):
            raise ValueError("claim evidence index contains duplicate reference IDs")
        if self.entries != tuple(
            sorted(self.entries, key=lambda item: item.evidence_reference_id)
        ):
            raise ValueError("claim evidence index entries are not in canonical order")
        for entry in self.entries:
            if entry.source_observation_id != _source_observation_id_for_key(
                self.archive_id, entry.identity_key
            ):
                raise ValueError(
                    "claim evidence source ID does not match its archive-scoped identity"
                )
        expected_digest = _canonical_index_digest(
            self.archive_id,
            self.source_observation_index_sha256,
            self.entries,
        )
        if self.index_sha256 != expected_digest:
            raise ValueError("claim evidence index digest does not match its contents")
        for digest_name, digest in (
            ("archive_id", self.archive_id),
            ("source_observation_index_sha256", self.source_observation_index_sha256),
            ("index_sha256", self.index_sha256),
        ):
            if any(character not in "0123456789abcdef" for character in digest):
                raise ValueError(f"{digest_name} must be lowercase hexadecimal")

    def resolve_reference(
        self,
        archive: CaptureArchive,
        source_index: SourceObservationIndex,
        evidence_reference: ClaimEvidenceReference,
    ) -> tuple[Any, ...]:
        """Resolve one archive-backed reference after re-verifying its full P2 binding."""
        self._validate_integrity()
        if self.archive_id != archive.archive_id:
            raise ValueError("claim evidence index belongs to a different capture archive")
        if self.source_observation_index_sha256 != source_index.index_sha256:
            raise ValueError("claim evidence index belongs to a different P2 observation index")
        if evidence_reference.source_kind != "archive_observation":
            raise ValueError("only archive-observation references resolve through this index")
        location_record = next(
            (
                item for item in self.entries
                if item.evidence_reference_id == evidence_reference.reference_id
            ),
            None,
        )
        if location_record is None:
            raise ValueError("claim evidence reference is not present in this index")
        if location_record.source_observation_id != evidence_reference.source_observation_id:
            raise ValueError("claim evidence reference target differs from indexed identity")
        source_entry = next(
            (
                item for item in source_index.entries
                if item.identity_key == location_record.identity_key
            ),
            None,
        )
        if source_entry is None:
            raise ValueError("claim evidence location no longer exists in the P2 index")
        if (
            source_observation_id(archive.archive_id, source_entry)
            != location_record.source_observation_id
            or source_entry.family != location_record.family
            or source_entry.scope_kind != location_record.scope_kind
            or source_entry.page_number != location_record.page_number
            or source_entry.evidence_locations != location_record.evidence_locations
        ):
            raise ValueError("claim evidence archive locations differ from the P2 index")
        # P2 verifies the complete archive/index binding once as part of resolve_entry.
        return SourceObservationResolver().resolve_entry(
            archive, source_index, source_entry
        )

    def resolve_archive_references(
        self,
        archive: CaptureArchive,
        source_index: SourceObservationIndex,
        evidence_references: tuple[ClaimEvidenceReference, ...],
    ) -> dict[str, tuple[Any, ...]]:
        """Resolve multiple archive references with one P2 verification pass.

        P2's batch resolver verifies the complete archive/index binding once and
        resolves the inventory as a batch. Use this when a specialist consumes
        several observations; repeated calls to resolve_reference would rebuild
        and verify the complete P2 index for every reference.
        """
        entries_by_identity = self._verify_location_bindings(archive, source_index)
        reference_ids = [item.reference_id for item in evidence_references]
        if len(reference_ids) != len(set(reference_ids)):
            raise ValueError("archive evidence references contain duplicate reference IDs")
        if not evidence_references:
            return {}

        locations_by_reference_id = {
            item.evidence_reference_id: item for item in self.entries
        }
        selected_locations: dict[str, ClaimEvidenceLocation] = {}
        for evidence_reference in evidence_references:
            if evidence_reference.source_kind != "archive_observation":
                raise ValueError(
                    "batch archive resolution accepts only archive-observation references"
                )
            location_record = locations_by_reference_id.get(
                evidence_reference.reference_id
            )
            if location_record is None:
                raise ValueError(
                    "claim evidence reference is not present in this index"
                )
            if (
                location_record.source_observation_id
                != evidence_reference.source_observation_id
            ):
                raise ValueError(
                    "claim evidence reference target differs from indexed identity"
                )
            if location_record.identity_key not in entries_by_identity:
                raise ValueError(
                    "claim evidence location no longer exists in the P2 index"
                )
            selected_locations[evidence_reference.reference_id] = location_record

        resolved_entries_by_identity = SourceObservationResolver().resolve_entries(
            archive, source_index
        )
        return {
            reference_id: resolved_entries_by_identity[location.identity_key]
            for reference_id, location in selected_locations.items()
        }

    def verify_binding(
        self,
        archive: CaptureArchive,
        source_index: SourceObservationIndex,
    ) -> None:
        """Fail closed if the archive or P2 index differs from this evidence index."""
        self._verify_location_bindings(archive, source_index)
        SourceObservationResolver().verify_index(archive, source_index)

    def _verify_location_bindings(
        self,
        archive: CaptureArchive,
        source_index: SourceObservationIndex,
    ) -> dict[tuple[str, ...], SourceObservationEntry]:
        """Check every P3 location against its supplied P2 identity without I/O."""
        self._validate_integrity()
        if self.archive_id != archive.archive_id:
            raise ValueError("claim evidence index belongs to a different capture archive")
        if self.source_observation_index_sha256 != source_index.index_sha256:
            raise ValueError("claim evidence index belongs to a different P2 observation index")

        entries_by_identity = {
            entry.identity_key: entry for entry in source_index.entries
        }
        for location_record in self.entries:
            source_entry = entries_by_identity.get(location_record.identity_key)
            if source_entry is None:
                raise ValueError("claim evidence location no longer exists in the P2 index")
            if (
                source_observation_id(archive.archive_id, source_entry)
                != location_record.source_observation_id
                or source_entry.family != location_record.family
                or source_entry.scope_kind != location_record.scope_kind
                or source_entry.page_number != location_record.page_number
                or source_entry.evidence_locations != location_record.evidence_locations
            ):
                raise ValueError("claim evidence location differs from verified P2 inventory")
        return entries_by_identity


def build_claim_evidence_index(
    archive: CaptureArchive,
    source_index: SourceObservationIndex,
    claim_set: ClaimSet,
) -> ClaimEvidenceIndex:
    """Bind every archive-backed claim reference to its exact P2 evidence locations.

    P2 performs archive integrity and reverse-resolution validation. P3 adds the
    stable reference bridge and validates claim scope. External sources and human
    adjudications are validated against their declarations in ClaimSet; they are
    intentionally not fetched or copied into this archive-location index.
    """
    resolver = SourceObservationResolver()
    resolver.verify_index(archive, source_index)

    entries_by_observation_id = {
        source_observation_id(archive.archive_id, entry): entry
        for entry in source_index.entries
    }
    if len(entries_by_observation_id) != len(source_index.entries):
        raise ValueError("P2 observation identities do not produce unique P3 references")

    references_by_id: dict[str, ClaimEvidenceReference] = {}
    for evidence_reference in claim_set.all_evidence_references():
        previous_reference = references_by_id.setdefault(
            evidence_reference.reference_id, evidence_reference
        )
        if previous_reference != evidence_reference:
            raise ValueError(
                "evidence reference ID is reused for different source identities or classes"
            )

    location_records: list[ClaimEvidenceLocation] = []
    for evidence_reference in references_by_id.values():
        if evidence_reference.source_kind != "archive_observation":
            continue
        observation_id = evidence_reference.source_observation_id
        if observation_id is None:
            raise ValueError("archive evidence reference has no source observation ID")
        source_entry = entries_by_observation_id.get(observation_id)
        if source_entry is None:
            raise ValueError(
                f"claim evidence reference does not resolve in P2 inventory: {observation_id}"
            )
        location_records.append(
            ClaimEvidenceLocation(
                evidence_reference_id=evidence_reference.reference_id,
                source_observation_id=observation_id,
                identity_key=source_entry.identity_key,
                family=source_entry.family,
                scope_kind=source_entry.scope_kind,
                page_number=source_entry.page_number,
                evidence_locations=source_entry.evidence_locations,
            )
        )

    _validate_correlation_groups(claim_set, entries_by_observation_id)
    _validate_claim_scopes(
        claim_set,
        entries_by_observation_id,
        expected_document_id=f"sha256:{archive.manifest.source_identity.sha256}",
    )

    ordered_entries = tuple(
        sorted(location_records, key=lambda item: item.evidence_reference_id)
    )
    digest = _canonical_index_digest(
        archive.archive_id,
        source_index.index_sha256,
        ordered_entries,
    )
    return ClaimEvidenceIndex(
        archive_id=archive.archive_id,
        source_observation_index_sha256=source_index.index_sha256,
        entries=ordered_entries,
        index_sha256=digest,
    )


def _validate_claim_scopes(
    claim_set: ClaimSet,
    entries_by_observation_id: dict[str, SourceObservationEntry],
    *,
    expected_document_id: str,
) -> None:
    for claim in claim_set.claims:
        if claim.scope.document_id != expected_document_id:
            raise ValueError(
                "claim scope document identity differs from the archive source identity"
            )

        archive_references = [
            item for item in claim.all_evidence_references
            if item.source_kind == "archive_observation"
        ]
        supporting_archive_references = [
            item for item in claim.supporting_evidence
            if item.source_kind == "archive_observation"
        ]
        if (
            claim.disposition not in {"abstained", "unavailable"}
            and not supporting_archive_references
        ):
            raise ValueError(
                "asserted material claims require archived source observations in supporting evidence"
            )

        if claim.scope.scope_kind == "source":
            scoped_id = claim.scope.source_observation_id
            if not any(
                item.source_observation_id == scoped_id
                for item in supporting_archive_references
            ):
                raise ValueError(
                    "source-scoped claim must support its exact source observation"
                )
            scoped_entry = entries_by_observation_id.get(scoped_id or "")
            if scoped_entry is None or scoped_entry.source_address is None:
                raise ValueError("source-scoped claim must identify a typed SourceAddress")
            if (
                claim.scope.page_number is not None
                and scoped_entry.page_number != claim.scope.page_number
            ):
                raise ValueError(
                    "source-scoped claim page number differs from its source observation"
                )
        elif claim.scope.scope_kind == "page":
            supporting_page_observations = [
                entries_by_observation_id[item.source_observation_id]
                for item in supporting_archive_references
                if item.source_observation_id is not None
                and item.source_observation_id in entries_by_observation_id
                and entries_by_observation_id[item.source_observation_id].page_number is not None
            ]
            if (
                claim.disposition not in {"abstained", "unavailable"}
                and not supporting_page_observations
            ):
                raise ValueError(
                    "page-scoped claims require page-scoped archived supporting evidence"
                )
            if any(
                item.page_number != claim.scope.page_number
                for item in supporting_page_observations
            ):
                raise ValueError("page-scoped claim cites source evidence from another page")
        elif (
            claim.scope.scope_kind in {"region", "node", "relation"}
            and claim.scope.page_number is not None
        ):
            supporting_page_observations = [
                entries_by_observation_id[item.source_observation_id]
                for item in supporting_archive_references
                if item.source_observation_id is not None
                and item.source_observation_id in entries_by_observation_id
                and entries_by_observation_id[item.source_observation_id].page_number is not None
            ]
            if (
                claim.disposition not in {"abstained", "unavailable"}
                and not supporting_page_observations
            ):
                raise ValueError(
                    "page-bound claims require page-scoped archived supporting evidence"
                )
            if any(
                item.page_number != claim.scope.page_number
                for item in supporting_page_observations
            ):
                raise ValueError(
                    "page-bound claim cites supporting evidence from another page"
                )

        for evidence_reference in archive_references:
            observation_id = evidence_reference.source_observation_id
            if observation_id is None or observation_id not in entries_by_observation_id:
                raise ValueError("claim scope validation encountered an unresolved P2 observation")
            source_entry = entries_by_observation_id[observation_id]
            if (
                source_entry.source_address is not None
                and source_entry.source_address.document_id != claim.scope.document_id
            ):
                raise ValueError("claim scope document identity differs from source evidence")


def _validate_correlation_groups(
    claim_set: ClaimSet,
    entries_by_observation_id: dict[str, SourceObservationEntry],
) -> None:
    """Check correlation declarations against the P2 scope that can be verified."""
    for claim in claim_set.claims:
        references_by_id = {
            item.reference_id: item for item in claim.all_evidence_references
        }
        for group in claim.evidence_correlation_groups:
            members = [
                references_by_id[reference_id]
                for reference_id in group.evidence_reference_ids
            ]
            if group.basis == "same_source_observation":
                source_ids = {
                    item.source_observation_id
                    for item in members
                    if item.source_kind == "archive_observation"
                }
                if len(source_ids) != 1 or any(
                    item.source_kind != "archive_observation" for item in members
                ):
                    raise ValueError(
                        "same_source_observation groups must reference one archive observation"
                    )
            elif group.basis == "same_external_source":
                external_ids = {
                    item.external_source_id
                    for item in members
                    if item.source_kind == "external_source"
                }
                if len(external_ids) != 1 or any(
                    item.source_kind != "external_source" for item in members
                ):
                    raise ValueError(
                        "same_external_source groups must reference one declared external source"
                    )
            elif group.basis in {"same_text_page", "same_layout_analysis", "same_render"}:
                if any(item.source_kind != "archive_observation" for item in members):
                    raise ValueError(
                        f"{group.basis} groups must reference archived page observations"
                    )
                source_entries = [
                    entries_by_observation_id[item.source_observation_id]
                    for item in members
                    if item.source_observation_id is not None
                    and item.source_observation_id in entries_by_observation_id
                ]
                page_numbers = {item.page_number for item in source_entries}
                if (
                    len(source_entries) != len(members)
                    or len(page_numbers) != 1
                    or None in page_numbers
                ):
                    raise ValueError(
                        f"{group.basis} evidence must resolve to one physical page"
                    )
                if group.basis == "same_text_page" and any(
                    item.family not in {"text_block", "text_span", "text"}
                    for item in source_entries
                ):
                    raise ValueError(
                        "same_text_page groups may contain only rawdict-derived text observations"
                    )
                if group.basis in {"same_layout_analysis", "same_render"}:
                    raise ValueError(
                        f"{group.basis} correlation is not supported by the current "
                        "P1/P2 observation inventory"
                    )


def build_claim_review_packet(
    archive: CaptureArchive,
    source_index: SourceObservationIndex,
    claim_set: ClaimSet,
    evidence_index: ClaimEvidenceIndex,
    claim_id: UUID,
    *,
    packet_id: UUID,
    crop_render_references: tuple[ReviewArtifactReference, ...] = (),
    evidence_summary: str,
    required_decision: Literal[
        "confirm_claim",
        "reject_claim",
        "select_alternative",
        "provide_evidence",
        "resolve_conflict",
    ],
    created_at: datetime,
) -> ClaimReviewPacket:
    """Build a bounded review packet tied to the exact claim/evidence-index revision."""
    claim = next(
        (item for item in claim_set.claims if item.claim_id == claim_id),
        None,
    )
    if claim is None:
        raise KeyError(f"unknown claim ID: {claim_id}")
    evidence_index.verify_binding(archive, source_index)
    if claim_set.effective_disposition(claim_id) not in {
        "alternatives_preserved", "abstained", "review_required", "unavailable"
    }:
        raise ValueError("review packets are only created for unresolved or actionable claims")
    if not evidence_summary.strip():
        raise ValueError("review packet requires a concise evidence summary")
    review_page_number = claim.scope.page_number
    if claim.scope.scope_kind == "source":
        scoped_observation_id = claim.scope.source_observation_id
        scoped_locations = [
            item for item in evidence_index.entries
            if item.source_observation_id == scoped_observation_id
        ]
        if not scoped_locations:
            raise ValueError(
                "source-scoped review claim is missing its observation from the bound P3 evidence index"
            )
        scoped_page_numbers = {item.page_number for item in scoped_locations}
        if len(scoped_page_numbers) != 1 or None in scoped_page_numbers:
            if crop_render_references:
                raise ValueError(
                    "source-scoped review crops require one known physical page"
                )
        else:
            review_page_number = next(iter(scoped_page_numbers))
    if crop_render_references and review_page_number is None:
        raise ValueError(
            "review crops require a claim scope bound to a physical page"
        )
    if any(
        item.page_number != review_page_number
        for item in crop_render_references
    ):
        raise ValueError("review crop/render references must match the claim's physical page")

    evidence_references = claim.all_evidence_references
    locations_by_reference_id = {
        item.evidence_reference_id: item for item in evidence_index.entries
    }
    source_observation_ids: set[str] = set()
    external_source_ids: set[str] = set()
    adjudication_ids: set[UUID] = set()
    for evidence_reference in evidence_references:
        if evidence_reference.source_kind == "archive_observation":
            location = locations_by_reference_id.get(evidence_reference.reference_id)
            if (
                location is None
                or location.source_observation_id
                != evidence_reference.source_observation_id
            ):
                raise ValueError(
                    "review packet source evidence is missing from the bound P3 evidence index"
                )
            source_observation_ids.add(location.source_observation_id)
        elif evidence_reference.source_kind == "external_source":
            if evidence_reference.external_source_id is not None:
                external_source_ids.add(evidence_reference.external_source_id)
        elif evidence_reference.adjudication_id is not None:
            adjudication_ids.add(evidence_reference.adjudication_id)

    dependents_by_claim: dict[UUID, set[UUID]] = {}
    for candidate in claim_set.claims:
        for dependency in candidate.dependencies:
            if dependency.relationship in {"supports", "constrains"}:
                dependents_by_claim.setdefault(
                    dependency.claim_id, set()
                ).add(candidate.claim_id)

    dependent_claim_ids: set[UUID] = set()
    pending_claim_ids: list[UUID] = [claim_id]
    while pending_claim_ids:
        upstream_claim_id = pending_claim_ids.pop()
        for dependent_claim_id in dependents_by_claim.get(upstream_claim_id, ()):
            if dependent_claim_id not in dependent_claim_ids:
                dependent_claim_ids.add(dependent_claim_id)
                pending_claim_ids.append(dependent_claim_id)

    return ClaimReviewPacket(
        packet_id=packet_id,
        claim_id=claim_id,
        claim_set_revision=claim_set.revision,
        archive_id=evidence_index.archive_id,
        claim_evidence_index_sha256=evidence_index.index_sha256,
        evidence_reference_ids=tuple(
            sorted(item.reference_id for item in evidence_references)
        ),
        source_observation_ids=tuple(sorted(source_observation_ids)),
        external_source_ids=tuple(sorted(external_source_ids)),
        adjudication_ids=tuple(sorted(adjudication_ids, key=str)),
        alternative_ids=tuple(sorted(item.alternative_id for item in claim.alternatives)),
        crop_render_references=crop_render_references,
        affected_dependent_claim_ids=tuple(sorted(dependent_claim_ids, key=str)),
        evidence_summary=evidence_summary,
        required_decision=required_decision,
        created_at=created_at,
    )
