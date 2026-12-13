"""Archive-derived source observation index and fail-closed reverse resolver."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator, Mapping
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.v1.document import SourceAddress
from learning_platform.pipeline.v1.capture.archive import (
    CaptureArchive,
    CaptureArchiveAsset,
    CaptureAssetReference,
)
from learning_platform.pipeline.v1.capture.contracts import FacetStatus

ScopeKind = Literal["archive", "document", "page"]
ReferenceKind = Literal["source_address", "asset", "facet_collection"]
ProfilePolicy = Literal["required", "optional", "unsupported"]
ArchiveSection = Literal[
    "mapper_input", "document_observations", "page_observations",
    "manifest", "evidence", "assets",
]
LocationRole = Literal["identity", "supporting", "reference", "payload"]


class EvidenceLocation(BaseModel):
    """Stable location within one sealed archive (JSON Pointer for JSON sections)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    section: ArchiveSection
    path: str
    role: LocationRole


class SourceObservationEntry(BaseModel):
    """One addressable source, archive asset, or non-empty raw-facet collection."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    reference_kind: ReferenceKind
    scope_kind: ScopeKind
    page_number: int | None = Field(default=None, ge=1)
    family: str = Field(min_length=1)
    source_address: SourceAddress | None = None
    asset_reference: CaptureAssetReference | None = None
    facet_name: str | None = None
    evidence_locations: tuple[EvidenceLocation, ...]

    @model_validator(mode="after")
    def validate_reference_shape(self) -> SourceObservationEntry:
        present = sum(value is not None for value in (
            self.source_address, self.asset_reference, self.facet_name
        ))
        if present != 1:
            raise ValueError("an observation entry must carry exactly one typed reference")
        if self.reference_kind == "source_address":
            if self.source_address is None:
                raise ValueError("source-address entry requires source_address")
            expected_scope = "document" if self.source_address.page_number is None else "page"
            if self.scope_kind != expected_scope or self.page_number != self.source_address.page_number:
                raise ValueError("source-address scope differs from its exact SourceAddress")
        elif self.reference_kind == "asset":
            if self.asset_reference is None or self.scope_kind != "archive" or self.page_number is not None:
                raise ValueError("asset entry must have archive-wide scope and an asset reference")
        elif self.reference_kind == "facet_collection":
            if self.facet_name is None or self.scope_kind not in {"document", "page"}:
                raise ValueError("facet collection requires a document/page scope and facet name")
            if (self.scope_kind == "document") != (self.page_number is None):
                raise ValueError("facet collection page number does not match its scope")
        if not self.evidence_locations:
            raise ValueError("observation entry must have at least one evidence location")
        return self

    @property
    def identity_key(self) -> tuple[str, ...]:
        if self.source_address is not None:
            return ("source", self.source_address.stable_id)
        if self.asset_reference is not None:
            return ("asset", self.asset_reference.sha256)
        assert self.facet_name is not None
        return (
            "facet", self.scope_kind,
            "" if self.page_number is None else str(self.page_number),
            self.facet_name,
        )


class FacetCoverage(BaseModel):
    """Profile-relative facet outcome; None means the archive omitted the outcome."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    scope_kind: Literal["document", "page"]
    page_number: int | None = Field(default=None, ge=1)
    facet_name: str = Field(min_length=1)
    profile_policy: ProfilePolicy
    status: FacetStatus | None = None
    detail: str | None = None

    @model_validator(mode="after")
    def validate_scope(self) -> FacetCoverage:
        if (self.scope_kind == "document") != (self.page_number is None):
            raise ValueError("facet coverage page number does not match its scope")
        return self


class InventoryIntegrityFinding(BaseModel):
    """Explicit index/coverage defect; never reinterpret it as successful absence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    code: str
    detail: str
    scope_kind: Literal["document", "page"] | None = None
    page_number: int | None = Field(default=None, ge=1)
    facet_name: str | None = None


class InventoryReconciliationResult(BaseModel):
    """Verified archive/index identity and profile-relative coverage outcome.

    Terminal dispositions are intentionally absent until a captured family has
    an approved terminal-unit and cardinality contract.
    """

    model_config = ConfigDict(frozen=True, extra="forbid")

    archive_id: str = Field(min_length=64, max_length=64)
    index_sha256: str = Field(min_length=64, max_length=64)
    identity_resolution: Literal["verified"] = "verified"
    verified_entry_count: int = Field(ge=0)
    coverage: tuple[FacetCoverage, ...]
    findings: tuple[InventoryIntegrityFinding, ...] = ()


def _canonical_json(value: Any) -> str:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    )


def _index_digest(
    archive_id: str,
    entries: tuple[SourceObservationEntry, ...],
    coverage: tuple[FacetCoverage, ...],
) -> str:
    ordered_entries = sorted(entries, key=lambda item: item.identity_key)
    ordered_coverage = sorted(
        coverage,
        key=lambda item: (item.scope_kind, item.page_number or 0, item.facet_name),
    )
    payload = {
        "archive_id": archive_id,
        "entries": [item.model_dump(mode="json") for item in ordered_entries],
        "coverage": [item.model_dump(mode="json") for item in ordered_coverage],
    }
    return hashlib.sha256(_canonical_json(payload).encode("utf-8")).hexdigest()


class SourceObservationIndex(BaseModel):
    """Deterministic, archive-scoped index derived only from sealed capture evidence."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    archive_id: str = Field(min_length=64, max_length=64)
    index_sha256: str = Field(min_length=64, max_length=64)
    entries: tuple[SourceObservationEntry, ...]
    coverage: tuple[FacetCoverage, ...]
    findings: tuple[InventoryIntegrityFinding, ...] = ()

    @model_validator(mode="after")
    def validate_index(self) -> SourceObservationIndex:
        keys = [item.identity_key for item in self.entries]
        if len(set(keys)) != len(keys):
            raise ValueError("source observation index contains duplicate composite identities")
        coverage_keys = [
            (item.scope_kind, item.page_number, item.facet_name) for item in self.coverage
        ]
        if len(set(coverage_keys)) != len(coverage_keys):
            raise ValueError("source observation index contains duplicate facet coverage identities")
        if self.entries != tuple(sorted(self.entries, key=lambda item: item.identity_key)):
            raise ValueError("source observation entries are not in canonical identity order")
        if self.coverage != tuple(sorted(
            self.coverage,
            key=lambda item: (item.scope_kind, item.page_number or 0, item.facet_name),
        )):
            raise ValueError("facet coverage is not in canonical scope order")
        expected = _index_digest(self.archive_id, self.entries, self.coverage)
        if self.index_sha256 != expected:
            raise ValueError("source observation index digest does not match its contents")
        return self


