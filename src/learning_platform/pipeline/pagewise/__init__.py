"""Pipeline2 pagewise package — per-page/per-unit processing (new pipeline).

Pipeline1 (``orchestrator``/``document_loop``/``definition``) is untouched;
this package implements the prescan → plan → scan → enrich → deep-capture →
book-attach flow with per-page commits and degrade-and-backfill semantics.
"""

from learning_platform.pipeline.pagewise.worker import (
    prescan_and_plan,
    record_stage_outcome,
    scan_unit_pages,
)

__all__ = ["prescan_and_plan", "record_stage_outcome", "scan_unit_pages"]
