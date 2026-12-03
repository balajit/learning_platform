"""Deterministic, read-only navigation projection for one persisted Book revision."""

from __future__ import annotations

import json
import re
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from learning_platform.models.book import (
    BookCandidateDecision,
    BookContentBlock,
    BookRevision,
    BookSourceLocation,
    BookStructuralCandidate,
    BookStructureNode,
    BookStructureType,
    CandidateEvidence,
    EvidenceGrade,
    ValidationDiagnostic,
)
from learning_platform.models.document import Heading, Link, Reference

_LEADING_HEADING_NUMBER_RE = re.compile(r"^\s*(\d+(?:\.\d+)*)\s*(?:[.):\-]|\s)")


class BookNavigationTargetKind(StrEnum):
    STRUCTURE = "structure"
    CONTENT = "content"


class BookNavigationLinkOrigin(StrEnum):
    SOURCE = "source"
    GENERATED = "generated"


class BookNavigationLinkKind(StrEnum):
    PARENT = "parent"
    CROSS_REFERENCE = "cross_reference"
    INTERNAL_LINK = "internal_link"
    UNSUPPORTED_REFERENCE = "unsupported_reference"
    UNSUPPORTED_LINK = "unsupported_link"


class BookNavigationLinkStatus(StrEnum):
    RESOLVED = "resolved"
    UNRESOLVED = "unresolved"


class BookNavigationNumber(BaseModel):
    """An evidenced source number; this projection does not synthesize ordinals."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    value: str = Field(min_length=1)
    origin: Literal["source_evidence"] = "source_evidence"
    evidence: CandidateEvidence


class BookNavigationTarget(BaseModel):
    """One unique revision-local target, independent of its tree placements."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    book_revision_id: UUID
    stable_key: str = Field(min_length=1)
    kind: BookNavigationTargetKind
    semantic_type: str = Field(min_length=1)
    title: str = ""
    source_node_ids: tuple[UUID, ...] = ()
    page_numbers: tuple[int, ...] = ()
    source_locations: tuple[BookSourceLocation, ...] = ()
    number: BookNavigationNumber | None = None


class BookNavigationPlacement(BaseModel):
    """One ordered placement of a target in the persisted hierarchy."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    target_key: str = Field(min_length=1)
    parent_key: str | None = None
    order: int = Field(ge=0)
    depth: int = Field(ge=0)


class BookNavigationLink(BaseModel):
    """Resolved same-revision navigation edge or explicit unresolved source link."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    book_revision_id: UUID
    origin: BookNavigationLinkOrigin
    kind: BookNavigationLinkKind
    status: BookNavigationLinkStatus
    source_key: str = Field(min_length=1)
    target_key: str | None = None
    source_target_node_id: UUID | None = None
    label: str = ""
    order: int | None = Field(default=None, ge=0)
    diagnostic_code: str | None = None