class SourceObservationResolver:
    """Resolve every index entry back to exact evidence in its sealed archive."""

    def resolve_entry(
        self,
        archive: CaptureArchive,
        index: SourceObservationIndex,
        entry: SourceObservationEntry,
    ) -> tuple[Any, ...]:
        self.verify_index(archive, index)
        if entry not in index.entries:
            raise ValueError("source observation entry does not belong to the supplied index")
        return self._resolve_entry_verified(archive, entry)

    def resolve_entries(
        self, archive: CaptureArchive, index: SourceObservationIndex
    ) -> dict[tuple[str, ...], tuple[Any, ...]]:
        """Resolve the complete index after one archive-bound integrity verification.

        Prefer this operation when a consumer needs multiple observations: calling
        resolve_entry repeatedly would rebuild and verify the complete index for
        every entry.
        """
        self.verify_index(archive, index)
        assets_by_path = _archive_assets_by_path(archive)
        return {
            entry.identity_key: self._resolve_entry_verified(
                archive, entry, assets_by_path
            )
            for entry in index.entries
        }

    def _resolve_entry_verified(
        self,
        archive: CaptureArchive,
        entry: SourceObservationEntry,
        assets_by_path: Mapping[str, CaptureArchiveAsset] | None = None,
    ) -> tuple[Any, ...]:
        if assets_by_path is None:
            assets_by_path = _archive_assets_by_path(archive)
        if archive.archive_id == "":
            raise ValueError("capture archive identity is empty")
        resolved: list[Any] = []
        if entry.reference_kind == "source_address":
            address = entry.source_address
            assert address is not None
            identity_locations = [
                location for location in entry.evidence_locations
                if location.role == "identity"
            ]
            reference_locations = [
                location for location in entry.evidence_locations
                if location.role == "reference"
            ]
            if len(identity_locations) != 1 or len(reference_locations) > 1:
                raise ValueError(
                    "SourceAddress must resolve to one typed record and at most one source_elements alias"
                )
            typed_record: Mapping[str, Any] | None = None
            document_support_locations: list[EvidenceLocation] = []
            for location in entry.evidence_locations:
                value = _resolve_location(archive, location, assets_by_path)
                if location.role == "identity":
                    if (
                        location.section not in {"mapper_input", "page_observations"}
                        or not isinstance(value, Mapping)
                    ):
                        raise ValueError(
                            "SourceAddress identity must resolve to a typed archived record"
                        )
                    if location.section == "page_observations":
                        parts = _pointer_parts(location.path)
                        if (
                            len(parts) != 3
                            or parts[1] != "native_objects"
                            or not parts[0].isdigit()
                            or not parts[2].isdigit()
                        ):
                            raise ValueError(
                                "archive-native SourceAddress identity must resolve through page native_objects"
                            )
                        envelope_index = int(parts[0])
                        if envelope_index >= len(archive.evidence.page_observations):
                            raise ValueError("archive-native SourceAddress references an unknown page")
                        envelope = archive.evidence.page_observations[envelope_index]
                        outcome = envelope.get("page_outcome")
                        if (
                            not isinstance(outcome, Mapping)
                            or outcome.get("status") != "failed"
                        ):
                            raise ValueError(
                                "archive-native SourceAddress must belong to a non-mappable page outcome"
                            )
                        if address.page_number != int(outcome.get("page_index", -1)) + 1:
                            raise ValueError("archive-native SourceAddress page differs from its page envelope")
                    raw_record_address = value.get("source_address")
                    if not isinstance(raw_record_address, Mapping):
                        raise ValueError("typed mapper_input record has no SourceAddress")
                    resolved_address = SourceAddress.model_validate(raw_record_address)
                    if resolved_address != address:
                        raise ValueError("typed record SourceAddress differs from indexed identity")
                    typed_record = value
                elif location.role == "reference":
                    if (
                        location.section != "mapper_input"
                        or "/source_elements/" not in location.path
                    ):
                        raise ValueError(
                            "SourceAddress reference must resolve through mapper_input.source_elements"
                        )
                    resolved_address = SourceAddress.model_validate(value)
                    if resolved_address != address:
                        raise ValueError("source_elements alias differs from indexed identity")
                elif location.role == "supporting":
                    if address.element_type in {"text_block", "text_span"}:
                        _validate_raw_text_location(archive, address, location)
                    else:
                        document_support_locations.append(location)
                else:
                    raise ValueError("source-address entry contains an invalid evidence role")
                resolved.append(value)
            if typed_record is None:
                raise ValueError("SourceAddress has no exact typed-record evidence location")
            for location in document_support_locations:
                _validate_document_support_location(archive, address, location, typed_record)
            _require_raw_text_support_when_retained(archive, address, entry.evidence_locations)
            _require_document_support_when_retained(archive, address, entry.evidence_locations)
        elif entry.reference_kind == "asset":
            reference = entry.asset_reference
            assert reference is not None
            required_roles = {"reference", "payload"}
            roles = {location.role for location in entry.evidence_locations}
            if not required_roles.issubset(roles):
                raise ValueError("asset entry must resolve manifest/evidence references and payload")
            found_manifest = found_evidence = found_payload = False
            for location in entry.evidence_locations:
                value = _resolve_location(archive, location, assets_by_path)
                if location.section == "manifest" and location.role == "reference":
                    if CaptureAssetReference.model_validate(value) != reference:
                        raise ValueError("manifest asset reference differs from indexed identity")
                    found_manifest = True
                elif location.section == "evidence" and location.role == "reference":
                    resolved_reference = CaptureAssetReference.model_validate(value)
                    if resolved_reference != reference:
                        raise ValueError("evidence asset reference differs from indexed identity")
                    found_evidence = True
                elif location.role == "reference":
                    raise ValueError("asset reference resolved through an unexpected archive section")
                elif location.section == "assets" and location.role == "payload":
                    asset = assets_by_path.get(reference.relative_path)
                    if asset is None or asset.reference != reference or value != asset.payload:
                        raise ValueError("asset payload/reference does not resolve exactly")
                    found_payload = True
                elif location.section == "manifest":
                    raise ValueError("unexpected manifest asset evidence role")
                elif location.section == "assets":
                    raise ValueError("unexpected asset payload evidence role")
                elif location.section == "evidence":
                    raise ValueError("unexpected asset evidence location")
                resolved.append(value)
            if not (found_manifest and found_evidence and found_payload):
                raise ValueError("asset does not resolve through all archive evidence layers")
        else:
            facet_name = entry.facet_name
            assert facet_name is not None
            if len(entry.evidence_locations) != 1:
                raise ValueError("facet collection must have exactly one evidence location")
            location = entry.evidence_locations[0]
            if location.role != "identity":
                raise ValueError("facet collection location must be its identity evidence")
            expected_section, expected_path = _facet_location(
                entry.scope_kind, entry.page_number, facet_name
            )
            if location.section != expected_section or location.path != expected_path:
                raise ValueError("facet collection location does not match its declared scope")
            value = _resolve_location(archive, location, assets_by_path)
            if not isinstance(value, list) or not value:
                raise ValueError("facet collection evidence is missing or empty")
            resolved.append(value)
        return tuple(resolved)

    def verify_index(self, archive: CaptureArchive, index: SourceObservationIndex) -> None:
        validated_index = SourceObservationIndex.model_validate(
            index.model_dump(mode="python")
        )
        if validated_index.archive_id != archive.archive_id:
            raise ValueError("source observation index belongs to a different archive")
        expected_index = build_source_observation_index(archive)
        if validated_index != expected_index:
            raise ValueError(
                "source observation index does not match the complete archive-derived inventory"
            )


