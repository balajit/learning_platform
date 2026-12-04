"""Document pipeline runner — prescan → segment → detect → resolve → verify → structure → attach.

Per-unit durability with degraded semantics: a unit failure marks only
that unit (siblings continue), every page commit is durable, and reruns
skip finished work. Stages operate on the unified layout model
(Page → Column → Block → Line), persisted as ``{"layout": {...}}``
envelopes in page rows.
"""

from __future__ import annotations

import hashlib
import logging
import os
import tempfile
from collections import Counter
from pathlib import Path
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker

from learning_platform.core.source_identity import document_id_for_path
from learning_platform.pipeline.document.extraction import ExtractionLimits
from learning_platform.pipeline.document.models import PageLayout
from learning_platform.pipeline.document.profile import RUNNER_MAX_ATTEMPTS

_LOG = logging.getLogger(__name__)


def _create_verified_execution_copy(
    source_path: str,
    expected_sha256: str,
    *,
    private_copy_holder: dict[str, str | None] | None = None,
) -> str:
    """Copy source bytes to a private file while hashing those exact bytes.

    The returned path is safe to use for every subsequent PDF read. On any
    failure, the partially-created file is removed best-effort and the
    original exception is preserved.
    """
    digest = hashlib.sha256()
    fd: int | None = None
    private_copy: str | None = None
    try:
        fd, private_copy = tempfile.mkstemp(
            prefix=".resource-processing-", suffix=".pdf"
        )
        if private_copy_holder is not None:
            private_copy_holder["path"] = private_copy
        with Path(source_path).open("rb") as source:
            target = os.fdopen(fd, "wb")
            fd = None  # ownership transferred to target
            with target:
                while chunk := source.read(1024 * 1024):
                    digest.update(chunk)
                    target.write(chunk)
        actual_sha256 = digest.hexdigest()
        if actual_sha256 != expected_sha256:
            raise ValueError("Resource source integrity verification failed")
        return private_copy
    except BaseException:
        if fd is not None:
            try:
                os.close(fd)
            except OSError:
                _LOG.warning(
                    "Unable to close private Resource processing descriptor",
                    exc_info=True,
                )
        if private_copy is not None:
            _cleanup_private_copy(private_copy)
            if private_copy_holder is not None:
                private_copy_holder["path"] = None
        raise

STAGE_SEGMENT = "segment"
STAGE_DETECT = "detect"
STAGE_RESOLVE = "resolve"
STAGE_VERIFY = "verify"
STAGE_STRUCTURE = "structure"
STAGE_ATTACH = "attach"


def _cleanup_private_copy(path: str | None) -> None:
    """Best-effort private-source cleanup that never masks processing errors."""
    if path is None:
        return
    try:
        os.unlink(path)
    except FileNotFoundError:
        return
    except OSError:
        _LOG.warning("Unable to remove private Resource processing copy", exc_info=True)

# Extraction-loop budget: a page gets at most this many segment→verify
# attempts. Attempt 1 is today's chain; attempts 2+ apply scoped repairs
# to issue areas only. Count, not a measurement: same on every document.
MAX_EXTRACTION_ATTEMPTS = RUNNER_MAX_ATTEMPTS

# (check, subkind) -> repair families. Unmapped checks are flag-only:
# their areas never trigger a repair attempt (segment-level geometry or
# typing issues no resolve pass can fix — flagging is the correct action).
_REPAIR_DISPATCH: dict[tuple[str, str], list[str]] = {
    ("relative_placement", "internal-order"): ["math", "rejoin"],
    ("relative_placement", "boundary-fusion"): ["split"],
    ("relative_placement", "boundary-swallow"): ["rejoin"],
    ("fusion", ""): ["split"],
    ("shatter", ""): ["rejoin"],
}


def _block_tokens(blk: object) -> list[str]:
    """Ink characters of a block (lines, figure labels, caption).

    Character-level, whitespace excluded: joins legitimately remove spaces
    ("v o" -> "vo") without dropping ink, so the token stream would cry
    wolf. Order-insensitive by construction — order is layout, not ink.
    """
    chars: list[str] = []
    for ln in getattr(blk, "lines", []) or []:
        chars.extend(ch for ch in str(getattr(ln, "text", "") or "") if not ch.isspace())
    for lb in getattr(blk, "labels", []) or []:
        chars.extend(ch for ch in str(getattr(lb, "text", "") or "") if not ch.isspace())
    caption = getattr(blk, "caption", "") or ""
    if caption:
        chars.extend(ch for ch in str(caption) if not ch.isspace())
    return chars


