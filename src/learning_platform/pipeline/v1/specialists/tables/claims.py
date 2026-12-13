"""P3 material claims for table candidate and cell-ownership decisions."""
from __future__ import annotations

import hashlib
from uuid import UUID, uuid5

from learning_platform.models.v1.document import CanonicalDocument
from learning_platform.pipeline.v1.capture.archive import CaptureArchive
from learning_platform.pipeline.v1.contracts.claim_contracts import (
    ClaimAssessment,
    ClaimEvidenceReference,
    ClaimMethod,
    ClaimObjectValue,
    ClaimOutputReference,
    ClaimPayload,
    ClaimScope,
    ClaimSet,
    EvidenceClass,
    EvidenceCorrelationGroup,
    MaterialClaim,
    claim_value_from_python,
)
from learning_platform.pipeline.v1.integrity import (
    ClaimEvidenceIndex,
    build_claim_evidence_index,
    source_observation_id,
)
from learning_platform.pipeline.v1.inventory.source_observation_index import (
    SourceObservationEntry,
    SourceObservationIndex,
)
from learning_platform.pipeline.v1.specialists.tables.contracts import TablePageResult

_NAMESPACE = UUID("8b4b0c90-2f86-5b32-9c76-4cb1cbca82a4")


def _claim_id(kind: str, *parts: str) -> UUID:
    digest = hashlib.sha256("\\x1f".join(parts).encode("utf-8")).hexdigest()
    return uuid5(_NAMESPACE, f"p4-table-claims-v1:{kind}:{digest}")


def _lineage(document: CanonicalDocument, output_id: str) -> tuple[str, ...]:
    nodes = {str(item.id): item for item in document.nodes}
    node = nodes.get(output_id)
    if node is None:
        raise ValueError(f"claim output {output_id} is absent from CanonicalDocument B")
    result: list[str] = []
    parent_id = node.parent_id
    while parent_id is not None:
        parent = str(parent_id)
        if parent in result:
            raise ValueError("canonical parent lineage contains a cycle")
        result.append(parent)
        parent_node = nodes.get(parent)
        if parent_node is None:
            raise ValueError(f"claim output {output_id} has a dangling parent {parent}")
        parent_id = parent_node.parent_id
    if not result:
        raise ValueError("table P3 claims must reference a non-root output with parent lineage")
    return tuple(result)


def _source_entry(
    source_index: SourceObservationIndex,
    source_id: str,
) -> SourceObservationEntry:
    matches = [
        item for item in source_index.entries
        if item.reference_kind == "source_address"
        and item.source_address is not None
        and item.source_address.stable_id == source_id
    ]
    if len(matches) != 1:
        raise ValueError(f"P2 must resolve exactly one source-address entry for {source_id}")
    return matches[0]


def _evidence(
    archive: CaptureArchive,
    entry: SourceObservationEntry,
    reference_id: str,
    independence_group_id: str,
    evidence_class: EvidenceClass = "direct_source_observation",
) -> ClaimEvidenceReference:
    return ClaimEvidenceReference(
        reference_id=reference_id,
        source_kind="archive_observation",
        evidence_class=evidence_class,
        independence_group_id=independence_group_id,
        source_observation_id=source_observation_id(archive.archive_id, entry),
    )


