"""Pipeline2 pagewise package — per-page/per-unit processing (new pipeline).

Pipeline1 (``orchestrator``/``document_loop``/``definition``) is untouched;
this package implements the prescan → plan → scan → enrich → deep-capture →
book-attach flow with per-page commits and degrade-and-backfill semantics.
"""

from learning_platform.pipeline.pagewise.attach import attach_completed_units
from learning_platform.pipeline.pagewise.backfill import reconcile_degraded_concepts
from learning_platform.pipeline.pagewise.concepts import extract_unit_concepts
from learning_platform.pipeline.pagewise.deep_capture import deep_capture_unit
from learning_platform.pipeline.pagewise.enrich import enrich_unit
from learning_platform.pipeline.pagewise.nodes import flatten_nodes, pages_from_rows
from learning_platform.pipeline.pagewise.worker import (
    prescan_and_plan,
    record_stage_outcome,
    scan_unit_pages,
)

__all__ = [
    "attach_completed_units",
    "deep_capture_unit",
    "enrich_unit",
    "extract_unit_concepts",
    "flatten_nodes",
    "pages_from_rows",
    "prescan_and_plan",
    "reconcile_degraded_concepts",
    "record_stage_outcome",
    "scan_unit_pages",
]
