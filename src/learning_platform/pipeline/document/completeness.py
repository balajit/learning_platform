"""Independent completeness reconciliation for document extraction.

This module consumes captured evidence and derived representations. It does
not extract, classify, or repair PDF content; its job is to account for every
observed outcome and fail closed when a required linkage is missing.
"""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from learning_platform.models.document import DocumentNode
    from learning_platform.pipeline.document.extraction.models import (
        DocumentExtraction,
        PageExtraction,
    )
    from learning_platform.pipeline.document.models import PageLayout


class CompletenessStatus(StrEnum):
    COMPLETE = "complete"
    COMPLETE_WITH_WARNINGS = "complete_with_warnings"
    PARTIAL = "partial"
    FAILED = "failed"


class CompletenessFinding(dict):
    """JSON-compatible invariant finding with a stable identity."""


class CompletenessReport:
    """Immutable-by-convention report for extraction and projection coverage."""

    def __init__(
        self,
        *,
        document_id: str,
        extraction_status: CompletenessStatus,
        projection_status: CompletenessStatus,
        native_inventory: dict[str, int],
        archived_inventory: dict[str, int],
        normalized_inventory: dict[str, int],
        semantic_inventory: dict[str, int],
        excluded_elements: list[dict[str, Any]],
        failed_elements: list[dict[str, Any]],
        unresolved_elements: list[dict[str, Any]],
        ocr_coverage: dict[str, int],
        provenance_coverage: dict[str, int],
        asset_integrity: dict[str, int],
        page_reports: list[dict[str, Any]],
        findings: list[dict[str, Any]],
    ) -> None:
        self.document_id = document_id
        self.extraction_status = extraction_status
        self.projection_status = projection_status
        self.native_inventory = native_inventory
        self.archived_inventory = archived_inventory
        self.normalized_inventory = normalized_inventory
        self.semantic_inventory = semantic_inventory
        self.excluded_elements = excluded_elements
        self.failed_elements = failed_elements
        self.unresolved_elements = unresolved_elements
        self.ocr_coverage = ocr_coverage
        self.provenance_coverage = provenance_coverage
        self.asset_integrity = asset_integrity
        self.page_reports = page_reports
        self.findings = findings

    @property
    def report_id(self) -> str:
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()

    def model_dump(self) -> dict[str, Any]:
        payload = self._payload()
        return {
            **payload,
            "report_id": self.report_id,
        }

    def _payload(self) -> dict[str, Any]:
        return {
            "schema_version": "1",
            "document_id": self.document_id,
            "extraction_status": self.extraction_status.value,
            "projection_status": self.projection_status.value,
            "native_inventory": self.native_inventory,
            "archived_inventory": self.archived_inventory,
            "normalized_inventory": self.normalized_inventory,
            "semantic_inventory": self.semantic_inventory,
            "excluded_elements": self.excluded_elements,
            "failed_elements": self.failed_elements,
            "unresolved_elements": self.unresolved_elements,
            "ocr_coverage": self.ocr_coverage,
            "provenance_coverage": self.provenance_coverage,
            "asset_integrity": self.asset_integrity,
            "page_reports": self.page_reports,
            "findings": self.findings,
        }

    def canonical_json(self) -> str:
        return json.dumps(self._payload(), sort_keys=True, separators=(",", ":"))


