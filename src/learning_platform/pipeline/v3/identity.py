"""Pipeline 3 identity — namespace gate (spec §2).

Structural UI isolation: Pipeline 3 derives its own document UUID so its
books/images can never collide with Pipeline 2 rows. No backend or UI
changes needed for the gate to hold.
"""

from __future__ import annotations

from uuid import UUID

from learning_platform.core.source_identity import stable_doc_id
from learning_platform.pipeline.v3 import NAMESPACE_SUFFIX, RUN_MODE

__all__ = ["pipeline_doc_id", "RUN_MODE"]


def pipeline_doc_id(abs_path: str) -> UUID:
    """Document UUID for Pipeline 3 output (never equals Pipeline 2's)."""
    return UUID(stable_doc_id(abs_path + NAMESPACE_SUFFIX)[:32])
