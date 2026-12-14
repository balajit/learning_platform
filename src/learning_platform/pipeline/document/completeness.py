"""Independent completeness reconciliation for document extraction.

This module consumes captured evidence and derived representations. It does
not extract, classify, or repair PDF content; its job is to account for every
observed outcome and fail closed when a required linkage is missing.
"""

from __future__ import annotations

import hashlib
import json
from enum import StrEnum
from typing import TYPE_CHECKING, Any, Literal

from learning_platform.pipeline.document.extraction.models import SourceReference

if TYPE_CHECKING:
    from learning_platform.models.document import DocumentNode
    from learning_platform.pipeline.document.extraction.archive import ExtractionArchive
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


class CertificationStatus(StrEnum):
    """Whether mandatory evidence supports a certification claim."""

    CERTIFIED = "certified"
    NOT_CERTIFIED = "not_certified"
    UNAVAILABLE = "unavailable"


class CompletenessFinding(dict):
    """JSON-compatible invariant finding with a stable identity."""


AccountingOutcome = Literal[
    "represented",
    "transformed",
    "excluded",
    "unsupported",
    "failed",
    "unresolved",
    "not_applicable",
]


class CompletenessReport:
    """Immutable-by-convention report for extraction and projection coverage."""

    def __init__(
        self,
        *,
        document_id: str,
        extraction_status: CompletenessStatus,
        projection_status: CompletenessStatus,
        certification_status: CertificationStatus,
        census_status: str,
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
        accounting: list[dict[str, Any]],
        census_reconciliation: list[dict[str, Any]],
    ) -> None:
        self.document_id = document_id
        self.extraction_status = extraction_status
        self.projection_status = projection_status
        self.certification_status = certification_status
        self.census_status = census_status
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
        self.accounting = accounting
        self.census_reconciliation = census_reconciliation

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
            "schema_version": "3",
            "document_id": self.document_id,
            "extraction_status": self.extraction_status.value,
            "projection_status": self.projection_status.value,
            "certification_status": self.certification_status.value,
            "census_status": self.census_status,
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
            "accounting": self.accounting,
            "census_reconciliation": self.census_reconciliation,
        }

    def canonical_json(self) -> str:
        return json.dumps(self._payload(), sort_keys=True, separators=(",", ":"))