def build_source_observation_index(archive: CaptureArchive) -> SourceObservationIndex:
    """Build a reproducible index from the verified archive; never access the source PDF."""
    assets_by_path = _archive_assets_by_path(archive)
    archive.verify()
    mapper_input = archive.evidence.mapper_input
    document_id = str(mapper_input.get("document_id") or "")
    expected_pages = archive.manifest.expected_page_count
    if not document_id:
        raise ValueError("archive mapper input has no document_id")
    if len(archive.evidence.document_observations) != 1:
        raise ValueError(
            "archive must contain exactly one document observation record"
        )

    manifest_outcomes = {
        item.page_index: item for item in archive.manifest.page_outcomes
    }
    page_envelopes: dict[int, tuple[int, Mapping[str, Any]]] = {}
    for page_observation_index, envelope in enumerate(archive.evidence.page_observations):
        outcome = envelope.get("page_outcome")
        if not isinstance(outcome, Mapping) or "page_index" not in outcome:
            raise ValueError("page observation envelope has no physical page outcome")
        raw_page_index = outcome["page_index"]
        if type(raw_page_index) is not int:
            raise ValueError("page observation envelope has an invalid physical page index")
        page_index = raw_page_index
        page_number = page_index + 1
        if page_number < 1 or page_number > expected_pages or page_number in page_envelopes:
            raise ValueError("page observation envelopes contain invalid/duplicate page identity")
        manifest_outcome = manifest_outcomes.get(page_index)
        if manifest_outcome is None or dict(outcome) != manifest_outcome.model_dump(mode="json"):
            raise ValueError("page observation outcome differs from the capture manifest")
        page_envelopes[page_number] = (page_observation_index, envelope)
    expected_page_numbers = set(range(1, expected_pages + 1))
    if set(page_envelopes) != expected_page_numbers:
        raise ValueError(
            "archive must contain exactly one page observation envelope per physical page"
        )

    mapper_pages = mapper_input.get("pages", [])
    if not isinstance(mapper_pages, list):
        raise ValueError("mapper_input.pages must be a list")
    captured_page_numbers = {
        page_index + 1
        for page_index, outcome in manifest_outcomes.items()
        if outcome.status == "captured"
    }
    mapper_page_numbers: set[int] = set()
    for page in mapper_pages:
        if not isinstance(page, Mapping):
            raise ValueError("mapper_input contains a non-mapping page record")
        mapper_page_number = page.get("page_number")
        if (
            type(mapper_page_number) is not int
            or mapper_page_number not in expected_page_numbers
        ):
            raise ValueError("mapper_input contains an invalid physical page number")
        if mapper_page_number in mapper_page_numbers:
            raise ValueError("mapper_input contains duplicate physical page records")
        mapper_page_numbers.add(mapper_page_number)
    if mapper_page_numbers != captured_page_numbers:
        raise ValueError(
            "mapper_input page records do not match captured manifest page outcomes"
        )

    entries_by_key: dict[tuple[str, ...], SourceObservationEntry] = {}
    source_locations: dict[str, list[tuple[str, str, Literal["identity", "reference"]]]] = {}
    source_addresses: dict[str, SourceAddress] = {}
    typed_source_ids: set[str] = set()
    reference_source_ids: set[str] = set()
    for path, raw_address, location_role in _walk_source_addresses(mapper_input):
        address = SourceAddress.model_validate(raw_address)
        if not address.stable_id:
            raise ValueError("SourceAddress stable_id must be non-empty")
        if address.document_id != document_id:
            raise ValueError("SourceAddress document identity differs from archive mapper input")
        if address.page_number is not None and not 1 <= address.page_number <= expected_pages:
            raise ValueError("SourceAddress physical page is outside the capture manifest")
        previous = source_addresses.get(address.stable_id)
        if previous is not None and previous != address:
            raise ValueError(f"conflicting SourceAddress values share stable_id {address.stable_id}")
        source_addresses[address.stable_id] = address
        if location_role == "identity":
            if address.stable_id in typed_source_ids:
                raise ValueError(
                    f"duplicate typed SourceAddress record for stable_id {address.stable_id}"
                )
            typed_source_ids.add(address.stable_id)
        else:
            if address.stable_id in reference_source_ids:
                raise ValueError(
                    f"duplicate source_elements alias for stable_id {address.stable_id}"
                )
            reference_source_ids.add(address.stable_id)
        source_locations.setdefault(address.stable_id, []).append(("mapper_input", path, location_role))

    if set(source_addresses) != typed_source_ids:
        raise ValueError("every SourceAddress alias must resolve to one exact typed mapper record")
    expected_reference_ids = {
        stable_id
        for stable_id, address in source_addresses.items()
        if address.page_number is not None and address.element_type != "page"
    }
    if reference_source_ids != expected_reference_ids:
        raise ValueError(
            "page source_elements aliases must cover every typed non-page observation exactly once"
        )

    # Failed/unavailable pages are absent from mapper_input.pages by contract.
    # Index their independently captured native records from the sealed envelope.
    for page_number, (envelope_index, failed_page_envelope) in sorted(page_envelopes.items()):
        failed_page_outcome = failed_page_envelope.get("page_outcome")
        if (
            not isinstance(failed_page_outcome, Mapping)
            or failed_page_outcome.get("status") != "failed"
        ):
            continue
        native_objects = failed_page_envelope.get("native_objects", [])
        if not isinstance(native_objects, list):
            raise ValueError(f"failed page {page_number} native_objects must be a list")
        for native_index, native_object in enumerate(native_objects):
            if not isinstance(native_object, Mapping):
                raise ValueError(f"failed page {page_number} contains a non-mapping native object")
            raw_native_address = native_object.get("source_address")
            if (
                not isinstance(raw_native_address, Mapping)
                or not _is_source_address(raw_native_address)
            ):
                raise ValueError(f"failed page {page_number} native object has no SourceAddress")
            kind = native_object.get("kind")
            if not isinstance(kind, str) or not kind:
                raise ValueError(f"failed page {page_number} native object has no valid kind")
            _validate_typed_record_owner(
                native_object, raw_native_address, expected_page_number=page_number,
                expected_element_type=kind, path=("native_objects", native_index),
            )
            address = SourceAddress.model_validate(raw_native_address)
            if address.document_id != document_id:
                raise ValueError("archive-native SourceAddress document identity differs from archive")
            if address.stable_id in source_addresses:
                raise ValueError(f"duplicate/conflicting SourceAddress stable_id {address.stable_id}")
            source_addresses[address.stable_id] = address
            typed_source_ids.add(address.stable_id)
            source_locations.setdefault(address.stable_id, []).append(
                (
                    "page_observations",
                    f"/{envelope_index}/native_objects/{native_index}",
                    "identity",
                )
            )

    for stable_id, address in sorted(source_addresses.items()):
        locations = [
            EvidenceLocation(section=section, path=path, role=role)
            for section, path, role in source_locations[stable_id]
        ]
        raw_location = _raw_text_location(page_envelopes, address)
        if raw_location is not None:
            locations.append(raw_location)
        document_location = _document_support_location(archive, address)
        if document_location is not None:
            locations.append(document_location)
        scope: Literal["document", "page"] = (
            "document" if address.page_number is None else "page"
        )
        entry = SourceObservationEntry(
            reference_kind="source_address",
            scope_kind=scope,
            page_number=address.page_number,
            family=address.element_type,
            source_address=address,
            evidence_locations=tuple(sorted(locations, key=_location_sort_key)),
        )
        entries_by_key[entry.identity_key] = entry

    manifest_references = archive.manifest.asset_references
    evidence_references = tuple(
        CaptureAssetReference.model_validate(item) for item in archive.evidence.asset_references
    )
    if tuple(sorted(manifest_references, key=lambda item: item.sha256)) != tuple(
        sorted(evidence_references, key=lambda item: item.sha256)
    ):
        raise ValueError("manifest and evidence asset-reference sets differ")
    archive_assets = {item.reference.sha256: item for item in archive.assets}
    manifest_positions = {
        item.sha256: position
        for position, item in enumerate(archive.manifest.asset_references)
    }
    evidence_positions = {
        str(item["sha256"]): position
        for position, item in enumerate(archive.evidence.asset_references)
    }
    for reference in sorted(manifest_references, key=lambda item: item.sha256):
        asset = archive_assets.get(reference.sha256)
        if asset is None or asset.reference != reference:
            raise ValueError("manifest asset reference does not resolve to archive payload")
        asset_locations = (
            EvidenceLocation(
                section="manifest",
                path=f"/asset_references/{manifest_positions[reference.sha256]}",
                role="reference",
            ),
            EvidenceLocation(
                section="evidence",
                path=f"/asset_references/{evidence_positions[reference.sha256]}",
                role="reference",
            ),
            EvidenceLocation(
                section="assets", path=reference.relative_path, role="payload"
            ),
        )
        entry = SourceObservationEntry(
            reference_kind="asset",
            scope_kind="archive",
            family="binary_asset",
            asset_reference=reference,
            evidence_locations=tuple(sorted(asset_locations, key=_location_sort_key)),
        )
        entries_by_key[entry.identity_key] = entry

    coverage, findings = _build_coverage(archive, page_envelopes)
    _add_raw_facet_entries(entries_by_key, archive, page_envelopes, coverage)

    entries = tuple(sorted(entries_by_key.values(), key=lambda item: item.identity_key))
    ordered_coverage = tuple(sorted(
        coverage,
        key=lambda item: (
            item.scope_kind, item.page_number or 0, item.facet_name
        ),
    ))
    ordered_findings = tuple(sorted(
        findings,
        key=lambda item: (
            item.scope_kind or "", item.page_number or 0,
            item.facet_name or "", item.code, item.detail,
        ),
    ))
    digest = _index_digest(archive.archive_id, entries, ordered_coverage)
    source_index = SourceObservationIndex(
        archive_id=archive.archive_id,
        index_sha256=digest,
        entries=entries,
        coverage=ordered_coverage,
        findings=ordered_findings,
    )
    resolver = SourceObservationResolver()
    for entry in source_index.entries:
        resolver._resolve_entry_verified(archive, entry, assets_by_path)
    return source_index


