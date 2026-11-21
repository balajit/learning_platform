"""Document pipeline — layout-first processing (the single pipeline).

Stages (spec docs/plans/pipeline3-verify.md §4):

  0  ingest    (prescan → units → per-unit processing)
  1  segment   spans → lines → blocks + columns (this package)
  2  detect    annotate regions (OCR / tables / figures / math)
  3  resolve   conflicts → block roles
  4  verify    apples-to-apples harness as a stage
  5  structure blocks → units + book
  6  attach    persist book + images + findings

Document identity is :func:`learning_platform.core.source_identity.document_id_for_path`:
the same file always maps to the same document id, so books, images, and
findings for a file share one id.
"""

from __future__ import annotations