def _page_tokens(layout: PageLayout) -> Counter[str]:
    """Multiset of a layout's ink tokens; the loop's drop detector."""
    toks: list[str] = []
    for blk in layout.blocks_in_order():
        toks.extend(_block_tokens(blk))
    return Counter(toks)


def _repair_plan(layout: PageLayout) -> dict[str, set[int]]:
    """Group repairable findings by family: family -> implicated block set."""
    plan: dict[str, set[int]] = {}
    for f in layout.findings:
        if f.severity not in ("degraded", "fail") or f.block_index < 0:
            continue
        for fam in _REPAIR_DISPATCH.get((f.check, f.subkind), ()):
            plan.setdefault(fam, set()).add(f.block_index)
    return plan


def _apply_scoped_repairs(
    layout: PageLayout, plan: dict[str, set[int]], table_regions: list | None = None
) -> tuple[PageLayout, dict]:
    """Run repair families; reconcile every block outside the issue areas.

    Implicated blocks plus their flat-order neighbors stay writable (joins
    legitimately pull neighbor lines in; splits legitimately subdivide
    them). All other blocks are guarded: after the passes, each guarded
    block keeps only lines that are unchanged or carry ink migrated in
    from writable blocks. Identity is tracked with live pre-repair ids
    (deep copies get fresh ids, so snapshot ids never match); content
    comparison is by value. Snapshot lines that moved out to writable
    blocks stay moved (never duplicated back); snapshot lines gone
    page-wide are rescued in place. Unrelated guarded splits revert to
    their snapshot lines. Unrescuable losses are reported, never hidden.
    Returns the layout plus a report dict for the dry run.
    """
    from learning_platform.pipeline.document.resolve import repair_blocks

    flat = layout.blocks_in_order()
    involved: set[int] = set().union(*plan.values()) if plan else set()
    keep = {i for b in involved for i in (b - 1, b, b + 1) if 0 <= i < len(flat)}
    # Snapshot guarded blocks: content copies plus LIVE pre-repair ids
    # (copies get fresh ids, so only live ids match post-repair objects).
    snaps: dict[int, tuple[int, int, int, object, set[int], list[set[int]]]] = {}
    for i, blk in enumerate(flat):
        if i in keep:
            continue
        ci, bi = next(
            (c, b)
            for c, col in enumerate(layout.columns)
            for b, bb in enumerate(col.blocks)
            if bb is blk
        )
        orig_line_ids = set()
        orig_line_spans: list[set[int]] = []
        for ln in blk.lines:
            orig_line_ids.add(id(ln))
            orig_line_spans.append({id(sp) for sp in (getattr(ln, "spans", []) or [])})
        snaps[id(blk)] = (i, ci, bi, blk.model_copy(deep=True), orig_line_ids, orig_line_spans)
    writable_span_ids: set[int] = set()
    for i, blk in enumerate(flat):
        if i in keep or i in involved:
            for ln in blk.lines:
                for sp in getattr(ln, "spans", []) or []:
                    writable_span_ids.add(id(sp))
    families = sorted(plan)
    ran = repair_blocks(layout, families, table_regions)
    flat = layout.blocks_in_order()
    pos2d: dict[int, tuple[int, int]] = {}
    for ci, col in enumerate(layout.columns):
        for bi, blk in enumerate(col.blocks):
            pos2d.setdefault(id(blk), (ci, bi))
    by_id = {id(b): b for b in flat}
    report: dict[str, list] = {
        "migrated": [],
        "reverted_splits": [],
        "rescued": [],
        "restructured": [],
    }
    # Phase 1: reconcile in-place guarded blocks (drops only; no re-adds
    # yet so moved-out lines cannot be duplicated back).Vanished blocks
    # are collected for phase 2.
    pending: list[tuple[int, int, int, object, list[set[int]]]] = []
    for oid, (pre_i, pre_ci, pre_bi, copy, orig_ids, orig_spans) in snaps.items():
        blk = by_id.get(oid)
        if blk is None:
            hit = next((b for b in flat if b == copy), None)
            if hit is not None:
                report["restructured"].append(pre_i)
                continue
            pending.append((pre_i, pre_ci, pre_bi, copy, orig_spans))
            continue
        kept: list = []
        for ln in blk.lines:
            if id(ln) in orig_ids and any(ln == cl for cl in copy.lines):
                kept.append(ln)
            elif any(id(sp) in writable_span_ids for sp in (getattr(ln, "spans", []) or [])):
                kept.append(ln)
                report["migrated"].append(pre_i)
        if len(kept) != len(blk.lines):
            report["reverted_splits"].append(pre_i)
        ci, bi = pos2d[oid]
        layout.columns[ci].blocks[bi].lines[:] = kept
    # Phase 2: rescue snapshot lines missing page-wide (moved-out lines
    # stay moved; genuinely dropped ink is replanted and reported).
    flat = layout.blocks_in_order()
    page_span_ids = {
        id(sp) for b in flat for ln in b.lines for sp in (getattr(ln, "spans", []) or [])
    }

    def _rescue_into(
        block_pre_i: int, copy: object, orig_spans: list[set[int]], host: list
    ) -> None:
        for idx, (cln, ss) in enumerate(zip(copy.lines, orig_spans, strict=False)):
            if not ss or (ss & page_span_ids):
                continue
            host.insert(min(idx, len(host)), cln)
            page_span_ids.update(ss)
            report["rescued"].append(block_pre_i)

    for oid, (pre_i, _pre_ci, _pre_bi, copy, _orig_ids, orig_spans) in snaps.items():
        blk = by_id.get(oid)
        if blk is None:
            continue  # handled as pending below
        _rescue_into(pre_i, copy, orig_spans, blk.lines)
    for pre_i, pre_ci, pre_bi, copy, orig_spans in pending:
        missing = [
            cln
            for cln, ss in zip(copy.lines, orig_spans, strict=False)
            if ss and not (ss & page_span_ids)
        ]
        if not missing:
            report["restructured"].append(pre_i)
            continue
        nb = copy.model_copy(deep=True)
        nb.lines = [
            cln
            for cln, ss in zip(nb.lines, orig_spans, strict=False)
            if ss and not (ss & page_span_ids)
        ]
        cols = layout.columns
        ci = min(pre_ci, len(cols) - 1)
        cols[ci].blocks.insert(min(pre_bi, len(cols[ci].blocks)), nb)
        page_span_ids.update(id(sp) for ln in nb.lines for sp in (getattr(ln, "spans", []) or []))
        report["rescued"].append(pre_i)
    return layout, {"families": families, "ran": ran, **_sorted_report(report)}


