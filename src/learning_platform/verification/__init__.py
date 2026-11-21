"""Verification harness — apples-to-apples page diff (pipeline vs native).

Compares canonical page nodes against PyMuPDF native ground truth and emits
per-page + whole-document scorecards as committed JSON artifacts.
"""

from __future__ import annotations
