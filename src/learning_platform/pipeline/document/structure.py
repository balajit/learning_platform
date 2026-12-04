"""Document pipeline stages 5–6 — structure + attach.

STRUCTURE reuses the unit builder and book assembler on emitted nodes:
blocks become nodes carrying ``metadata.block_group`` (the UI grouping
contract), so downstream code and the frontend work unchanged. The
pipeline value is all upstream (segment → resolve + verify);
structure/attach are thin adapters.

ATTACH assembles the book under the single canonical document id derived
from the file path — one file, one document, one book.
"""

from __future__ import annotations

import hashlib
import logging
import platform
import sys
from pathlib import Path
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from learning_platform.pipeline.document.completeness import verify_completeness
from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.extraction import (
    DocumentExtraction,
    ExtractionCoverage,
    build_extraction_archive,
    load_extraction_archive,
)
from learning_platform.pipeline.document.extraction.models import (
    DOCUMENT_FACETS,
    ExtractionFailure,
)

if TYPE_CHECKING:
    from learning_platform.pipeline.document.extraction import ExtractionArchive
    from learning_platform.pipeline.document.models import PageLayout

_LOG = logging.getLogger(__name__)


def _json_reference_counts(value: object) -> tuple[int, int]:
    """Count stable source and transformation references in a page model."""
    if isinstance(value, dict):
        references = value.get("source_reference")
        source_count = 1 if isinstance(references, dict) else 0
        transformation_count = 1 if isinstance(value.get("transformation_id"), str) else 0
        for item in value.values():
            nested_sources, nested_transformations = _json_reference_counts(item)
            source_count += nested_sources
            transformation_count += nested_transformations
        return source_count, transformation_count
    if isinstance(value, list):
        counts = [_json_reference_counts(item) for item in value]
        return sum(item[0] for item in counts), sum(item[1] for item in counts)
    return 0, 0


def _archive_path(source_path: str, archive_id: str) -> Path:
    return Path(f"{source_path}.extraction-archive-{archive_id}")


def _require_persisted_extraction_archive(
    source_path: str,
    extraction: object | None,
    *,
    expected_archive_id: str | None = None,
) -> str:
    """Return only an archive ID backed by the exact persisted archive file."""
    archive_id = getattr(extraction, "archive_id", None)
    manifest_id = getattr(extraction, "manifest_id", None)
    if not isinstance(archive_id, str) or not archive_id.strip():
        raise ValueError("Pagewise attach requires a real ExtractionBinding.archive_id")
    if expected_archive_id is not None and archive_id != expected_archive_id:
        raise ValueError("ExtractionBinding.archive_id does not match the extracted archive")
    if not isinstance(manifest_id, str) or not manifest_id.strip():
        raise ValueError("Pagewise attach requires a real ExtractionBinding.manifest_id")

    archive_path = _archive_path(source_path, archive_id)
    try:
        archive = load_extraction_archive(archive_path)
    except Exception as exc:  # noqa: BLE001 — no persisted/reusable archive means no candidate
        raise ValueError(
            "Pagewise attach requires a persisted, reusable ExtractionArchive"
        ) from exc
    if archive.archive_id != archive_id or archive.manifest_id != manifest_id:
        raise ValueError("Persisted ExtractionArchive does not match its ExtractionBinding")
    return archive_id