def _sorted_report(report: dict[str, list]) -> dict[str, list]:
    return {
        k: (sorted(v) if v and all(isinstance(x, int) for x in v) else v)
        for k, v in report.items()
    }


def extract_page_layout(
    page,
    abs_path: str,
    *,
    max_attempts: int = MAX_EXTRACTION_ATTEMPTS,
    limits: ExtractionLimits | None = None,
) -> tuple[PageLayout, list[dict]]:
    """Segment → verify a page, repairing issue areas up to a fixed budget.

    Attempt 1 is the standard chain. Later attempts apply only the repair
    families dispatched from the previous attempt's repairable findings,
    with snapshot/restore guarding every block outside the issue areas,
    then re-emit and re-verify against the native PDF view. A repair that
    drops ink page-wide is discarded on the spot (the guard reports what
    moved where). Keeps the layout with the fewest issues (ties keep the
    earlier attempt); stops early on zero issues, on no improvement, or
    when nothing is repairable. Returns the winning layout plus
    per-attempt history for the dry run.
    """
    from learning_platform.pipeline.document.detect import CachedTableProvider, detect_page
    from learning_platform.pipeline.document.extraction import capture_page
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page
    from learning_platform.pipeline.document.tables import inspect_table_regions
    from learning_platform.pipeline.document.verify import count_issues, verify_layout

    # Lattice regions once per page: shared by the chain (via resolve) and
    # the repair path below, so the fence holds everywhere with one detect.
    table_regions, table_observations = inspect_table_regions(
        page,
        owner_identity=f"{document_id_for_path(abs_path)}:page:{int(getattr(page, 'number', 0)) + 1}",
        max_candidates=(limits.max_table_candidates if limits is not None else None),
    )
    extraction = capture_page(
        page,
        str(document_id_for_path(abs_path)),
        int(getattr(page, "number", 0)) + 1,
        limits=limits,
        table_regions_override=table_regions,
        table_observations_override=table_observations,
        table_observation_owner=(
            f"{document_id_for_path(abs_path)}:page:{int(getattr(page, 'number', 0)) + 1}"
        ),
    )
    layout = segment_page(
        page,
        doc_id=abs_path,
        extraction_context=extraction,
        table_regions_override=table_regions,
        table_candidate_observations_override=table_observations,
    )
    layout = resolve_page(
        detect_page(
            layout,
            page,
            tables=CachedTableProvider(layout.table_regions),
            limits=limits,
        ),
        page,
        extraction_context=extraction,
        table_regions=layout.table_regions,
    )
    layout = verify_layout(abs_path, layout)
    # PyMuPDF table handles are provider objects used during resolution, not
    # durable layout evidence. Remove them before the bounded repair loop so
    # deep-copy snapshots remain deterministic and serializable.
    table_regions = [
        {key: value for key, value in region.items() if key != "table"} for region in table_regions
    ]
    layout.table_regions = [
        {key: value for key, value in region.items() if key != "table"}
        for region in layout.table_regions
    ]
    first = count_issues(layout)
    history = [
        {
            "attempt": 1,
            "issues": first,
            "families": [],
            "blocks": [],
            "passes": [],
            "untouched_ok": True,
            "ink_ok": True,
            "discarded": False,
        }
    ]
    best = layout.model_copy(deep=True)
    best_count, prev = first, first
    for attempt in range(2, max_attempts + 1):
        plan = _repair_plan(layout)
        if not plan:
            break
        pre_ink = _page_tokens(layout)
        pre_layout = layout.model_copy(deep=True)
        layout, rep = _apply_scoped_repairs(layout, plan, table_regions)
        ink_ok = _page_tokens(layout) == pre_ink
        if not ink_ok:
            # A repair dropped ink — never keep it. Revert to pre-repair,
            # record the discarded attempt for the dry run, and stop: a
            # pass that deletes ink will not improve on retry.
            layout = pre_layout
            history.append(
                {
                    "attempt": attempt,
                    "issues": count_issues(layout),
                    "families": sorted(plan),
                    "blocks": sorted({b for bs in plan.values() for b in bs}),
                    "passes": rep["ran"],
                    "untouched_ok": False,
                    "migrated": rep["migrated"],
                    "reverted_splits": rep["reverted_splits"],
                    "rescued": rep["rescued"],
                    "restructured": rep["restructured"],
                    "ink_ok": False,
                    "discarded": True,
                }
            )
            break
        del layout.findings[:]
        layout = verify_layout(abs_path, layout)
        n = count_issues(layout)
        families = sorted(plan)
        blocks = sorted({b for bs in plan.values() for b in bs})
        history.append(
            {
                "attempt": attempt,
                "issues": n,
                "families": families,
                "blocks": blocks,
                "passes": rep["ran"],
                "untouched_ok": True,
                "migrated": rep["migrated"],
                "reverted_splits": rep["reverted_splits"],
                "rescued": rep["rescued"],
                "restructured": rep["restructured"],
                "ink_ok": True,
                "discarded": False,
            }
        )
        if n < best_count:
            best, best_count = layout.model_copy(deep=True), n
        if n == 0 or n >= prev:
            break
        prev = n
    return best, history