def _archive_assets_by_path(archive: CaptureArchive) -> dict[str, CaptureArchiveAsset]:
    """Build an unambiguous archive asset lookup before CaptureArchive.verify()."""
    assets_by_path: dict[str, CaptureArchiveAsset] = {}
    digests: set[str] = set()
    for asset in archive.assets:
        digest = asset.reference.sha256
        path = asset.reference.relative_path
        if digest in digests:
            raise ValueError(f"duplicate archive asset identity: {digest}")
        if path in assets_by_path:
            raise ValueError(f"duplicate archive asset path: {path}")
        digests.add(digest)
        assets_by_path[path] = asset
    return assets_by_path


def _is_source_address(value: Mapping[str, Any]) -> bool:
    address_fields = {
        "provider", "document_id", "page_number", "element_type",
        "native_position", "stable_id",
    }
    return address_fields.issubset(value.keys())


def _typed_record_address(
    record: Any, path: tuple[str | int, ...]
) -> tuple[str, Mapping[str, Any]]:
    if not isinstance(record, Mapping):
        raise ValueError(f"typed mapper record is not a mapping: {_json_pointer(path)}")
    raw_address = record.get("source_address")
    if not isinstance(raw_address, Mapping) or not _is_source_address(raw_address):
        raise ValueError(f"typed mapper record has no valid SourceAddress: {_json_pointer(path)}")
    return _json_pointer(path), raw_address