def verify_completeness(
    evidence: DocumentExtraction,
    layouts: list[PageLayout],
    nodes: list[DocumentNode],
    *,
    archive: ExtractionArchive | None = None,
    native_census: dict[int, dict[str, Any]] | None = None,
    native_census_status: str | None = None,
    archive_assets: list[Any] | None = None,
    node_validation_failures: list[dict[str, Any]] | None = None,
    source_atom_inventory: tuple[Any, ...] | None = None,
    document_flow: tuple[Any, ...] | None = None,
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
    accounting: list[dict[str, Any]] = []
    census_reconciliation: list[dict[str, Any]] = []
    if source_atom_inventory is not None or document_flow is not None:
        from learning_platform.pipeline.document.table_contracts import validate_document_flow

        flow_validation = validate_document_flow(
            evidence.document_id,
            tuple(source_atom_inventory or ()),
            tuple(document_flow or ()),
            target_ids={str(node.id) for node in nodes},
        )
        if not flow_validation.valid:
            detail = "; ".join(
                f"{item.code}:{item.source_atom_id}" for item in flow_validation.findings
            )
            findings.append(_finding("document_source_atom_flow", "failed", None, detail))
            failed.extend(
                {
                    "scope": "document",
                    "source_atom_id": item.source_atom_id,
                    "reason": item.message,
                }
                for item in flow_validation.findings
            )
        dispositions = {
            row.source_atom_id: row.representation.value for row in flow_validation.dispositions
        }
        blocking_outcomes = {
            "empty",
            "absent",
            "excluded",
            "unresolved",
            "failed",
            "extraction_failure",
            "unsupported",
        }
        for item in tuple(source_atom_inventory or ()):
            outcome = dispositions.get(item.source_atom_id, "unaccounted")
            status = "represented" if outcome in {"canonical_table", "ordinary_flow"} else outcome
            if not flow_validation.valid:
                status = "failed"
            accounting.append(
                _accounting(
                    "canonical",
                    "source_atom",
                    item.source_atom_id,
                    status,
                    outcome,
                )
            )
            if outcome in blocking_outcomes or outcome == "unaccounted":
                detail = f"source atom disposition is {outcome}"
                failed.append(
                    {
                        "scope": "document",
                        "source_atom_id": item.source_atom_id,
                        "reason": detail,
                    }
                )
                findings.append(
                    _finding(
                        "source_atom_disposition",
                        "failed",
                        item.page_number,
                        detail,
                    )
                )
    census_status = native_census_status or (
        "succeeded" if native_census is not None else "unavailable"
    )
    if census_status != "succeeded":
        detail = f"native census is {census_status}; native inventory is not certified"
        findings.append(_finding("native_census_availability", "failed", None, detail))
        failed.append({"reason": detail})
        accounting.append(
            _accounting(
                "native",
                "census",
                evidence.document_id,
                "unavailable",
                detail,
            )
        )
    else:
        census_reconciliation = _reconcile_native_census(evidence, native_census)
        for item in census_reconciliation:
            if item["disposition"] == "matched":
                accounting.append(
                    _accounting(
                        "native",
                        item["native_category"],
                        item["scope"],
                        "represented",
                        "native census matches archived evidence",
                    )
                )
                continue
            detail = (
                f"native {item['native_category']}={item['observed']} does not match "
                f"archived {item['archive_category']}={item['expected']}"
            )
            failed.append(
                {
                    "scope": "native_census",
                    "page": item.get("page"),
                    "category": item["native_category"],
                    "reason": detail,
                }
            )
            findings.append(
                _finding(
                    "native_census_reconciliation",
                    "failed",
                    item.get("page"),
                    detail,
                )
            )
            accounting.append(
                _accounting(
                    "native",
                    item["native_category"],
                    item["scope"],
                    "failed",
                    detail,
                )
            )
    for failure in evidence.failures:
        payload = failure.model_dump(mode="json")
        failed.append({"scope": "document", **payload})
        findings.append(
            _finding(
                "document_failure",
                "failed",
                failure.page_number,
                failure.code,
            )
        )
        accounting.append(
            _accounting(
                "document",
                "failure",
                failure.element_reference or failure.code,
                "failed",
                failure.message,
            )
        )
    for coverage in evidence.coverage:
        status = coverage.status.value
        accounting.append(
            _accounting(
                "document",
                coverage.facet,
                f"{evidence.document_id}/{coverage.facet}",
                "represented"
                if status in {"observed", "absent", "partial"}
                else "unsupported"
                if status == "unsupported"
                else "failed",
                coverage.detail or f"document facet is {status}",
            )
        )
        # Page-level coverage is reconciled by the page loop below so a
        # missing/partial page is never counted twice. Other failed document
        # facets are document-scope failures and must affect certification.
        if status == "failed" and coverage.facet != "pages":
            failed.append(
                {
                    "scope": "document",
                    "facet": coverage.facet,
                    "reason": coverage.detail or "document facet capture failed",
                }
            )
            findings.append(
                _finding(
                    "document_coverage",
                    "failed",
                    None,
                    coverage.facet,
                )
            )
    ocr = {
        "required": 0,
        "completed": 0,
        "failed": 0,
        "empty": 0,
        "excluded": 0,
        "unresolved": 0,
    }
    provenance = {"source_backed_nodes": 0, "traceable_nodes": 0, "unresolved_nodes": 0}
    for failure in node_validation_failures or []:
        failed.append(failure)
        findings.append(
            _finding(
                "canonical_consistency",
                "failed",
                int(failure.get("page", 0) or 0),
                str(failure.get("error", "node validation failed")),
            )
        )
        accounting.append(
            _accounting(
                "canonical",
                "node",
                failure.get("node_id"),
                "failed",
                "canonical node validation failed",
            )
        )

    reference_index = evidence.reference_index()
    _verify_archive_identity(
        evidence,
        archive,
        findings,
        failed,
        unresolved,
        accounting,
    )

    expected_pages = evidence.page_count
    for page_number in range(1, expected_pages + 1):
        page = pages.get(page_number)
        layout = layout_by_page.get(page_number)
        page_nodes = nodes_by_page.get(page_number, [])
        page_findings: list[dict[str, Any]] = []
        if page is None:
            failed.append(
                {
                    "page": page_number,
                    "reason": "page evidence is missing",
                }
            )
            page_findings.append(
                _finding(
                    "page_coverage",
                    "failed",
                    page_number,
                    "page evidence is missing",
                )
            )
            accounting.append(
                _accounting(
                    "archive",
                    "page",
                    f"{evidence.document_id}/page/{page_number}",
                    "failed",
                    "page evidence is missing",
                )
            )
        else:
            accounting.extend(_page_accounting(page))
            for resource in page.image_resources:
                if resource.extraction_failure:
                    failed.append(
                        {
                            "page": page_number,
                            "category": "image_resource",
                            "source_id": resource.source_reference.stable_id,
                            "reason": resource.extraction_failure,
                        }
                    )
                    page_findings.append(
                        _finding(
                            "image_occurrence_reconciliation",
                            "failed",
                            page_number,
                            resource.extraction_failure,
                        )
                    )
            for occurrence in page.image_occurrences:
                if occurrence.extraction_failure:
                    failed.append(
                        {
                            "page": page_number,
                            "category": "image_occurrence",
                            "source_id": occurrence.source_reference.stable_id,
                            "reason": occurrence.extraction_failure,
                        }
                    )
                    page_findings.append(
                        _finding(
                            "image_occurrence_reconciliation",
                            "failed",
                            page_number,
                            occurrence.extraction_failure,
                        )
                    )
            for table in page.tables:
                for cell in table.cells:
                    if cell.status not in {"extraction_failed", "no_extractable_text"}:
                        continue
                    cell_id = (
                        f"{table.source_reference.stable_id}/cell/"
                        f"{cell.row_index}.{cell.column_index}"
                    )
                    record = {
                        "page": page_number,
                        "category": "table_cell",
                        "source_id": cell_id,
                        "reason": (
                            "table cell extraction failed"
                            if cell.status == "extraction_failed"
                            else "table cell has no extractable text"
                        ),
                    }
                    if cell.status == "extraction_failed":
                        failed.append(record)
                    else:
                        unresolved.append(record)
                    page_findings.append(
                        _finding(
                            "table_cell_reconciliation",
                            "failed" if cell.status == "extraction_failed" else "unresolved",
                            page_number,
                            record["reason"],
                        )
                    )
            for failure in page.failures:
                failed.append(failure.model_dump(mode="json"))
                page_findings.append(
                    _finding(
                        "source_preservation",
                        "failed",
                        page_number,
                        failure.code,
                    )
                )
                accounting.append(
                    _accounting(
                        "archive",
                        "element",
                        failure.element_reference,
                        "failed",
                        failure.message,
                    )
                )
            for coverage in page.coverage:
                if coverage.status.value == "failed":
                    failure = {
                        "page": page_number,
                        "facet": coverage.facet,
                        "reason": coverage.detail,
                    }
                    failed.append(failure)
                    page_findings.append(
                        _finding(
                            "source_preservation",
                            "failed",
                            page_number,
                            coverage.facet,
                        )
                    )
                    accounting.append(
                        _accounting(
                            "archive",
                            coverage.facet,
                            f"page:{page_number}",
                            "failed",
                            coverage.detail or "capture facet failed",
                        )
                    )
                elif coverage.status.value == "unsupported":
                    accounting.append(
                        _accounting(
                            "archive",
                            coverage.facet,
                            f"page:{page_number}",
                            "unsupported",
                            coverage.detail or "capture facet unsupported",
                        )
                    )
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
                if outcome.status == "ocr_completed":
                    provenance_errors = _ocr_provenance_errors(
                        outcome,
                        reference_index,
                    )
                    if provenance_errors:
                        ocr["unresolved"] += 1
                        for reason in provenance_errors:
                            unresolved.append(
                                {
                                    "page": page_number,
                                    "region_id": outcome.region_id,
                                    "reason": reason,
                                }
                            )
                            page_findings.append(
                                _finding(
                                    "ocr_provenance",
                                    "failed",
                                    page_number,
                                    reason,
                                )
                            )
                            accounting.append(
                                _accounting(
                                    "archive",
                                    "ocr_region",
                                    outcome.region_id,
                                    "unresolved",
                                    reason,
                                )
                            )
                if outcome.status in {"ocr_failed", "ocr_empty", "unresolved"}:
                    if outcome.status in {"ocr_empty", "unresolved"}:
                        ocr["unresolved"] += 1
                    unresolved.append(
                        {
                            "page": page_number,
                            "region_id": outcome.region_id,
                            "reason": outcome.detail,
                        }
                    )
                    accounting.append(
                        _accounting(
                            "archive",
                            "ocr_region",
                            outcome.region_id,
                            "failed" if outcome.status == "ocr_failed" else "unresolved",
                            outcome.detail or outcome.status,
                        )
                    )
                elif outcome.status == "intentionally_excluded":
                    accounting.append(
                        _accounting(
                            "archive",
                            "ocr_region",
                            outcome.region_id,
                            "excluded",
                            outcome.detail or "intentionally excluded",
                        )
                    )
        for node in page_nodes:
            node_result = _resolve_node_references(node, evidence, reference_index)
            status = node_result["status"]
            refs = node_result["references"]
            provenance["source_backed_nodes"] += int(bool(refs))
            accounting.append(
                _accounting(
                    "canonical",
                    "node",
                    str(node.id),
                    status,
                    node_result["reason"],
                    target_id=str(node.id),
                )
            )
            if status in {"represented", "transformed", "not_applicable"}:
                provenance["traceable_nodes"] += 1
            else:
                provenance["unresolved_nodes"] += 1
                unresolved.append(
                    {
                        "page": page_number,
                        "node_id": str(node.id),
                        "reason": node_result["reason"],
                    }
                )
                page_findings.append(
                    _finding(
                        "provenance",
                        "failed",
                        page_number,
                        node_result["reason"],
                    )
                )
            for transformation_id in node_result["transformation_ids"]:
                if transformation_id not in reference_index:
                    unresolved.append(
                        {
                            "page": page_number,
                            "node_id": str(node.id),
                            "reason": f"transformation reference is unresolved: {transformation_id}",
                        }
                    )
                    accounting.append(
                        _accounting(
                            "transformation",
                            "transformation",
                            transformation_id,
                            "unresolved",
                            "transformation ID is not archived",
                            target_id=str(node.id),
                        )
                    )
                else:
                    accounting.append(
                        _accounting(
                            "transformation",
                            "transformation",
                            transformation_id,
                            "transformed",
                            "canonical node references archived transformation",
                            target_id=str(node.id),
                        )
                    )
        if layout is None:
            failed.append(
                {
                    "page": page_number,
                    "reason": "layout is missing",
                }
            )
            page_findings.append(
                _finding(
                    "layout_coverage",
                    "failed",
                    page_number,
                    "layout is missing",
                )
            )
        else:
            topology_rows, topology_unresolved, topology_findings = _layout_topology_accounting(
                layout, page_number
            )
            accounting.extend(topology_rows)
            unresolved.extend(topology_unresolved)
            page_findings.extend(topology_findings)
            math_rows, math_unresolved, math_findings = _layout_math_accounting(
                layout, page_number
            )
            accounting.extend(math_rows)
            unresolved.extend(math_unresolved)
            page_findings.extend(math_findings)
            table_math_rows, table_math_unresolved, table_math_findings = (
                _canonical_table_math_accounting(page_nodes, layout, page_number)
            )
            accounting.extend(table_math_rows)
            unresolved.extend(table_math_unresolved)
            page_findings.extend(table_math_findings)
        page_reports.append(
            {
                "page": page_number,
                "native": native_census.get(page_number, {}) if native_census else {},
                "archived": _page_inventory(page),
                "normalized": _page_layout_inventory(layout),
                "semantic": _page_semantic_inventory(page_nodes),
                "ocr": [item.model_dump(mode="json") for item in page.ocr_regions] if page else [],
                "findings": page_findings,
                "status": "failed" if page_findings else "complete",
            }
        )
        findings.extend(page_findings)
    for page_number, page_nodes in nodes_by_page.items():
        if page_number < 1 or page_number > expected_pages:
            for node in page_nodes:
                provenance["unresolved_nodes"] += 1
                unresolved.append(
                    {
                        "page": page_number,
                        "node_id": str(node.id),
                        "reason": "semantic node is outside source page coverage",
                    }
                )
                findings.append(
                    _finding(
                        "canonical_consistency",
                        "failed",
                        page_number,
                        str(node.id),
                    )
                )

    assets = (
        list(archive.assets)
        if archive_assets is None and archive is not None
        else (archive_assets or [])
    )
    asset_integrity = {
        "retained": len(assets),
        "expected": 0,
        "verified": 0,
        "failed": 0,
        "missing": 0,
    }
    expected_assets = _expected_asset_references(
        archive.evidence if archive is not None else evidence
    )
    asset_integrity["expected"] = len(expected_assets)
    provided_assets: dict[str, Any] = {}
    duplicate_assets: set[str] = set()
    for asset in assets:
        declared_digest = str(getattr(getattr(asset, "reference", None), "sha256", ""))
        if declared_digest in provided_assets:
            duplicate_assets.add(declared_digest)
        else:
            provided_assets[declared_digest] = asset
    for digest in sorted(duplicate_assets):
        asset_integrity["failed"] += 1
        failed.append({"asset": f"sha256:{digest}", "reason": "duplicate asset record"})
        findings.append(_finding("asset_integrity", "failed", None, f"sha256:{digest}"))
    for digest, reference in expected_assets.items():
        if digest not in provided_assets:
            asset_integrity["missing"] += 1
            failed.append({"asset": reference.asset_id, "reason": "asset payload is missing"})
            findings.append(_finding("asset_integrity", "failed", None, reference.asset_id))
    for asset in assets:
        digest = hashlib.sha256(asset.payload).hexdigest()
        if digest == asset.reference.sha256:
            asset_integrity["verified"] += 1
        else:
            asset_integrity["failed"] += 1
            failed.append({"asset": asset.reference.asset_id, "reason": "digest mismatch"})
            findings.append(_finding("asset_integrity", "failed", None, asset.reference.asset_id))

    if len(pages) != expected_pages:
        findings.append(
            _finding(
                "page_coverage",
                "failed",
                None,
                f"{len(pages)} of {expected_pages}",
            )
        )
        accounting.append(
            _accounting(
                "archive",
                "page",
                evidence.document_id,
                "failed",
                f"{len(pages)} of {expected_pages} pages are archived",
            )
        )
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
        else CompletenessStatus.COMPLETE_WITH_WARNINGS
        if findings
        else CompletenessStatus.COMPLETE
    )
    certification_status = (
        CertificationStatus.UNAVAILABLE
        if census_status != "succeeded"
        else CertificationStatus.CERTIFIED
        if extraction_status == CompletenessStatus.COMPLETE
        and projection_status == CompletenessStatus.COMPLETE
        else CertificationStatus.NOT_CERTIFIED
    )
    return CompletenessReport(
        document_id=evidence.document_id,
        extraction_status=extraction_status,
        projection_status=projection_status,
        certification_status=certification_status,
        census_status=census_status,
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
        accounting=accounting,
        census_reconciliation=census_reconciliation,
    )