async def _run_pipeline_impl(
    process_id: UUID,
    abs_path: str,
    session_factory: async_sessionmaker,
    *,
    limits: ExtractionLimits | None = None,
    private_copy_holder: dict[str, str | None] | None = None,
) -> dict[str, int]:
    """Execute the document pipeline chain for one document process row."""
    from learning_platform.infrastructure.persistence.models.document_units import (
        STAGE_COMPLETE,
        STAGE_DEGRADED,
        UNIT_COMPLETE,
    )
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
        DocumentUnitRepository,
        UnitStageStatusRepository,
    )
    from learning_platform.pipeline.pagewise.worker import prescan_and_plan

    execution_path = abs_path
    private_copy: str | None = None
    async with session_factory() as session:
        from learning_platform.infrastructure.persistence.models.document_process import (
            DocumentProcessRow,
        )
        from learning_platform.infrastructure.persistence.models.learning_resource import (
            ResourceSourceUploadRow,
        )
        process = await session.get(DocumentProcessRow, process_id)
        if process is None or process.abs_path != abs_path:
            raise ValueError("DocumentProcess source identity is inconsistent")
        doc_id = process.document_id
        if doc_id is None:
            raise ValueError("DocumentProcess has no canonical document identity")
        provenance = process.processing_run_id
        run = None
        if provenance is not None:
            from learning_platform.infrastructure.persistence.repositories.processing_run import (
                ProcessingRunRepository,
            )
            run = await ProcessingRunRepository(session).find_run(provenance)
        resource_owned = process.resource_id is not None
        if resource_owned:
            if any(
                value is None
                for value in (
                    process.organization_id,
                    process.resource_operation,
                    process.idempotency_key_sha256,
                    process.request_fingerprint_sha256,
                )
            ):
                raise ValueError("Resource DocumentProcess typed identity is incomplete")
            if run is None or not isinstance(run.provenance_json, dict):
                raise ValueError("Resource run provenance is missing or malformed")
            integrity = run.provenance_json.get("source_integrity")
            if (
                run.document_id != doc_id
                or run.provenance_json.get("operation_type") != "learning_resource"
                or run.provenance_json.get("document_process_id") != str(process.id)
                or run.provenance_json.get("resource_id") != str(process.resource_id)
                or run.provenance_json.get("organization_id") != str(process.organization_id)
                or run.provenance_json.get("resource_operation") != process.resource_operation
            ):
                raise ValueError("Resource process and run identity is inconsistent")
            if not isinstance(integrity, dict):
                raise ValueError("Resource source integrity policy is missing")
            policy = integrity.get("policy")
            if policy not in {"receipt_sha256", "legacy_unverified"}:
                raise ValueError("Resource source integrity policy is invalid")
            if policy == "receipt_sha256":
                expected = str(integrity.get("expected_sha256", ""))
                receipt_id = integrity.get("receipt_id")
                if not receipt_id or len(expected) != 64:
                    raise ValueError("Resource source integrity receipt provenance is malformed")
                try:
                    receipt_uuid = UUID(str(receipt_id))
                except (TypeError, ValueError) as exc:
                    raise ValueError("Resource source integrity receipt ID is malformed") from exc
                receipt = await session.get(ResourceSourceUploadRow, receipt_uuid)
                if (
                    receipt is None
                    or receipt.content_sha256 != expected
                    or receipt.resource_id != process.resource_id
                    or receipt.organization_id != process.organization_id
                    or receipt.document_id != doc_id
                ):
                    raise ValueError("Resource source integrity receipt is unavailable")
                private_copy = _create_verified_execution_copy(
                    abs_path,
                    expected,
                    private_copy_holder=private_copy_holder,
                )
                execution_path = private_copy
        else:
            if run is not None:
                run_provenance = run.provenance_json
                if (
                    isinstance(run_provenance, dict)
                    and run_provenance.get("operation_type") == "learning_resource"
                ):
                    raise ValueError(
                        "Resource ProcessingRun cannot be associated with a legacy DocumentProcess"
                    )
                integrity = (
                    run_provenance.get("source_integrity")
                    if isinstance(run_provenance, dict)
                    else None
                )
                if isinstance(integrity, dict) and integrity.get("policy") == "receipt_sha256":
                    raise ValueError("Receipt integrity is not valid for a legacy process")
        units = await prescan_and_plan(
                session,
                process_id,
                execution_path,
                max_pages=limits.max_pages if limits is not None else None,
            )
        await session.commit()

    _LOG.info("pipeline: process %s -> document %s", process_id, doc_id)

    all_layouts: list[PageLayout] = []
    complete = failed = 0
    for unit in sorted(units, key=lambda u: u.seq):
        try:
            # Resume-safety: a unit already complete for this process keeps
            # its persisted layouts — reload them instead of re-running the
            # page chain (retry after partial failure stays cheap).
            if getattr(unit, "status", None) == UNIT_COMPLETE:
                reloaded = await _load_unit_layouts(session_factory, process_id, unit)
                if reloaded:
                    all_layouts.extend(reloaded)
                    complete += 1
                    continue
            async with session_factory() as session:
                page_repo = DocumentPageRepository(session)  # type: ignore[arg-type]
                statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
                unit_repo = DocumentUnitRepository(session)  # type: ignore[arg-type]
                layouts = await _process_unit_pages(
                    session,
                    page_repo,
                    process_id,
                    unit,
                    execution_path,
                    limits=limits,
                    document_id=doc_id,
                )
                await statuses.set_status(unit.id, STAGE_SEGMENT, STAGE_COMPLETE)
                await statuses.set_status(unit.id, STAGE_DETECT, STAGE_COMPLETE)
                await statuses.set_status(unit.id, STAGE_RESOLVE, STAGE_COMPLETE)
                if any(f.severity == "fail" for lay in layouts for f in lay.findings):
                    await statuses.set_status(
                        unit.id,
                        STAGE_VERIFY,
                        STAGE_DEGRADED,
                        error_message="page verdict fail; see layout findings",
                    )
                else:
                    await statuses.set_status(unit.id, STAGE_VERIFY, STAGE_COMPLETE)
                await unit_repo.mark_status(unit, "complete")
                await session.commit()  # type: ignore[union-attr]
            all_layouts.extend(layouts)
            complete += 1
        except Exception:  # noqa: BLE001 — per-unit failure, siblings continue
            _LOG.exception("pipeline: unit %s failed", unit.id)
            try:
                async with session_factory() as session:
                    unit_repo = DocumentUnitRepository(session)  # type: ignore[arg-type]
                    failed_row = await unit_repo.find_by_id(unit.id)  # type: ignore[attr-defined]
                    if failed_row is not None:
                        await unit_repo.mark_failed(failed_row, "unit processing raised")
                    await session.commit()  # type: ignore[union-attr]
            except Exception:  # noqa: BLE001 — status bookkeeping never blocks
                _LOG.exception("pipeline: unit failure bookkeeping failed")
            failed += 1

    attached = 0
    if resource_owned and (failed > 0 or complete != len(units)):
        _LOG.warning(
            "pipeline: withholding Resource attachment for incomplete process %s "
            "(%d/%d units complete, %d failed)",
            process_id,
            complete,
            len(units),
            failed,
        )
        return {
            "units_total": len(units),
            "units_complete": complete,
            "units_failed": failed,
            "attached": 0,
        }
    if all_layouts:
        try:
            async with session_factory() as session:
                from learning_platform.infrastructure.persistence.repositories.document_process import (
                    DocumentProcessRepository,
                )
                from learning_platform.infrastructure.persistence.repositories.processing_run import (
                    ProcessingRunRepository,
                )

                process = await DocumentProcessRepository(session).find_by_id(process_id)
                if process is None or process.document_id != doc_id:
                    raise ValueError("DocumentProcessRow does not match the pagewise document")
                if process.processing_run_id is None:
                    raise ValueError("DocumentProcessRow has no durable ProcessingRun")
                run = await ProcessingRunRepository(session).find_run(process.processing_run_id)
                if run is None or run.document_id != doc_id:
                    raise ValueError("DocumentProcessRow references a missing or foreign run")
                if not isinstance(run.provenance_json, dict):
                    raise ValueError("ProcessingRun provenance must be a JSON object")
                provenance = run.provenance_json
                operation_type = provenance.get("operation_type")
                if operation_type == "learning_resource":
                    if (
                        not resource_owned
                        or process.resource_id is None
                        or process.organization_id is None
                        or process.resource_operation is None
                        or process.idempotency_key_sha256 is None
                        or process.request_fingerprint_sha256 is None
                        or provenance.get("document_process_id") != str(process.id)
                        or provenance.get("resource_id") != str(process.resource_id)
                        or provenance.get("organization_id") != str(process.organization_id)
                        or provenance.get("resource_operation") != process.resource_operation
                    ):
                        raise ValueError("Resource process and run identity is inconsistent at attachment")
                    from learning_platform.pipeline.document.structure import attach_resource

                    attached = await attach_resource(
                        session,
                        process_id,
                        doc_id,
                        all_layouts,
                        abs_path,
                        limits=limits,
                        source_read_path=execution_path,
                    )
                elif operation_type is None:
                    if resource_owned:
                        raise ValueError("Resource DocumentProcess cannot attach through the Book path")
                    from learning_platform.pipeline.document.structure import attach_book

                    attached = await attach_book(
                        session,
                        process_id,
                        doc_id,
                        all_layouts,
                        abs_path,
                        limits=limits,
                    )
                else:
                    raise ValueError(f"Unsupported document processing operation: {operation_type}")
                statuses = UnitStageStatusRepository(session)  # type: ignore[arg-type]
                for unit in units:
                    await statuses.set_status(
                        unit.id,
                        STAGE_ATTACH,
                        STAGE_COMPLETE if attached else STAGE_DEGRADED,
                    )
                await session.commit()  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001 — attach failure must not lose page work
            _LOG.exception("pipeline: attach failed for process %s", process_id)
    return {
        "units_total": len(units),
        "units_complete": complete,
        "units_failed": failed,
        "attached": attached,
    }