class BookNavigationIssue(BaseModel):
    """Deterministic diagnostic for non-authoritative projection evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(min_length=1)
    entity_key: str = Field(min_length=1)
    message: str = Field(min_length=1)
    details: dict[str, object] = Field(default_factory=dict)
    findings: tuple[ValidationDiagnostic, ...] = ()


class BookNavigationProjection(BaseModel):
    """Read-only navigation view over one exact hydrated BookRevision."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    book_revision_id: UUID
    source_document_id: UUID
    targets: tuple[BookNavigationTarget, ...]
    placements: tuple[BookNavigationPlacement, ...]
    links: tuple[BookNavigationLink, ...]
    issues: tuple[BookNavigationIssue, ...]

    @model_validator(mode="after")
    def targets_and_links_are_revision_local(self) -> BookNavigationProjection:
        target_keys = [target.stable_key for target in self.targets]
        if len(target_keys) != len(set(target_keys)):
            raise ValueError("navigation target stable keys must be unique")
        known_targets = set(target_keys)
        if any(target.book_revision_id != self.book_revision_id for target in self.targets):
            raise ValueError("navigation targets must belong to the projected BookRevision")
        for placement in self.placements:
            if placement.target_key not in known_targets:
                raise ValueError(
                    "navigation placement target must exist in the projected revision"
                )
            if placement.parent_key is not None and placement.parent_key not in known_targets:
                raise ValueError(
                    "navigation placement parent must exist in the projected revision"
                )
        for link in self.links:
            if link.book_revision_id != self.book_revision_id:
                raise ValueError("navigation links must belong to the projected BookRevision")
            if link.source_key not in known_targets:
                raise ValueError("navigation link source must exist in the projected revision")
            if link.status == BookNavigationLinkStatus.RESOLVED:
                if link.target_key not in known_targets or link.diagnostic_code is not None:
                    raise ValueError("resolved navigation links require an exact local target")
            elif link.target_key is not None or link.diagnostic_code is None:
                raise ValueError(
                    "unresolved navigation links must retain a diagnostic, not a target"
                )
            if link.origin == BookNavigationLinkOrigin.GENERATED and (
                link.kind != BookNavigationLinkKind.PARENT
                or link.status != BookNavigationLinkStatus.RESOLVED
            ):
                raise ValueError("generated navigation links must be resolved parent links")
            if (
                link.origin == BookNavigationLinkOrigin.SOURCE
                and link.kind == BookNavigationLinkKind.PARENT
            ):
                raise ValueError("source-authored links cannot use the generated parent relation")
        return self


def project_book_navigation(revision: BookRevision) -> BookNavigationProjection:
    """Project resolved revision structure and exact source anchors without mutation."""

    revision_id = revision.id
    content_by_key = {block.stable_key: block for block in revision.content_blocks}
    content_by_source = {
        source_id: block
        for block in revision.content_blocks
        for source_id in block.source_node_ids
    }
    candidates_by_key: dict[str, list[BookStructuralCandidate]] = {}
    for candidate in revision.structural_candidates:
        if candidate.resolved_structure_key is not None:
            candidates_by_key.setdefault(candidate.resolved_structure_key, []).append(candidate)

    targets_by_key: dict[str, BookNavigationTarget] = {}
    placements: list[BookNavigationPlacement] = []
    issues: list[BookNavigationIssue] = []
    source_anchor_targets: dict[UUID, set[str]] = {}

    def add_target(target: BookNavigationTarget, *, source_anchor: bool = True) -> None:
        if target.stable_key in targets_by_key:
            existing = targets_by_key[target.stable_key]
            if existing != target:
                raise ValueError(f"conflicting navigation target identity: {target.stable_key}")
            return
        targets_by_key[target.stable_key] = target
        if source_anchor:
            for source_node_id in target.source_node_ids:
                source_anchor_targets.setdefault(source_node_id, set()).add(target.stable_key)

    def visit_structure(node: BookStructureNode, parent_key: str | None, depth: int) -> None:
        number = _accepted_source_number(
            node,
            candidates_by_key.get(node.stable_key, []),
            content_by_source,
            issues,
        )
        page_numbers = _structure_page_numbers(node)
        target = BookNavigationTarget(
            book_revision_id=revision_id,
            stable_key=node.stable_key,
            kind=BookNavigationTargetKind.STRUCTURE,
            semantic_type=node.type.value,
            title=node.title,
            source_node_ids=tuple(sorted(node.source_node_ids, key=str)),
            page_numbers=page_numbers,
            number=number,
        )
        add_target(
            target,
            source_anchor=node.type
            not in {
                BookStructureType.BOOK,
                BookStructureType.UNSTRUCTURED_CONTENT,
            },
        )
        placements.append(
            BookNavigationPlacement(
                target_key=node.stable_key,
                parent_key=parent_key,
                order=node.order,
                depth=depth,
            )
        )

        for reference in sorted(
            node.content_references, key=lambda item: (item.order, item.content_block_key)
        ):
            block = content_by_key.get(reference.content_block_key)
            if block is None:
                # BookRevision validation rejects this state; keep the projection defensive.
                issues.append(
                    BookNavigationIssue(
                        code="CONTENT_TARGET_MISSING",
                        entity_key=f"{node.stable_key}:{reference.content_block_key}",
                        message="Persisted content reference has no matching content block.",
                    )
                )
                continue
            content_target = _content_target(revision_id, block)
            add_target(content_target)
            placements.append(
                BookNavigationPlacement(
                    target_key=block.stable_key,
                    parent_key=node.stable_key,
                    order=reference.order,
                    depth=depth + 1,
                )
            )

        for child in sorted(node.children, key=lambda item: (item.order, item.stable_key)):
            visit_structure(child, node.stable_key, depth + 1)

    visit_structure(revision.root, None, 0)

    for candidate in sorted(revision.structural_candidates, key=lambda item: item.candidate_key):
        if candidate.decision in {
            BookCandidateDecision.UNRESOLVED,
            BookCandidateDecision.REJECTED,
        }:
            issues.append(
                BookNavigationIssue(
                    code=f"STRUCTURAL_CANDIDATE_{candidate.decision.value.upper()}",
                    entity_key=candidate.candidate_key,
                    message="Candidate is retained as diagnostic evidence, not an authoritative target.",
                    details={
                        "proposed_type": candidate.proposed_type.value,
                        "source_node_ids": [
                            str(source_id) for source_id in candidate.source_node_ids
                        ],
                    },
                    findings=tuple(candidate.findings),
                )
            )

    projected_content_by_key = {
        key: block
        for key, block in content_by_key.items()
        if key in targets_by_key and targets_by_key[key].kind == BookNavigationTargetKind.CONTENT
    }
    links = _navigation_links(
        revision,
        placements,
        projected_content_by_key,
        source_anchor_targets,
        targets_by_key,
        issues,
    )
    targets = tuple(targets_by_key[key] for key in sorted(targets_by_key))
    issue_values = tuple(
        sorted(issues, key=lambda issue: (issue.entity_key, issue.code, issue.message))
    )
    return BookNavigationProjection(
        book_revision_id=revision_id,
        source_document_id=revision.manifest.source_document_id,
        targets=targets,
        placements=tuple(placements),
        links=tuple(links),
        issues=issue_values,
    )


