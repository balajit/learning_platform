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
from types import SimpleNamespace
from typing import TYPE_CHECKING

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
    from uuid import UUID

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
) -> tuple[object | None, ExtractionArchive | None]:
    from learning_platform.models.document import (
        ExtractionBinding,
        ExtractionCompleteness,
        ExtractionPageBinding,
    )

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
    if Path(source_path).is_file():
        try:
            import pymupdf

            with pymupdf.open(source_path) as document:
                page_count = max(page_count, int(document.page_count))
        except Exception:  # noqa: BLE001 — source page count remains bounded by rows
            pass
    source_sha256, source_size = _source_digest(source_path)
    document_capture = None
    if Path(source_path).is_file():
        try:
            import pymupdf

            from learning_platform.pipeline.document.extraction import capture_document

            with pymupdf.open(source_path) as source_document:
                document_capture = capture_document(
                    source_document,
                    str(document_id),
                    pages=[],
                )
        except Exception:  # noqa: BLE001 — document facets remain explicit below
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


async def attach_book(
    session: object,
    process_id: UUID,
    document_id: UUID,
    layouts: list[PageLayout],
    abs_path: str,
    *,
    limits=None,
) -> int:
    """Assemble + persist the book. Returns 1 on success, 0 otherwise.

    The canonical document row uses the file's absolute path as its
    source, so ``lp_documents.source`` joins back to
    ``lp_document_process.abs_path`` for process lookups.
    """
    from learning_platform.infrastructure.persistence.repositories.book import BookRepository
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
    )
    from learning_platform.models.document import CanonicalDocument
    from learning_platform.pipeline.document.units import stabilize_unit_ids
    from learning_platform.pipeline.pagewise.images import persist_figure_images
    from learning_platform.stages.book_assembler.assembler import BookAssembler

    node_dicts = layouts_to_nodes(layouts)
    validation_failures: list[dict] = []
    built = build_pages_and_units(node_dicts, validation_failures)
    if built is None:
        units: list[object] = []
        nodes: list[object] = []
    else:
        _, units, nodes = built

    try:
        page_rows = await DocumentPageRepository(session).find_by_process(process_id)  # type: ignore[arg-type]
    except AttributeError:
        page_rows = []
    extraction_binding, _archive = _archive_binding(
        abs_path,
        document_id,
        page_rows,
        layouts,
        limits,
    )
    completeness_report = None
    native_census: dict[int, dict] | None = None
    native_census_status = "unavailable"
    if Path(abs_path).is_file():
        try:
            import pymupdf

            from learning_platform.verification.census import native_census as _native_census

            with pymupdf.open(abs_path) as source_document:
                native_census = {
                    index + 1: _native_census(page) for index, page in enumerate(source_document)
                }
                native_census_status = "succeeded"
        except Exception:  # noqa: BLE001 — completeness remains explicit below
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

    # Figure images: render straight from the source PDF by bbox. Page rows
    # hold layout envelopes, so hydrate via lightweight row stand-ins
    # carrying the emitted nodes.
    try:
        await persist_figure_images(
            session, document_id, abs_path, [SimpleNamespace(nodes_json=node_dicts)]
        )
    except Exception:  # noqa: BLE001 — figures enhance, never block attach
        _LOG.exception("pipeline figure persist failed; attaching without images")

    # Hydrate image bytes onto the assembled nodes so book ImageItems carry
    # inline base64 (the UI renders item.data).
    try:
        from learning_platform.pipeline.pagewise.images import hydrate_figures

        await hydrate_figures(session, document_id, nodes)
    except Exception:  # noqa: BLE001 — figures enhance, never block attach
        _LOG.exception("pipeline figure hydrate failed; attaching without images")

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
    # The book row FK-references lp_documents: persist the canonical
    # document first (upsert — reruns replace). Without this, save_book
    # dies on fk_lp_books_document and attach silently yields 0.
    from learning_platform.infrastructure.persistence.repositories.document import (
        DocumentRepository,
    )

    await DocumentRepository(session).save_document(document, doc_id=document_id)
    if not nodes:
        await session.commit()  # type: ignore[union-attr]
        return 0
    book = BookAssembler().assemble(units, document)
    book.document_id = document_id
    from learning_platform.services.book_studyplan_integrity import (
        validate_and_record_book_study_plan,
    )

    book, _integrity = await validate_and_record_book_study_plan(
        session,
        book,
        units,
        source_label=abs_path,
        source_full=abs_path,
        document_process_id=process_id,
    )
    await BookRepository(session).save_book(book)  # type: ignore[arg-type]
    await session.commit()  # type: ignore[union-attr]

    # Agent outputs (flashcards, quiz/practice questions, keywords,
    # summaries) run only when the process row opts in (run_agents=True,
    # off by default). The agent poller loop stays up to serve opted-in rows.
    if await _agents_requested(session, process_id):
        try:
            from learning_platform.infrastructure.persistence.repositories.agent_process import (
                AgentProcessRepository,
            )

            await AgentProcessRepository(session).create_entry(document_id, process_id)  # type: ignore[arg-type]
            await session.commit()  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001 — agent enrichment never blocks attach
            _LOG.exception("pipeline agent enqueue failed for process %s", process_id)

    # Mark units complete-ish: stages already recorded per-page; attach
    # itself is recorded by the caller.
    _ = (DocumentPageRepository, DocumentUnitRepository)
    return 1