async def run_pipeline(
    process_id: UUID,
    abs_path: str,
    session_factory: async_sessionmaker,
    *,
    limits: ExtractionLimits | None = None,
) -> dict[str, int]:
    """Run processing with exception-safe cleanup of any verified copy."""
    private_copy_holder: dict[str, str | None] = {"path": None}
    try:
        return await _run_pipeline_impl(
            process_id,
            abs_path,
            session_factory,
            limits=limits,
            private_copy_holder=private_copy_holder,
        )
    finally:
        _cleanup_private_copy(private_copy_holder["path"])


async def _load_unit_layouts(
    session_factory: async_sessionmaker,
    process_id: UUID,
    unit: object,
) -> list[PageLayout]:
    """Reload persisted layouts for an already-complete unit.

    Returns [] when any page lacks a valid layout envelope, in which
    case the caller re-runs the unit instead of trusting partial state.
    """
    from learning_platform.infrastructure.persistence.repositories.document_units import (
        DocumentPageRepository,
    )

    async with session_factory() as session:
        page_repo = DocumentPageRepository(session)  # type: ignore[arg-type]
        rows = await page_repo.find_by_unit(unit.id)  # type: ignore[union-attr]
    layouts: list[PageLayout] = []
    for row in sorted(rows, key=lambda r: r.page_no):
        env = getattr(row, "nodes_json", None)
        layout_dict = env.get("layout") if isinstance(env, dict) else None
        if not isinstance(layout_dict, dict):
            return []
        try:
            layouts.append(PageLayout.model_validate(layout_dict))
        except Exception:  # noqa: BLE001 — corrupt envelope means re-run
            return []
    return layouts