def _content_target(revision_id: UUID, block: BookContentBlock) -> BookNavigationTarget:
    payload_type = getattr(block.payload, "type", type(block.payload).__name__.casefold())
    locations = tuple(
        sorted(
            block.source_locations,
            key=lambda item: (
                item.source_node_id.hex,
                item.location.page,
                item.location.file,
                item.location.offset,
                item.location.length,
                item.location.element_ref,
            ),
        )
    )
    pages = {location.location.page for location in locations if location.location.page > 0}
    if not pages:
        pages = _metadata_pages(block.metadata)
    title = (
        block.payload.text.plain_text
        if isinstance(block.payload, Heading)
        else getattr(block.payload, "title", "")
    )
    return BookNavigationTarget(
        book_revision_id=revision_id,
        stable_key=block.stable_key,
        kind=BookNavigationTargetKind.CONTENT,
        semantic_type=str(payload_type),
        title=title if isinstance(title, str) else "",
        source_node_ids=tuple(sorted(block.source_node_ids, key=str)),
        page_numbers=tuple(sorted(pages)),
        source_locations=locations,
    )


def _structure_page_numbers(node: BookStructureNode) -> tuple[int, ...]:
    return tuple(sorted(_metadata_pages(node.metadata)))


def _metadata_pages(metadata: dict[str, object]) -> set[int]:
    pages: set[int] = set()
    source_page = metadata.get("source_page")
    if isinstance(source_page, int) and not isinstance(source_page, bool) and source_page > 0:
        pages.add(source_page)
    source_pages = metadata.get("source_pages")
    if isinstance(source_pages, (list, tuple)):
        pages.update(
            value
            for value in source_pages
            if isinstance(value, int) and not isinstance(value, bool) and value > 0
        )
    return pages