def _validate_typed_record_owner(
    record: Mapping[str, Any],
    raw_address: Mapping[str, Any],
    *,
    expected_page_number: int | None,
    expected_element_type: str,
    path: tuple[str | int, ...],
) -> None:
    """Validate identity against the record's owning page and declared family."""
    address = SourceAddress.model_validate(raw_address)
    location = _json_pointer(path)
    if address.page_number != expected_page_number:
        raise ValueError(
            f"SourceAddress page scope differs from its owning record: {location}"
        )
    if address.element_type != expected_element_type:
        raise ValueError(
            f"SourceAddress family differs from its typed record: {location}"
        )
    if "page_number" in record and record["page_number"] != expected_page_number:
        raise ValueError(
            f"typed record page_number differs from its owning scope: {location}"
        )
    if "kind" in record and record["kind"] != expected_element_type:
        raise ValueError(
            f"typed record kind differs from its SourceAddress family: {location}"
        )


def _walk_source_addresses(
    mapper_input: Mapping[str, Any],
) -> Iterator[tuple[str, Mapping[str, Any], Literal["identity", "reference"]]]:
    """Walk typed mapper records and validate their owning page/family invariants."""
    pages = mapper_input.get("pages", [])
    if not isinstance(pages, list):
        raise ValueError("mapper_input.pages must be a list")
    for page_index, page in enumerate(pages):
        page_path: tuple[str | int, ...] = ("pages", page_index)
        page_location, page_address = _typed_record_address(page, page_path)
        if not isinstance(page, Mapping):
            raise ValueError("captured page record is not a mapping")
        page_number = page.get("page_number")
        if type(page_number) is not int or page_number < 1:
            raise ValueError(
                f"captured page record has no valid physical page number: {page_location}"
            )
        _validate_typed_record_owner(
            page, page_address, expected_page_number=page_number,
            expected_element_type="page", path=page_path,
        )
        yield page_location, page_address, "identity"

        source_elements = page.get("source_elements", [])
        if not isinstance(source_elements, list):
            raise ValueError(f"page {page_index} source_elements must be a list")
        for alias_index, raw_address in enumerate(source_elements):
            if not isinstance(raw_address, Mapping) or not _is_source_address(raw_address):
                raise ValueError(
                    f"page {page_index} source_elements contains an invalid SourceAddress"
                )
            alias_path = (*page_path, "source_elements", alias_index)
            alias_address = SourceAddress.model_validate(raw_address)
            if alias_address.page_number != page_number or alias_address.element_type == "page":
                raise ValueError(
                    f"source_elements alias does not belong to its containing page: {_json_pointer(alias_path)}"
                )
            yield _json_pointer(alias_path), raw_address, "reference"

        text_blocks = page.get("text_blocks", [])
        if not isinstance(text_blocks, list):
            raise ValueError(f"page {page_index} text_blocks must be a list")
        for block_index, block in enumerate(text_blocks):
            block_path = (*page_path, "text_blocks", block_index)
            block_location, block_address = _typed_record_address(block, block_path)
            if not isinstance(block, Mapping):
                raise ValueError("captured text block is not a mapping")
            _validate_typed_record_owner(
                block, block_address, expected_page_number=page_number,
                expected_element_type="text_block", path=block_path,
            )
            yield block_location, block_address, "identity"
            spans = block.get("spans", [])
            if not isinstance(spans, list):
                raise ValueError(f"text block {block_index} spans must be a list")
            for span_index, span in enumerate(spans):
                span_path = (*block_path, "spans", span_index)
                span_location, span_address = _typed_record_address(span, span_path)
                if not isinstance(span, Mapping):
                    raise ValueError("captured text span is not a mapping")
                _validate_typed_record_owner(
                    span, span_address, expected_page_number=page_number,
                    expected_element_type="text_span", path=span_path,
                )
                yield span_location, span_address, "identity"

        native_objects = page.get("native_objects", [])
        if not isinstance(native_objects, list):
            raise ValueError(f"page {page_index} native_objects must be a list")
        for native_index, native_object in enumerate(native_objects):
            native_path = (*page_path, "native_objects", native_index)
            native_location, native_address = _typed_record_address(
                native_object, native_path
            )
            if not isinstance(native_object, Mapping):
                raise ValueError("captured native object is not a mapping")
            native_kind = native_object.get("kind")
            if not isinstance(native_kind, str) or not native_kind:
                raise ValueError(
                    f"page native object has no valid kind: {_json_pointer(native_path)}"
                )
            _validate_typed_record_owner(
                native_object, native_address, expected_page_number=page_number,
                expected_element_type=native_kind, path=native_path,
            )
            yield native_location, native_address, "identity"

    document_native_objects = mapper_input.get("document_native_objects", [])
    if not isinstance(document_native_objects, list):
        raise ValueError("mapper_input.document_native_objects must be a list")
    for native_index, native_object in enumerate(document_native_objects):
        native_path = ("document_native_objects", native_index)
        native_location, native_address = _typed_record_address(
            native_object, native_path
        )
        if not isinstance(native_object, Mapping):
            raise ValueError("document native object is not a mapping")
        native_kind = native_object.get("kind")
        if not isinstance(native_kind, str) or not native_kind:
            raise ValueError(
                f"document native object has no valid kind: {_json_pointer(native_path)}"
            )
        _validate_typed_record_owner(
            native_object, native_address, expected_page_number=None,
            expected_element_type=native_kind, path=native_path,
        )
        yield native_location, native_address, "identity"


