"""Pipeline 3 — layout-first document pipeline (scaffold).

Stages (spec docs/plans/pipeline3-verify.md §4):
  0  ingest    (reuse Pipeline 2 prescan)
  1  segment   spans → lines → blocks + columns (this package)
  2  detect    annotate regions (OCR / tables / figures / math)
  3  resolve   conflicts → block roles
  4  verify    apples-to-apples harness as a stage
  5  structure blocks → units + book (live id-refs, no copies)
  6  attach    persist book + images + findings

Namespace rule: Pipeline 3 NEVER writes under a Pipeline 2 document id.
See identity.pipeline_doc_id. The UI keeps reading Pipeline 2 books
until the whole-PDF gate passes and an explicit cutover happens.
"""

from __future__ import annotations

PIPELINE_TAG = "pipeline3"
RUN_MODE = "pipeline3"
NAMESPACE_SUFFIX = "|pipeline3"