def _accepted_source_number(
    node: BookStructureNode,
    candidates: list[BookStructuralCandidate],
    content_by_source: dict[UUID, BookContentBlock],
    issues: list[BookNavigationIssue],
) -> BookNavigationNumber | None:
    evidence_by_value: dict[str, CandidateEvidence] = {}
    for candidate in sorted(candidates, key=lambda item: item.candidate_key):
        if candidate.decision != BookCandidateDecision.ACCEPTED:
            continue
        candidate_source_ids = set(candidate.source_node_ids)
        if not candidate_source_ids.issubset(set(node.source_node_ids)):
            issues.append(
                BookNavigationIssue(
                    code="NUMBERING_CANDIDATE_STRUCTURE_MISMATCH",
                    entity_key=node.stable_key,
                    message="Accepted numbering candidate is not anchored to this structure node.",
                    details={"candidate_key": candidate.candidate_key},
                )
            )
            continue
        for evidence in sorted(
            candidate.numbering_evidence,
            key=lambda item: json.dumps(
                item.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
            ),
        ):
            value = evidence.details.get("number")
            if evidence.kind != "heading_numbering":
                continue
            anchor_value = evidence.details.get("anchor_node_id")
            heading_text = evidence.details.get("heading_text")
            mismatch = (
                not isinstance(anchor_value, str)
                or not isinstance(value, str)
                or not value.strip()
                or evidence.grade != EvidenceGrade.HIGH
                or len(evidence.source_node_ids) != 1
                or anchor_value != str(evidence.source_node_ids[0])
                or anchor_value not in {str(source_id) for source_id in candidate_source_ids}
                or heading_text != candidate.heading_text.strip()
            )
            source_node_id: UUID | None = None
            source_block: BookContentBlock | None = None
            if not mismatch:
                source_node_id = evidence.source_node_ids[0]
                source_block = content_by_source.get(source_node_id)
                mismatch = (
                    source_block is None
                    or not isinstance(source_block.payload, Heading)
                    or source_block.payload.text.plain_text.strip()
                    != candidate.heading_text.strip()
                )
            if not mismatch and source_block is not None:
                heading_number = source_block.payload.number.strip()
                if not heading_number:
                    match = _LEADING_HEADING_NUMBER_RE.match(
                        source_block.payload.text.plain_text.strip()
                    )
                    heading_number = match.group(1) if match is not None else ""
                mismatch = value.strip() != heading_number or evidence.details.get("depth") != len(
                    heading_number.split(".")
                )
            if mismatch:
                issues.append(
                    BookNavigationIssue(
                        code="NUMBERING_EVIDENCE_ANCHOR_MISMATCH",
                        entity_key=node.stable_key,
                        message="Numbering evidence is not bound to the exact accepted heading and was ignored.",
                        details={"candidate_key": candidate.candidate_key},
                    )
                )
                continue
            assert isinstance(value, str)
            evidence_by_value.setdefault(value.strip(), evidence)
    if len(evidence_by_value) > 1:
        issues.append(
            BookNavigationIssue(
                code="AMBIGUOUS_NUMBERING_EVIDENCE",
                entity_key=node.stable_key,
                message="Accepted source numbering evidence conflicts; no display number was selected.",
            )
        )
        return None
    if not evidence_by_value:
        return None
    value, evidence = next(iter(evidence_by_value.items()))
    return BookNavigationNumber(value=value, evidence=evidence)