def _finding(invariant: str, severity: str, page: int | None, detail: str) -> dict[str, Any]:
    return {"invariant": invariant, "severity": severity, "page": page, "detail": detail}


def _ocr_provenance_errors(
    outcome: Any,
    reference_index: dict[str, object],
) -> list[str]:
    """Validate the archived lineage required for successful OCR."""
    errors: list[str] = []
    region_key = f"ocr/{outcome.region_id}"
    if reference_index.get(region_key) is not outcome:
        errors.append("OCR region is not indexed by its stable identity")
    if not outcome.provider or outcome.provider == "unknown":
        errors.append("OCR provider identity is unavailable")
    if outcome.render_scale is None:
        errors.append("OCR render scale is unavailable")
    occurrence = reference_index.get(outcome.source_image_reference or "")
    resource = reference_index.get(outcome.source_image_resource_reference or "")
    if occurrence is None:
        errors.append("OCR source image occurrence reference is unresolved")
    if resource is None:
        errors.append("OCR source image resource reference is unresolved")
    if occurrence is not None:
        linked_resource = getattr(
            getattr(occurrence, "resource_reference", None),
            "stable_id",
            None,
        )
        if linked_resource != outcome.source_image_resource_reference:
            errors.append("OCR occurrence/resource linkage is inconsistent")
    resource_digest = getattr(resource, "image_sha256", None)
    if not resource_digest or resource_digest != outcome.source_image_sha256:
        errors.append("OCR source image digest does not match archived resource")
    for transformation in outcome.transformations:
        transformation_value = reference_index.get(transformation.transformation_id)
        if transformation_value is None:
            errors.append(
                f"OCR transformation reference is unresolved: {transformation.transformation_id}"
            )
            continue
    if not outcome.transformations:
        errors.append("OCR outcome has no archived transformation record")
    return errors