def build_table_claims(
    *,
    archive: CaptureArchive,
    source_index: SourceObservationIndex,
    page_result: TablePageResult,
    working_document: CanonicalDocument,
) -> tuple[ClaimSet, ClaimEvidenceIndex]:
    """Build and bind tentative P3 claims for every table decision made in this slice."""
    page_group = f"table-page:{archive.archive_id}:{page_result.page_number}"
    table_collection_entry = next((
        item for item in source_index.entries
        if item.reference_kind == "facet_collection"
        and item.facet_name == "tables"
        and item.page_number == page_result.page_number
        and page_result.attempt_collection_id == ":".join(item.identity_key)
    ), None)
    claims: list[MaterialClaim] = []
    nodes = {str(item.id): item for item in working_document.nodes}
    dispositions = {item.source_id: item for item in page_result.source_dispositions}

    for alternative in page_result.alternatives:
        evidence: list[ClaimEvidenceReference] = []
        if table_collection_entry is not None:
            evidence.append(_evidence(
                archive, table_collection_entry,
                f"p4:table:{alternative.candidate_id}:native-attempt-collection",
                page_group,
                evidence_class="derived_observation",
            ))
        edge_source_ids = {
            source_id
            for edge in alternative.region.edge_support
            for source_id in edge.source_ids
        }
        alignment_source_ids = set(alternative.region.alignment_source_ids)
        for source_id in sorted(edge_source_ids | alignment_source_ids):
            entry = _source_entry(source_index, source_id)
            evidence.append(_evidence(
                archive, entry,
                f"p4:table:{alternative.candidate_id}:region:{source_id}",
                page_group,
            ))
        if not evidence:
            # No item-level identity or collection evidence means no material claim.
            continue
        evidence_ids = tuple(item.reference_id for item in evidence)
        selected = alternative.candidate_id in page_result.selected_candidate_ids
        candidate_outputs: list[ClaimOutputReference] = []
        if selected:
            table_root = next((
                item for item in working_document.nodes
                if item.type.value == "table"
                and getattr(item.payload, "candidate_id", None) == alternative.candidate_id
            ), None)
            if table_root is not None:
                candidate_outputs.extend(
                    ClaimOutputReference(
                        output_id=str(item.id),
                        parent_lineage=_lineage(working_document, str(item.id)),
                    )
                    for item in working_document.nodes
                    if item.type.value == "table_cell"
                    and _lineage(working_document, str(item.id))[-1] == str(table_root.id)
                )
        configuration = claim_value_from_python({
            "rule_version": "1.0",
            "promotion_policy": "explicit caller adjudication only",
            "attempt_id": alternative.attempt_id,
            "attempt_family": alternative.attempt_family,
            "row_count": alternative.row_count,
            "column_count": alternative.column_count,
            "slot_count": sum(len(row) for row in alternative.rows),
            "edge_support": [
                item.model_dump(mode="json") for item in alternative.region.edge_support
            ],
            "text_alignment_source_ids": list(alternative.region.alignment_source_ids),
            "local_rotation_degrees": alternative.region.local_rotation_degrees,
        })
        if not isinstance(configuration, ClaimObjectValue):
            raise TypeError("table candidate claim configuration must be an object")
        claims.append(MaterialClaim(
            claim_id=_claim_id(
                "candidate", archive.archive_id, str(page_result.page_number),
                alternative.candidate_id, "accepted" if selected else "unselected",
            ),
            claim_type="table_candidate_topology",
            owner="p4.table_reconstruction",
            scope=ClaimScope(
                scope_kind="page",
                document_id=f"sha256:{archive.manifest.source_identity.sha256}",
                page_number=page_result.page_number,
            ),
            payload=ClaimPayload(
                subject=claim_value_from_python({
                    "candidate_id": alternative.candidate_id,
                    "attempt_id": alternative.attempt_id,
                    "component_id": alternative.region.component_id,
                }),
                predicate="table_candidate_topology_adjudication",
                object=claim_value_from_python({
                    "decision": "accepted" if selected else "preserved_as_alternative",
                    "logical_table_groups": [
                        group.logical_table_id
                        for group in page_result.logical_groups
                        if alternative.candidate_id in group.candidate_ids
                    ],
                }),
            ),
            supporting_evidence=tuple(evidence),
            evidence_correlation_groups=(EvidenceCorrelationGroup(
                group_id=page_group,
                basis="same_layout_analysis",
                evidence_reference_ids=evidence_ids,
            ),),
            method=ClaimMethod.from_configuration(
                method_id="p4.table.candidate_topology",
                algorithm="pymupdf-native-attempt-plus-explicit-adjudication",
                version="1.0",
                configuration=configuration,
            ),
            assessment=ClaimAssessment(
                level="TENTATIVE" if selected else "UNRESOLVED",
                rationale=(
                    "Native topology is retained as a qualified candidate and was explicitly "
                    "selected by the caller; the claim does not establish semantic correctness."
                    if selected else
                    "Native topology remains an unselected alternative and is not promoted."
                ),
            ),
            disposition="accepted_with_qualification" if selected else "review_required",
            canonical_outputs=tuple(candidate_outputs),
        ))

        if not selected:
            continue
        for assignment in alternative.content_assignments:
            if assignment.status == "outside_region":
                continue
            source_entry = _source_entry(source_index, assignment.source_id)
            assignment_evidence = [
                _evidence(
                    archive, source_entry,
                    f"p4:table:{alternative.candidate_id}:content:{assignment.source_id}",
                    page_group,
                )
            ]
            if table_collection_entry is not None:
                assignment_evidence.append(_evidence(
                    archive, table_collection_entry,
                    f"p4:table:{alternative.candidate_id}:content-attempt:{assignment.source_id}",
                    page_group,
                    evidence_class="derived_observation",
                ))
            disposition = dispositions.get(assignment.source_id)
            output_refs = tuple(
                ClaimOutputReference(
                    output_id=target_id,
                    parent_lineage=_lineage(working_document, target_id),
                )
                for target_id in (disposition.canonical_target_ids if disposition else ())
                if target_id in nodes and nodes[target_id].parent_id is not None
            )
            assigned = (
                assignment.status == "assigned"
                and disposition is not None
                and disposition.disposition == "represented"
            )
            config = claim_value_from_python({
                "rule_version": "1.0",
                "assignment_status": assignment.status,
                "candidate_cell_slot_ids": list(assignment.candidate_cell_slot_ids),
                "selected_cell_slot_id": assignment.cell_slot_id,
                "evidence": list(assignment.evidence),
            })
            if not isinstance(config, ClaimObjectValue):
                raise TypeError("table content claim configuration must be an object")
            ref_ids = tuple(item.reference_id for item in assignment_evidence)
            claims.append(MaterialClaim(
                claim_id=_claim_id(
                    "content", archive.archive_id, str(page_result.page_number),
                    alternative.candidate_id, assignment.source_id,
                ),
                claim_type="table_cell_content_ownership",
                owner="p4.table_reconstruction",
                scope=ClaimScope(
                    scope_kind="page",
                    document_id=f"sha256:{archive.manifest.source_identity.sha256}",
                    page_number=page_result.page_number,
                ),
                payload=ClaimPayload(
                    subject=claim_value_from_python({
                        "source_observation_id": assignment.source_id,
                        "source_kind": assignment.source_kind,
                    }),
                    predicate="table_cell_content_assignment",
                    object=claim_value_from_python({
                        "status": assignment.status,
                        "cell_slot_id": assignment.cell_slot_id,
                        "candidate_cell_slot_ids": list(assignment.candidate_cell_slot_ids),
                    }),
                ),
                supporting_evidence=tuple(assignment_evidence),
                evidence_correlation_groups=(EvidenceCorrelationGroup(
                    group_id=page_group,
                    basis="same_layout_analysis",
                    evidence_reference_ids=ref_ids,
                ),),
                method=ClaimMethod.from_configuration(
                    method_id="p4.table.cell_content_assignment",
                    algorithm="source-bounds-containment-with-overlap-abstention",
                    version="1.0",
                    configuration=config,
                ),
                assessment=ClaimAssessment(
                    level="TENTATIVE" if assigned else "UNRESOLVED",
                    rationale=(
                        "Source bounds are fully contained by exactly one accepted native cell."
                        if assigned else
                        "Source-to-cell ownership remains unresolved; no content is silently assigned."
                    ),
                ),
                disposition="accepted_with_qualification" if assigned else "review_required",
                canonical_outputs=output_refs,
            ))

    claim_set = ClaimSet(
        claims=tuple(sorted(claims, key=lambda item: str(item.claim_id)))
    )
    evidence_index = build_claim_evidence_index(archive, source_index, claim_set)
    evidence_index.verify_binding(archive, source_index)
    return claim_set, evidence_index