def _navigation_links(
    revision: BookRevision,
    placements: list[BookNavigationPlacement],
    content_by_key: dict[str, BookContentBlock],
    source_anchor_targets: dict[UUID, set[str]],
    targets_by_key: dict[str, BookNavigationTarget],
    issues: list[BookNavigationIssue],
) -> list[BookNavigationLink]:
    links: list[BookNavigationLink] = []
    for placement in placements:
        if placement.parent_key is not None:
            links.append(
                BookNavigationLink(
                    book_revision_id=revision.id,
                    origin=BookNavigationLinkOrigin.GENERATED,
                    kind=BookNavigationLinkKind.PARENT,
                    status=BookNavigationLinkStatus.RESOLVED,
                    source_key=placement.target_key,
                    target_key=placement.parent_key,
                    order=placement.order,
                )
            )

    for block in sorted(content_by_key.values(), key=lambda item: item.stable_key):
        payload = block.payload
        if isinstance(payload, Reference):
            ref_type = payload.ref_type.casefold()
            if ref_type == "bibliographic":
                continue
            if ref_type != "cross":
                _append_unresolved_link(
                    links,
                    issues,
                    revision.id,
                    block.stable_key,
                    BookNavigationLinkKind.UNSUPPORTED_REFERENCE,
                    payload.target_id,
                    payload.label or payload.text,
                    "UNSUPPORTED_REFERENCE_TYPE",
                )
                continue
            _append_source_link(
                links,
                issues,
                revision.id,
                block.stable_key,
                BookNavigationLinkKind.CROSS_REFERENCE,
                payload.target_id,
                payload.label or payload.text,
                source_anchor_targets,
                targets_by_key,
            )
        elif isinstance(payload, Link):
            if payload.link_type == "external":
                continue
            if payload.link_type != "internal":
                _append_unresolved_link(
                    links,
                    issues,
                    revision.id,
                    block.stable_key,
                    BookNavigationLinkKind.UNSUPPORTED_LINK,
                    payload.target_id,
                    payload.text.plain_text,
                    "UNSUPPORTED_LINK_TARGET",
                )
                continue
            _append_source_link(
                links,
                issues,
                revision.id,
                block.stable_key,
                BookNavigationLinkKind.INTERNAL_LINK,
                payload.target_id,
                payload.text.plain_text,
                source_anchor_targets,
                targets_by_key,
            )
    return links


def _append_source_link(
    links: list[BookNavigationLink],
    issues: list[BookNavigationIssue],
    revision_id: UUID,
    source_key: str,
    kind: BookNavigationLinkKind,
    target_node_id: UUID | None,
    label: str,
    source_anchor_targets: dict[UUID, set[str]],
    targets_by_key: dict[str, BookNavigationTarget],
) -> None:
    if target_node_id is None:
        _append_unresolved_link(
            links,
            issues,
            revision_id,
            source_key,
            kind,
            None,
            label,
            "SOURCE_TARGET_ID_MISSING",
        )
        return
    targets = set(source_anchor_targets.get(target_node_id, set()))
    if len(targets) > 1:
        structural_targets = {
            key
            for key in targets
            if targets_by_key[key].kind == BookNavigationTargetKind.STRUCTURE
        }
        duplicate_heading_targets = {
            key
            for key in targets
            if targets_by_key[key].kind == BookNavigationTargetKind.CONTENT
            and targets_by_key[key].semantic_type == "heading"
        }
        if (
            len(structural_targets) == 1
            and targets == structural_targets | duplicate_heading_targets
        ):
            targets = structural_targets
    if len(targets) != 1:
        code = "SOURCE_TARGET_MISSING" if not targets else "SOURCE_TARGET_AMBIGUOUS"
        _append_unresolved_link(
            links,
            issues,
            revision_id,
            source_key,
            kind,
            target_node_id,
            label,
            code,
        )
        return
    links.append(
        BookNavigationLink(
            book_revision_id=revision_id,
            origin=BookNavigationLinkOrigin.SOURCE,
            kind=kind,
            status=BookNavigationLinkStatus.RESOLVED,
            source_key=source_key,
            target_key=next(iter(targets)),
            source_target_node_id=target_node_id,
            label=label,
        )
    )


def _append_unresolved_link(
    links: list[BookNavigationLink],
    issues: list[BookNavigationIssue],
    revision_id: UUID,
    source_key: str,
    kind: BookNavigationLinkKind,
    target_node_id: UUID | None,
    label: str,
    code: str,
) -> None:
    links.append(
        BookNavigationLink(
            book_revision_id=revision_id,
            origin=BookNavigationLinkOrigin.SOURCE,
            kind=kind,
            status=BookNavigationLinkStatus.UNRESOLVED,
            source_key=source_key,
            source_target_node_id=target_node_id,
            label=label,
            diagnostic_code=code,
        )
    )
    issues.append(
        BookNavigationIssue(
            code=code,
            entity_key=source_key,
            message="Source-authored navigation target is unresolved and was not guessed.",
        )
    )