def _accounting(
    layer: str,
    category: str,
    source_id: object,
    outcome: AccountingOutcome,
    reason: str,
    *,
    target_id: str | None = None,
) -> dict[str, Any]:
    row: dict[str, Any] = {
        "layer": layer,
        "category": category,
        "source_id": str(source_id) if source_id is not None else None,
        "outcome": outcome,
        "reason": reason,
    }
    if target_id is not None:
        row["target_id"] = target_id
    return row


def _page_accounting(page: PageExtraction) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    def add_collection(category: str, values: object) -> None:
        for value in values if isinstance(values, (tuple, list)) else ():
            reference = getattr(value, "source_reference", None)
            stable_id = getattr(reference, "stable_id", None)
            rows.append(
                _accounting(
                    "archive",
                    category,
                    stable_id,
                    "represented",
                    "native element captured in immutable page evidence",
                )
            )

    add_collection("text_block", page.text_blocks)
    add_collection("word", page.words)
    add_collection("image_resource", page.image_resources)
    add_collection("image_occurrence", page.image_occurrences)
    add_collection("drawing", page.drawings)
    add_collection("table", page.tables)
    add_collection("link", page.links)
    add_collection("annotation", page.annotations)
    add_collection("widget", page.widgets)
    for block in page.text_blocks:
        for line in block.lines:
            add_collection("text_line", (line,))
            for span in line.spans:
                add_collection("text_span", (span,))
                add_collection("character", span.characters)
    for table in page.tables:
        for cell in table.cells:
            outcome = "failed" if cell.status == "extraction_failed" else "represented"
            rows.append(
                _accounting(
                    "archive",
                    "table_cell",
                    f"{table.source_reference.stable_id}/cell/{cell.row_index}.{cell.column_index}",
                    outcome,
                    cell.status,
                )
            )
    for transformation in page.transformations:
        rows.append(
            _accounting(
                "transformation",
                "transformation",
                transformation.transformation_id,
                "transformed",
                "native transformation was captured",
            )
        )
    return rows


