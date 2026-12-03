"""Assemble revisioned semantic Books from canonical source evidence."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field, replace
from io import BytesIO
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from learning_platform.models.book import (
    AssetReferenceStatus,
    BookAssetReference,
    BookCandidateDecision,
    BookConceptEndpoint,
    BookContentBlock,
    BookContentReference,
    BookContentRelationship,
    BookContentRelationshipStatus,
    BookContentRelationshipType,
    BookFigureContent,
    BookLearningUnitMapping,
    BookRevision,
    BookRevisionManifest,
    BookSemanticEvidenceClaim,
    BookSemanticRelationship,
    BookSemanticRelationshipEvidence,
    BookSemanticRelationshipStatus,
    BookSemanticRelationshipType,
    BookSemanticTarget,
    BookSemanticTargetKind,
    BookSourceAliasInput,
    BookSourceDisposition,
    BookSourceLocation,
    BookSourceProvenance,
    BookStructuralCandidate,
    BookStructureNode,
    BookStructureType,
    BookValidationReport,
    BookValidationStatus,
    CandidateEvidence,
    ConceptPrerequisiteEvidenceClaim,
    CoversConceptEvidenceClaim,
    DiagnosticSeverity,
    EvidenceGrade,
    LearningMappingEvidence,
    LearningMappingMethod,
    LearningMappingStatus,
    LearningUnitMappingInput,
    LearningUnitPrerequisiteEvidenceClaim,
    SourceDispositionType,
    SupportsObjectiveEvidenceClaim,
    UnknownBookContent,
    ValidationDiagnostic,
    WorkedExampleContent,
    is_book_caption_content,
    sanitize_book_asset_locators,
    semantic_relationship_binding_digest,
    semantic_relationship_digest,
    semantic_relationship_edge_key,
)
from learning_platform.models.concept import (
    ConceptMap,
    ConceptVersionBinding,
    RelationType,
    concept_version_digest,
)
from learning_platform.models.document import (
    Callout,
    CanonicalDocument,
    CodeBlock,
    Definition,
    DocumentNode,
    Equation,
    Exercise,
    Figure,
    FormAreaBlock,
    Heading,
    HeadingLevel,
    Link,
    ListBlock,
    Note,
    Paragraph,
    Question,
    Reference,
    TableBlock,
    UnknownDocumentContent,
)
from learning_platform.models.document import TextItem as CanonicalTextItem
from learning_platform.models.document import (
    WorkedExample as CanonicalWorkedExample,
)
from learning_platform.models.learning_unit import LearningUnit
from learning_platform.models.source_snapshot import (
    book_source_digest,
    canonical_source_snapshot_digest_for_document,
)
from learning_platform.services.study_plan_eligibility import select_plan_eligible_units

_NON_CONTENT_TYPES = frozenset({"page_break", "page_header", "page_footer", "table_of_contents"})
_SUPPORTED_CONTENT_TYPES = (
    Paragraph,
    CanonicalTextItem,
    Heading,
    Definition,
    Note,
    Callout,
    Reference,
    Exercise,
    CanonicalWorkedExample,
    Question,
    TableBlock,
    Equation,
    CodeBlock,
    ListBlock,
    FormAreaBlock,
    Link,
)
_LEARNING_UNIT_REFERENCE_FIELDS = (
    "content_references",
    "definitions",
    "examples",
    "figures",
    "tables",
    "equations",
    "exercises",
)
_LEADING_NUMBER_RE = re.compile(r"^\s*(\d+(?:\.\d+)*)\s*(?:[.):\-]|\s)")
_SPACE_RE = re.compile(r"\s+")
_KEYWORD_TYPES: tuple[tuple[re.Pattern[str], BookStructureType], ...] = (
    (re.compile(r"^(?:part)\b", re.IGNORECASE), BookStructureType.PART),
    (re.compile(r"^(?:chapter|unit|module)\b", re.IGNORECASE), BookStructureType.CHAPTER),
    (re.compile(r"^(?:appendix|appendices)\b", re.IGNORECASE), BookStructureType.APPENDIX),
    (re.compile(r"^(?:lesson|section)\b", re.IGNORECASE), BookStructureType.SECTION),
    (re.compile(r"^(?:topic|lab)\b", re.IGNORECASE), BookStructureType.TOPIC),
    (
        re.compile(r"^(?:review|review questions|review exercises)\b", re.IGNORECASE),
        BookStructureType.REVIEW_SECTION,
    ),
    (
        re.compile(r"^(?:preface|foreword|acknowledgments?)\b", re.IGNORECASE),
        BookStructureType.FRONT_MATTER,
    ),
    (
        re.compile(r"^(?:references|bibliography|index|glossary)\b", re.IGNORECASE),
        BookStructureType.BACK_MATTER,
    ),
)
_TYPE_DEPTH = {
    BookStructureType.FRONT_MATTER: 1,
    BookStructureType.BACK_MATTER: 1,
    BookStructureType.APPENDIX: 1,
    BookStructureType.CHAPTER: 1,
    BookStructureType.REVIEW_SECTION: 2,
    BookStructureType.SECTION: 2,
    BookStructureType.SUBSECTION: 3,
    BookStructureType.TOPIC: 4,
}


@dataclass
class _StructureDraft:
    stable_key: str
    type: BookStructureType
    title: str
    order: int
    parent: _StructureDraft | None
    source_node_ids: list[UUID] = field(default_factory=list)
    children: list[_StructureDraft] = field(default_factory=list)
    content_keys: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    id: UUID | None = None


@dataclass(frozen=True)
class _HeadingAnalysis:
    structure_type: BookStructureType
    depth: int | None
    decision: BookCandidateDecision
    confidence: float
    reliable_level: int | None
    distinctive_layout: bool
    exact_toc_anchor: bool
    consistent_numbering: bool
    numbering: list[CandidateEvidence]
    toc: list[CandidateEvidence]
    layout: list[CandidateEvidence]
    conflicts: list[str]
    context: list[str]


@dataclass(frozen=True)
class _HeadingPlan:
    node: DocumentNode
    candidate_key: str
    analysis: _HeadingAnalysis
    parent_structure_key: str
    semantic_structure_key: str | None


@dataclass(frozen=True)
class _SourceDispositionPlan:
    source_node_id: UUID
    disposition: SourceDispositionType
    reason: str | None = None
    alias_target_source_node_id: UUID | None = None


class BookAssembler:
    """Build a revision from canonical hierarchy, content, and extraction evidence."""

    def assemble(
        self,
        units: list[LearningUnit],
        document: CanonicalDocument,
        *,
        revision_number: int = 1,
        configuration: dict[str, Any] | None = None,
        domain_schema_version: str = "3",
        structural_analyzer_version: str = "1",
        assembler_version: str = "4",
        mapping_version: str = "1",
        normalization_version: str = "1",
        content_transformation_version: str = "2",
        source_aliases: list[BookSourceAliasInput | dict[str, Any]] | None = None,
        verified_asset_source_node_ids: set[UUID] | None = None,
        source_snapshot_id: UUID | None = None,
        source_provenance: BookSourceProvenance | None = None,
        concept_map: ConceptMap | None = None,
        concept_version_bindings: dict[UUID, ConceptVersionBinding] | None = None,
        processing_run_id: UUID | None = None,
        _relationship_digests: tuple[str, str] | None = None,
    ) -> BookRevision:
        """Assemble a deterministic BookRevision without evaluating learning readiness.

        ``source_aliases`` is an explicit, evidence-bearing inventory input. Alias
        relationships are never inferred from matching content or source metadata.
        ``verified_asset_source_node_ids`` is populated only from the exact persisted
        source snapshot whose image rows were hydrated for this assembly.
        ``concept_version_bindings`` must come from the same exact ProcessingRun as
        ``concept_map``; semantic IDs alone never authorize a resolved Concept edge.
        """
        if revision_number < 1:
            raise ValueError("revision_number must be positive")

        if source_provenance is None:
            if processing_run_id is not None or source_snapshot_id is not None:
                raise ValueError(
                    "ProcessingRun and source snapshot IDs require exact source provenance"
                )
        else:
            if source_provenance.source_document_id != document.id:
                raise ValueError("source snapshot provenance belongs to another document")
            if processing_run_id is not None and (
                processing_run_id != source_provenance.processing_run_id
            ):
                raise ValueError("source snapshot provenance does not match the ProcessingRun")
            if source_snapshot_id is not None and (
                source_snapshot_id != source_provenance.source_snapshot_id
            ):
                raise ValueError("source snapshot provenance does not match the supplied snapshot")
            actual_snapshot_digest = canonical_source_snapshot_digest_for_document(
                document,
                source_type=source_provenance.source_type,
            )
            if actual_snapshot_digest != source_provenance.source_snapshot_digest.lower():
                raise ValueError("canonical document content does not match its source snapshot")
            processing_run_id = source_provenance.processing_run_id
            source_snapshot_id = source_provenance.source_snapshot_id

        source_occurrences = self._source_occurrences(document)
        nodes = self._ordered_nodes(document, source_occurrences)
        canonical_child_edges = self._canonical_child_edges(source_occurrences)
        canonical_children_by_parent: dict[UUID, list[UUID]] = {}
        for parent_source_id, child_source_id, child_order in canonical_child_edges:
            children = canonical_children_by_parent.setdefault(parent_source_id, [])
            if len(children) != child_order:
                raise ValueError(
                    "canonical child edge orders must be contiguous and deterministic"
                )
            children.append(child_source_id)
        verified_asset_ids = set(verified_asset_source_node_ids or ())
        if not nodes:
            raise ValueError("Book assembly requires at least one canonical source node")
        alias_by_source = self._validate_source_alias_inputs(
            source_occurrences,
            source_aliases or [],
        )
        alias_inventory_payload = [
            alias_by_source[source_id].model_dump(mode="json")
            for source_id in sorted(alias_by_source, key=str)
        ]
        alias_source_ids = set(alias_by_source)

        source_digest = self._source_digest(document, nodes)
        mapping_inventory = self._learning_unit_mapping_inventory(units)
        mapping_inventory_payload = [item.model_dump(mode="json") for item in mapping_inventory]
        mapping_digest = self._sha256(mapping_inventory_payload)
        eligible_units, _ = select_plan_eligible_units(
            units,
            unit_type=lambda unit: unit.unit_type.value,
            content_bearing=lambda unit: bool(self._unit_source_ids(unit)),
            children=lambda unit: unit.children_ids,
        )
        eligible_unit_ids = sorted((unit.id for unit in eligible_units), key=str)
        extraction = document.metadata.extraction
        archive_id = extraction.archive_id if extraction and extraction.archive_id else ""
        archive_id = archive_id or f"unbound:{source_digest}"
        if (
            source_provenance is not None
            and source_provenance.source_archive_id is not None
            and archive_id != source_provenance.source_archive_id
        ):
            raise ValueError("canonical document archive does not match its source snapshot")
        asset_inventory_payload = [
            {
                "page": node.page,
                "sequence": node.seq,
                "asset_id": asset_id,
                "content_sha256": content_sha256,
                "status": status.value,
            }
            for node in nodes
            if isinstance(node.content, Figure)
            for asset_id, content_sha256, status in [
                self._asset_reference_values(node, verified_asset_ids, source_snapshot_id)
            ]
        ]
        effective_configuration = configuration or {}
        configuration_digest = self._sha256(effective_configuration)
        version_values = {
            "domain_schema_version": domain_schema_version,
            "structural_analyzer_version": structural_analyzer_version,
            "assembler_version": assembler_version,
            "mapping_version": mapping_version,
            "normalization_version": normalization_version,
            "content_transformation_version": content_transformation_version,
        }
        semantic_version = 2 if source_provenance is not None else 1
        fingerprint_relationship_digests = _relationship_digests or (
            semantic_relationship_digest([], schema_version=semantic_version),
            semantic_relationship_binding_digest([]),
        )
        fingerprint_payload = {
            "source_document_id": str(document.id),
            "source_digest": source_digest,
            "source_archive_id": archive_id,
            "learning_unit_mapping_digest": mapping_digest,
            "learning_unit_mapping_inventory": mapping_inventory_payload,
            "eligible_learning_unit_ids": [str(unit_id) for unit_id in eligible_unit_ids],
            "semantic_relationship_version": semantic_version,
            "semantic_relationship_digest": fingerprint_relationship_digests[0],
            "semantic_relationship_binding_digest": fingerprint_relationship_digests[1],
            **version_values,
            "configuration_digest": configuration_digest,
        }
        if source_provenance is not None:
            fingerprint_payload["source_provenance"] = {
                "version": 1,
                "source_document_id": str(source_provenance.source_document_id),
                "processing_run_id": str(source_provenance.processing_run_id),
                "source_snapshot_id": str(source_provenance.source_snapshot_id),
                "source_snapshot_digest": source_provenance.source_snapshot_digest.lower(),
            }
        if alias_inventory_payload:
            fingerprint_payload["source_alias_inventory"] = alias_inventory_payload
        if asset_inventory_payload:
            fingerprint_payload["asset_inventory"] = asset_inventory_payload
        fingerprint = self._sha256(fingerprint_payload)
        revision_id = self._uuid("revision", fingerprint)
        book_id = self._uuid("book", document.id)
        root_key = self._stable_key("structure", document.id, "book", [], "root")
        toc_nodes = [
            node for node in nodes if getattr(node.content, "type", "") == "table_of_contents"
        ]
        toc_matches = self._toc_matches(toc_nodes)
        all_heading_nodes = [node for node in nodes if isinstance(node.content, Heading)]
        heading_nodes = [node for node in all_heading_nodes if node.id not in alias_source_ids]
        heading_ids = {node.id for node in all_heading_nodes}
        heading_titles = {
            self._normalize(node.content.text.plain_text) for node in all_heading_nodes
        }
        heading_plans = self._plan_heading_candidates(
            document.id, root_key, heading_nodes, toc_matches, nodes
        )
        owner_by_source, disposition_plans, residual_by_page = self._preflight_source_inventory(
            nodes, heading_plans, alias_by_source
        )
        disposition_plan_by_source = {plan.source_node_id: plan for plan in disposition_plans}
        for alias in alias_by_source.values():
            target_plan = disposition_plan_by_source[alias.canonical_source_node_id]
            if target_plan.disposition not in {
                SourceDispositionType.INCLUDED,
                SourceDispositionType.UNSUPPORTED_PRESERVED,
            }:
                raise ValueError("source alias target must be included or unsupported-preserved")
        unowned_ids = {
            plan.source_node_id
            for plan in disposition_plans
            if plan.disposition
            in {
                SourceDispositionType.UNRESOLVED,
                SourceDispositionType.UNSUPPORTED_PRESERVED,
            }
        }
        residual_source_ids = set(unowned_ids)
        fallback_key = (
            self._stable_key(
                "structure",
                document.id,
                BookStructureType.UNSTRUCTURED_CONTENT.value,
                [],
                root_key,
            )
            if residual_source_ids
            else None
        )
        page_bucket_keys = {
            page: self._stable_key(
                "structure",
                document.id,
                BookStructureType.UNSTRUCTURED_CONTENT.value,
                [node.id for node in page_nodes],
                fallback_key or root_key,
            )
            for page, page_nodes in sorted(residual_by_page.items())
        }
        structural_candidates = [
            self._heading_candidate(revision_id, plan, page_bucket_keys) for plan in heading_plans
        ]
        page_candidate_keys: dict[int, str] = {}
        for page, page_nodes in sorted(residual_by_page.items()):
            candidate_key = self._stable_key(
                "candidate",
                document.id,
                "page_presentation_fallback",
                [node.id for node in page_nodes],
                str(page),
            )
            page_candidate_keys[page] = candidate_key
            candidate_id = self._revision_uuid("candidate", revision_id, candidate_key)
            structural_candidates.append(
                BookStructuralCandidate(
                    id=candidate_id,
                    candidate_key=candidate_key,
                    proposed_type=BookStructureType.UNSTRUCTURED_CONTENT,
                    source_node_ids=[node.id for node in page_nodes],
                    heading_text=f"Page {page} presentation group",
                    layout_evidence=[
                        CandidateEvidence(
                            kind="page_based_inferred_presentation",
                            description=(
                                "Source nodes are grouped by page for presentation only; "
                                "page grouping is not semantic ownership."
                            ),
                            source_node_ids=[node.id for node in page_nodes],
                            grade=EvidenceGrade.LOW,
                            details={
                                "page_number": page,
                                "semantic_ownership": False,
                                "readiness_eligible": False,
                                "source_node_ids": [str(node.id) for node in page_nodes],
                            },
                        )
                    ],
                    confidence=0.25,
                    decision=BookCandidateDecision.INFERRED,
                    resolved_structure_key=page_bucket_keys[page],
                )
            )

        root = _StructureDraft(
            stable_key=root_key,
            type=BookStructureType.BOOK,
            title=document.title or document.metadata.title or "",
            order=0,
            parent=None,
            id=self._revision_uuid("structure", revision_id, root_key),
        )
        content_blocks: list[BookContentBlock] = []
        dispositions: list[BookSourceDisposition] = []
        current_structure = root
        structure_order: dict[str, int] = {}
        content_by_source: dict[UUID, BookContentBlock] = {}
        structure_by_key: dict[str, _StructureDraft] = {root_key: root}
        fallback_draft: _StructureDraft | None = None
        page_drafts: dict[int, _StructureDraft] = {}

        def create_unstructured_content(page: int) -> _StructureDraft:
            nonlocal fallback_draft
            if fallback_draft is None:
                assert fallback_key is not None
                order = structure_order.get(root_key, 0)
                structure_order[root_key] = order + 1
                fallback_draft = _StructureDraft(
                    stable_key=fallback_key,
                    type=BookStructureType.UNSTRUCTURED_CONTENT,
                    title="Unstructured content",
                    order=order,
                    parent=root,
                    metadata={
                        "inference": "page-based inferred presentation only",
                        "presentation_only": True,
                        "page_based_inferred_presentation": True,
                        "semantic_ownership": False,
                        "readiness_eligible": False,
                        "page_buckets": [],
                        "page_candidate_keys": [],
                        "unresolved_candidate_keys": [],
                        "unresolved_heading_source_node_ids": [],
                    },
                    id=self._revision_uuid("structure", revision_id, fallback_key),
                )
                root.children.append(fallback_draft)
                structure_by_key[fallback_key] = fallback_draft
            if page in page_drafts:
                return fallback_draft
            stable_key = page_bucket_keys[page]
            order = structure_order.get(fallback_key, 0)
            structure_order[fallback_key] = order + 1
            draft = _StructureDraft(
                stable_key=stable_key,
                type=BookStructureType.UNSTRUCTURED_CONTENT,
                title=f"Page {page} presentation",
                order=order,
                parent=fallback_draft,
                metadata={
                    "inference": "page-based inferred presentation only",
                    "presentation_only": True,
                    "presentation_basis": "source_page_grouping",
                    "source_page": page,
                    "source_node_ids": [str(node.id) for node in residual_by_page[page]],
                    "semantic_ownership": False,
                    "readiness_eligible": False,
                    "page_candidate_key": page_candidate_keys[page],
                    "content_block_keys": [],
                },
                id=self._revision_uuid("structure", revision_id, stable_key),
            )
            fallback_draft.children.append(draft)
            page_drafts[page] = draft
            structure_by_key[stable_key] = draft
            fallback_draft.metadata["page_buckets"].append(stable_key)
            fallback_draft.metadata["page_candidate_keys"].append(page_candidate_keys[page])
            return fallback_draft

        for node in nodes:
            if node.id in alias_source_ids:
                continue
            content_type = getattr(node.content, "type", "")
            if content_type in _NON_CONTENT_TYPES:
                continue

            if isinstance(node.content, Heading):
                heading_plan = next(plan for plan in heading_plans if plan.node.id == node.id)
                analysis = heading_plan.analysis
                title = node.content.text.plain_text.strip()
                if analysis.decision == BookCandidateDecision.ACCEPTED:
                    parent = structure_by_key[heading_plan.parent_structure_key]
                    stable_key = heading_plan.semantic_structure_key
                    assert stable_key is not None
                    order = structure_order.get(parent.stable_key, 0)
                    structure_order[parent.stable_key] = order + 1
                    draft = _StructureDraft(
                        stable_key=stable_key,
                        type=analysis.structure_type,
                        title=title,
                        order=order,
                        parent=parent,
                        source_node_ids=[node.id],
                        id=self._revision_uuid("structure", revision_id, stable_key),
                        metadata={
                            "source_page": node.page,
                            "number": node.content.number,
                            "candidate_decision": analysis.decision.value,
                        },
                    )
                    if (
                        analysis.structure_type != BookStructureType.PART
                        and analysis.reliable_level is not None
                    ):
                        draft.metadata["heading_level"] = analysis.reliable_level
                    parent.children.append(draft)
                    structure_by_key[stable_key] = draft
                    if analysis.structure_type == BookStructureType.PART:
                        continue

            owner_key = owner_by_source.get(node.id)
            if owner_key is not None:
                current_structure = structure_by_key[owner_key]
            else:
                current_structure = create_unstructured_content(node.page)
                if isinstance(node.content, Heading):
                    heading_plan = next(plan for plan in heading_plans if plan.node.id == node.id)
                    candidate_keys = current_structure.metadata["unresolved_candidate_keys"]
                    if heading_plan.candidate_key not in candidate_keys:
                        candidate_keys.append(heading_plan.candidate_key)
                    current_structure.metadata["unresolved_heading_source_node_ids"].append(
                        str(node.id)
                    )

            payload, unsupported = self._content_payload(
                node,
                verified_asset_source_node_ids=verified_asset_ids,
                source_snapshot_id=source_snapshot_id,
            )
            block_key = self._stable_key(
                "content",
                document.id,
                content_type or "unknown",
                [node.id],
                current_structure.stable_key,
            )
            block = BookContentBlock(
                id=self._revision_uuid("content", revision_id, block_key),
                stable_key=block_key,
                payload=payload,
                source_node_ids=[node.id],
                source_locations=[
                    BookSourceLocation(source_node_id=node.id, location=node.source)
                ],
                transformation_lineage=["canonical_source_preserved"],
                metadata={
                    "canonical_child_node_ids": [
                        str(child_id) for child_id in canonical_children_by_parent.get(node.id, [])
                    ],
                    "source_page": node.page,
                    "source_sequence": node.seq,
                    "canonical_node_metadata": sanitize_book_asset_locators(node.metadata),
                },
            )
            content_blocks.append(block)
            content_by_source[node.id] = block
            current_structure.content_keys.append(block_key)
            if node.id in residual_source_ids and node.page in page_bucket_keys:
                page_draft = page_drafts[node.page]
                page_draft.metadata.setdefault("content_block_keys", []).append(block_key)

        source_node_by_id = {node.id: node for node in source_occurrences}
        unresolved_internal_references: list[tuple[str, UUID, UUID, str]] = []
        for node in source_occurrences:
            parent_block = content_by_source.get(node.id)
            if parent_block is None:
                continue
            for child_order, child_source_id in enumerate(
                canonical_children_by_parent.get(node.id, [])
            ):
                child_block = content_by_source.get(child_source_id)
                if child_block is None:
                    continue
                parent_block.relationships.append(
                    BookContentRelationship(
                        relation=BookContentRelationshipType.NESTED,
                        source_node_id=node.id,
                        target_source_node_id=child_source_id,
                        target_content_block_key=child_block.stable_key,
                        order=child_order,
                        status=BookContentRelationshipStatus.RESOLVED,
                        evidence="canonical DocumentNode parent-child relationship",
                    )
                )
            if isinstance(node.content, ListBlock) and node.content.continues_from_node_id:
                continuation_source_id = node.content.continues_from_node_id
                continuation_block = content_by_source.get(continuation_source_id)
                parent_block.relationships.append(
                    BookContentRelationship(
                        relation=BookContentRelationshipType.CONTINUATION,
                        source_node_id=node.id,
                        target_source_node_id=continuation_source_id,
                        target_content_block_key=(
                            continuation_block.stable_key if continuation_block else None
                        ),
                        order=0,
                        status=(
                            BookContentRelationshipStatus.RESOLVED
                            if continuation_block is not None
                            else BookContentRelationshipStatus.UNRESOLVED
                        ),
                        evidence="explicit canonical ListBlock.continues_from_node_id",
                    )
                )
            if isinstance(node.content, Figure) and node.content.caption_node_id is not None:
                caption_source_id = node.content.caption_node_id
                caption_block = content_by_source.get(caption_source_id)
                if caption_block is not None and not is_book_caption_content(
                    caption_block.payload
                ):
                    caption_block = None
                parent_block.relationships.append(
                    BookContentRelationship(
                        relation=BookContentRelationshipType.CAPTION,
                        source_node_id=node.id,
                        target_source_node_id=caption_source_id,
                        target_content_block_key=(
                            caption_block.stable_key if caption_block else None
                        ),
                        order=0,
                        status=(
                            BookContentRelationshipStatus.RESOLVED
                            if caption_block is not None
                            else BookContentRelationshipStatus.UNRESOLVED
                        ),
                        evidence="explicit canonical Figure.caption_node_id",
                    )
                )
            target_source_id = (
                node.content.target_id if isinstance(node.content, (Reference, Link)) else None
            )
            target_source_node = source_node_by_id.get(target_source_id)
            if target_source_id is not None and target_source_node is None:
                unresolved_internal_references.append(
                    (
                        parent_block.stable_key,
                        node.id,
                        target_source_id,
                        node.content.type,
                    )
                )
            elif (
                target_source_id is not None
                and target_source_node is not None
                and isinstance(target_source_node.content, Figure)
            ):
                target_block = content_by_source.get(target_source_id)
                parent_block.relationships.append(
                    BookContentRelationship(
                        relation=BookContentRelationshipType.FIGURE_REFERENCE,
                        source_node_id=node.id,
                        target_source_node_id=target_source_id,
                        target_content_block_key=(
                            target_block.stable_key if target_block else None
                        ),
                        order=0,
                        status=(
                            BookContentRelationshipStatus.RESOLVED
                            if target_block is not None
                            else BookContentRelationshipStatus.UNRESOLVED
                        ),
                        evidence=f"explicit canonical {node.content.type}.target_id",
                    )
                )

        disposition_by_source = {item.source_node_id: item for item in disposition_plans}
        structure_keys = set(structure_by_key)
        for node in nodes:
            plan = disposition_by_source[node.id]
            owners = [owner_by_source[node.id]] if node.id in owner_by_source else []
            if any(owner not in structure_keys for owner in owners):
                raise ValueError("source disposition references an unknown planned owner")
            dispositions.append(
                self._disposition(
                    revision_id,
                    node,
                    plan.disposition,
                    owners=owners,
                    reason=plan.reason,
                    alias_target_source_node_id=plan.alias_target_source_node_id,
                )
            )

        for toc_node in toc_nodes:
            for entry_index, entry in enumerate(toc_node.content.entries):
                if entry.node_id in heading_ids or self._normalize(entry.label) in heading_titles:
                    continue
                proposed_type = (
                    self._type_for_depth(entry.indent_level + 1) or BookStructureType.SECTION
                )
                candidate_key = self._stable_key(
                    "candidate",
                    document.id,
                    "unmatched_toc_entry",
                    [toc_node.id],
                    str(entry_index),
                )
                candidate_id = self._revision_uuid("candidate", revision_id, candidate_key)
                conflict = "TOC entry has no matching canonical heading source node"
                structural_candidates.append(
                    BookStructuralCandidate(
                        id=candidate_id,
                        candidate_key=candidate_key,
                        proposed_type=proposed_type,
                        source_node_ids=[toc_node.id],
                        heading_text=entry.label,
                        toc_evidence=[
                            CandidateEvidence(
                                kind="unmatched_table_of_contents_entry",
                                description=f"TOC entry {entry.label!r} has no heading anchor.",
                                source_node_ids=[toc_node.id],
                                grade=EvidenceGrade.MEDIUM,
                                details={
                                    "page_number": entry.page_number,
                                    "indent_level": entry.indent_level,
                                    "node_id": str(entry.node_id) if entry.node_id else None,
                                },
                            )
                        ],
                        confidence=0.25,
                        conflicts=[conflict],
                        decision=BookCandidateDecision.UNRESOLVED,
                        findings=self._candidate_findings(revision_id, candidate_id, [conflict]),
                    )
                )

        structure_nodes = self._materialize_structure(root, revision_id)
        content_refs_by_structure: dict[str, list[BookContentReference]] = {}
        for draft in self._drafts(root):
            references = [
                BookContentReference(
                    id=self._revision_uuid(
                        "content-reference",
                        revision_id,
                        f"{draft.stable_key}:{key}",
                    ),
                    content_block_key=key,
                    order=order,
                )
                for order, key in enumerate(draft.content_keys)
            ]
            content_refs_by_structure[draft.stable_key] = references
        root_node = self._build_structure_node(root, content_refs_by_structure, revision_id)
        mappings = self._map_learning_units(
            units, nodes, content_by_source, structure_nodes, revision_id
        )
        semantic_relationships = self._build_semantic_relationships(
            units=units,
            nodes=nodes,
            content_blocks=content_blocks,
            structure_nodes=structure_nodes,
            mappings=mappings,
            eligible_learning_unit_ids=eligible_unit_ids,
            concept_map=concept_map,
            concept_version_bindings=concept_version_bindings or {},
            processing_run_id=processing_run_id,
            revision_id=revision_id,
        )
        actual_relationship_digests = (
            semantic_relationship_digest(semantic_relationships, schema_version=semantic_version),
            semantic_relationship_binding_digest(semantic_relationships),
        )
        if actual_relationship_digests != fingerprint_relationship_digests:
            if _relationship_digests is not None:
                raise ValueError(
                    "semantic relationship digests changed while finalizing the revision"
                )
            return self.assemble(
                units,
                document,
                revision_number=revision_number,
                configuration=configuration,
                domain_schema_version=domain_schema_version,
                structural_analyzer_version=structural_analyzer_version,
                assembler_version=assembler_version,
                mapping_version=mapping_version,
                normalization_version=normalization_version,
                content_transformation_version=content_transformation_version,
                source_aliases=source_aliases,
                verified_asset_source_node_ids=verified_asset_source_node_ids,
                source_snapshot_id=source_snapshot_id,
                source_provenance=source_provenance,
                concept_map=concept_map,
                concept_version_bindings=concept_version_bindings,
                processing_run_id=processing_run_id,
                _relationship_digests=actual_relationship_digests,
            )

        validation_report_id = self._revision_uuid("validation-report", revision_id, fingerprint)
        validation_report = self._reconcile_source_inventory(
            source_occurrences=source_occurrences,
            dispositions=dispositions,
            owner_by_source=owner_by_source,
            root=root_node,
            content_blocks=content_blocks,
            mappings=mappings,
            mapping_inventory=mapping_inventory,
            revision_id=revision_id,
            validation_report_id=validation_report_id,
        )
        unsupported_content_diagnostics = [
            ValidationDiagnostic(
                id=self._revision_uuid(
                    "unsupported-content-finding",
                    revision_id,
                    block.stable_key,
                ),
                code="UNKNOWN_CONTENT_UNSUPPORTED",
                severity=DiagnosticSeverity.WARNING,
                message="Canonical content is retained as an explicit unsupported payload.",
                entity_key=block.stable_key,
                details={
                    "original_type": block.payload.original_type,
                    "source_node_ids": [str(source_id) for source_id in block.source_node_ids],
                },
            )
            for block in content_blocks
            if isinstance(block.payload, UnknownBookContent)
        ]
        unresolved_internal_reference_diagnostics = [
            ValidationDiagnostic(
                id=self._revision_uuid(
                    "unresolved-internal-reference-finding",
                    revision_id,
                    f"{source_key}:{source_id}:{target_source_id}",
                ),
                code="CONTENT_REFERENCE_TARGET_UNRESOLVED",
                severity=DiagnosticSeverity.ERROR,
                message="An explicit Reference/Link target is absent from the source inventory.",
                entity_key=source_key,
                details={
                    "source_node_id": str(source_id),
                    "target_source_node_id": str(target_source_id),
                    "source_content_type": source_content_type,
                },
            )
            for source_key, source_id, target_source_id, source_content_type in unresolved_internal_references
        ]
        unresolved_relationship_diagnostics = [
            ValidationDiagnostic(
                id=self._revision_uuid(
                    "content-relationship-finding",
                    revision_id,
                    f"{block.stable_key}:{relationship.relation.value}:"
                    f"{relationship.source_node_id}:{relationship.target_source_node_id}",
                ),
                code="CONTENT_RELATIONSHIP_UNRESOLVED",
                severity=DiagnosticSeverity.ERROR,
                message="An explicit source content relationship has no preserved target block.",
                entity_key=block.stable_key,
                details={
                    "relation": relationship.relation.value,
                    "source_node_id": str(relationship.source_node_id),
                    "target_source_node_id": str(relationship.target_source_node_id),
                },
            )
            for block in content_blocks
            for relationship in block.relationships
            if relationship.status == BookContentRelationshipStatus.UNRESOLVED
        ]
        semantic_relationship_diagnostics: list[ValidationDiagnostic] = []
        for relationship in semantic_relationships:
            if (
                relationship.status == BookSemanticRelationshipStatus.ACCEPTED
                and not relationship.findings
            ):
                continue
            edge_key = semantic_relationship_edge_key(relationship)
            if relationship.findings:
                semantic_relationship_diagnostics.extend(
                    ValidationDiagnostic(
                        id=self._revision_uuid(
                            "semantic-relationship-report-finding",
                            revision_id,
                            f"{edge_key}:{finding.code}",
                        ),
                        code=finding.code,
                        severity=finding.severity,
                        message=finding.message,
                        entity_key=edge_key,
                        details=finding.details,
                    )
                    for finding in relationship.findings
                )
            else:
                semantic_relationship_diagnostics.append(
                    ValidationDiagnostic(
                        id=self._revision_uuid(
                            "semantic-relationship-report-finding",
                            revision_id,
                            f"{edge_key}:{relationship.status.value}",
                        ),
                        code=f"SEMANTIC_RELATIONSHIP_{relationship.status.value.upper()}",
                        severity=DiagnosticSeverity.WARNING,
                        message=(
                            "An inferred or unresolved semantic relationship is not an "
                            "authoritative downstream fact."
                        ),
                        entity_key=edge_key,
                        details={"relationship_type": relationship.type.value},
                    )
                )
        additional_diagnostics = [
            *unsupported_content_diagnostics,
            *unresolved_internal_reference_diagnostics,
            *unresolved_relationship_diagnostics,
            *semantic_relationship_diagnostics,
        ]
        if additional_diagnostics:
            report_status = validation_report.status
            if unresolved_relationship_diagnostics or unresolved_internal_reference_diagnostics:
                report_status = BookValidationStatus.INVALID
            elif (
                unsupported_content_diagnostics or semantic_relationship_diagnostics
            ) and report_status in {BookValidationStatus.VALID, BookValidationStatus.NOT_RUN}:
                report_status = BookValidationStatus.DEGRADED
            validation_report = validation_report.model_copy(
                update={
                    "status": report_status,
                    "diagnostics": [
                        *validation_report.diagnostics,
                        *additional_diagnostics,
                    ],
                }
            )
        manifest = BookRevisionManifest(
            source_document_id=document.id,
            source_provenance_version=1 if source_provenance is not None else 0,
            processing_run_id=(
                source_provenance.processing_run_id if source_provenance is not None else None
            ),
            source_snapshot_id=(
                source_provenance.source_snapshot_id if source_provenance is not None else None
            ),
            source_snapshot_digest=(
                source_provenance.source_snapshot_digest.lower()
                if source_provenance is not None
                else None
            ),
            source_digest=source_digest,
            source_archive_id=archive_id,
            canonical_source_node_ids=[node.id for node in nodes],
            domain_schema_version=domain_schema_version,
            structural_analyzer_version=structural_analyzer_version,
            assembler_version=assembler_version,
            mapping_version=mapping_version,
            normalization_version=normalization_version,
            content_transformation_version=content_transformation_version,
            configuration_digest=configuration_digest,
            revision_fingerprint=fingerprint,
            learning_unit_mapping_digest=mapping_digest,
            semantic_relationship_digest=actual_relationship_digests[0],
            semantic_relationship_binding_digest=actual_relationship_digests[1],
            semantic_relationship_version=semantic_version,
            learning_unit_mapping_inventory=mapping_inventory,
            eligible_learning_unit_ids=eligible_unit_ids,
            validation_report_id=validation_report_id,
        )
        return BookRevision(
            id=revision_id,
            book_id=book_id,
            revision_number=revision_number,
            revision_fingerprint=fingerprint,
            manifest=manifest,
            validation_report=validation_report,
            root=root_node,
            content_blocks=content_blocks,
            structural_candidates=structural_candidates,
            source_dispositions=dispositions,
            learning_unit_mappings=mappings,
            semantic_relationships=semantic_relationships,
        )

    @staticmethod
    def _source_occurrences(document: CanonicalDocument) -> list[DocumentNode]:
        """Inventory node objects before collapsing them by their canonical UUID."""
        occurrences: list[DocumentNode] = []
        seen_object_ids: set[int] = set()
        for node in document.nodes:
            BookAssembler._collect(node, occurrences, seen_object_ids)
        return occurrences

    @staticmethod
    def _validate_source_alias_inputs(
        source_occurrences: list[DocumentNode],
        source_aliases: list[BookSourceAliasInput | dict[str, Any]],
    ) -> dict[UUID, BookSourceAliasInput]:
        source_ids = {node.id for node in source_occurrences}
        alias_by_source: dict[UUID, BookSourceAliasInput] = {}
        for alias_input in source_aliases:
            alias = (
                alias_input
                if isinstance(alias_input, BookSourceAliasInput)
                else BookSourceAliasInput.model_validate(alias_input)
            )
            if alias.source_node_id not in source_ids:
                raise ValueError("source alias references an unknown alias occurrence")
            if alias.canonical_source_node_id not in source_ids:
                raise ValueError("source alias references an unknown canonical occurrence")
            if alias.source_node_id in alias_by_source:
                raise ValueError("source occurrence has multiple alias declarations")
            alias_by_source[alias.source_node_id] = alias

        alias_source_ids = set(alias_by_source)
        if any(
            alias.canonical_source_node_id in alias_source_ids
            for alias in alias_by_source.values()
        ):
            raise ValueError("source alias chains and cycles are not supported")
        return alias_by_source

    @staticmethod
    def _ordered_nodes(
        document: CanonicalDocument,
        source_occurrences: list[DocumentNode] | None = None,
    ) -> list[DocumentNode]:
        occurrences = (
            source_occurrences
            if source_occurrences is not None
            else BookAssembler._source_occurrences(document)
        )
        by_id: dict[UUID, DocumentNode] = {}
        for node in occurrences:
            existing = by_id.get(node.id)
            if existing is not None and existing is not node:
                raise ValueError(f"distinct canonical source occurrences share node ID {node.id}")
            by_id[node.id] = node
        return sorted(by_id.values(), key=lambda node: (node.page, node.seq, str(node.id)))

    @staticmethod
    def _canonical_child_edges(
        source_occurrences: list[DocumentNode],
    ) -> list[tuple[UUID, UUID, int]]:
        """Normalize nested and flat parent links without mutating the source document.

        Explicit ``children`` order wins for edges it declares. Additional flat
        ``parent_id``-only children follow in canonical source-occurrence order.
        A duplicate declaration of the same edge is reconciled once; conflicting
        parents, duplicate child entries, self-parenting, and cycles fail closed.
        """
        node_by_id = {node.id: node for node in source_occurrences}
        if len(node_by_id) != len(source_occurrences):
            raise ValueError("canonical parent-child graph requires unique source node IDs")

        explicit_children: dict[UUID, list[UUID]] = {}
        explicit_parent_by_child: dict[UUID, UUID] = {}
        parent_id_children: dict[UUID, list[UUID]] = {}

        for parent in source_occurrences:
            child_ids: list[UUID] = []
            seen_child_ids: set[UUID] = set()
            for child in parent.children:
                if child.id not in node_by_id or node_by_id[child.id] is not child:
                    raise ValueError("canonical child reference is outside the source inventory")
                if child.id == parent.id:
                    raise ValueError("canonical nodes cannot be their own parent")
                if child.id in seen_child_ids:
                    raise ValueError("canonical parent contains a duplicate child edge")
                seen_child_ids.add(child.id)
                if child.parent_id is not None and child.parent_id != parent.id:
                    raise ValueError("canonical children and parent_id declarations conflict")
                prior_parent = explicit_parent_by_child.get(child.id)
                if prior_parent is not None and prior_parent != parent.id:
                    raise ValueError("canonical child is declared under multiple parents")
                explicit_parent_by_child[child.id] = parent.id
                child_ids.append(child.id)
            explicit_children[parent.id] = child_ids

        for child in source_occurrences:
            parent_id = child.parent_id
            if parent_id is None:
                continue
            if parent_id not in node_by_id:
                raise ValueError(
                    "canonical parent_id references a node outside the source inventory"
                )
            if parent_id == child.id:
                raise ValueError("canonical nodes cannot be their own parent")
            explicit_parent = explicit_parent_by_child.get(child.id)
            if explicit_parent is not None and explicit_parent != parent_id:
                raise ValueError("canonical children and parent_id declarations conflict")
            parent_id_children.setdefault(parent_id, []).append(child.id)

        children_by_parent: dict[UUID, list[UUID]] = {}
        for parent in source_occurrences:
            declared_children = explicit_children[parent.id]
            declared_child_ids = set(declared_children)
            flat_only_children = [
                child_id
                for child_id in parent_id_children.get(parent.id, [])
                if child_id not in declared_child_ids
            ]
            children_by_parent[parent.id] = [*declared_children, *flat_only_children]

        visiting: set[UUID] = set()
        visited: set[UUID] = set()

        def visit(source_id: UUID) -> None:
            if source_id in visiting:
                raise ValueError("canonical parent-child relationships cannot contain cycles")
            if source_id in visited:
                return
            visiting.add(source_id)
            for child_id in children_by_parent.get(source_id, []):
                visit(child_id)
            visiting.remove(source_id)
            visited.add(source_id)

        for source_id in node_by_id:
            visit(source_id)

        return [
            (parent_id, child_id, child_order)
            for parent_id in (node.id for node in source_occurrences)
            for child_order, child_id in enumerate(children_by_parent[parent_id])
        ]

    @staticmethod
    def _collect(
        node: DocumentNode,
        occurrences: list[DocumentNode],
        seen_object_ids: set[int],
    ) -> None:
        object_id = id(node)
        if object_id in seen_object_ids:
            return
        seen_object_ids.add(object_id)
        occurrences.append(node)
        for child in node.children:
            BookAssembler._collect(child, occurrences, seen_object_ids)

    @staticmethod
    def _source_digest(document: CanonicalDocument, nodes: list[DocumentNode]) -> str:
        return book_source_digest(document, nodes)

    @staticmethod
    def _sha256(value: Any) -> str:
        serialized = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(serialized.encode("utf-8")).hexdigest()

    @staticmethod
    def _uuid(kind: str, identity: Any) -> UUID:
        return uuid5(NAMESPACE_URL, f"learning-platform:book:{kind}:{identity}")

    @classmethod
    def _revision_uuid(cls, kind: str, revision_id: UUID, identity: Any) -> UUID:
        return cls._uuid(kind, f"revision:{revision_id}:{identity}")

    @classmethod
    def _stable_key(
        cls,
        kind: str,
        document_id: UUID,
        content_kind: str,
        source_ids: list[UUID],
        parent_or_occurrence: str,
    ) -> str:
        identity = {
            "document_id": str(document_id),
            "kind": kind,
            "content_kind": content_kind,
            "source_ids": [str(item) for item in source_ids],
            "parent_or_occurrence": parent_or_occurrence,
        }
        return f"{kind}:{cls._sha256(identity)[:32]}"

    @staticmethod
    def _toc_matches(toc_nodes: list[DocumentNode]) -> dict[UUID, list[tuple[DocumentNode, Any]]]:
        matches: dict[UUID, list[tuple[DocumentNode, Any]]] = {}
        for toc_node in toc_nodes:
            for entry in getattr(toc_node.content, "entries", []):
                if entry.node_id is not None:
                    matches.setdefault(entry.node_id, []).append((toc_node, entry))
                matches.setdefault(UUID(int=0), []).append((toc_node, entry))
        return matches

    def _plan_heading_candidates(
        self,
        document_id: UUID,
        root_key: str,
        heading_nodes: list[DocumentNode],
        toc_matches: dict[UUID, list[tuple[DocumentNode, Any]]],
        all_nodes: list[DocumentNode],
    ) -> list[_HeadingPlan]:
        margin_repeats = self._repeated_margin_heading_evidence(heading_nodes, all_nodes)
        analyses = [
            self._analyze_heading(node, toc_matches, all_nodes, margin_repeats.get(node.id, []))
            for node in heading_nodes
        ]

        # Typography disagreement among otherwise comparable heading levels is retained
        # as contradictory evidence; it never becomes a classifier override.
        for index, node in enumerate(heading_nodes):
            analysis = analyses[index]
            if analysis.reliable_level is None:
                continue
            styled_peers = [
                peer
                for peer in heading_nodes
                if peer.id != node.id
                and self._reliable_heading_level(peer) == analysis.reliable_level
                and self._layout_values(peer)
            ]
            own_style = self._layout_values(node)
            if not own_style or not styled_peers:
                continue
            disagreeing = [
                peer
                for peer in styled_peers
                if self._style_signatures_disagree(own_style, self._layout_values(peer))
            ]
            if not disagreeing:
                continue
            peer_ids = [peer.id for peer in disagreeing]
            conflict = "same-level headings have inconsistent source typography/layout"
            layout = [
                *analysis.layout,
                CandidateEvidence(
                    kind="same_level_typography_comparison",
                    description=(
                        "Comparable heading levels have differing source typography; "
                        "the disagreement is retained as a conflict."
                    ),
                    source_node_ids=[node.id, *peer_ids],
                    grade=EvidenceGrade.MEDIUM,
                    details={
                        "multi_node_comparison": "same_level_typography_comparison",
                        "heading_level": analysis.reliable_level,
                        "source_node_ids": [str(source_id) for source_id in [node.id, *peer_ids]],
                        "comparison_source_node_ids": [
                            str(source_id) for source_id in [node.id, *peer_ids]
                        ],
                        "style": own_style,
                        "peer_styles": [self._layout_values(peer) for peer in disagreeing],
                    },
                ),
            ]
            analyses[index] = replace(
                analysis,
                decision=BookCandidateDecision.UNRESOLVED,
                confidence=0.25,
                layout=layout,
                conflicts=[*analysis.conflicts, conflict],
            )

        stack: list[tuple[int, str, str]] = []
        active_part: tuple[str, str, int | None] | None = None
        blocked_part_indent: int | None = None
        last_direct_book_chapter_indent: int | None = None
        plans: list[_HeadingPlan] = []
        previous_candidate_was_accepted = False
        for node, analysis in zip(heading_nodes, analyses, strict=True):
            if not isinstance(node.content, Heading):
                raise TypeError("heading candidate source must contain Heading content")
            heading = node.content
            context = [title for _, _, title in stack]
            decision = analysis.decision
            if (
                decision == BookCandidateDecision.INFERRED
                and analysis.reliable_level is not None
                and analysis.distinctive_layout
                and previous_candidate_was_accepted
                and not analysis.conflicts
                and stack
                and analysis.reliable_level - stack[-1][0] in {0, 1}
            ):
                decision = BookCandidateDecision.ACCEPTED
                analysis = replace(
                    analysis,
                    decision=decision,
                    confidence=0.8,
                    context=context,
                )
            else:
                analysis = replace(analysis, context=context)

            candidate_key = self._stable_key("candidate", document_id, "heading", [node.id], "")
            nested_part_rejected = False
            if blocked_part_indent is not None:
                candidate_indent = self._exact_toc_indent(analysis)
                if candidate_indent is None or candidate_indent > blocked_part_indent:
                    analysis = replace(
                        analysis,
                        decision=BookCandidateDecision.UNRESOLVED,
                        confidence=0.25,
                        conflicts=[
                            *analysis.conflicts,
                            "heading remains unresolved below an unsupported nested PART",
                        ],
                    )
                    decision = BookCandidateDecision.UNRESOLVED
                    if analysis.structure_type == BookStructureType.PART:
                        nested_part_rejected = True
                        if candidate_indent is not None:
                            blocked_part_indent = candidate_indent
                else:
                    blocked_part_indent = None
            if decision == BookCandidateDecision.ACCEPTED and (
                analysis.structure_type == BookStructureType.PART
            ):
                part_indent = self._exact_toc_indent(analysis)
                if (
                    active_part is not None
                    and active_part[2] is not None
                    and part_indent is not None
                    and part_indent > active_part[2]
                ):
                    analysis = replace(
                        analysis,
                        decision=BookCandidateDecision.UNRESOLVED,
                        confidence=0.25,
                        conflicts=[
                            *analysis.conflicts,
                            "nested PART candidates are unresolved under the non-nested policy",
                        ],
                    )
                    decision = BookCandidateDecision.UNRESOLVED
                    nested_part_rejected = True
                    blocked_part_indent = part_indent
            chapter_indent = (
                self._exact_toc_indent(analysis)
                if analysis.structure_type == BookStructureType.CHAPTER
                else None
            )
            if decision == BookCandidateDecision.ACCEPTED and (
                analysis.structure_type == BookStructureType.CHAPTER
            ):
                if active_part is not None:
                    part_indent = active_part[2]
                    if part_indent is None or chapter_indent is None:
                        analysis = replace(
                            analysis,
                            decision=BookCandidateDecision.UNRESOLVED,
                            confidence=0.25,
                            conflicts=[
                                *analysis.conflicts,
                                "CHAPTER hierarchy relative to active PART is not established by TOC evidence",
                            ],
                        )
                        decision = BookCandidateDecision.UNRESOLVED
                    elif chapter_indent <= part_indent:
                        active_part = None
                        blocked_part_indent = None
                if (
                    decision == BookCandidateDecision.ACCEPTED
                    and active_part is None
                    and last_direct_book_chapter_indent is not None
                    and (
                        chapter_indent is None or chapter_indent > last_direct_book_chapter_indent
                    )
                ):
                    analysis = replace(
                        analysis,
                        decision=BookCandidateDecision.UNRESOLVED,
                        confidence=0.25,
                        conflicts=[
                            *analysis.conflicts,
                            "indented CHAPTER has no active PART or supported BOOK parent",
                        ],
                    )
                    decision = BookCandidateDecision.UNRESOLVED
            if decision == BookCandidateDecision.ACCEPTED:
                if analysis.structure_type == BookStructureType.PART:
                    stack.clear()
                    parent_key = root_key
                else:
                    reliable_level = analysis.reliable_level
                    if reliable_level is None:
                        raise ValueError(
                            "accepted non-PART structural candidates require a reliable heading level"
                        )
                    if (
                        active_part is not None
                        and chapter_indent is not None
                        and active_part[2] is not None
                        and chapter_indent > active_part[2]
                    ):
                        parent_key = active_part[0]
                        stack.clear()
                    elif (
                        active_part is not None
                        and not stack
                        and analysis.structure_type != BookStructureType.CHAPTER
                    ):
                        analysis = replace(
                            analysis,
                            decision=BookCandidateDecision.UNRESOLVED,
                            confidence=0.25,
                            conflicts=[
                                *analysis.conflicts,
                                "PART requires a source-backed CHAPTER before nested headings",
                            ],
                        )
                        decision = BookCandidateDecision.UNRESOLVED
                        parent_key = active_part[0]
                    else:
                        while stack and stack[-1][0] >= reliable_level:
                            stack.pop()
                        parent_key = stack[-1][1] if stack else root_key
                semantic_key: str | None = self._stable_key(
                    "structure", document_id, analysis.structure_type.value, [node.id], parent_key
                )
                if decision == BookCandidateDecision.ACCEPTED:
                    assert semantic_key is not None
                    if analysis.structure_type == BookStructureType.PART:
                        last_direct_book_chapter_indent = None
                        active_part = (
                            semantic_key,
                            heading.text.plain_text.strip(),
                            self._exact_toc_indent(analysis),
                        )
                    else:
                        assert reliable_level is not None
                        stack.append(
                            (
                                reliable_level,
                                semantic_key,
                                heading.text.plain_text.strip(),
                            )
                        )
                        if (
                            analysis.structure_type == BookStructureType.CHAPTER
                            and parent_key == root_key
                            and chapter_indent is not None
                        ):
                            last_direct_book_chapter_indent = chapter_indent
                    previous_candidate_was_accepted = True
                else:
                    semantic_key = None
                    previous_candidate_was_accepted = False
            else:
                if analysis.structure_type == BookStructureType.PART and not nested_part_rejected:
                    active_part = None
                    stack.clear()
                    last_direct_book_chapter_indent = None
                parent_key = stack[-1][1] if stack else root_key
                semantic_key = None
                previous_candidate_was_accepted = False
            plans.append(
                _HeadingPlan(
                    node=node,
                    candidate_key=candidate_key,
                    analysis=analysis,
                    parent_structure_key=parent_key,
                    semantic_structure_key=semantic_key,
                )
            )

        supported_part_keys = {
            plan.parent_structure_key
            for plan in plans
            if plan.analysis.decision == BookCandidateDecision.ACCEPTED
            and plan.analysis.structure_type == BookStructureType.CHAPTER
            and plan.parent_structure_key != root_key
        }
        for index, plan in enumerate(plans):
            if (
                plan.analysis.structure_type == BookStructureType.PART
                and plan.analysis.decision == BookCandidateDecision.ACCEPTED
                and plan.semantic_structure_key not in supported_part_keys
            ):
                analysis = replace(
                    plan.analysis,
                    decision=BookCandidateDecision.UNRESOLVED,
                    confidence=0.25,
                    conflicts=[
                        *plan.analysis.conflicts,
                        "PART candidate has no source-backed CHAPTER child",
                    ],
                )
                plans[index] = replace(
                    plan,
                    analysis=analysis,
                    parent_structure_key=root_key,
                    semantic_structure_key=None,
                )
        return plans

    @staticmethod
    def _exact_toc_indent(analysis: _HeadingAnalysis) -> int | None:
        if not analysis.exact_toc_anchor:
            return None
        indents: list[int] = []
        for evidence in analysis.toc:
            indent = evidence.details.get("indent_level")
            if isinstance(indent, int):
                indents.append(indent)
        return min(indents) if indents else None

    def _analyze_heading(
        self,
        node: DocumentNode,
        toc_matches: dict[UUID, list[tuple[DocumentNode, Any]]],
        all_nodes: list[DocumentNode],
        margin_peers: list[tuple[DocumentNode, str]],
    ) -> _HeadingAnalysis:
        text = node.content.text.plain_text.strip()
        normalized = self._normalize(text)
        level = self._reliable_heading_level(node)
        keyword_type = next(
            (kind for pattern, kind in _KEYWORD_TYPES if pattern.search(text)), None
        )
        numbering_match = _LEADING_NUMBER_RE.match(text)
        number = node.content.number or (numbering_match.group(1) if numbering_match else "")
        number_depth = len(number.split(".")) if number else None
        number_type = self._type_for_depth(number_depth) if number_depth else None
        level_type = self._type_for_heading_level(level) if level is not None else None
        matched_toc = list(toc_matches.get(node.id, []))
        if not matched_toc:
            matched_toc = [
                (toc_node, entry)
                for toc_node, entry in toc_matches.get(UUID(int=0), [])
                if self._normalize(entry.label) == normalized
            ]
        toc_type = self._type_for_depth(
            1 + min((entry.indent_level for _, entry in matched_toc), default=99)
        )
        proposed = (
            keyword_type or number_type or toc_type or level_type or BookStructureType.SECTION
        )
        depth = (
            None
            if proposed == BookStructureType.PART
            else _TYPE_DEPTH.get(proposed, max(1, level or 1))
        )

        numbering: list[CandidateEvidence] = []
        if number:
            numbering.append(
                CandidateEvidence(
                    kind="heading_numbering",
                    description=f"Heading number {number!r} indicates hierarchy depth {number_depth}.",
                    source_node_ids=[node.id],
                    grade=EvidenceGrade.HIGH,
                    details={
                        "number": number,
                        "depth": number_depth,
                        "anchor_node_id": str(node.id),
                        "heading_text": text,
                    },
                )
            )
        toc: list[CandidateEvidence] = []
        conflicts: list[str] = []
        for toc_node, entry in matched_toc:
            toc.append(
                CandidateEvidence(
                    kind="table_of_contents_entry",
                    description=f"TOC entry {entry.label!r} references this heading.",
                    source_node_ids=[toc_node.id],
                    grade=EvidenceGrade.HIGH if entry.node_id == node.id else EvidenceGrade.MEDIUM,
                    details={
                        "label": entry.label,
                        "page_number": entry.page_number,
                        "indent_level": entry.indent_level,
                        "heading_page": node.page,
                        "anchor_node_id": str(node.id),
                    },
                )
            )
            if self._normalize(entry.label) != normalized:
                conflicts.append(f"TOC label {entry.label!r} differs from heading text {text!r}")
            if (
                level is not None
                and proposed != BookStructureType.PART
                and not (proposed == BookStructureType.CHAPTER and entry.indent_level > 0)
                and entry.indent_level + 1 != level
            ):
                conflicts.append(
                    f"heading level {level} differs from TOC indentation depth {entry.indent_level + 1}"
                )
        if number_depth is not None and level is not None and number_depth != level:
            conflicts.append(f"heading level {level} differs from numbering depth {number_depth}")
        if keyword_type is not None and level is not None:
            keyword_depth = _TYPE_DEPTH.get(keyword_type)
            if keyword_depth is not None and keyword_depth != level:
                conflicts.append(
                    f"heading level {level} differs from heading-label depth {keyword_depth}"
                )
        if keyword_type is not None and number_type is not None:
            if _TYPE_DEPTH.get(keyword_type) != _TYPE_DEPTH.get(number_type):
                conflicts.append(
                    f"heading label implies {keyword_type.value}, while numbering implies {number_type.value}"
                )

        layout: list[CandidateEvidence] = []
        style_details = (
            node.style.model_dump(mode="json", exclude_defaults=True)
            if node.style is not None
            else {}
        )
        bbox_details = (
            node.bbox.model_dump(mode="json", exclude_defaults=True)
            if node.bbox is not None
            else {}
        )
        layout_values = self._layout_values(node)
        text_peers = [
            peer
            for peer in all_nodes
            if peer.id != node.id
            and not isinstance(peer.content, Heading)
            and getattr(peer.content, "type", "") not in _NON_CONTENT_TYPES
            and self._layout_values(peer)
        ]
        same_page_peers = [peer for peer in text_peers if peer.page == node.page]
        comparison_peers = same_page_peers or text_peers
        distinctive_peers = [
            peer
            for peer in comparison_peers
            if self._style_signatures_disagree(layout_values, self._layout_values(peer))
        ]
        distinctive_layout = bool(layout_values and distinctive_peers)
        if style_details or bbox_details:
            layout.append(
                CandidateEvidence(
                    kind="heading_layout",
                    description="Heading source typography and/or geometry is retained.",
                    source_node_ids=[node.id],
                    grade=EvidenceGrade.MEDIUM,
                    details={
                        "style": style_details,
                        "bbox": bbox_details,
                        "layout_values": layout_values,
                    },
                )
            )
        if distinctive_layout:
            layout.append(
                CandidateEvidence(
                    kind="distinctive_relative_typography",
                    description=(
                        "Heading typography differs on explicit shared dimensions from "
                        "available non-heading text on the same page or document."
                    ),
                    source_node_ids=[node.id, *(peer.id for peer in distinctive_peers)],
                    grade=EvidenceGrade.MEDIUM,
                    details={
                        "multi_node_comparison": "distinctive_relative_typography",
                        "comparison_scope": "same_page" if same_page_peers else "document",
                        "heading_style": layout_values,
                        "peer_styles": [self._layout_values(peer) for peer in distinctive_peers],
                        "peer_source_node_ids": [str(peer.id) for peer in distinctive_peers],
                        "comparison_source_node_ids": [
                            str(source_id)
                            for source_id in [node.id, *(peer.id for peer in distinctive_peers)]
                        ],
                    },
                )
            )
        layout.append(
            CandidateEvidence(
                kind="heading_source_anchor",
                description="Canonical heading level and page/reading-order anchors.",
                source_node_ids=[node.id],
                grade=EvidenceGrade.HIGH,
                details={
                    "source_page": node.page,
                    "source_sequence": node.seq,
                    "proposed_level": level,
                    "heading_level_explicit": level is not None,
                    "node_level": node.level,
                    "content_level": int(node.content.level),
                },
            )
        )
        for peer, edge in margin_peers:
            layout.append(
                CandidateEvidence(
                    kind="repeated_page_edge_heading",
                    description=(
                        "Normalized heading text repeats on distinct pages at the same "
                        "first/last positioned reading-order edge; it is retained as a conflict."
                    ),
                    source_node_ids=[node.id, peer.id],
                    grade=EvidenceGrade.MEDIUM,
                    details={
                        "multi_node_comparison": "repeated_page_edge_heading",
                        "edge": edge,
                        "source_pages": [node.page, peer.page],
                        "comparison_source_node_ids": [str(node.id), str(peer.id)],
                        "reading_order_sequences": [node.seq, peer.seq],
                        "positions": [
                            {
                                "source_node_id": str(item.id),
                                "y": item.bbox.y,
                                "page_height": item.bbox.page_height,
                            }
                            for item in (node, peer)
                        ],
                    },
                )
            )
            conflicts.append("heading text repeats at the same page-edge reading-order position")

        exact_toc_anchor = any(
            entry.node_id == node.id and self._normalize(entry.label) == normalized
            for _, entry in matched_toc
        )
        consistent_numbering = bool(
            number and number_depth is not None and level is not None and number_depth == level
        )
        if not text:
            decision = BookCandidateDecision.REJECTED
            confidence = 1.0
            conflicts.append("empty heading text cannot establish a structural boundary")
        elif conflicts:
            decision = BookCandidateDecision.UNRESOLVED
            confidence = 0.25
        elif exact_toc_anchor:
            decision = BookCandidateDecision.ACCEPTED
            confidence = 1.0
        elif consistent_numbering:
            decision = BookCandidateDecision.ACCEPTED
            confidence = 0.9
        elif keyword_type or level is not None or number or matched_toc or layout_values:
            decision = BookCandidateDecision.INFERRED
            confidence = 0.5
        else:
            decision = BookCandidateDecision.UNRESOLVED
            confidence = 0.25
        return _HeadingAnalysis(
            structure_type=proposed,
            depth=depth,
            decision=decision,
            confidence=confidence,
            reliable_level=level,
            distinctive_layout=distinctive_layout,
            exact_toc_anchor=exact_toc_anchor,
            consistent_numbering=consistent_numbering,
            numbering=numbering,
            toc=toc,
            layout=layout,
            conflicts=conflicts,
            context=[],
        )

    def _heading_candidate(
        self,
        revision_id: UUID,
        plan: _HeadingPlan,
        page_bucket_keys: dict[int, str],
    ) -> BookStructuralCandidate:
        analysis = plan.analysis
        node = plan.node
        candidate_id = self._revision_uuid("candidate", revision_id, plan.candidate_key)
        resolved_key = plan.semantic_structure_key
        layout = list(analysis.layout)
        if analysis.decision == BookCandidateDecision.INFERRED:
            resolved_key = page_bucket_keys.get(node.page)
            layout.append(
                CandidateEvidence(
                    kind="page_based_inferred_presentation",
                    description=(
                        "The heading candidate is shown in a page bucket for presentation only; "
                        "it does not establish semantic ownership."
                    ),
                    source_node_ids=[node.id],
                    grade=EvidenceGrade.LOW,
                    details={
                        "page_number": node.page,
                        "semantic_ownership": False,
                        "readiness_eligible": False,
                    },
                )
            )
        return BookStructuralCandidate(
            id=candidate_id,
            candidate_key=plan.candidate_key,
            proposed_type=analysis.structure_type,
            source_node_ids=[node.id],
            heading_text=node.content.text.plain_text.strip(),
            numbering_evidence=analysis.numbering,
            toc_evidence=analysis.toc,
            layout_evidence=layout,
            neighboring_hierarchy=analysis.context,
            confidence=analysis.confidence,
            conflicts=analysis.conflicts,
            decision=analysis.decision,
            resolved_structure_key=resolved_key,
            findings=self._candidate_findings(revision_id, candidate_id, analysis.conflicts),
        )

    @staticmethod
    def _reliable_heading_level(node: DocumentNode) -> int | None:
        explicit = node.level > 0 or "level" in node.content.model_fields_set
        level = int(node.level or node.content.level)
        return level if explicit and level in {1, 2, 3, 4} else None

    @staticmethod
    def _layout_values(node: DocumentNode) -> dict[str, Any]:
        if node.style is None:
            return {}
        values: dict[str, Any] = {}
        font_fields = node.style.font.model_fields_set
        for field_name in ("size", "is_bold", "is_italic", "is_underline"):
            if field_name in font_fields:
                value = getattr(node.style.font, field_name)
                if field_name != "size" or value:
                    values[field_name] = value
        for field_name in ("indent_level", "space_before", "space_after", "line_spacing"):
            if field_name in node.style.model_fields_set:
                values[field_name] = getattr(node.style, field_name)
        return values

    @staticmethod
    def _style_signatures_disagree(first: dict[str, Any], second: dict[str, Any]) -> bool:
        shared = set(first).intersection(second)
        return bool(shared and any(first[key] != second[key] for key in shared))

    @staticmethod
    def _repeated_margin_heading_evidence(
        heading_nodes: list[DocumentNode], all_nodes: list[DocumentNode]
    ) -> dict[UUID, list[tuple[DocumentNode, str]]]:
        positioned_by_page: dict[int, list[DocumentNode]] = {}
        for node in all_nodes:
            if node.bbox.page_height > 0:
                positioned_by_page.setdefault(node.page, []).append(node)
        edges: dict[UUID, str] = {}
        for page_nodes in positioned_by_page.values():
            ordered = sorted(page_nodes, key=lambda item: (item.bbox.y, item.seq, str(item.id)))
            if ordered:
                edges[ordered[0].id] = "first_positioned_reading_order"
                edges[ordered[-1].id] = "last_positioned_reading_order"

        grouped: dict[str, list[DocumentNode]] = {}
        for node in heading_nodes:
            normalized = BookAssembler._normalize(node.content.text.plain_text)
            if normalized:
                grouped.setdefault(normalized, []).append(node)
        result: dict[UUID, list[tuple[DocumentNode, str]]] = {}
        for repeated in grouped.values():
            pages = {node.page for node in repeated}
            if len(pages) < 2:
                continue
            positioned = [(node, edges[node.id]) for node in repeated if node.id in edges]
            for node, edge in positioned:
                peers = [
                    (peer, peer_edge)
                    for peer, peer_edge in positioned
                    if peer.id != node.id and peer.page != node.page and peer_edge == edge
                ]
                if peers:
                    result[node.id] = peers
        return result

    @staticmethod
    def _validate_source_disposition_inventory(
        nodes: list[DocumentNode], plans: list[_SourceDispositionPlan]
    ) -> None:
        source_ids = [node.id for node in nodes]
        if len(source_ids) != len(set(source_ids)):
            raise ValueError("canonical source inventory contains duplicate node IDs")
        plan_ids = [plan.source_node_id for plan in plans]
        if len(plan_ids) != len(set(plan_ids)):
            raise ValueError("source disposition preflight contains duplicate node IDs")
        source_set, plan_set = set(source_ids), set(plan_ids)
        if source_set - plan_set:
            raise ValueError("source disposition preflight is missing canonical nodes")
        if plan_set - source_set:
            raise ValueError("source disposition preflight contains foreign nodes")
        if any(
            plan.disposition == SourceDispositionType.INTENTIONALLY_EXCLUDED
            and not (plan.reason and plan.reason.strip())
            for plan in plans
        ):
            raise ValueError("intentionally excluded source nodes require an explicit reason")

    @classmethod
    def _reconcile_source_inventory(
        cls,
        *,
        source_occurrences: list[DocumentNode],
        dispositions: list[BookSourceDisposition],
        owner_by_source: dict[UUID, str],
        root: BookStructureNode,
        content_blocks: list[BookContentBlock],
        mappings: list[BookLearningUnitMapping],
        mapping_inventory: list[LearningUnitMappingInput],
        revision_id: UUID,
        validation_report_id: UUID,
    ) -> BookValidationReport:
        """Reconcile canonical source occurrences with all assembled assignments."""
        occurrence_ids = [node.id for node in source_occurrences]
        if len(occurrence_ids) != len(set(occurrence_ids)):
            raise ValueError("distinct source occurrences share a canonical node ID")
        source_ids = set(occurrence_ids)

        disposition_by_source: dict[UUID, BookSourceDisposition] = {}
        for disposition in dispositions:
            if disposition.source_node_id in disposition_by_source:
                raise ValueError("source occurrence has duplicate primary dispositions")
            disposition_by_source[disposition.source_node_id] = disposition
        if set(disposition_by_source) != source_ids:
            missing = source_ids - set(disposition_by_source)
            extra = set(disposition_by_source) - source_ids
            raise ValueError(
                "source occurrence dispositions do not reconcile; "
                f"missing={len(missing)}, extra={len(extra)}"
            )

        structures_by_key: dict[str, BookStructureNode] = {}
        anchors_by_source: dict[UUID, set[str]] = {}

        def visit_structure(node: BookStructureNode) -> None:
            if node.stable_key in structures_by_key:
                raise ValueError(f"duplicate structure assignment: {node.stable_key}")
            structures_by_key[node.stable_key] = node
            for source_id in node.source_node_ids:
                if source_id not in source_ids:
                    raise ValueError(
                        "structure assignment references an unknown source occurrence"
                    )
                anchors_by_source.setdefault(source_id, set()).add(node.stable_key)
            for child in node.children:
                visit_structure(child)

        visit_structure(root)

        block_by_key: dict[str, BookContentBlock] = {}
        blocks_by_source: dict[UUID, list[BookContentBlock]] = {}
        for block in content_blocks:
            if block.stable_key in block_by_key:
                raise ValueError(f"duplicate content assignment key: {block.stable_key}")
            block_by_key[block.stable_key] = block
            for source_id in block.source_node_ids:
                if source_id not in source_ids:
                    raise ValueError("content lineage references an unknown source occurrence")
                blocks_by_source.setdefault(source_id, []).append(block)

        references_by_block: dict[str, list[tuple[str, BookContentReference]]] = {}

        def visit_references(node: BookStructureNode) -> None:
            for reference in node.content_references:
                if reference.content_block_key not in block_by_key:
                    raise ValueError("structural assignment references an unknown content block")
                references_by_block.setdefault(reference.content_block_key, []).append(
                    (node.stable_key, reference)
                )
            for child in node.children:
                visit_references(child)

        visit_references(root)
        for source_id, blocks in blocks_by_source.items():
            if len(blocks) > 1:
                raise ValueError(
                    f"source occurrence has duplicate content assignments: {source_id}"
                )
        for block_key in block_by_key:
            block_references = references_by_block.get(block_key, [])
            if not block_references:
                raise ValueError(f"orphaned content assignment: {block_key}")
            if len(block_references) > 1 and any(
                not reference.shared_content_evidence
                or not reference.shared_content_evidence.strip()
                for _, reference in block_references
            ):
                raise ValueError(f"overlapping content assignment lacks evidence: {block_key}")

        declared_owner_sources = {
            source_id
            for source_id, disposition in disposition_by_source.items()
            if disposition.owning_structure_keys
        }
        if set(owner_by_source) != declared_owner_sources:
            raise ValueError("planned owners and source dispositions do not reconcile")

        unresolved_source_ids: list[UUID] = []
        unsupported_source_ids: list[UUID] = []
        for source_id in occurrence_ids:
            disposition = disposition_by_source[source_id]
            blocks = blocks_by_source.get(source_id, [])
            anchors = anchors_by_source.get(source_id, set())
            referenced_owners = {
                structure_key
                for block in blocks
                for structure_key, _ in references_by_block.get(block.stable_key, [])
            }
            represented_owners = anchors | referenced_owners
            declared_owners = set(disposition.owning_structure_keys)

            if disposition.disposition == SourceDispositionType.INCLUDED:
                if not blocks and not anchors:
                    raise ValueError(f"included source occurrence has no assignment: {source_id}")
            elif disposition.disposition in {
                SourceDispositionType.UNSUPPORTED_PRESERVED,
                SourceDispositionType.UNRESOLVED,
            }:
                if not blocks:
                    raise ValueError(
                        f"preserved source occurrence has no content assignment: {source_id}"
                    )
            elif disposition.disposition == SourceDispositionType.DUPLICATE_OR_ALIAS:
                target = disposition.alias_target_source_node_id
                if target is None or target not in source_ids or target == source_id:
                    raise ValueError(f"invalid source alias assignment: {source_id}")
                target_disposition = disposition_by_source[target]
                if not (disposition.reason and disposition.reason.strip()):
                    raise ValueError(f"alias source occurrence lacks evidence: {source_id}")
                if target_disposition.disposition not in {
                    SourceDispositionType.INCLUDED,
                    SourceDispositionType.UNSUPPORTED_PRESERVED,
                }:
                    raise ValueError(
                        f"alias target is not a retained canonical occurrence: {target}"
                    )
                if not blocks_by_source.get(target) and not anchors_by_source.get(target):
                    raise ValueError(f"alias target has no canonical representation: {target}")
                if target_disposition.disposition == SourceDispositionType.UNSUPPORTED_PRESERVED:
                    target_blocks = blocks_by_source.get(target, [])
                    if not target_blocks:
                        raise ValueError(
                            f"unsupported alias target has no preserved content: {target}"
                        )
                    if not isinstance(target_blocks[0].payload, UnknownBookContent):
                        raise ValueError(
                            f"unsupported alias target lacks typed unknown content: {target}"
                        )
                if blocks or anchors or declared_owners:
                    raise ValueError(
                        f"alias source occurrence has duplicate materialization: {source_id}"
                    )
            elif blocks or anchors or declared_owners:
                raise ValueError(
                    f"excluded or non-content source occurrence has an assignment: {source_id}"
                )

            if disposition.disposition == SourceDispositionType.UNRESOLVED:
                if declared_owners:
                    raise ValueError(
                        f"unresolved source occurrence has a semantic owner: {source_id}"
                    )
                unresolved_source_ids.append(source_id)
            elif disposition.disposition == SourceDispositionType.UNSUPPORTED_PRESERVED:
                unsupported_source_ids.append(source_id)

            if declared_owners:
                if not declared_owners.issubset(structures_by_key):
                    raise ValueError("source disposition references an unknown structural owner")
                if declared_owners != represented_owners:
                    raise ValueError(
                        f"source occurrence owners do not match materialized assignments: {source_id}"
                    )
                if owner_by_source[source_id] not in declared_owners:
                    raise ValueError(f"planned source owner is not declared: {source_id}")

        inventory_by_unit = {item.learning_unit_id: item for item in mapping_inventory}
        declared_sources_by_unit = {
            unit_id: set(item.source_node_ids) | set(item.content_reference_node_ids)
            for unit_id, item in inventory_by_unit.items()
        }
        mappings_by_unit: dict[UUID, list[BookLearningUnitMapping]] = {}
        valid_mapped_sources_by_unit: dict[UUID, set[UUID]] = {}
        mapping_targets: set[tuple[UUID, str, str]] = set()
        non_authoritative_mapping_ids: list[UUID] = []
        for mapping in mappings:
            inventory_item = inventory_by_unit.get(mapping.learning_unit_id)
            if inventory_item is None:
                raise ValueError("learning-unit mapping has no source inventory entry")
            if mapping.structural_node_key is not None:
                target_key = mapping.structural_node_key
                if target_key not in structures_by_key:
                    raise ValueError("learning-unit mapping targets an unknown structure")
                target_kind = "structure"
                target_source_ids = set(structures_by_key[target_key].source_node_ids)
            elif mapping.content_block_key is not None:
                target_key = mapping.content_block_key
                if target_key not in block_by_key:
                    raise ValueError("learning-unit mapping targets an unknown content block")
                target_kind = "content"
                target_source_ids = set(block_by_key[target_key].source_node_ids)
            else:
                raise ValueError("learning-unit mapping has no target")
            identity = (mapping.learning_unit_id, target_kind, target_key)
            if identity in mapping_targets:
                raise ValueError("duplicate learning-unit mapping assignment")
            mapping_targets.add(identity)
            if not target_source_ids:
                raise ValueError("learning-unit mapping target has no source lineage")
            declared_sources = declared_sources_by_unit[mapping.learning_unit_id]
            undeclared_target_sources = target_source_ids - declared_sources
            if undeclared_target_sources:
                raise ValueError(
                    "learning-unit mapping target includes undeclared source lineage: "
                    f"{sorted(map(str, undeclared_target_sources))}"
                )
            if not target_source_ids.intersection(declared_sources):
                raise ValueError("learning-unit mapping has no matching source assignment")
            mappings_by_unit.setdefault(mapping.learning_unit_id, []).append(mapping)
            if mapping.eligible_for_learning_readiness:
                valid_mapped_sources_by_unit.setdefault(mapping.learning_unit_id, set()).update(
                    target_source_ids
                )
            else:
                non_authoritative_mapping_ids.append(mapping.id)

        missing_mapping_unit_ids = sorted(
            (
                unit_id
                for unit_id, item in inventory_by_unit.items()
                if (item.source_node_ids or item.content_reference_node_ids)
                and unit_id not in mappings_by_unit
            ),
            key=str,
        )
        unresolved_mapping_source_ids = sorted(
            {
                source_id
                for item in mapping_inventory
                for source_id in [*item.source_node_ids, *item.content_reference_node_ids]
                if source_id not in source_ids
            },
            key=str,
        )
        uncovered_known_source_ids_by_unit = {
            unit_id: sorted(
                (declared & source_ids) - valid_mapped_sources_by_unit.get(unit_id, set()),
                key=str,
            )
            for unit_id, declared in declared_sources_by_unit.items()
            if (declared & source_ids) - valid_mapped_sources_by_unit.get(unit_id, set())
        }

        disposition_counts: dict[str, int] = {}
        for disposition in dispositions:
            disposition_counts[disposition.disposition.value] = (
                disposition_counts.get(disposition.disposition.value, 0) + 1
            )
        diagnostics: list[ValidationDiagnostic] = []

        def add_diagnostic(
            code: str,
            message: str,
            entity_key: str,
            details: dict[str, Any],
            severity: DiagnosticSeverity,
        ) -> None:
            diagnostics.append(
                ValidationDiagnostic(
                    id=cls._revision_uuid(
                        "reconciliation-diagnostic", revision_id, f"{code}:{entity_key}"
                    ),
                    code=code,
                    severity=severity,
                    message=message,
                    entity_key=entity_key,
                    details=details,
                )
            )

        warning = DiagnosticSeverity.WARNING
        add_diagnostic(
            "SOURCE_RECONCILIATION_COMPLETE",
            "Every canonical source occurrence has one reconciled disposition.",
            "source-inventory",
            {
                "source_occurrence_count": len(source_occurrences),
                "source_disposition_count": len(dispositions),
                "content_block_count": len(content_blocks),
                "structural_node_count": len(structures_by_key),
                "learning_unit_mapping_count": len(mappings),
                "disposition_counts": disposition_counts,
            },
            DiagnosticSeverity.INFO,
        )
        if unresolved_source_ids:
            add_diagnostic(
                "SOURCE_OCCURRENCES_UNRESOLVED",
                "Canonical source occurrences are preserved without semantic ownership.",
                "source-inventory",
                {
                    "source_node_ids": [
                        str(item) for item in sorted(unresolved_source_ids, key=str)
                    ]
                },
                warning,
            )
        if unsupported_source_ids:
            add_diagnostic(
                "SOURCE_OCCURRENCES_UNSUPPORTED_PRESERVED",
                "Unsupported canonical source occurrences are retained as typed unknown content.",
                "source-inventory",
                {
                    "source_node_ids": [
                        str(item) for item in sorted(unsupported_source_ids, key=str)
                    ]
                },
                warning,
            )
        if non_authoritative_mapping_ids:
            add_diagnostic(
                "LEARNING_UNIT_MAPPINGS_NON_AUTHORITATIVE",
                "Some LearningUnit mappings remain non-authoritative and are not promoted.",
                "learning-unit-mappings",
                {
                    "mapping_ids": [
                        str(item) for item in sorted(non_authoritative_mapping_ids, key=str)
                    ]
                },
                warning,
            )
        if missing_mapping_unit_ids:
            add_diagnostic(
                "LEARNING_UNIT_MAPPINGS_MISSING",
                "Source-bearing LearningUnits have no materialized mapping.",
                "learning-unit-mappings",
                {"learning_unit_ids": [str(item) for item in missing_mapping_unit_ids]},
                warning,
            )
        if uncovered_known_source_ids_by_unit:
            add_diagnostic(
                "LEARNING_UNIT_SOURCE_COVERAGE_UNRESOLVED",
                "Known LearningUnit source references are not all covered by valid mappings.",
                "learning-unit-mappings",
                {
                    "uncovered_known_source_node_ids_by_unit": {
                        str(unit_id): [str(source_id) for source_id in source_ids_for_unit]
                        for unit_id, source_ids_for_unit in sorted(
                            uncovered_known_source_ids_by_unit.items(),
                            key=lambda item: str(item[0]),
                        )
                    }
                },
                warning,
            )
        if unresolved_mapping_source_ids:
            add_diagnostic(
                "LEARNING_UNIT_SOURCE_REFERENCES_UNRESOLVED",
                "LearningUnit source references outside the canonical inventory remain unresolved.",
                "learning-unit-mappings",
                {"source_node_ids": [str(item) for item in unresolved_mapping_source_ids]},
                warning,
            )

        status = (
            BookValidationStatus.DEGRADED
            if any(diagnostic.severity == warning for diagnostic in diagnostics)
            else BookValidationStatus.VALID
        )
        return BookValidationReport(
            id=validation_report_id,
            status=status,
            diagnostics=diagnostics,
        )

    def _preflight_source_inventory(
        self,
        nodes: list[DocumentNode],
        heading_plans: list[_HeadingPlan],
        aliases_by_source: dict[UUID, BookSourceAliasInput],
    ) -> tuple[dict[UUID, str], list[_SourceDispositionPlan], dict[int, list[DocumentNode]]]:
        plans_by_heading = {plan.node.id: plan for plan in heading_plans}
        owner_by_source: dict[UUID, str] = {}
        disposition_plans: list[_SourceDispositionPlan] = []
        residual_by_page: dict[int, list[DocumentNode]] = {}
        active_owner: str | None = None

        for node in nodes:
            alias = aliases_by_source.get(node.id)
            if alias is not None:
                disposition_plans.append(
                    _SourceDispositionPlan(
                        source_node_id=node.id,
                        disposition=SourceDispositionType.DUPLICATE_OR_ALIAS,
                        reason=alias.evidence,
                        alias_target_source_node_id=alias.canonical_source_node_id,
                    )
                )
                continue
            content_type = getattr(node.content, "type", "")
            if content_type in _NON_CONTENT_TYPES:
                reason = (
                    "table of contents retained as structural evidence only"
                    if content_type == "table_of_contents"
                    else f"canonical {content_type} marker is non-content"
                )
                disposition_plans.append(
                    _SourceDispositionPlan(node.id, SourceDispositionType.NON_CONTENT, reason)
                )
                continue

            heading_plan = plans_by_heading.get(node.id)
            if heading_plan is not None:
                if heading_plan.analysis.decision == BookCandidateDecision.ACCEPTED:
                    assert heading_plan.semantic_structure_key is not None
                    active_owner = heading_plan.semantic_structure_key
                    owner_by_source[node.id] = active_owner
                    disposition_plans.append(
                        _SourceDispositionPlan(node.id, SourceDispositionType.INCLUDED)
                    )
                    if heading_plan.analysis.structure_type == BookStructureType.PART:
                        active_owner = None
                else:
                    active_owner = None
                    residual_by_page.setdefault(node.page, []).append(node)
                    disposition_plans.append(
                        _SourceDispositionPlan(
                            node.id,
                            SourceDispositionType.UNRESOLVED,
                            "heading does not establish semantic ownership",
                        )
                    )
                continue

            _, unsupported = self._content_payload(node)
            if active_owner is not None:
                owner_by_source[node.id] = active_owner
                disposition_plans.append(
                    _SourceDispositionPlan(
                        node.id,
                        SourceDispositionType.UNSUPPORTED_PRESERVED
                        if unsupported
                        else SourceDispositionType.INCLUDED,
                        "canonical type preserved as UnknownBookContent" if unsupported else None,
                    )
                )
            else:
                residual_by_page.setdefault(node.page, []).append(node)
                disposition_plans.append(
                    _SourceDispositionPlan(
                        node.id,
                        SourceDispositionType.UNRESOLVED,
                        "page grouping is presentation only, not semantic ownership",
                    )
                )

        self._validate_source_disposition_inventory(nodes, disposition_plans)
        return owner_by_source, disposition_plans, residual_by_page

    @staticmethod
    def _normalize(value: str) -> str:
        return _SPACE_RE.sub(" ", value).strip().casefold()

    @staticmethod
    def _type_for_heading_level(level: int) -> BookStructureType:
        return {
            int(HeadingLevel.CHAPTER): BookStructureType.CHAPTER,
            int(HeadingLevel.SECTION): BookStructureType.SECTION,
            int(HeadingLevel.SUBSECTION): BookStructureType.SUBSECTION,
            int(HeadingLevel.SUBSUBSECTION): BookStructureType.TOPIC,
        }.get(level, BookStructureType.SECTION)

    @staticmethod
    def _type_for_depth(depth: int | None) -> BookStructureType | None:
        return {
            1: BookStructureType.CHAPTER,
            2: BookStructureType.SECTION,
            3: BookStructureType.SUBSECTION,
            4: BookStructureType.TOPIC,
        }.get(depth)

    @staticmethod
    def _draft_depth(draft: _StructureDraft) -> int | None:
        if draft.type == BookStructureType.BOOK:
            return -1
        if draft.type == BookStructureType.PART:
            return None
        return _TYPE_DEPTH.get(draft.type, 1)

    @classmethod
    def _candidate_findings(
        cls, revision_id: UUID, candidate_id: UUID, conflicts: list[str]
    ) -> list[ValidationDiagnostic]:
        return [
            ValidationDiagnostic(
                id=cls._revision_uuid("candidate-finding", revision_id, f"{candidate_id}:{index}"),
                code="STRUCTURAL_EVIDENCE_CONFLICT",
                severity=DiagnosticSeverity.WARNING,
                message=conflict,
                entity_key=str(candidate_id),
            )
            for index, conflict in enumerate(conflicts)
        ]

    @staticmethod
    def _content_payload(
        node: DocumentNode,
        *,
        verified_asset_source_node_ids: set[UUID] | None = None,
        source_snapshot_id: UUID | None = None,
    ) -> tuple[Any, bool]:
        content = node.content
        if isinstance(content, CanonicalWorkedExample):
            return (
                WorkedExampleContent(
                    title=content.title,
                    problem=content.problem,
                    solution=content.solution,
                    explanation=content.explanation,
                    metadata=content.metadata,
                ),
                False,
            )
        if isinstance(content, UnknownDocumentContent):
            return (
                UnknownBookContent(
                    original_type=content.original_type,
                    original_payload=sanitize_book_asset_locators(content.original_payload),
                ),
                True,
            )
        if isinstance(content, Figure):
            asset_id, content_sha256, status = BookAssembler._asset_reference_values(
                node, verified_asset_source_node_ids or set(), source_snapshot_id
            )
            return (
                BookFigureContent(
                    asset=BookAssetReference(
                        asset_id=asset_id,
                        source_node_id=node.id,
                        source_snapshot_id=source_snapshot_id,
                        content_sha256=content_sha256,
                        status=status,
                    ),
                    alt_text=content.alt_text,
                    caption=content.caption_text,
                    metadata={
                        **sanitize_book_asset_locators(content.metadata),
                        "mimetype": content.mimetype,
                        "format": content.format,
                        "width": content.width,
                        "height": content.height,
                        "size_bytes": content.size_bytes,
                        "caption_node_id": str(content.caption_node_id)
                        if content.caption_node_id
                        else None,
                        **sanitize_book_asset_locators(node.metadata),
                    },
                ),
                False,
            )
        if isinstance(content, _SUPPORTED_CONTENT_TYPES):
            return content, False
        original_type = getattr(content, "type", content.__class__.__name__.casefold())
        payload = (
            content.model_dump(mode="json")
            if hasattr(content, "model_dump")
            else {"repr": repr(content)}
        )
        payload = sanitize_book_asset_locators(payload)
        return UnknownBookContent(original_type=str(original_type), original_payload=payload), True

    @staticmethod
    def _asset_reference_values(
        node: DocumentNode,
        verified_asset_source_node_ids: set[UUID],
        source_snapshot_id: UUID | None,
    ) -> tuple[str, str | None, AssetReferenceStatus]:
        if not isinstance(node.content, Figure):
            raise TypeError("asset references can only be created for Figure source nodes")
        content = node.content
        image_bytes = bytes(content.image_base64) if content.image_base64 is not None else None
        if image_bytes is None:
            status = (
                AssetReferenceStatus.UNVERIFIED
                if (
                    node.id in verified_asset_source_node_ids
                    or content.storage_key
                    or content.image_uri
                )
                else AssetReferenceStatus.MISSING
            )
            return f"source-node:{node.id}", None, status

        content_sha256 = hashlib.sha256(image_bytes).hexdigest()
        asset_id = f"sha256:{content_sha256}"
        if not BookAssembler._image_bytes_are_valid(image_bytes):
            return asset_id, content_sha256, AssetReferenceStatus.CORRUPT
        if node.id in verified_asset_source_node_ids and source_snapshot_id is not None:
            return asset_id, content_sha256, AssetReferenceStatus.AVAILABLE
        return asset_id, content_sha256, AssetReferenceStatus.UNVERIFIED

    @staticmethod
    def _image_bytes_are_valid(image_bytes: bytes) -> bool:
        """Verify decodability without copying image data into Book payloads."""
        if not image_bytes:
            return False
        try:
            from PIL import Image

            with Image.open(BytesIO(image_bytes)) as image:
                if (image.format or "").upper() not in {"PNG", "JPEG", "WEBP"}:
                    return False
                image.verify()
        except Exception:  # noqa: BLE001 - malformed/hostile image data is corrupt
            return False
        return True

    @classmethod
    def _disposition(
        cls,
        revision_id: UUID,
        node: DocumentNode,
        disposition: SourceDispositionType,
        *,
        owners: list[str] | None = None,
        reason: str | None = None,
        alias_target_source_node_id: UUID | None = None,
    ) -> BookSourceDisposition:
        return BookSourceDisposition(
            id=cls._revision_uuid("source-disposition", revision_id, node.id),
            source_node_id=node.id,
            disposition=disposition,
            owning_structure_keys=owners or [],
            reason=reason,
            alias_target_source_node_id=alias_target_source_node_id,
        )

    @staticmethod
    def _drafts(root: _StructureDraft) -> list[_StructureDraft]:
        result = [root]
        for child in root.children:
            result.extend(BookAssembler._drafts(child))
        return result

    @classmethod
    def _materialize_structure(
        cls, root: _StructureDraft, revision_id: UUID
    ) -> list[BookStructureNode]:
        nodes: list[BookStructureNode] = []
        for draft in cls._drafts(root):
            nodes.append(
                BookStructureNode(
                    id=draft.id or cls._revision_uuid("structure", revision_id, draft.stable_key),
                    stable_key=draft.stable_key,
                    type=draft.type,
                    title=draft.title,
                    order=draft.order,
                    source_node_ids=draft.source_node_ids,
                    metadata=draft.metadata,
                )
            )
        return nodes

    @classmethod
    def _build_structure_node(
        cls,
        draft: _StructureDraft,
        refs: dict[str, list[BookContentReference]],
        revision_id: UUID,
    ) -> BookStructureNode:
        return BookStructureNode(
            id=draft.id or cls._revision_uuid("structure", revision_id, draft.stable_key),
            stable_key=draft.stable_key,
            type=draft.type,
            title=draft.title,
            order=draft.order,
            children=[
                cls._build_structure_node(child, refs, revision_id) for child in draft.children
            ],
            content_references=refs.get(draft.stable_key, []),
            source_node_ids=draft.source_node_ids,
            metadata=draft.metadata,
        )

    @classmethod
    def _build_semantic_relationships(
        cls,
        *,
        units: list[LearningUnit],
        nodes: list[DocumentNode],
        content_blocks: list[BookContentBlock],
        structure_nodes: list[BookStructureNode],
        mappings: list[BookLearningUnitMapping],
        eligible_learning_unit_ids: list[UUID],
        concept_map: ConceptMap | None,
        concept_version_bindings: dict[UUID, ConceptVersionBinding],
        processing_run_id: UUID | None,
        revision_id: UUID,
    ) -> list[BookSemanticRelationship]:
        """Build finite revision-owned edges from explicit run/source evidence."""
        if processing_run_id is None:
            return []

        node_by_id = {node.id: node for node in nodes}
        source_ids = set(node_by_id)
        unit_by_id = {unit.id: unit for unit in units}
        eligible_ids = set(eligible_learning_unit_ids)
        concepts = {
            concept.id: concept for concept in (concept_map.concepts if concept_map else [])
        }
        if concept_map is not None and len(concepts) != len(concept_map.concepts):
            raise ValueError("ConceptMap contains duplicate semantic IDs")
        for semantic_id, binding in concept_version_bindings.items():
            concept = concepts.get(semantic_id)
            if concept is None or binding.semantic_id != semantic_id:
                raise ValueError("Concept version bindings must match ConceptMap identities")
            if binding.processing_run_id != processing_run_id:
                raise ValueError("Concept version bindings must belong to the exact ProcessingRun")
            if binding.version_digest != concept_version_digest(concept):
                raise ValueError("Concept version binding digest does not match the ConceptMap")

        raw_relationships: list[BookSemanticRelationship] = []

        def evidence(
            kind: str,
            source_node_ids: set[UUID] | list[UUID],
            *,
            claim: BookSemanticEvidenceClaim,
            reference: str | None = None,
            details: dict[str, Any] | None = None,
        ) -> list[BookSemanticRelationshipEvidence]:
            anchored = sorted(set(source_node_ids) & source_ids, key=str)
            locations = [
                BookSourceLocation(source_node_id=source_id, location=node_by_id[source_id].source)
                for source_id in anchored
                if node_by_id[source_id].source is not None
            ]
            return [
                BookSemanticRelationshipEvidence(
                    kind=kind,
                    claim=claim,
                    source_node_ids=anchored,
                    source_locations=locations,
                    reference=reference,
                    details=details or {},
                )
            ]

        def finding(
            edge_key: str, code: str, message: str, details: dict[str, Any]
        ) -> ValidationDiagnostic:
            return ValidationDiagnostic(
                id=cls._revision_uuid(
                    "semantic-relationship-finding", revision_id, f"{edge_key}:{code}"
                ),
                code=code,
                severity=DiagnosticSeverity.WARNING,
                message=message,
                entity_key=edge_key,
                details=details,
            )

        def concept_endpoint(semantic_id: UUID) -> BookConceptEndpoint:
            concept = concepts.get(semantic_id)
            binding = concept_version_bindings.get(semantic_id)
            if concept is None:
                return BookConceptEndpoint(semantic_id=semantic_id)
            version_digest = concept_version_digest(concept)
            if binding is None:
                return BookConceptEndpoint(
                    semantic_id=semantic_id,
                    version_digest=version_digest,
                )
            return BookConceptEndpoint(
                semantic_id=semantic_id,
                version_digest=version_digest,
                storage_id=binding.storage_id,
                processing_run_id=binding.processing_run_id,
            )

        def add_relationship(relationship: BookSemanticRelationship) -> None:
            raw_relationships.append(relationship)

        # A Book target supports each objective carried by a source-anchored unit
        # mapping. Ambiguous and inferred mappings remain non-authoritative.
        for mapping in mappings:
            unit = unit_by_id.get(mapping.learning_unit_id)
            if unit is None or mapping.learning_unit_id not in eligible_ids:
                continue
            objective_texts = [text.strip() for text in unit.learning_objectives if text.strip()]
            if not objective_texts:
                continue
            target = (
                BookSemanticTarget(
                    kind=BookSemanticTargetKind.STRUCTURE,
                    stable_key=mapping.structural_node_key,
                )
                if mapping.structural_node_key is not None
                else BookSemanticTarget(
                    kind=BookSemanticTargetKind.CONTENT,
                    stable_key=mapping.content_block_key,
                )
                if mapping.content_block_key is not None
                else None
            )
            if target is None:
                continue
            mapping_source_ids = {
                UUID(item.reference)
                for item in mapping.evidence
                if item.reference in {str(source_id) for source_id in source_ids}
            }
            mapping_status = (
                BookSemanticRelationshipStatus.ACCEPTED
                if mapping.status in {LearningMappingStatus.EXACT, LearningMappingStatus.SUPPORTED}
                and mapping_source_ids
                else BookSemanticRelationshipStatus.INFERRED
                if mapping.status == LearningMappingStatus.INFERRED
                else BookSemanticRelationshipStatus.UNRESOLVED
            )
            for objective_text in objective_texts:
                relation = BookSemanticRelationship(
                    type=BookSemanticRelationshipType.SUPPORTS_OBJECTIVE,
                    status=mapping_status,
                    confidence=mapping.confidence,
                    processing_run_id=processing_run_id,
                    book_target=target,
                    learning_unit_id=mapping.learning_unit_id,
                    objective_text=objective_text,
                    evidence=evidence(
                        "learning_unit_objective_source_mapping",
                        mapping_source_ids,
                        claim=SupportsObjectiveEvidenceClaim(
                            relationship_type=BookSemanticRelationshipType.SUPPORTS_OBJECTIVE,
                            learning_unit_id=mapping.learning_unit_id,
                            objective_text=objective_text,
                            book_target=target,
                        ),
                        reference=str(mapping.learning_unit_id),
                        details={"mapping_status": mapping.status.value},
                    ),
                    provenance={"derivation": "source_anchored_learning_unit_mapping"},
                )
                if mapping_status == BookSemanticRelationshipStatus.UNRESOLVED:
                    relation = relation.model_copy(
                        update={
                            "findings": [
                                finding(
                                    semantic_relationship_edge_key(relation),
                                    "OBJECTIVE_MAPPING_UNRESOLVED",
                                    "Objective support lacks an accepted source-anchored mapping.",
                                    {"learning_unit_id": str(mapping.learning_unit_id)},
                                )
                            ]
                        }
                    )
                add_relationship(relation)

        # LearningUnit.prerequisite_ids is an explicit dependent-side declaration.
        # Normalize it to prerequisite -> dependent; never derive these edges from
        # unit order, parent/child order, or document proximity.
        for dependent in units:
            for prerequisite_id in dependent.prerequisite_ids:
                prerequisite = unit_by_id.get(prerequisite_id)
                endpoints_known = (
                    prerequisite is not None
                    and prerequisite_id in eligible_ids
                    and dependent.id in eligible_ids
                )
                status = (
                    BookSemanticRelationshipStatus.ACCEPTED
                    if endpoints_known
                    else BookSemanticRelationshipStatus.UNRESOLVED
                )
                source_ids = cls._unit_source_ids(dependent)
                if prerequisite is not None:
                    source_ids.update(cls._unit_source_ids(prerequisite))
                relation = BookSemanticRelationship(
                    type=BookSemanticRelationshipType.LEARNING_UNIT_PREREQUISITE_OF,
                    status=status,
                    processing_run_id=processing_run_id,
                    prerequisite_learning_unit_id=prerequisite_id,
                    dependent_learning_unit_id=dependent.id,
                    evidence=evidence(
                        "explicit_learning_unit_prerequisite_ids",
                        source_ids,
                        claim=LearningUnitPrerequisiteEvidenceClaim(
                            relationship_type=(
                                BookSemanticRelationshipType.LEARNING_UNIT_PREREQUISITE_OF
                            ),
                            prerequisite_learning_unit_id=prerequisite_id,
                            dependent_learning_unit_id=dependent.id,
                            declaration_source="LearningUnit.prerequisite_ids",
                        ),
                        reference=str(dependent.id),
                        details={"declared_prerequisite_id": str(prerequisite_id)},
                    ),
                    provenance={"derivation": "explicit_learning_unit_prerequisite_ids"},
                )
                if not endpoints_known:
                    relation = relation.model_copy(
                        update={
                            "findings": [
                                finding(
                                    semantic_relationship_edge_key(relation),
                                    "LEARNING_UNIT_PREREQUISITE_UNRESOLVED",
                                    "A declared LearningUnit prerequisite is outside the eligible revision inventory.",
                                    {"prerequisite_learning_unit_id": str(prerequisite_id)},
                                )
                            ]
                        }
                    )
                add_relationship(relation)

        if concept_map is not None:
            # Concept coverage is emitted only for exact canonical source-node
            # overlap; no title, order, or proximity matching is used.
            for concept in concept_map.concepts:
                concept_source_ids = set(concept.source_node_ids) & source_ids
                if not concept_source_ids:
                    continue
                endpoint = concept_endpoint(concept.id)
                targets: list[tuple[BookSemanticTarget, set[UUID]]] = []
                for block in content_blocks:
                    overlap = concept_source_ids.intersection(block.source_node_ids)
                    if overlap:
                        targets.append(
                            (
                                BookSemanticTarget(
                                    kind=BookSemanticTargetKind.CONTENT,
                                    stable_key=block.stable_key,
                                ),
                                overlap,
                            )
                        )
                for structure in structure_nodes:
                    overlap = concept_source_ids.intersection(structure.source_node_ids)
                    if overlap:
                        targets.append(
                            (
                                BookSemanticTarget(
                                    kind=BookSemanticTargetKind.STRUCTURE,
                                    stable_key=structure.stable_key,
                                ),
                                overlap,
                            )
                        )
                for target, overlap in targets:
                    status = (
                        BookSemanticRelationshipStatus.ACCEPTED
                        if endpoint.storage_id is not None
                        else BookSemanticRelationshipStatus.UNRESOLVED
                    )
                    relation = BookSemanticRelationship(
                        type=BookSemanticRelationshipType.COVERS_CONCEPT,
                        status=status,
                        confidence=concept.importance,
                        processing_run_id=processing_run_id,
                        book_target=target,
                        concept=endpoint,
                        evidence=evidence(
                            "concept_canonical_source_node_overlap",
                            overlap,
                            claim=CoversConceptEvidenceClaim(
                                relationship_type=BookSemanticRelationshipType.COVERS_CONCEPT,
                                concept_semantic_id=concept.id,
                                book_target=target,
                            ),
                            reference=str(concept.id),
                            details={"concept_category": concept.category.value},
                        ),
                        provenance={"derivation": "exact_concept_source_node_overlap"},
                    )
                    if status == BookSemanticRelationshipStatus.UNRESOLVED:
                        relation = relation.model_copy(
                            update={
                                "findings": [
                                    finding(
                                        semantic_relationship_edge_key(relation),
                                        "CONCEPT_VERSION_UNRESOLVED",
                                        "The Concept semantic identity has no exact persisted version binding in this run.",
                                        {"concept_semantic_id": str(concept.id)},
                                    )
                                ]
                            }
                        )
                    add_relationship(relation)

            # ConceptExtractor's prerequisite relation direction is prerequisite
            # source -> dependent target. Its mined relations stay INFERRED and
            # retain the exact source nodes that supported the mention evidence.
            for concept_relation in concept_map.relationships:
                if concept_relation.relation_type != RelationType.PREREQUISITE:
                    continue
                metadata = concept_relation.metadata
                evidence_ids: set[UUID] = set()
                for raw_id in metadata.get("evidence_source_node_ids", []):
                    try:
                        source_id = UUID(str(raw_id))
                    except (TypeError, ValueError):
                        continue
                    if source_id in source_ids:
                        evidence_ids.add(source_id)
                prerequisite_concept = concept_endpoint(concept_relation.source_id)
                dependent_concept = concept_endpoint(concept_relation.target_id)
                exact_bindings = (
                    prerequisite_concept.storage_id is not None
                    and dependent_concept.storage_id is not None
                    and bool(evidence_ids)
                )
                status = (
                    BookSemanticRelationshipStatus.INFERRED
                    if exact_bindings
                    else BookSemanticRelationshipStatus.UNRESOLVED
                )
                relation = BookSemanticRelationship(
                    type=BookSemanticRelationshipType.CONCEPT_PREREQUISITE_OF,
                    status=status,
                    confidence=concept_relation.weight,
                    processing_run_id=processing_run_id,
                    prerequisite_concept=prerequisite_concept,
                    dependent_concept=dependent_concept,
                    evidence=evidence(
                        "concept_prerequisite_source_mention",
                        evidence_ids,
                        claim=ConceptPrerequisiteEvidenceClaim(
                            relationship_type=(
                                BookSemanticRelationshipType.CONCEPT_PREREQUISITE_OF
                            ),
                            prerequisite_concept_semantic_id=concept_relation.source_id,
                            dependent_concept_semantic_id=concept_relation.target_id,
                            relationship_source_id=concept_relation.source_id,
                            relationship_target_id=concept_relation.target_id,
                        ),
                        reference=str(concept_relation.source_id),
                        details={
                            "dependent_concept_id": str(concept_relation.target_id),
                            "concept_relationship_metadata": metadata,
                        },
                    ),
                    provenance={"derivation": "concept_prerequisite_candidate"},
                )
                if status == BookSemanticRelationshipStatus.UNRESOLVED:
                    relation = relation.model_copy(
                        update={
                            "findings": [
                                finding(
                                    semantic_relationship_edge_key(relation),
                                    "CONCEPT_PREREQUISITE_UNRESOLVED",
                                    "A concept prerequisite lacks exact same-run Concept versions or source mention evidence.",
                                    {
                                        "prerequisite_concept_id": str(concept_relation.source_id),
                                        "dependent_concept_id": str(concept_relation.target_id),
                                    },
                                )
                            ]
                        }
                    )
                add_relationship(relation)

        by_identity: dict[str, BookSemanticRelationship] = {}
        for relationship in raw_relationships:
            identity_key = semantic_relationship_edge_key(relationship)
            existing = by_identity.get(identity_key)
            if existing is None:
                by_identity[identity_key] = relationship
                continue
            status_values = {existing.status, relationship.status}
            merged_status = (
                BookSemanticRelationshipStatus.UNRESOLVED
                if BookSemanticRelationshipStatus.UNRESOLVED in status_values
                else BookSemanticRelationshipStatus.INFERRED
                if BookSemanticRelationshipStatus.INFERRED in status_values
                else BookSemanticRelationshipStatus.ACCEPTED
            )
            merged_evidence = {
                json.dumps(item.model_dump(mode="json"), sort_keys=True): item
                for item in [*existing.evidence, *relationship.evidence]
            }
            merged_findings = {
                json.dumps(item.model_dump(mode="json", exclude={"id"}), sort_keys=True): item
                for item in [*existing.findings, *relationship.findings]
            }
            derivations = {
                json.dumps(item, ensure_ascii=False, sort_keys=True)
                for item in (
                    existing.provenance.get("derivations", [existing.provenance]),
                    relationship.provenance.get("derivations", [relationship.provenance]),
                )
                for item in item
            }
            by_identity[identity_key] = BookSemanticRelationship.model_validate(
                {
                    **existing.model_dump(mode="python"),
                    "status": merged_status,
                    "confidence": min(
                        value
                        for value in (existing.confidence, relationship.confidence)
                        if value is not None
                    )
                    if existing.confidence is not None or relationship.confidence is not None
                    else None,
                    "evidence": list(merged_evidence.values()),
                    "findings": list(merged_findings.values()),
                    "provenance": {"derivations": sorted(derivations)},
                }
            )

        result: list[BookSemanticRelationship] = []
        for identity_key, relationship in sorted(by_identity.items()):
            finding_items = [
                item.model_copy(
                    update={
                        "id": cls._revision_uuid(
                            "semantic-relationship-finding",
                            revision_id,
                            f"{identity_key}:{item.code}",
                        ),
                        "entity_key": identity_key,
                    }
                )
                for item in relationship.findings
            ]
            result.append(
                relationship.model_copy(
                    update={
                        "id": cls._revision_uuid(
                            "semantic-relationship", revision_id, identity_key
                        ),
                        "findings": finding_items,
                    }
                )
            )
        return result

    @staticmethod
    def _unit_source_ids(unit: LearningUnit) -> set[UUID]:
        identifiers = set(unit.source_node_ids)
        for field_name in _LEARNING_UNIT_REFERENCE_FIELDS:
            identifiers.update(reference.node_id for reference in getattr(unit, field_name, []))
        return identifiers

    @classmethod
    def _learning_unit_mapping_inventory(
        cls, units: list[LearningUnit]
    ) -> list[LearningUnitMappingInput]:
        unit_ids = [unit.id for unit in units]
        if len(unit_ids) != len(set(unit_ids)):
            raise ValueError("LearningUnit IDs must be unique for Book mapping")

        inventory: list[LearningUnitMappingInput] = []
        for unit in units:
            content_reference_ids = {
                reference.node_id
                for field_name in _LEARNING_UNIT_REFERENCE_FIELDS
                for reference in getattr(unit, field_name, [])
            }
            inventory.append(
                LearningUnitMappingInput(
                    learning_unit_id=unit.id,
                    unit_type=unit.unit_type,
                    parent_id=unit.parent_id,
                    children_ids=sorted(set(unit.children_ids), key=str),
                    source_node_ids=sorted(set(unit.source_node_ids), key=str),
                    content_reference_node_ids=sorted(content_reference_ids, key=str),
                )
            )
        return sorted(inventory, key=lambda item: str(item.learning_unit_id))

    def _map_learning_units(
        self,
        units: list[LearningUnit],
        nodes: list[DocumentNode],
        content_by_source: dict[UUID, BookContentBlock],
        structure_nodes: list[BookStructureNode],
        revision_id: UUID,
    ) -> list[BookLearningUnitMapping]:
        known_ids = {node.id for node in nodes}
        ordered_units = sorted(units, key=lambda unit: str(unit.id))
        declared_sources = {unit.id: self._unit_source_ids(unit) for unit in ordered_units}
        unit_sources = {unit.id: declared_sources[unit.id] & known_ids for unit in units}
        unresolved_sources = {unit.id: declared_sources[unit.id] - known_ids for unit in units}
        owners: dict[UUID, list[LearningUnit]] = {}
        for unit in ordered_units:
            for source_id in unit_sources[unit.id]:
                owners.setdefault(source_id, []).append(unit)

        mappings: list[BookLearningUnitMapping] = []
        for unit in ordered_units:
            source_ids = unit_sources[unit.id]
            matched = sorted(source_ids, key=str)
            targets: list[tuple[str, str, set[UUID]]] = []
            for source_id in matched:
                block = content_by_source.get(source_id)
                if block is not None:
                    targets.append(("content", block.stable_key, {source_id}))
            for structure in structure_nodes:
                overlap = source_ids.intersection(structure.source_node_ids)
                if overlap:
                    targets.append(("structure", structure.stable_key, overlap))
            for target_kind, target_key, overlap in targets:
                competing = {
                    other.id
                    for source_id in overlap
                    for other in owners.get(source_id, [])
                    if other.id != unit.id
                }
                if competing:
                    status = LearningMappingStatus.AMBIGUOUS
                elif unresolved_sources[unit.id]:
                    status = LearningMappingStatus.INFERRED
                elif len(source_ids) == 1 and len(overlap) == 1:
                    status = LearningMappingStatus.EXACT
                else:
                    status = LearningMappingStatus.SUPPORTED
                method = LearningMappingMethod.STRUCTURAL_EVIDENCE
                evidence = [
                    LearningMappingEvidence(
                        kind="canonical_source_node_overlap",
                        reference=str(source_id),
                        grade=EvidenceGrade.HIGH
                        if status == LearningMappingStatus.EXACT
                        else EvidenceGrade.MEDIUM,
                        details={
                            "target_kind": target_kind,
                            "unresolved_source_node_count": len(unresolved_sources[unit.id]),
                        },
                    )
                    for source_id in sorted(overlap, key=str)
                ]
                identity = f"{unit.id}:{target_kind}:{target_key}:{status.value}"
                mappings.append(
                    BookLearningUnitMapping(
                        id=self._revision_uuid("learning-mapping", revision_id, identity),
                        learning_unit_id=unit.id,
                        structural_node_key=target_key if target_kind == "structure" else None,
                        content_block_key=target_key if target_kind == "content" else None,
                        method=method,
                        evidence=evidence,
                        status=status,
                        confidence=(
                            1.0
                            if status == LearningMappingStatus.EXACT
                            else 0.5
                            if status == LearningMappingStatus.INFERRED
                            else 0.75
                        ),
                        candidate_alternatives=sorted(competing, key=str),
                    )
                )
        return mappings