def verify_completeness(
    evidence: DocumentExtraction,
    layouts: list[PageLayout],
    nodes: list[DocumentNode],
    *,
    native_census: dict[int, dict[str, Any]] | None = None,
    archive_assets: list[Any] | None = None,
    node_validation_failures: list[dict[str, Any]] | None = None,
) -> CompletenessReport:
    """Reconcile source evidence through canonical projection, fail-closed."""
    pages = {page.page_number: page for page in evidence.pages}
    layout_by_page = {layout.page_no: layout for layout in layouts}
    nodes_by_page: dict[int, list[DocumentNode]] = {}
    for node in nodes:
        nodes_by_page.setdefault(int(node.page or 0), []).append(node)

    findings: list[dict[str, Any]] = []
    page_reports: list[dict[str, Any]] = []
    archived = _archived_inventory(evidence)
    normalized = _normalized_inventory(layouts)
    semantic = _semantic_inventory(nodes)
    native = _native_inventory(native_census)
    excluded: list[dict[str, Any]] = []
    failed: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    ocr = {"required": 0, "completed": 0, "failed": 0, "empty": 0, "excluded": 0}
    provenance = {"source_backed_nodes": 0, "traceable_nodes": 0, "unresolved_nodes": 0}
    for failure in node_validation_failures or []:
        failed.append(failure)
        findings.append(_finding(
            "canonical_consistency",
            "failed",
            int(failure.get("page", 0) or 0),
            str(failure.get("error", "node validation failed")),
        ))

    expected_pages = evidence.page_count
    for page_number in range(1, expected_pages + 1):
        page = pages.get(page_number)
        layout = layout_by_page.get(page_number)
        page_nodes = nodes_by_page.get(page_number, [])
        page_findings: list[dict[str, Any]] = []
        if page is None:
            failed.append({
                "page": page_number,
                "reason": "page evidence is missing",
            })
            page_findings.append(_finding(
                "page_coverage", "failed", page_number, "page evidence is missing",
            ))
        else:
            for failure in page.failures:
                failed.append(failure.model_dump(mode="json"))
                page_findings.append(_finding(
                    "source_preservation",
                    "failed",
                    page_number,
                    failure.code,
                ))
            for coverage in page.coverage:
                if coverage.status.value in {"failed", "unsupported"}:
                    failed.append({
                        "page": page_number,
                        "facet": coverage.facet,
                        "reason": coverage.detail,
                    })
                    page_findings.append(_finding(
                        "source_preservation", "failed", page_number, coverage.facet,
                    ))
            for outcome in page.ocr_regions:
                key = {
                    "ocr_required": "required",
                    "ocr_completed": "completed",
                    "ocr_failed": "failed",
                    "ocr_empty": "empty",
                    "intentionally_excluded": "excluded",
                }.get(outcome.status)
                if key:
                    ocr[key] += 1
                if outcome.status in {"ocr_failed", "unresolved"}:
                    unresolved.append({
                        "page": page_number,
                        "region_id": outcome.region_id,
                        "reason": outcome.detail,
                    })
        for node in page_nodes:
            source_backed = bool(
                node.source.element_ref
                or node.metadata.get("extraction_source_references")
            )
            provenance["source_backed_nodes"] += int(source_backed)
            if source_backed:
                provenance["traceable_nodes"] += 1
            else:
                provenance["unresolved_nodes"] += 1
                unresolved.append({
                    "page": page_number,
                    "node_id": str(node.id),
                    "reason": "source reference missing",
                })
                page_findings.append(_finding(
                    "provenance", "failed", page_number, str(node.id),
                ))
        if layout is None:
            failed.append({
                "page": page_number,
                "reason": "layout is missing",
            })
            page_findings.append(_finding(
                "layout_coverage", "failed", page_number, "layout is missing",
            ))
        page_reports.append({
            "page": page_number,
            "native": native_census.get(page_number, {}) if native_census else {},
            "archived": _page_inventory(page),
            "normalized": _page_layout_inventory(layout),
            "semantic": _page_semantic_inventory(page_nodes),
            "ocr": [item.model_dump(mode="json") for item in page.ocr_regions] if page else [],
            "findings": page_findings,
            "status": "failed" if page_findings else "complete",
        })
        findings.extend(page_findings)
    for page_number, page_nodes in nodes_by_page.items():
        if page_number < 1 or page_number > expected_pages:
            for node in page_nodes:
                provenance["unresolved_nodes"] += 1
                unresolved.append({
                    "page": page_number,
                    "node_id": str(node.id),
                    "reason": "semantic node is outside source page coverage",
                })
                findings.append(_finding(
                    "canonical_consistency",
                    "failed",
                    page_number,
                    str(node.id),
                ))

    assets = archive_assets or []
    asset_integrity = {"retained": len(assets), "verified": 0, "failed": 0}
    for asset in assets:
        digest = hashlib.sha256(asset.payload).hexdigest()
        if digest == asset.reference.sha256:
            asset_integrity["verified"] += 1
        else:
            asset_integrity["failed"] += 1
            failed.append({"asset": asset.reference.asset_id, "reason": "digest mismatch"})
            findings.append(_finding("asset_integrity", "failed", None, asset.reference.asset_id))

    if len(pages) != expected_pages:
        findings.append(_finding(
            "page_coverage", "failed", None, f"{len(pages)} of {expected_pages}",
        ))
    if not pages and expected_pages:
        extraction_status = CompletenessStatus.FAILED
    elif failed or unresolved or asset_integrity["failed"]:
        extraction_status = CompletenessStatus.PARTIAL
    elif findings:
        extraction_status = CompletenessStatus.COMPLETE_WITH_WARNINGS
    else:
        extraction_status = CompletenessStatus.COMPLETE
    projection_status = (
        CompletenessStatus.FAILED
        if not pages and expected_pages
        else CompletenessStatus.PARTIAL
        if unresolved or failed
        else CompletenessStatus.COMPLETE_WITH_WARNINGS if findings
        else CompletenessStatus.COMPLETE
    )
    return CompletenessReport(
        document_id=evidence.document_id,
        extraction_status=extraction_status,
        projection_status=projection_status,
        native_inventory=native,
        archived_inventory=archived,
        normalized_inventory=normalized,
        semantic_inventory=semantic,
        excluded_elements=excluded,
        failed_elements=failed,
        unresolved_elements=unresolved,
        ocr_coverage=ocr,
        provenance_coverage=provenance,
        asset_integrity=asset_integrity,
        page_reports=page_reports,
        findings=findings,
    )