def measure_document_units(abs_path: str, start: int, end: int, step: int = 5) -> dict:
    """Census a page range's native ink into document-level units.

    Samples every `step`-th page (plus first/last) and aggregates median
    line height, span size, and row gap via compute_page_units. Sparse
    ranges yield {} → callers keep per-page behavior. Best-effort: one
    bad page never stops the census, and no census failure propagates.
    """
    import pymupdf

    from learning_platform.pipeline.document.profile import compute_page_units as _cpu

    _hs: list = []
    _ss: list = []
    _gs: list = []
    try:
        with pymupdf.open(abs_path) as _doc:
            _n = len(_doc)
            _lo = max(1, min(start, _n))
            _hi = max(1, min(end, _n))
            if _lo > _hi:
                return {}
            _pnos = sorted(set(list(range(_lo, _hi + 1, max(step, 1))) + [_lo, _hi]))
            for _p in _pnos:
                try:
                    _pg = _doc[_p - 1]
                    _d = _pg.get_text("dict") or {}
                    _prev = None
                    for _b in _d.get("blocks", []):
                        if _b.get("type", 0) != 0:
                            continue
                        for _ln in _b.get("lines", []):
                            _lb = _ln.get("bbox") or [0, 0, 0, 0]
                            if _lb[3] > _lb[1]:
                                _hs.append(_lb[3] - _lb[1])
                            for _sp in _ln.get("spans", []):
                                try:
                                    _z = float(_sp.get("size", 0) or 0)
                                except (TypeError, ValueError):
                                    _z = 0.0
                                if _z > 0:
                                    _ss.append(_z)
                            if _prev is not None:
                                _g = _lb[1] - _prev
                                if _g >= 0:
                                    _gs.append(_g)
                            _prev = _lb[3]
                except Exception:  # noqa: BLE001 — one bad page never stops the census
                    continue
        _pu = _cpu(_hs, _ss, _gs)
        if getattr(_pu, "degenerate", True):
            return {}
        return {
            "unit_line": float(_pu.unit_line or 0.0),
            "unit_glyph": float(_pu.unit_glyph or 0.0),
            "unit_pitch": float(_pu.unit_pitch or 0.0),
        }
    except Exception:  # noqa: BLE001 — census is best-effort
        return {}