def _json_pointer(path: tuple[str | int, ...]) -> str:
    if not path:
        return ""
    return "/" + "/".join(
        str(part).replace("~", "~0").replace("/", "~1") for part in path
    )


def _pointer_parts(pointer: str) -> tuple[str, ...]:
    if pointer == "":
        return ()
    if not pointer.startswith("/"):
        raise ValueError(f"invalid JSON Pointer: {pointer}")
    return tuple(
        part.replace("~1", "/").replace("~0", "~")
        for part in pointer[1:].split("/")
    )


def _resolve_location(
    archive: CaptureArchive,
    location: EvidenceLocation,
    assets_by_path: Mapping[str, CaptureArchiveAsset] | None = None,
) -> Any:
    if location.section == "assets":
        if location.role != "payload":
            raise ValueError("binary asset location must use payload role")
        if assets_by_path is None:
            assets_by_path = {
                item.reference.relative_path: item for item in archive.assets
            }
        expected = assets_by_path.get(location.path)
        if expected is None:
            raise ValueError(f"archive asset location does not exist: {location.path}")
        return expected.payload
    if location.section == "manifest":
        root: Any = {"asset_references": archive.manifest.asset_references}
    elif location.section == "mapper_input":
        root = archive.evidence.mapper_input
    elif location.section == "evidence":
        root = {"asset_references": archive.evidence.asset_references}
    elif location.section == "document_observations":
        root = archive.evidence.document_observations
    else:
        root = archive.evidence.page_observations
    value = root
    for part in _pointer_parts(location.path):
        if isinstance(value, Mapping) and part in value:
            value = value[part]
        elif isinstance(value, (list, tuple)) and part.isdigit() and int(part) < len(value):
            value = value[int(part)]
        else:
            raise ValueError(f"archive evidence location does not resolve: {location.section}{location.path}")
    return value


def _raw_text_location(
    page_envelopes: Mapping[int, tuple[int, Mapping[str, Any]]],
    address: SourceAddress,
) -> EvidenceLocation | None:
    if address.element_type not in {"text_block", "text_span"}:
        return None
    if address.page_number is None or address.page_number not in page_envelopes:
        return None
    page_index, envelope = page_envelopes[address.page_number]
    if "text_rawdict" not in envelope:
        return None
    rawdict = envelope.get("text_rawdict")
    if not isinstance(rawdict, Mapping):
        raise ValueError("retained text_rawdict evidence is not a mapping")
    positions = address.native_position
    if address.element_type == "text_block" and len(positions) == 1:
        block_position = positions[0]
        path = f"/{page_index}/text_rawdict/blocks/{block_position}"
    elif address.element_type == "text_span" and len(positions) == 3:
        block_position, line_position, span_position = positions
        path = (
            f"/{page_index}/text_rawdict/blocks/{block_position}/lines/"
            f"{line_position}/spans/{span_position}"
        )
    else:
        raise ValueError("text SourceAddress has an invalid native_position shape")
    location = EvidenceLocation(section="page_observations", path=path, role="supporting")
    _validate_raw_text_location_from_envelope(envelope, address, location, page_index)
    return location


def _validate_raw_text_location(
    archive: CaptureArchive, address: SourceAddress, location: EvidenceLocation
) -> None:
    parts = _pointer_parts(location.path)
    if not parts or not parts[0].isdigit():
        raise ValueError("raw text supporting location has an invalid page index")
    page_index = int(parts[0])
    if page_index >= len(archive.evidence.page_observations):
        raise ValueError("raw text supporting location references an unknown page envelope")
    envelope = archive.evidence.page_observations[page_index]
    _validate_raw_text_location_from_envelope(envelope, address, location, page_index)


def _validate_raw_text_location_from_envelope(
    envelope: Mapping[str, Any],
    address: SourceAddress,
    location: EvidenceLocation,
    page_index: int,
) -> None:
    positions = address.native_position
    if address.page_number != page_index + 1:
        raise ValueError("raw text supporting location page differs from SourceAddress")
    if address.element_type == "text_block" and len(positions) == 1:
        block_position = positions[0]
        expected = f"/{page_index}/text_rawdict/blocks/{block_position}"
    elif address.element_type == "text_span" and len(positions) == 3:
        block_position, line_position, span_position = (
            positions[0], positions[1], positions[2]
        )
        expected = (
            f"/{page_index}/text_rawdict/blocks/{block_position}/lines/"
            f"{line_position}/spans/{span_position}"
        )
    else:
        raise ValueError("raw text supporting location has an invalid SourceAddress")
    if location.section != "page_observations" or location.path != expected:
        raise ValueError("raw text supporting location differs from provider-native position")
    value: Any = envelope.get("text_rawdict")
    if not isinstance(value, Mapping):
        raise ValueError("raw text supporting evidence is not retained in the archive")
    for key in ("blocks",):
        value = value.get(key)
        if not isinstance(value, list):
            raise ValueError("raw text block collection is missing")
    block_position = positions[0]
    if block_position >= len(value):
        raise ValueError("raw text block position does not resolve")
    block = value[block_position]
    if not isinstance(block, Mapping) or block.get("type") != 0:
        raise ValueError("raw text block position resolves to a non-text block")
    if address.element_type == "text_span":
        lines = block.get("lines")
        position_iter = iter(positions)
        next(position_iter)  # block position was already used to resolve the block
        line_position = next(position_iter)
        span_position = next(position_iter)
        if not isinstance(lines, list) or line_position >= len(lines):
            raise ValueError("raw text line position does not resolve")
        line = lines[line_position]
        spans = line.get("spans") if isinstance(line, Mapping) else None
        if not isinstance(spans, list) or span_position >= len(spans):
            raise ValueError("raw text span position does not resolve")
        if not isinstance(spans[span_position], Mapping):
            raise ValueError("raw text span position does not resolve to a span record")


