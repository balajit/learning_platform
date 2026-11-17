"""Verification harness — apples-to-apples page diff (Pipeline 2 vs 3 vs native).

Compares canonical page nodes against PyMuPDF native ground truth and emits
per-page + whole-document scorecards as committed JSON artifacts. See
docs/plans/pipeline3-verify.md §3.
"""

from __future__ import annotations