async def _process_unit_pages(
    session: object,
    page_repo: object,
    process_id: UUID,
    unit: object,
    abs_path: str,
    *,
    limits: ExtractionLimits | None = None,
    ocr=None,
    document_id: UUID | None = None,
) -> list[PageLayout]:
    """Segment → detect → resolve → verify every page of one unit."""
    import asyncio

    import pymupdf

    from learning_platform.infrastructure.persistence.models.document_units import PAGE_FULL
    from learning_platform.pipeline.document.detect import CachedTableProvider, detect_page
    from learning_platform.pipeline.document.extraction import (
        ExtractionFailure,
        OcrRegionOutcome,
        capture_page,
    )
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import segment_page
    from learning_platform.pipeline.document.verify import verify_layout

    start, end = int(unit.page_start), int(unit.page_end)  # type: ignore[attr-defined]
    logical_document_id = document_id or document_id_for_path(abs_path)
    # Native outline once per unit (document-level): titles grouped by
    # 1-based page. Pages without entries get [] → pure geometric logic.
    toc_by_page: dict[int, list[str]] = {}
    try:
        with pymupdf.open(abs_path) as _doc:
            for _lvl, _title, _pno in _doc.get_toc() or []:
                if isinstance(_pno, int) and start <= _pno <= end and str(_title or "").strip():
                    toc_by_page.setdefault(_pno, []).append(str(_title))
    except Exception:  # noqa: BLE001 — no outline means pure custom
        toc_by_page = {}

    # Document-level units once per unit: sample the unit's native ink
    # (every 5th page + first/last) and aggregate medians. Sparse units
    # yield zeros → layouts keep empty doc_units → per-page behavior
    # unchanged. Best-effort: never blocks page processing.
    _doc_units: dict = measure_document_units(abs_path, start, end)

    def one(pno: int) -> tuple[PageLayout, object]:
        with pymupdf.open(abs_path) as doc:
            page = doc[pno - 1]
            extraction = capture_page(
                page,
                str(logical_document_id),
                pno,
                limits=limits,
                table_observation_owner=f"{logical_document_id}:page:{pno}",
            )
            layout = segment_page(
                page,
                doc_units=_doc_units or None,
                doc_id=str(logical_document_id),
                extraction_context=extraction,
            )
            layout = detect_page(
                layout,
                page,
                ocr=ocr,
                tables=CachedTableProvider(layout.table_regions),
                limits=limits,
                extraction_context=extraction,
            )
            layout = resolve_page(
                layout,
                page,
                toc_titles=toc_by_page.get(pno),
                extraction_context=extraction,
                table_regions=layout.table_regions,
            )
            ocr_regions = tuple(
                OcrRegionOutcome.model_validate(item) for item in layout.ocr_region_outcomes
            )
            extraction = extraction.model_copy(
                update={
                    "evidence": extraction.evidence.model_copy(
                        update={
                            "ocr_regions": ocr_regions,
                        }
                    ),
                }
            )
            if layout.resource_failures:
                failures = tuple(
                    ExtractionFailure.model_validate(failure)
                    for failure in layout.resource_failures
                )
                extraction = extraction.model_copy(
                    update={
                        "evidence": extraction.evidence.model_copy(
                            update={
                                "failures": (*extraction.evidence.failures, *failures),
                            }
                        ),
                    }
                )
            return verify_layout(abs_path, layout), extraction

    results = await asyncio.gather(*(asyncio.to_thread(one, p) for p in range(start, end + 1)))
    layouts = [layout for layout, _ in results]
    for layout, extraction in results:
        await page_repo.upsert_page(  # type: ignore[union-attr]
            process_id,
            layout.page_no,
            unit_id=unit.id,  # type: ignore[union-attr]
            depth=PAGE_FULL,
            nodes_json={
                "layout": layout.model_dump(mode="json"),
                "extraction": extraction.extraction_dict(),
            },  # type: ignore[arg-type]
        )
    return list(layouts)