def _require_raw_text_support_when_retained(
    archive: CaptureArchive,
    address: SourceAddress,
    locations: tuple[EvidenceLocation, ...],
) -> None:
    if address.element_type not in {"text_block", "text_span"} or address.page_number is None:
        return
    matching = [
        envelope for envelope in archive.evidence.page_observations
        if isinstance(envelope.get("page_outcome"), Mapping)
        and int(envelope["page_outcome"].get("page_index", -1)) + 1 == address.page_number
    ]
    if len(matching) > 1:
        raise ValueError("multiple page envelopes claim one physical page")
    if matching and "text_rawdict" in matching[0]:
        if not any(
            location.role == "supporting"
            and location.section == "page_observations"
            for location in locations
        ):
            raise ValueError("retained raw text evidence is missing its supporting location")


def _document_support_location(
    archive: CaptureArchive, address: SourceAddress
) -> EvidenceLocation | None:
    if address.page_number is not None or not archive.evidence.document_observations:
        return None
    facts = archive.evidence.document_observations[0]
    if address.element_type == "document_metadata" and "metadata" in facts:
        return EvidenceLocation(
            section="document_observations", path="/0/metadata", role="supporting"
        )
    navigation = facts.get("navigation")
    if (
        address.element_type == "document_outline"
        and isinstance(navigation, Mapping)
        and "outline" in navigation
    ):
        return EvidenceLocation(
            section="document_observations",
            path="/0/navigation/outline",
            role="supporting",
        )
    return None


def _validate_document_support_location(
    archive: CaptureArchive,
    address: SourceAddress,
    location: EvidenceLocation,
    typed_record: Mapping[str, Any],
) -> None:
    expected = _document_support_location(archive, address)
    if expected is None or location != expected:
        raise ValueError("document supporting location differs from captured document facts")
    raw_value = _resolve_location(archive, location)
    if typed_record.get("kind") != address.element_type:
        raise ValueError("typed document record kind differs from SourceAddress family")
    payload = typed_record.get("payload")
    if not isinstance(payload, Mapping):
        raise ValueError("typed document native observation has no mapping payload")
    expected_value = (
        payload
        if address.element_type == "document_metadata"
        else payload.get("entries")
    )
    if raw_value != expected_value:
        raise ValueError("raw document fact differs from its typed native observation")


def _require_document_support_when_retained(
    archive: CaptureArchive,
    address: SourceAddress,
    locations: tuple[EvidenceLocation, ...],
) -> None:
    if address.element_type not in {"document_metadata", "document_outline"}:
        return
    expected = _document_support_location(archive, address)
    if expected is not None and expected not in locations:
        raise ValueError("retained raw document fact is missing its supporting location")


# P2 – index P1 layout-list metadata as one archive-resolvable document facet;
# do not mint per-item SourceAddress identities from provider chunk positions.
_DOCUMENT_FACETS = {"metadata", "navigation", "page_labels", "layout_lists"}


def _build_coverage(
    archive: CaptureArchive,
    page_envelopes: Mapping[int, tuple[int, Mapping[str, Any]]],
) -> tuple[list[FacetCoverage], list[InventoryIntegrityFinding]]:
    profile = archive.manifest.profile
    policy_by_facet: dict[str, ProfilePolicy] = {}
    policies: tuple[tuple[ProfilePolicy, tuple[str, ...]], ...] = (
        ("required", profile.required_facets),
        ("optional", profile.optional_facets),
        ("unsupported", profile.unsupported_facets),
    )
    for policy, facets in policies:
        for facet in facets:
            policy_by_facet[facet] = policy  # CaptureProfile validates disjoint declarations.

    findings: list[InventoryIntegrityFinding] = []
    coverage: list[FacetCoverage] = []
    document_outcomes: dict[str, Any] = {}
    for document_facet_outcome in archive.evidence.document_facets:
        if document_facet_outcome.facet in document_outcomes:
            raise ValueError(
                f"duplicate document facet outcome: {document_facet_outcome.facet}"
            )
        document_outcomes[document_facet_outcome.facet] = document_facet_outcome
    page_outcomes: dict[tuple[int, str], Any] = {}
    for page_number, (_index, envelope) in page_envelopes.items():
        facets = envelope.get("facets", [])
        if not isinstance(facets, list):
            raise ValueError(f"page {page_number} facets are not a list")
        for facet_index, raw in enumerate(facets):
            if not isinstance(raw, Mapping):
                raise ValueError(
                    f"page {page_number} facet outcome at index {facet_index} is not a mapping"
                )
            facet = str(raw.get("facet") or "")
            key = (page_number, facet)
            if not facet or key in page_outcomes:
                raise ValueError(f"duplicate/invalid page {page_number} facet outcome")
            page_outcomes[key] = raw

    for facet, outcome in document_outcomes.items():
        if facet not in policy_by_facet:
            findings.append(InventoryIntegrityFinding(
                code="undeclared_facet_outcome",
                detail=f"document facet {facet!r} is not declared by the capture profile",
                scope_kind="document", facet_name=facet,
            ))
    for page_number, facet in page_outcomes:
        if facet not in policy_by_facet:
            findings.append(InventoryIntegrityFinding(
                code="undeclared_facet_outcome",
                detail=f"page facet {facet!r} is not declared by the capture profile",
                scope_kind="page", page_number=page_number, facet_name=facet,
            ))

    for facet, policy in sorted(policy_by_facet.items()):
        scope_kind: Literal["document", "page"] = (
            "document" if facet in _DOCUMENT_FACETS or policy == "unsupported" else "page"
        )
        if scope_kind == "document":
            document_outcome = document_outcomes.get(facet)
            status: FacetStatus | None = (
                document_outcome.status if document_outcome is not None else (
                    "unsupported" if policy == "unsupported" else None
                )
            )
            detail = document_outcome.detail if document_outcome is not None else None
            if status is None:
                findings.append(InventoryIntegrityFinding(
                    code="missing_facet_outcome",
                    detail=f"document facet {facet!r} has no explicit P1 outcome",
                    scope_kind="document", facet_name=facet,
                ))
            coverage.append(FacetCoverage(
                scope_kind="document", facet_name=facet, profile_policy=policy,
                status=status, detail=detail,
            ))
        else:
            for page_number in range(1, archive.manifest.expected_page_count + 1):
                raw = page_outcomes.get((page_number, facet))
                status = raw.get("status") if raw is not None else None
                detail = raw.get("detail") if raw is not None else None
                if status is None:
                    findings.append(InventoryIntegrityFinding(
                        code="missing_facet_outcome",
                        detail=f"page {page_number} facet {facet!r} has no explicit P1 outcome",
                        scope_kind="page", page_number=page_number, facet_name=facet,
                    ))
                coverage.append(FacetCoverage(
                    scope_kind="page", page_number=page_number, facet_name=facet,
                    profile_policy=policy, status=status, detail=detail,
                ))
    return coverage, findings