def _finding(invariant: str, severity: str, page: int | None, detail: str) -> dict[str, Any]:
    return {"invariant": invariant, "severity": severity, "page": page, "detail": detail}


def _archived_inventory(evidence: DocumentExtraction) -> dict[str, int]:
    return {
        "pages": len(evidence.pages),
        "text_blocks": sum(len(page.text_blocks) for page in evidence.pages),
        "words": sum(len(page.words) for page in evidence.pages),
        "images": sum(len(page.image_resources) for page in evidence.pages),
        "drawings": sum(len(page.drawings) for page in evidence.pages),
        "tables": sum(len(page.tables) for page in evidence.pages),
        "transformations": sum(len(page.transformations) for page in evidence.pages),
    }


def _normalized_inventory(layouts: list[PageLayout]) -> dict[str, int]:
    blocks = [block for layout in layouts for block in layout.blocks_in_order()]
    return {
        "pages": len(layouts),
        "blocks": len(blocks),
        "lines": sum(len(block.lines) for block in blocks),
    }


def _semantic_inventory(nodes: list[DocumentNode]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for node in nodes:
        key = getattr(node.content, "type", "unknown")
        counts[key] = counts.get(key, 0) + 1
    counts["nodes"] = len(nodes)
    return counts


def _native_inventory(census: dict[int, dict[str, Any]] | None) -> dict[str, int]:
    if not census:
        return {"pages": 0, "text_lines": 0, "images": 0, "pymupdf_tables": 0}
    return {
        "pages": len(census),
        "text_lines": sum(int(item.get("text_lines", 0)) for item in census.values()),
        "images": sum(int(item.get("images", 0)) for item in census.values()),
        "pymupdf_tables": sum(int(item.get("pymupdf_tables", 0)) for item in census.values()),
    }


def _page_inventory(page: PageExtraction | None) -> dict[str, int]:
    if page is None:
        return {}
    return {
        "text_blocks": len(page.text_blocks),
        "words": len(page.words),
        "images": len(page.image_resources),
        "tables": len(page.tables),
    }


def _page_layout_inventory(layout: PageLayout | None) -> dict[str, int]:
    if layout is None:
        return {}
    blocks = layout.blocks_in_order()
    return {"blocks": len(blocks), "lines": sum(len(block.lines) for block in blocks)}


def _page_semantic_inventory(nodes: list[DocumentNode]) -> dict[str, int]:
    return _semantic_inventory(nodes)