def _source_digest(source_path: str) -> tuple[str | None, int | None]:
    try:
        digest = hashlib.sha256()
        size = 0
        with Path(source_path).open("rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
                size += len(chunk)
        return digest.hexdigest(), size
    except OSError:
        return None, None


def _effective_extraction_configuration(
    evidence: DocumentExtraction,
    layouts: list[PageLayout],
    limits=None,
) -> dict[str, object]:
    """Return deterministic behavior-affecting configuration without secrets."""
    from dataclasses import asdict

    from learning_platform.pipeline.document.extraction import ExtractionLimits

    configured_limits = asdict(limits) if limits is not None else asdict(ExtractionLimits())
    resolved_limits = (limits or ExtractionLimits()).table_reconstruction_limits().as_dict()
    table_strategies = sorted(
        {
            str(observation.strategy)
            for layout in layouts
            for observation in getattr(layout, "table_candidate_observations", ())
            if getattr(observation, "strategy", None)
        }
    )
    ocr_policies = sorted(
        {
            (
                outcome.provider,
                outcome.provider_version,
                outcome.confidence_threshold,
                outcome.confidence_policy,
                outcome.render_scale,
            )
            for page in evidence.pages
            for outcome in page.ocr_regions
        }
    )
    return {
        "schema": "effective-extraction-configuration.v1",
        "runner": "document.v3",
        "native_capture": "pymupdf.page",
        "semantic_stages": ["segment", "detect", "resolve", "verify", "structure"],
        "configured_limits": configured_limits,
        "effective_table_limits": resolved_limits,
        "table_strategies": table_strategies,
        "ocr_policies": [list(item) for item in ocr_policies],
        "algorithms": {
            "normalization": "document-v3",
            "ocr_reconciliation": "ocr-region-v1",
            "table_reconciliation": "table-topology-v1",
        },
        "runtime": {
            "python": platform.python_version(),
            "python_implementation": platform.python_implementation(),
            "python_major_minor": f"{sys.version_info.major}.{sys.version_info.minor}",
        },
    }


def _archive_binding(
    source_path: str,
    document_id: UUID,
    page_rows: list[object],
    layouts: list[PageLayout],
    limits=None,
    source_read_path: str | None = None,
    strict_source_reads: bool = False,
) -> tuple[object | None, ExtractionArchive | None]:
    from learning_platform.models.document import (
        ExtractionBinding,
        ExtractionCompleteness,
        ExtractionPageBinding,
    )

    if strict_source_reads and (
        source_read_path is None or not Path(source_read_path).is_file()
    ):
        raise ValueError("Resource archive binding requires the verified source read path")

    evidence_pages = []
    page_bindings: list[ExtractionPageBinding] = []
    for row in sorted(page_rows, key=lambda item: int(getattr(item, "page_no", 0))):
        envelope = getattr(row, "nodes_json", None)
        extraction_payload = envelope.get("extraction") if isinstance(envelope, dict) else None
        if not isinstance(extraction_payload, dict):
            page_bindings.append(
                ExtractionPageBinding(
                    page_number=int(getattr(row, "page_no", 0)),
                    status="unavailable",
                )
            )
            continue
        try:
            from learning_platform.pipeline.document.extraction import PageExtraction

            page = PageExtraction.model_validate(extraction_payload)
        except Exception:  # noqa: BLE001 — incomplete page rows remain explicit
            page_bindings.append(
                ExtractionPageBinding(
                    page_number=int(getattr(row, "page_no", 0)),
                    status="failed",
                )
            )
            continue
        source_count, transformation_count = _json_reference_counts(extraction_payload)
        evidence_pages.append(page)
        page_bindings.append(
            ExtractionPageBinding(
                page_number=page.page_number,
                extraction_id=page.extraction_id,
                geometry=page.geometry.model_dump(mode="json"),
                source_reference_count=source_count,
                transformation_count=transformation_count,
                status="captured",
            )
        )

    page_count = max(
        len(page_rows),
        max((layout.page_no for layout in layouts), default=0),
    )
    read_path = source_read_path if strict_source_reads else source_read_path or source_path
    if Path(read_path).is_file():
        try:
            import pymupdf

            with pymupdf.open(read_path) as document:
                page_count = max(page_count, int(document.page_count))
        except Exception:  # noqa: BLE001 — source page count remains bounded by rows
            if strict_source_reads:
                raise
            pass
    source_sha256, source_size = _source_digest(read_path)
    if strict_source_reads and (source_sha256 is None or source_size is None):
        raise ValueError("Resource verified source could not be digested")
    document_capture = None
    if Path(read_path).is_file():
        try:
            import pymupdf

            from learning_platform.pipeline.document.extraction import capture_document

            with pymupdf.open(read_path) as source_document:
                document_capture = capture_document(
                    source_document,
                    str(document_id),
                    pages=[],
                )
        except Exception:  # noqa: BLE001 — document facets remain explicit below
            if strict_source_reads:
                raise
            _LOG.exception("document-level capture failed for %s", source_path)
    if document_capture is not None:
        evidence = document_capture.model_copy(
            update={
                "pages": tuple(evidence_pages),
                "coverage": (
                    *document_capture.coverage,
                    ExtractionCoverage(
                        facet="persisted_pages",
                        status=(
                            "observed"
                            if len(evidence_pages) == page_count
                            else "partial"
                            if evidence_pages
                            else "failed"
                        ),
                        detail=f"{len(evidence_pages)} of {page_count} pages captured",
                    ),
                ),
            }
        )
    else:
        capture_failure = ExtractionFailure(
            code="DOCUMENT_CAPTURE_FAILED",
            stage="document_capture",
            message="document-level capture failed; document facets are unavailable",
            recoverable=False,
        )
        evidence = DocumentExtraction(
            document_id=str(document_id),
            page_count=page_count,
            pages=tuple(evidence_pages),
            provider=(evidence_pages[0].provider if evidence_pages else "pymupdf"),
            provider_version=(evidence_pages[0].provider_version if evidence_pages else None),
            engine_version=(evidence_pages[0].engine_version if evidence_pages else None),
            coverage=(
                *(
                    ExtractionCoverage(
                        facet=facet,
                        status="failed",
                        detail="document-level capture failed",
                    )
                    for facet in DOCUMENT_FACETS
                ),
                ExtractionCoverage(
                    facet="pages",
                    status=(
                        "observed"
                        if len(evidence_pages) == page_count
                        else "partial"
                        if evidence_pages
                        else "failed"
                    ),
                    detail=f"{len(evidence_pages)} of {page_count} pages captured",
                ),
            ),
            failures=(capture_failure,),
        )
    ocr_by_page = {page.page_number: page.ocr_regions for page in evidence_pages}
    if ocr_by_page:
        evidence = evidence.model_copy(
            update={
                "pages": tuple(
                    page.model_copy(update={"ocr_regions": ocr_by_page.get(page.page_number, ())})
                    for page in evidence.pages
                ),
            }
        )
    ocr_providers = sorted(
        {
            outcome.provider
            for page in evidence.pages
            for outcome in page.ocr_regions
            if outcome.provider
        }
    )
    ocr_versions = sorted(
        {
            outcome.provider_version
            for page in evidence.pages
            for outcome in page.ocr_regions
            if outcome.provider_version
        }
    )
    archive = build_extraction_archive(
        evidence,
        source_sha256=source_sha256,
        source_size=source_size,
        source_filename=Path(source_path).name,
        extraction_configuration=_effective_extraction_configuration(
            evidence,
            layouts,
            limits,
        ),
        normalization_version="document-v3",
        ocr_provider=ocr_providers[0] if ocr_providers else None,
        ocr_provider_version=ocr_versions[0] if ocr_versions else None,
        pipeline_version="document.v3",
    )
    destination = _archive_path(source_path, archive.archive_id)
    if Path(source_path).is_file():
        if destination.exists():
            archive = load_extraction_archive(destination)
        else:
            archive.write(destination)
    verified_pages = len(layouts)
    failed_verifications = sum(
        1 for layout in layouts if any(f.severity == "fail" for f in layout.findings)
    )
    failed_pages = sum(item.status == "failed" for item in page_bindings)
    completeness = ExtractionCompleteness(
        status=(
            "complete"
            if page_count and len(evidence_pages) == page_count and not failed_verifications
            else "failed"
            if failed_pages == page_count and page_count
            else "partial"
        ),
        expected_pages=page_count,
        captured_pages=len(evidence_pages),
        failed_pages=failed_pages,
        verified_pages=verified_pages,
        failed_verifications=failed_verifications,
        warnings=list(archive.manifest.extraction_warnings),
    )
    return ExtractionBinding(
        manifest_id=archive.manifest_id,
        archive_id=archive.archive_id,
        source_sha256=archive.manifest.source_sha256 or "",
        extraction_schema_version=archive.manifest.extraction_schema_version,
        extraction_status=completeness.status,
        certification_status="unavailable",
        page_count=page_count,
        page_geometries=page_bindings,
        completeness=completeness,
    ), archive


def layouts_to_nodes(layouts: list[PageLayout]) -> list[dict]:
    """Emit canonical node dicts for all page layouts, in page order."""
    out: list[dict] = []
    for layout in sorted(layouts, key=lambda l: l.page_no):
        out.extend(emit_nodes(layout))
    return out


def _node_source_references(node: object) -> tuple[str, ...]:
    references: list[str] = []

    def visit(value: object) -> None:
        if isinstance(value, dict):
            for key, child in value.items():
                if key in {"source_references", "extraction_source_references"}:
                    if isinstance(child, list):
                        references.extend(item for item in child if isinstance(item, str))
                    continue
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(node)
    return tuple(dict.fromkeys(references))


def _terminal_text_atoms_by_reference(
    evidence: DocumentExtraction,
) -> dict[str, tuple[str, ...]]:
    """Map aggregate text evidence to its terminal text-run identities.

    Page, block, line, character, and word references are parent/derived
    evidence views. They may authorize the terminal spans they contain, but
    they are not themselves final flow atoms. References with no captured
    mapping are intentionally omitted so the caller can preserve them as
    foreign identities and fail closed during flow validation.
    """
    mappings: dict[str, tuple[str, ...]] = {}

    def reference_id(value: object) -> str:
        reference = getattr(value, "source_reference", None)
        source_id = str(getattr(reference, "stable_id", "") or "")
        return source_id or str(getattr(value, "stable_id", "") or "")

    for page in evidence.pages:
        page_spans = tuple(
            span for block in page.text_blocks for line in block.lines for span in line.spans
        )
        page_terminal_ids = tuple(
            item_id for item_id in (reference_id(span) for span in page_spans) if item_id
        )

        def add(value: object, terminal_ids: tuple[str, ...]) -> None:
            value_id = reference_id(value)
            if value_id and terminal_ids:
                mappings[value_id] = tuple(dict.fromkeys(terminal_ids))

        add(page, page_terminal_ids)
        for block in page.text_blocks:
            block_spans = tuple(span for line in block.lines for span in line.spans)
            block_terminal_ids = tuple(
                item_id for item_id in (reference_id(span) for span in block_spans) if item_id
            )
            add(block, block_terminal_ids)
            for line in block.lines:
                line_terminal_ids = tuple(
                    item_id for item_id in (reference_id(span) for span in line.spans) if item_id
                )
                add(line, line_terminal_ids)
                for span in line.spans:
                    span_id = reference_id(span)
                    if not span_id:
                        continue
                    add(span, (span_id,))
                    for character in span.characters:
                        add(character, (span_id,))
        for word in page.words:
            span_reference = getattr(word, "span_reference", None)
            span_id = str(getattr(span_reference, "stable_id", "") or "")
            if span_id:
                add(word, (span_id,))

    return mappings


def _production_document_flow(evidence: DocumentExtraction, nodes: list[object]):
    """Derive final source dispositions from captured evidence and emitted nodes."""
    from learning_platform.pipeline.document.table_contracts import (
        FlowAssignment,
        FlowRepresentation,
        text_run_inventory_from_document_extraction,
    )

    inventory = tuple(text_run_inventory_from_document_extraction(evidence))
    inventory_ids = {item.source_atom_id for item in inventory}
    terminal_mapping = _terminal_text_atoms_by_reference(evidence)
    by_reference: dict[str, list[tuple[str, FlowRepresentation]]] = {}
    for node in nodes:
        payload = node.model_dump(mode="json") if hasattr(node, "model_dump") else node
        refs = _node_source_references(payload)
        content = payload.get("content", {}) if isinstance(payload, dict) else {}
        metadata = content.get("metadata", {}) if isinstance(content, dict) else {}
        topology = metadata.get("table_topology", {}) if isinstance(metadata, dict) else {}
        outcome = (
            str(topology.get("outcome", "accepted")) if isinstance(topology, dict) else "accepted"
        )
        representation = (
            FlowRepresentation.CANONICAL_TABLE
            if content.get("type") == "table" and outcome == "accepted"
            else FlowRepresentation.UNSUPPORTED
            if outcome == "unsupported"
            else FlowRepresentation.UNRESOLVED
            if outcome in {"unresolved", "degraded", "unverified", "resource_unsafe"}
            else FlowRepresentation.ORDINARY_FLOW
        )
        target = (
            str(payload.get("id", "document-flow"))
            if isinstance(payload, dict)
            else "document-flow"
        )
        for reference in refs:
            mapped_references = terminal_mapping.get(reference, (reference,))
            for mapped_reference in mapped_references:
                owners = by_reference.setdefault(mapped_reference, [])
                owner = (target, representation)
                if owner not in owners:
                    owners.append(owner)

    assignments = []
    sequence = 0
    for atom in inventory:
        owners = by_reference.get(atom.source_atom_id, [])
        for owner_index, (target, representation) in enumerate(owners):
            assignments.append(
                FlowAssignment(
                    f"flow-{sequence:08d}-{owner_index}",
                    evidence.document_id,
                    atom.source_atom_id,
                    "document",
                    representation,
                    target,
                )
            )
            sequence += 1

    # Preserve foreign references as assignments so the authoritative flow
    # validator reports them instead of silently dropping them.
    for source_atom_id in sorted(set(by_reference) - inventory_ids):
        for owner_index, (target, representation) in enumerate(by_reference[source_atom_id]):
            assignments.append(
                FlowAssignment(
                    f"flow-foreign-{sequence:08d}-{owner_index}",
                    evidence.document_id,
                    source_atom_id,
                    "document",
                    representation,
                    target,
                )
            )
            sequence += 1
    return inventory, tuple(assignments)


def build_pages_and_units(
    node_dicts: list[dict],
    validation_failures: list[dict] | None = None,
) -> tuple[list[object], list[object], list[object]] | None:
    """Validate node dicts, group into pages, and build learning units.

    Shared by attach (book assembly) and the in-memory plan builder so
    both see identical units. Returns ``None`` when no valid nodes exist.
    """
    from learning_platform.models.document import DocumentNode
    from learning_platform.models.page_context import PageContext
    from learning_platform.stages.unit_builder.builder import LearningUnitBuilder

    nodes: list[DocumentNode] = []
    for entry in node_dicts:
        try:
            nodes.append(DocumentNode.model_validate(entry))
        except Exception as exc:  # noqa: BLE001 — preserve invalid emit evidence
            if validation_failures is not None:
                validation_failures.append(
                    {
                        "code": "NODE_VALIDATION_FAILED",
                        "page": entry.get("page", 0),
                        "node_id": entry.get("id"),
                        "record": entry,
                        "error": str(exc),
                    }
                )
            _LOG.debug("dropping unvalidatable node", exc_info=True)
    if not nodes:
        return None

    by_page: dict[int, list[DocumentNode]] = {}
    for node in nodes:
        by_page.setdefault(int(node.page or 0), []).append(node)
    pages = [
        PageContext(page_number=page_no, nodes=page_nodes)
        for page_no, page_nodes in sorted(by_page.items())
    ]
    units = LearningUnitBuilder().build_pages(pages)
    return pages, units, nodes


async def _agents_requested(session: object, process_id: UUID) -> bool:
    """Whether the process row opts into the agent pipeline (default off)."""
    try:
        from learning_platform.infrastructure.persistence.repositories.document_process import (
            DocumentProcessRepository,
        )

        row = await DocumentProcessRepository(session).find_by_id(process_id)  # type: ignore[arg-type]
        return bool(row is not None and getattr(row, "run_agents", False))
    except Exception:  # noqa: BLE001 — any lookup failure means no agents
        return False


def _canonical_node_ids(nodes: list[object]) -> set[UUID]:
    result: set[UUID] = set()
    stack = list(nodes)
    while stack:
        node = stack.pop()
        node_id = getattr(node, "id", None)
        if isinstance(node_id, UUID):
            result.add(node_id)
        stack.extend(getattr(node, "children", ()) or ())
    return result


async def _stage_pagewise_run(
    session: object,
    process_id: UUID,
    document_id: UUID,
    document: object,
    units: list[object],
    *,
    source_archive_id: str | None = None,
    image_path: str | None = None,
    image_nodes: list[dict] | None = None,
    strict_source_reads: bool = False,
) -> tuple[UUID, object, object, list[object], object]:
    """Append exact source, image, unit, graph, and plan outputs for one process run."""
    from learning_platform.infrastructure.persistence.repositories.annotation import (
        AnnotationRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.concept import ConceptRepository
    from learning_platform.infrastructure.persistence.repositories.document import (
        DocumentRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.document_process import (
        DocumentProcessRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.knowledge_graph import (
        KnowledgeGraphRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.learning_unit import (
        LearningUnitRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.sequence import (
        StudyPlanRepository,
    )
    from learning_platform.models.concept import ConceptMap
    from learning_platform.models.learning_unit import LearningUnitVersion, SourceNodeEvidence
    from learning_platform.pipeline.document.units import teachable_units
    from learning_platform.services.learning_unit_lineage import resolve_learning_unit_lineage
    from learning_platform.stages.graph_builder.graph import NetworkxGraphBuilder
    from learning_platform.stages.sequence_builder.sequencer import TopologicalSequenceBuilder

    candidate_graph = NetworkxGraphBuilder().build(teachable_units(units), ConceptMap())
    candidate_plan = TopologicalSequenceBuilder().build(candidate_graph)
    if not candidate_plan.lessons:
        raise ValueError("Pagewise LearningUnits produced no StudyPlan lessons")

    process = await DocumentProcessRepository(session).find_by_id(process_id)  # type: ignore[arg-type]
    if process is None or process.document_id != document_id:
        raise ValueError("DocumentProcessRow does not identify the requested canonical document")
    if process.abs_path != document.source:
        raise ValueError("Canonical source does not match the exact DocumentProcessRow")
    processing_run_id = getattr(process, "processing_run_id", None)
    if processing_run_id is None:
        raise ValueError("DocumentProcessRow has no associated ProcessingRun")

    run_repository = ProcessingRunRepository(session)  # type: ignore[arg-type]
    run = await run_repository.find_run(processing_run_id)
    if run is None or run.document_id != document_id:
        raise ValueError("DocumentProcessRow references a missing or foreign ProcessingRun")
    if run.status not in {"queued", "running"}:
        raise ValueError(f"Pagewise attach cannot write ProcessingRun in state {run.status}")

    document_repository = DocumentRepository(session)  # type: ignore[arg-type]
    extraction = getattr(document.metadata, "extraction", None)
    source_archive_id = _require_persisted_extraction_archive(
        document.source,
        extraction,
        expected_archive_id=source_archive_id,
    )
    snapshot = await document_repository.stage_source_snapshot(
        document_id,
        processing_run_id,
        document,
        source_archive_id=source_archive_id,
    )
    if image_path is not None and image_nodes:
        from types import SimpleNamespace

        from learning_platform.pipeline.pagewise.images import persist_figure_images

        await persist_figure_images(
            session,
            document_id,
            image_path,
            [SimpleNamespace(nodes_json=image_nodes)],
            processing_run_id=processing_run_id,
            source_snapshot_id=snapshot.id,
            strict_source_reads=strict_source_reads,
        )
    await run_repository.select_artifact(processing_run_id, snapshot.id)

    unit_repository = LearningUnitRepository(session)  # type: ignore[arg-type]
    current_versions = []
    for unit in units:
        version_id = unit.version_id or uuid4()
        current_versions.append(
            LearningUnitVersion(
                version_id=version_id,
                processing_run_id=processing_run_id,
                unit=unit.model_copy(
                    update={
                        "version_id": version_id,
                        "processing_run_id": processing_run_id,
                    }
                ),
            )
        )
    current_run = await run_repository.find_current_run(document_id)
    previous_versions: list[LearningUnitVersion] = []
    evidence: dict[UUID, SourceNodeEvidence] = {}
    if current_run is not None:
        previous_document = await document_repository.find_document_by_run(
            document_id, current_run.id
        )
        prior_node_ids = _canonical_node_ids(previous_document.nodes)
        previous_units = await unit_repository.find_by_run(current_run.id)
        for unit in previous_units:
            version = LearningUnitVersion(
                version_id=unit.version_id or unit.id,
                processing_run_id=current_run.id,
                unit=unit.model_copy(
                    update={
                        "version_id": unit.version_id or unit.id,
                        "processing_run_id": current_run.id,
                    }
                ),
            )
            if not set(unit.source_node_ids).issubset(prior_node_ids):
                raise ValueError(
                    "Previous LearningUnit evidence is absent from its source snapshot"
                )
            previous_versions.append(version)
            evidence[version.version_id] = SourceNodeEvidence(
                version_id=version.version_id,
                canonical_node_ids=tuple(unit.source_node_ids),
                stable_canonical=bool(unit.source_node_ids),
            )

    current_node_ids = _canonical_node_ids(document.nodes)
    for version in current_versions:
        source_node_ids = version.unit.source_node_ids
        if not set(source_node_ids).issubset(current_node_ids):
            raise ValueError("LearningUnit evidence is absent from the staged source snapshot")
        evidence[version.version_id] = SourceNodeEvidence(
            version_id=version.version_id,
            canonical_node_ids=tuple(source_node_ids),
            stable_canonical=bool(source_node_ids),
        )
    resolution = resolve_learning_unit_lineage(
        previous_versions,
        current_versions,
        source_evidence=evidence,
    )
    saved_resolution = await unit_repository.save_run_units(
        resolution.current_versions,
        document_id,
        processing_run_id,
        lineage=resolution.lineage,
    )
    saved_units = [version.unit for version in saved_resolution.current_versions]

    # Pagewise has no separate annotation/concept stage. Persist its empty
    # annotation and concept inventories, then build the real graph and plan
    # from these exact run-selected unit identities.
    concepts = ConceptMap()
    teachable = teachable_units(saved_units)
    graph = NetworkxGraphBuilder().build(teachable, concepts)
    plan = TopologicalSequenceBuilder().build(graph)
    plan.title = document.title
    if not plan.lessons:
        raise ValueError("Pagewise LearningUnits produced no StudyPlan lessons")
    await AnnotationRepository(session).save_all_annotations(  # type: ignore[arg-type]
        [], document_id, processing_run_id=processing_run_id
    )
    await ConceptRepository(session).save_concept_map(  # type: ignore[arg-type]
        concepts, document_id, processing_run_id=processing_run_id
    )
    await KnowledgeGraphRepository(session).save_graph(  # type: ignore[arg-type]
        graph, document_id, processing_run_id=processing_run_id
    )
    await StudyPlanRepository(session).save_plan(  # type: ignore[arg-type]
        plan, document_id, processing_run_id=processing_run_id
    )

    details = dict(run.detail_json or {})
    details["pipeline_complete"] = True
    details["pipeline_stage_outcome"] = {
        "status": "complete",
        "completed_stages": ["pagewise_attach"],
        "required_artifacts": [
            "source_snapshot",
            "learning_units",
            "annotations",
            "concepts",
            "knowledge_graph",
            "study_plan",
        ],
        "units_completed": bool(saved_units),
        "artifact_outputs_persisted": [
            "source_snapshot",
            "learning_units",
            "annotations",
            "concepts",
            "knowledge_graph",
            "study_plan",
        ],
        "published": False,
    }
    run.detail_json = details
    await session.flush()  # type: ignore[union-attr]

    return processing_run_id, snapshot, document, saved_units, process


async def _attach_pagewise_document(
    session: object,
    process_id: UUID,
    document_id: UUID,
    layouts: list[PageLayout],
    abs_path: str,
    *,
    limits=None,
    resource_owned: bool = False,
    source_read_path: str | None = None,
) -> int:
    """Persist canonical pagewise outputs and optionally assemble a Book.

    The canonical document row uses the file's absolute path as its
    source, so ``lp_documents.source`` joins back to
    ``lp_document_process.abs_path`` for process lookups.
    """
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
    )
    from learning_platform.infrastructure.persistence.repositories.processing_run import (
        ProcessingRunRepository,
    )
    from learning_platform.models.document import CanonicalDocument
    from learning_platform.pipeline.document.units import stabilize_unit_ids

    node_dicts = layouts_to_nodes(layouts)
    validation_failures: list[dict] = []
    built = build_pages_and_units(node_dicts, validation_failures)
    if built is None:
        units: list[object] = []
        nodes: list[object] = []
    else:
        _, units, nodes = built

    if resource_owned and (
        source_read_path is None or not Path(source_read_path).is_file()
    ):
        raise ValueError("Resource attachment requires a verified source read path")

    try:
        page_rows = await DocumentPageRepository(session).find_by_process(process_id)  # type: ignore[arg-type]
    except AttributeError:
        if resource_owned:
            raise
        page_rows = []
    extraction_binding, _archive = _archive_binding(
        abs_path,
        document_id,
        page_rows,
        layouts,
        limits,
        source_read_path=source_read_path,
        strict_source_reads=resource_owned,
    )
    completeness_report = None
    native_census: dict[int, dict] | None = None
    native_census_status = "unavailable"
    extraction_path = source_read_path if resource_owned else source_read_path or abs_path
    if Path(extraction_path).is_file():
        try:
            import pymupdf

            from learning_platform.verification.census import native_census as _native_census

            with pymupdf.open(extraction_path) as source_document:
                native_census = {
                    index + 1: _native_census(page) for index, page in enumerate(source_document)
                }
                native_census_status = "succeeded"
        except Exception:  # noqa: BLE001 — completeness remains explicit below
            if resource_owned:
                raise
            _LOG.exception("independent native census failed for %s", abs_path)
    if extraction_binding is not None:
        from learning_platform.pipeline.document.extraction import PageExtraction

        page_evidence = [
            PageExtraction.model_validate(payload)
            for row in page_rows
            if isinstance(getattr(row, "nodes_json", None), dict)
            for payload in [row.nodes_json.get("extraction")]
            if isinstance(payload, dict)
        ]

        completeness_evidence = _archive.evidence if _archive is not None else None
        if completeness_evidence is None:
            from learning_platform.pipeline.document.extraction import DocumentExtraction

            completeness_evidence = DocumentExtraction(
                document_id=str(document_id),
                page_count=extraction_binding.page_count,
                pages=tuple(page_evidence),
            )
        source_atom_inventory, document_flow = _production_document_flow(
            completeness_evidence,
            nodes,
        )
        completeness_report = verify_completeness(
            completeness_evidence,
            layouts,
            nodes,
            archive=_archive,
            native_census=native_census,
            native_census_status=native_census_status,
            archive_assets=list(_archive.assets) if _archive is not None else [],
            node_validation_failures=validation_failures,
            source_atom_inventory=source_atom_inventory,
            document_flow=document_flow,
        )
        extraction_binding = extraction_binding.model_copy(
            update={
                "completeness_report_id": completeness_report.report_id,
                "completeness_report": {
                    "extraction_status": completeness_report.extraction_status.value,
                    "projection_status": completeness_report.projection_status.value,
                    "certification_status": completeness_report.certification_status.value,
                    "census_status": completeness_report.census_status,
                    "native_inventory": completeness_report.native_inventory,
                    "archived_inventory": completeness_report.archived_inventory,
                    "normalized_inventory": completeness_report.normalized_inventory,
                    "semantic_inventory": completeness_report.semantic_inventory,
                    "ocr_coverage": completeness_report.ocr_coverage,
                    "provenance_coverage": completeness_report.provenance_coverage,
                    "asset_integrity": completeness_report.asset_integrity,
                    "finding_count": len(completeness_report.findings),
                },
                "extraction_status": completeness_report.extraction_status.value,
                "certification_status": completeness_report.certification_status.value,
                "completeness": extraction_binding.completeness.model_copy(
                    update={
                        "certification_status": completeness_report.certification_status.value,
                        "census_status": completeness_report.census_status,
                    }
                ),
            }
        )

    # Stable ids: every builder that processes these layouts (book attach
    # here, in-memory plans, reprocessing) must derive identical unit ids
    # so books join back to master lessons and plan checkpoints.
    stabilize_unit_ids(units, document_id)

    from pathlib import Path as _Path

    from learning_platform.models.document import DocumentMetadata

    document = CanonicalDocument(
        source=abs_path,
        title=_Path(abs_path).name,
        metadata=DocumentMetadata(
            title=_Path(abs_path).name,
            page_count=extraction_binding.page_count if extraction_binding else 0,
            file_size=extraction_binding.source_size if extraction_binding else 0,
            checksum=extraction_binding.source_sha256 if extraction_binding else "",
            extraction=extraction_binding,
        ),
        nodes=nodes,
    )
    document = document.model_copy(update={"id": document_id})
    if not nodes or not units:
        return 0
    if _archive is None or extraction_binding is None:
        raise ValueError("Pagewise attach could not establish an ExtractionArchive")
    source_archive_id = _require_persisted_extraction_archive(
        abs_path,
        extraction_binding,
        expected_archive_id=_archive.archive_id,
    )

    (
        processing_run_id,
        snapshot,
        revision_document,
        run_units,
        process,
    ) = await _stage_pagewise_run(
        session,
        process_id,
        document_id,
        document,
        units,
        source_archive_id=source_archive_id,
        image_path=source_read_path if resource_owned else abs_path,
        image_nodes=node_dicts,
        strict_source_reads=resource_owned,
    )
    if resource_owned:
        from learning_platform.services.resource_snapshot_publication import (
            ResourceSnapshotPublicationService,
        )

        published = await ResourceSnapshotPublicationService(session).publish_for_run(
            document_id,
            processing_run_id,
            snapshot.id,
        )
        return 1 if published else 0

    from learning_platform.infrastructure.persistence.repositories.book import BookRepository
    from learning_platform.pipeline.pagewise.images import hydrate_figures
    from learning_platform.stages.book_assembler.assembler import BookAssembler

    await hydrate_figures(
        session,
        document_id,
        nodes,
        processing_run_id=processing_run_id,
    )
    revision = BookAssembler().assemble(
        run_units,
        revision_document,
        revision_number=await BookRepository(session).next_revision_number(document_id),
    )
    from learning_platform.services.book_studyplan_integrity import (
        validate_and_record_book_study_plan,
    )

    assessment = await validate_and_record_book_study_plan(
        session,
        revision,
        run_units,
        source_label=abs_path,
        source_full=abs_path,
        document_process_id=process_id,
        processing_run_id=processing_run_id,
        enqueue_agent=bool(getattr(process, "run_agents", False)),
    )
    pointer = await ProcessingRunRepository(session).find_current_pointer(document_id)  # type: ignore[arg-type]
    if assessment.processing_run_id != processing_run_id or (
        pointer is None or pointer.processing_run_id != processing_run_id
    ):
        _LOG.info(
            "pagewise attach lost ProcessingRun publication CAS for process %s run %s",
            process_id,
            processing_run_id,
        )
        return 0
    # Mark units complete-ish: stages already recorded per-page; attach
    # itself is recorded by the caller.
    return 1


async def attach_book(
    session: object,
    process_id: UUID,
    document_id: UUID,
    layouts: list[PageLayout],
    abs_path: str,
    *,
    limits=None,
    source_read_path: str | None = None,
) -> int:
    """Persist canonical outputs and perform the existing Book assembly/readiness flow."""
    return await _attach_pagewise_document(
        session,
        process_id,
        document_id,
        layouts,
        abs_path,
        limits=limits,
        resource_owned=False,
        source_read_path=source_read_path,
    )


async def attach_resource(
    session: object,
    process_id: UUID,
    document_id: UUID,
    layouts: list[PageLayout],
    abs_path: str,
    *,
    source_read_path: str,
    limits=None,
) -> int:
    """Persist canonical outputs and publish the exact Resource snapshot without a Book."""
    return await _attach_pagewise_document(
        session,
        process_id,
        document_id,
        layouts,
        abs_path,
        limits=limits,
        resource_owned=True,
        source_read_path=source_read_path,
    )