def _facet_location(
    scope_kind: ScopeKind, page_number: int | None, facet_name: str
) -> tuple[ArchiveSection, str]:
    if scope_kind == "document" and facet_name == "page_labels":
        return "document_observations", "/0/navigation/page_labels"
    if scope_kind == "document" and facet_name == "layout_lists":
        return "document_observations", "/0/layout_lists"
    if scope_kind == "page" and facet_name in {"texttrace", "bboxlog"} and page_number is not None:
        return "page_observations", f"/{page_number - 1}/{facet_name}"
    if scope_kind == "page" and facet_name == "tables" and page_number is not None:
        return "page_observations", f"/{page_number - 1}/tables/attempts"
    raise ValueError(f"no collection-level identity contract for {scope_kind}:{facet_name}")


def _add_raw_facet_entries(
    entries: dict[tuple[str, ...], SourceObservationEntry],
    archive: CaptureArchive,
    page_envelopes: Mapping[int, tuple[int, Mapping[str, Any]]],
    coverage: list[FacetCoverage],
) -> None:
    coverage_by_key = {
        (item.scope_kind, item.page_number, item.facet_name): item for item in coverage
    }
    candidates: list[tuple[Literal["document", "page"], int | None, str, Any]] = []
    document_observations = archive.evidence.document_observations
    if document_observations:
        navigation = document_observations[0].get("navigation", {})
        if isinstance(navigation, Mapping) and "page_labels" in navigation:
            candidates.append(("document", None, "page_labels", navigation["page_labels"]))
        if "layout_lists" in document_observations[0]:
            candidates.append(("document", None, "layout_lists", document_observations[0]["layout_lists"]))
    for facet_name in ("page_labels", "layout_lists"):
        facet_coverage = coverage_by_key.get(("document", None, facet_name))
        if (
            facet_coverage is not None
            and facet_coverage.status in {"observed", "partial"}
            and not any(candidate[2] == facet_name for candidate in candidates)
        ):
            raise ValueError(
                f"{facet_name} has an observed/partial outcome but no archived collection"
            )
    for page_number, (_index, envelope) in page_envelopes.items():
        for facet in ("texttrace", "bboxlog"):
            if facet in envelope:
                candidates.append(("page", page_number, facet, envelope[facet]))
            coverage_item = coverage_by_key.get(("page", page_number, facet))
            if (
                coverage_item is not None
                and coverage_item.status in {"observed", "partial"}
                and facet not in envelope
            ):
                raise ValueError(
                    f"page {page_number} {facet} has an observed/partial outcome "
                    "but no archived collection"
                )

        table_evidence = envelope.get("tables")
        if isinstance(table_evidence, Mapping) and "attempts" in table_evidence:
            candidates.append(("page", page_number, "tables", table_evidence["attempts"]))
        table_coverage = coverage_by_key.get(("page", page_number, "tables"))
        if (
            table_coverage is not None
            and table_coverage.status in {"observed", "partial"}
            and not isinstance(table_evidence, Mapping)
        ):
            raise ValueError(
                f"page {page_number} tables has an observed/partial outcome "
                "but no archived attempt collection"
            )

    for candidate_scope, candidate_page_number, facet_name, value in candidates:
        coverage_item = coverage_by_key.get(
            (candidate_scope, candidate_page_number, facet_name)
        )
        if not isinstance(value, list):
            raise ValueError(f"{facet_name} collection evidence must be a list")
        if not value:
            if coverage_item is not None and coverage_item.status == "observed":
                raise ValueError(f"{facet_name} is marked observed but its collection is empty")
            continue
        if (
            coverage_item is not None
            and coverage_item.status not in {None, "observed", "partial"}
            and not (facet_name == "tables" and coverage_item.status in {"capture_failed", "checked_absent"})
        ):
            raise ValueError(
                f"{facet_name} collection is non-empty but coverage status is "
                f"{coverage_item.status!r}"
            )
        section, path = _facet_location(candidate_scope, candidate_page_number, facet_name)
        entry = SourceObservationEntry(
            reference_kind="facet_collection",
            scope_kind=candidate_scope,
            page_number=candidate_page_number,
            family=facet_name,
            facet_name=facet_name,
            evidence_locations=(
                EvidenceLocation(section=section, path=path, role="identity"),
            ),
        )
        if entry.identity_key in entries:
            raise ValueError(f"duplicate raw-facet collection identity: {entry.identity_key}")
        entries[entry.identity_key] = entry


def reconcile_source_observation_index(
    archive: CaptureArchive, index: SourceObservationIndex
) -> InventoryReconciliationResult:
    """Verify a complete archive-derived index and emit the narrow P2 result."""
    SourceObservationResolver().verify_index(archive, index)
    return InventoryReconciliationResult(
        archive_id=index.archive_id,
        index_sha256=index.index_sha256,
        verified_entry_count=len(index.entries),
        coverage=index.coverage,
        findings=index.findings,
    )


def _location_sort_key(location: EvidenceLocation) -> tuple[str, str, str]:
    return (location.section, location.path, location.role)
