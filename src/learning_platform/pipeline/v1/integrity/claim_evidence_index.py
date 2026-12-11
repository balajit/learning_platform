"""Archive-bound P3 evidence index; stores locations, never copied source payloads."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.contracts.claim_contracts import (
    ClaimEvidenceReference,
    ClaimSet,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    EvidenceLocation,
    SourceObservationEntry,
    SourceObservationIndex,
    SourceObservationResolver,
    ScopeKind,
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
        return self

    def resolve_reference(
        self,
        archive: CaptureArchive,
        source_index: SourceObservationIndex,
        evidence_reference: ClaimEvidenceReference,
    ) -> tuple[Any, ...]:
        """Resolve one archive-backed reference after re-verifying its full P2 binding."""
        self.verify_binding(archive, source_index)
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
        if source_entry.evidence_locations != location_record.evidence_locations:
            raise ValueError("claim evidence archive locations differ from the P2 index")
        return SourceObservationResolver().resolve_entry(
            archive, source_index, source_entry
        )

    def verify_binding(
        self,
        archive: CaptureArchive,
        source_index: SourceObservationIndex,
    ) -> None:
        """Fail closed if the archive or P2 index differs from this evidence index."""
        if self.archive_id != archive.archive_id:
            raise ValueError("claim evidence index belongs to a different capture archive")
        if self.source_observation_index_sha256 != source_index.index_sha256:
            raise ValueError("claim evidence index belongs to a different P2 observation index")
        resolver = SourceObservationResolver()
        resolver.verify_index(archive, source_index)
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
    archive.verify()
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

    _validate_claim_scopes(claim_set, entries_by_observation_id)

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
) -> None:
    for claim in claim_set.claims:
        archive_references = [
            item for item in claim.all_evidence_references
            if item.source_kind == "archive_observation"
        ]
        if claim.scope.scope_kind == "source":
            scoped_id = claim.scope.source_observation_id
            if not any(item.source_observation_id == scoped_id for item in archive_references):
                raise ValueError(
                    "source-scoped claim must cite its exact source observation"
                )
            scoped_entry = entries_by_observation_id.get(scoped_id or "")
            if scoped_entry is None or scoped_entry.source_address is None:
                raise ValueError("source-scoped claim must identify a typed SourceAddress")
        elif claim.scope.scope_kind == "page":
            page_observations = [
                entries_by_observation_id[item.source_observation_id]
                for item in archive_references
                if item.source_observation_id is not None
                and item.source_observation_id in entries_by_observation_id
                and entries_by_observation_id[item.source_observation_id].page_number is not None
            ]
            if page_observations and any(
                item.page_number != claim.scope.page_number for item in page_observations
            ):
                raise ValueError("page-scoped claim cites source evidence from another page")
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