def _layout_topology_accounting(
    layout: PageLayout,
    page_number: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Account topology coordinates and physical observations in the layout.

    Archive table-cell capture and canonical topology ownership are separate
    layers. This ledger makes that distinction explicit and fail-closed for
    unresolved positions.
    """
    rows: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    table_index = 0

    def outcome(value: str, *, physical: bool) -> str:
        if value in {"unresolved", "missing_geometry", "geometry_uncertain"}:
            return "unresolved"
        if value == "extraction_failed":
            return "failed"
        if value == "physical_empty":
            return "explicitly_empty"
        if value == "merged_continuation":
            return "merged_into_logical_cell"
        if value in {"logical_cell", "observed_content"}:
            return "represented"
        return "unsupported" if physical else "unresolved"

    for block in layout.blocks_in_order():
        topology = getattr(block, "table_topology", None)
        if not isinstance(topology, dict):
            continue
        table_id = f"page/{page_number}/table/{table_index}"
        table_index += 1
        topology_status = str(topology.get("status", "valid"))
        topology_outcome = str(topology.get("outcome", "accepted"))
        if topology_status != "valid":
            reason = (
                f"topology status is {topology_status}: "
                f"{len(topology.get('findings') or [])} finding(s)"
            )
            rows.append(
                _accounting(
                    "canonical",
                    "table_topology",
                    table_id,
                    "unresolved",
                    reason,
                    target_id=table_id,
                )
            )
            unresolved.append(
                {
                    "page": page_number,
                    "table": table_id,
                    "reason": reason,
                }
            )
            findings.append(
                _finding(
                    "table_topology_validation",
                    "failed",
                    page_number,
                    table_id,
                )
            )
        elif topology_outcome != "accepted":
            outcome_state = {
                "unsupported": "unsupported",
                "degraded": "degraded",
                "unverified": "unresolved",
                "resource_unsafe": "failed",
                "unresolved": "unresolved",
            }.get(topology_outcome, "unresolved")
            reason = f"table topology outcome is {topology_outcome}"
            rows.append(
                _accounting(
                    "canonical",
                    "table_topology",
                    table_id,
                    outcome_state,
                    reason,
                    target_id=table_id,
                )
            )
            if outcome_state in {"unresolved", "degraded", "failed"}:
                unresolved.append(
                    {
                        "page": page_number,
                        "table": table_id,
                        "reason": reason,
                    }
                )
            findings.append(
                _finding(
                    "table_topology_outcome",
                    "failed",
                    page_number,
                    table_id,
                )
            )
        for row, column, disposition in topology.get("coordinate_dispositions") or ():
            state = outcome(str(disposition), physical=False)
            target = f"{table_id}/coordinate/{row}.{column}"
            rows.append(
                _accounting(
                    "canonical",
                    "table_coordinate",
                    target,
                    state,
                    f"logical coordinate disposition: {disposition}",
                    target_id=target,
                )
            )
            if state == "unresolved":
                unresolved.append(
                    {
                        "page": page_number,
                        "table": table_id,
                        "coordinate": [row, column],
                        "reason": f"logical coordinate disposition: {disposition}",
                    }
                )
                findings.append(
                    _finding(
                        "table_coordinate_conservation",
                        "failed",
                        page_number,
                        target,
                    )
                )
        for row, column, disposition in topology.get("physical_dispositions") or ():
            state = outcome(str(disposition), physical=True)
            target = f"{table_id}/physical/{row}.{column}"
            rows.append(
                _accounting(
                    "canonical",
                    "physical_table_cell",
                    target,
                    state,
                    f"physical observation disposition: {disposition}",
                    target_id=target,
                )
            )
            if state == "unresolved":
                unresolved.append(
                    {
                        "page": page_number,
                        "table": table_id,
                        "physical": [row, column],
                        "reason": f"physical observation disposition: {disposition}",
                    }
                )
                findings.append(
                    _finding(
                        "table_physical_conservation",
                        "failed",
                        page_number,
                        target,
                    )
                )
    return rows, unresolved, findings


def _math_result_accounting(
    result: dict[str, Any],
    equation_id: str,
    page_number: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Fail closed unless every parser token has one explicit AST owner or exclusion."""
    rows: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    tokens = list(result.get("tokens") or ())
    dispositions = list(result.get("token_dispositions") or ())
    ownership = {
        int(item.get("token_index", -1)): tuple(item.get("owner_node_paths") or ())
        for item in (result.get("token_ownership") or ())
        if isinstance(item, dict)
    }
    by_index: dict[int, list[dict[str, Any]]] = {}
    for item in dispositions:
        try:
            index = int(item.get("token_index"))
        except (TypeError, ValueError, AttributeError):
            continue
        by_index.setdefault(index, []).append(item)

    if (result.get("accounting") or {}).get("partition_valid") is not True:
        findings.append(_finding(
            "equation_token_conservation", "failed", page_number,
            f"{equation_id}: token partition is not valid",
        ))

    for token_index in range(len(tokens)):
        candidates = by_index.get(token_index, [])
        if len(candidates) != 1:
            disposition = "unresolved"
            reason = "missing_or_duplicate_token_disposition"
        else:
            item = candidates[0]
            disposition = str(item.get("disposition", "unresolved"))
            reason = str(item.get("reason", disposition))
        owner_paths = ownership.get(token_index, ())
        if disposition == "represented":
            if len(owner_paths) != 1:
                disposition = "unresolved"
                reason = "represented_token_does_not_have_exactly_one_parser_node_owner"
        elif disposition == "excluded":
            if owner_paths:
                disposition = "unresolved"
                reason = "excluded_token_has_parser_node_owner"
        else:
            disposition = "unresolved"

        state = "represented" if disposition == "represented" else (
            "excluded" if disposition == "excluded" else "unresolved"
        )
        target = f"{equation_id}/token/{token_index}"
        rows.append(_accounting(
            "canonical", "equation_token", target, state, reason, target_id=target
        ))
        if state == "unresolved":
            unresolved.append({
                "page": page_number,
                "equation": equation_id,
                "token_index": token_index,
                "reason": reason,
            })
            findings.append(_finding(
                "equation_token_conservation", "failed", page_number, target
            ))

    extra_indexes = sorted(index for index in by_index if index < 0 or index >= len(tokens))
    if extra_indexes:
        findings.append(_finding(
            "equation_token_conservation", "failed", page_number,
            f"{equation_id}: token dispositions reference out-of-range indexes {extra_indexes}",
        ))

    status = str(result.get("status", "unresolved"))
    if status not in {"reconstructed", "reconstructed_with_warnings"} or unresolved:
        reason = f"math reconstruction status: {status}; unresolved tokens: {len(unresolved)}"
        rows.append(_accounting(
            "canonical", "equation", equation_id, "unresolved", reason, target_id=equation_id
        ))
        if status not in {"reconstructed", "reconstructed_with_warnings"}:
            unresolved.append({"page": page_number, "equation": equation_id, "reason": reason})
            findings.append(_finding(
                "equation_reconstruction", "failed", page_number, equation_id
            ))
    return rows, unresolved, findings


def _layout_math_accounting(
    layout: PageLayout,
    page_number: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Account cached math reconstruction tokens and unresolved misses."""
    rows: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    line_index = 0
    for block in layout.blocks_in_order():
        for line in getattr(block, "lines", ()) or ():
            result = getattr(line, "math_reconstruction", None)
            if isinstance(result, dict):
                equation_id = f"page/{page_number}/equation/{line_index}"
                result_rows, result_unresolved, result_findings = _math_result_accounting(
                    result, equation_id, page_number
                )
                rows.extend(result_rows)
                unresolved.extend(result_unresolved)
                findings.extend(result_findings)
            line_index += 1
    return rows, unresolved, findings


def _canonical_table_math_accounting(
    nodes: list[DocumentNode],
    layout: PageLayout,
    page_number: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Account table-cell math results not already represented by layout lines."""
    known_results: set[str] = set()
    for block in layout.blocks_in_order():
        for line in getattr(block, "lines", ()) or ():
            result = getattr(line, "math_reconstruction", None)
            if isinstance(result, dict):
                known_results.add(json.dumps(result, sort_keys=True, ensure_ascii=False))

    rows: list[dict[str, Any]] = []
    unresolved: list[dict[str, Any]] = []
    findings: list[dict[str, Any]] = []
    for node in nodes:
        content = node.content
        if getattr(content, "type", None) != "table":
            continue
        for row_index, row in enumerate(getattr(content, "rows", ()) or ()):
            for column_index, cell in enumerate(getattr(row, "cells", ()) or ()):
                metadata = getattr(cell, "metadata", {}) or {}
                payload = metadata.get("math_reconstruction")
                if isinstance(payload, dict):
                    results = [payload]
                elif isinstance(payload, (list, tuple)):
                    results = list(payload)
                else:
                    continue
                for result_index, result in enumerate(results):
                    if not isinstance(result, dict):
                        continue
                    signature = json.dumps(result, sort_keys=True, ensure_ascii=False)
                    if signature in known_results:
                        continue
                    known_results.add(signature)
                    equation_id = (
                        f"page/{page_number}/table/{node.id}/row/{row_index}/"
                        f"cell/{column_index}/math/{result_index}"
                    )
                    result_rows, result_unresolved, result_findings = _math_result_accounting(
                        result, equation_id, page_number
                    )
                    rows.extend(result_rows)
                    unresolved.extend(result_unresolved)
                    findings.extend(result_findings)
    return rows, unresolved, findings

def _resolve_node_references(
    node: DocumentNode,
    evidence: DocumentExtraction,
    reference_index: dict[str, object],
) -> dict[str, Any]:
    metadata = node.metadata if isinstance(node.metadata, dict) else {}
    provenance_status = metadata.get("provenance_status")
    if metadata.get("workspace") is True or provenance_status in {"synthetic", "not_applicable"}:
        return {
            "status": "not_applicable",
            "reason": "canonical node is explicitly synthetic",
            "references": (),
            "transformation_ids": (),
        }
    references: list[str] = []
    if node.source.element_ref:
        references.append(node.source.element_ref)
    for value in metadata.get("extraction_source_references", []) or []:
        if isinstance(value, str) and value not in references:
            references.append(value)
    if not references:
        return {
            "status": "unresolved",
            "reason": "source reference missing",
            "references": (),
            "transformation_ids": tuple(metadata.get("extraction_transformation_ids", ()) or ()),
        }
    for value in references:
        try:
            reference = SourceReference.from_stable_id(value)
        except ValueError as exc:
            return {
                "status": "unresolved",
                "reason": f"invalid source reference: {exc}",
                "references": tuple(references),
                "transformation_ids": tuple(
                    metadata.get("extraction_transformation_ids", ()) or ()
                ),
            }
        if reference.document_id != evidence.document_id:
            return {
                "status": "unresolved",
                "reason": "source reference belongs to another document",
                "references": tuple(references),
                "transformation_ids": tuple(
                    metadata.get("extraction_transformation_ids", ()) or ()
                ),
            }
        if node.page is not None and reference.page_number != int(node.page):
            return {
                "status": "unresolved",
                "reason": "source reference belongs to another page",
                "references": tuple(references),
                "transformation_ids": tuple(
                    metadata.get("extraction_transformation_ids", ()) or ()
                ),
            }
        if reference.stable_id not in reference_index:
            return {
                "status": "unresolved",
                "reason": f"source reference is not present in archived evidence: {value}",
                "references": tuple(references),
                "transformation_ids": tuple(
                    metadata.get("extraction_transformation_ids", ()) or ()
                ),
            }
        source_value = reference_index[reference.stable_id]
        representation = getattr(source_value, "text_representation", None)
        if getattr(representation, "mapping_status", None) in {
            "heuristic_recovery",
            "unresolved",
        }:
            return {
                "status": "unresolved",
                "reason": "source text mapping is heuristic, unresolved, or lossy",
                "references": tuple(references),
                "transformation_ids": tuple(
                    metadata.get("extraction_transformation_ids", ()) or ()
                ),
            }
    transformations = tuple(
        item
        for item in metadata.get("extraction_transformation_ids", ()) or ()
        if isinstance(item, str)
    )
    return {
        "status": "transformed" if transformations else "represented",
        "reason": "canonical references resolve to archived native evidence",
        "references": tuple(references),
        "transformation_ids": transformations,
    }


def _verify_archive_identity(
    evidence: DocumentExtraction,
    archive: ExtractionArchive | None,
    findings: list[dict[str, Any]],
    failed: list[dict[str, Any]],
    unresolved: list[dict[str, Any]],
    accounting: list[dict[str, Any]],
) -> None:
    if archive is None:
        accounting.append(
            _accounting(
                "archive",
                "archive",
                evidence.document_id,
                "failed",
                "completeness was called without an ExtractionArchive",
            )
        )
        failed.append(
            {
                "reason": "completeness was called without an ExtractionArchive",
            }
        )
        findings.append(
            _finding(
                "archive_identity",
                "failed",
                None,
                "completeness was called without an ExtractionArchive",
            )
        )
        return
    archive_digest = archive.evidence.evidence_digest()
    if archive_digest != evidence.evidence_digest():
        failed.append({"reason": "archive evidence does not match verifier evidence"})
        accounting.append(
            _accounting(
                "archive",
                "archive",
                archive.archive_id,
                "failed",
                "archive evidence digest differs from verifier evidence",
            )
        )
        findings.append(
            _finding(
                "archive_identity",
                "failed",
                None,
                "archive evidence does not match verifier evidence",
            )
        )
    manifest = archive.manifest
    if manifest.evidence_sha256 != archive_digest:
        failed.append({"reason": "archive manifest evidence digest mismatch"})
        findings.append(
            _finding(
                "archive_identity",
                "failed",
                None,
                "archive manifest evidence digest mismatch",
            )
        )
    if manifest.document_id != evidence.document_id:
        failed.append({"reason": "archive document identity mismatch"})
        findings.append(
            _finding(
                "archive_identity",
                "failed",
                None,
                "archive document identity mismatch",
            )
        )
    if manifest.page_count != evidence.page_count:
        failed.append({"reason": "archive page count mismatch"})
        findings.append(
            _finding(
                "archive_identity",
                "failed",
                None,
                "archive page count mismatch",
            )
        )
    if manifest.extraction_schema_version != evidence.schema_version:
        failed.append({"reason": "archive schema version mismatch"})
        findings.append(
            _finding(
                "archive_identity",
                "failed",
                None,
                "archive schema version mismatch",
            )
        )
    accounting.append(
        _accounting(
            "archive",
            "archive",
            archive.archive_id,
            "represented",
            "manifest and archive identity were inspected",
        )
    )


def _expected_asset_references(evidence: DocumentExtraction) -> dict[str, Any]:
    """Return every content-addressed asset declared by captured evidence."""
    references: dict[str, Any] = {}
    resources = list(evidence.image_resources)
    resources.extend(resource for page in evidence.pages for resource in page.image_resources)
    for resource in resources:
        reference = getattr(resource, "asset_reference", None)
        digest = getattr(reference, "sha256", None)
        if reference is not None and isinstance(digest, str):
            references[digest] = reference
    return references


def _archived_inventory(evidence: DocumentExtraction) -> dict[str, int]:
    return {
        "pages": len(evidence.pages),
        "text_blocks": sum(len(page.text_blocks) for page in evidence.pages),
        "text_lines": sum(
            len(block.lines) for page in evidence.pages for block in page.text_blocks
        ),
        "text_spans": sum(
            len(line.spans)
            for page in evidence.pages
            for block in page.text_blocks
            for line in block.lines
        ),
        "characters": sum(
            len(span.characters)
            for page in evidence.pages
            for block in page.text_blocks
            for line in block.lines
            for span in line.spans
        ),
        "words": sum(len(page.words) for page in evidence.pages),
        "image_resources": sum(len(page.image_resources) for page in evidence.pages),
        "image_occurrences": sum(len(page.image_occurrences) for page in evidence.pages),
        "drawings": sum(len(page.drawings) for page in evidence.pages),
        "tables": sum(len(page.tables) for page in evidence.pages),
        "table_rows": sum(table.row_count for page in evidence.pages for table in page.tables),
        "table_cells": sum(len(table.cells) for page in evidence.pages for table in page.tables),
        "links": sum(len(page.links) for page in evidence.pages),
        "annotations": sum(len(page.annotations) for page in evidence.pages),
        "widgets": sum(len(page.widgets) for page in evidence.pages),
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


_CENSUS_ARCHIVE_CATEGORIES: tuple[tuple[str, str], ...] = (
    ("text_blocks", "text_blocks"),
    ("text_lines", "text_lines"),
    ("text_spans", "text_spans"),
    ("characters", "characters"),
    ("words", "words"),
    ("images", "image_resources"),
    ("image_occurrences", "image_occurrences"),
    ("pymupdf_tables", "tables"),
    ("table_rows", "table_rows"),
    ("table_cells", "table_cells"),
    ("links", "links"),
    ("annotations", "annotations"),
    ("widgets", "widgets"),
)


def _archived_page_census_inventory(page: PageExtraction | None) -> dict[str, int]:
    if page is None:
        return {}
    return {
        "text_blocks": len(page.text_blocks),
        "text_lines": sum(len(block.lines) for block in page.text_blocks),
        "text_spans": sum(len(line.spans) for block in page.text_blocks for line in block.lines),
        "characters": sum(
            len(span.characters)
            for block in page.text_blocks
            for line in block.lines
            for span in line.spans
        ),
        "words": len(page.words),
        "image_resources": len(page.image_resources),
        "image_occurrences": len(page.image_occurrences),
        "tables": len(page.tables),
        "table_rows": sum(table.row_count for table in page.tables),
        "table_cells": sum(len(table.cells) for table in page.tables),
        "links": len(page.links),
        "annotations": len(page.annotations),
        "widgets": len(page.widgets),
    }


def _reconcile_native_census(
    evidence: DocumentExtraction,
    native_census: dict[int, dict[str, Any]] | None,
) -> list[dict[str, Any]]:
    """Compare only categories with documented archive semantics.

    Native census categories such as vector segment counts, column bands, and
    image coverage are diagnostic rather than one-to-one archive inventories;
    they are intentionally not treated as failures here. Missing native keys
    mean that category was not observed by the census and are not coerced to
    zero.
    """
    if native_census is None:
        return []
    if not native_census and evidence.page_count == 0:
        return []
    if not native_census:
        return [
            {
                "scope": f"page:{page_number}",
                "page": page_number,
                "native_category": "page",
                "archive_category": "page",
                "observed": 0,
                "expected": 1,
                "disposition": "unexplained_mismatch",
            }
            for page_number in range(1, evidence.page_count + 1)
        ]
    pages = {page.page_number: page for page in evidence.pages}
    records: list[dict[str, Any]] = []
    census_pages = set(native_census)
    archive_pages = set(pages)
    for page_number in sorted(census_pages | archive_pages):
        census_page = native_census.get(page_number)
        archive_page = _archived_page_census_inventory(pages.get(page_number))
        if census_page is None:
            records.append(
                {
                    "scope": f"page:{page_number}",
                    "page": page_number,
                    "native_category": "page",
                    "archive_category": "page",
                    "observed": 0,
                    "expected": 1,
                    "disposition": "unexplained_mismatch",
                }
            )
            continue
        if page_number not in archive_pages:
            records.append(
                {
                    "scope": f"page:{page_number}",
                    "page": page_number,
                    "native_category": "page",
                    "archive_category": "page",
                    "observed": 1,
                    "expected": 0,
                    "disposition": "unexplained_mismatch",
                }
            )
            continue
        for native_category, archive_category in _CENSUS_ARCHIVE_CATEGORIES:
            if native_category not in census_page:
                continue
            observed = int(census_page.get(native_category, 0) or 0)
            expected = int(archive_page.get(archive_category, 0) or 0)
            records.append(
                {
                    "scope": f"page:{page_number}",
                    "page": page_number,
                    "native_category": native_category,
                    "archive_category": archive_category,
                    "observed": observed,
                    "expected": expected,
                    "disposition": "matched" if observed == expected else "unexplained_mismatch",
                }
            )
    return records


def _native_inventory(census: dict[int, dict[str, Any]] | None) -> dict[str, int]:
    if not census:
        return {"pages": 0, "text_lines": 0, "images": 0, "pymupdf_tables": 0}
    result = {
        "pages": len(census),
        "text_lines": sum(int(item.get("text_lines", 0)) for item in census.values()),
        "images": sum(int(item.get("images", 0)) for item in census.values()),
        "pymupdf_tables": sum(int(item.get("pymupdf_tables", 0)) for item in census.values()),
    }
    for category in (
        "text_blocks",
        "text_spans",
        "characters",
        "words",
        "image_resources",
        "image_occurrences",
        "drawings",
        "table_rows",
        "table_cells",
        "links",
        "annotations",
        "widgets",
        "ocr_regions",
        "failed_elements",
        "unsupported_elements",
    ):
        result[category] = sum(int(item.get(category, 0)) for item in census.values())
    return result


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
