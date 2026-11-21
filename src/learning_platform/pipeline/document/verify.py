"""Document pipeline Stage 4 — verify.

Runs the apples-to-apples harness on the EMITted node view of the layout
and records typed findings ON the layout. Repair loop (≤2 passes) lives in
RESOLVE's future; this stage measures and flags. A failing page degrades
the unit — never silently ships.
"""

from __future__ import annotations

import logging

from learning_platform.pipeline.document.emit import emit_nodes
from learning_platform.pipeline.document.models import PageLayout, RegionFinding
from learning_platform.verification.harness import run_page

_LOG = logging.getLogger(__name__)

_MAX_EVIDENCE = 3


def verify_layout(abs_path: str, layout: PageLayout) -> PageLayout:
    """Harness-check one resolved layout; attach findings; return it."""
    nodes = emit_nodes(layout)
    try:
        card = run_page(abs_path, layout.page_no, nodes, "pipeline")
    except Exception as exc:  # noqa: BLE001 — verification never blocks the pipeline
        _LOG.debug("verify failed for page %s: %s", layout.page_no, exc)
        layout.findings.append(
            RegionFinding(check="harness", severity="degraded",
                          evidence=f"harness crashed: {exc!r}", action="flagged")
        )
        return layout
    for name, c in card["checks"].items():
        if c["status"] == "pass":
            continue
        layout.findings.append(
            RegionFinding(
                check=name,
                severity="degraded" if c["status"] == "degraded" else "fail",
                evidence="; ".join(c["evidence"][:_MAX_EVIDENCE]),
                action="flagged",
            )
        )
    return layout
