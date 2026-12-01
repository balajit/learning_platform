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
from learning_platform.pipeline.document.profile import VERIFY_MAX_EVIDENCE
from learning_platform.verification.harness import run_page

_LOG = logging.getLogger(__name__)

_MAX_EVIDENCE = VERIFY_MAX_EVIDENCE


def _node_block_index(layout: PageLayout, nodes: list[dict]) -> dict[str, int]:
    """Map emitted node id -> layout block index by bbox overlap.

    Lets area-scoped repair find the layout working unit for a culprit
    node without trusting hashed group ids. Max-overlap wins; -1 when
    nothing overlaps (workspace blanks, off-page artifacts).
    """
    blocks = layout.blocks_in_order()
    out: dict[str, int] = {}
    for n in nodes:
        if not isinstance(n, dict):
            continue
        nid = str(n.get("id", ""))
        b = n.get("bbox") or {}
        try:
            if isinstance(b, dict):
                nx0, ny0 = float(b.get("x", 0)), float(b.get("y", 0))
                nx1, ny1 = nx0 + float(b.get("width", 0)), ny0 + float(b.get("height", 0))
            else:
                nx0, ny0, nx1, ny1 = (float(v) for v in b)
        except (TypeError, ValueError):
            continue
        best, best_area = -1, 0.0
        for bi, blk in enumerate(blocks):
            try:
                bx0, by0, bx1, by1 = (float(v) for v in blk.bbox)
            except (TypeError, ValueError):
                continue
            area = max(0.0, min(nx1, bx1) - max(nx0, bx0)) * max(
                0.0, min(ny1, by1) - max(ny0, by0)
            )
            if area > best_area:
                best, best_area = bi, area
        out[nid] = best
    return out


def count_issues(layout: PageLayout) -> int:
    """Findings with fail/degraded severity on one layout.

    Shared by the extraction loop, the dry run, and persistence — one
    counting rule everywhere, so the gate never disagrees with itself.
    """
    return sum(1 for f in layout.findings if f.severity in ("degraded", "fail"))


def verify_layout(abs_path: str, layout: PageLayout) -> PageLayout:
    """Harness-check one resolved layout; attach findings; return it."""
    nodes = emit_nodes(layout)
    try:
        card = run_page(abs_path, layout.page_no, nodes, "pipeline")
    except Exception as exc:  # noqa: BLE001 — verification never blocks the pipeline
        _LOG.debug("verify failed for page %s: %s", layout.page_no, exc)
        layout.findings.append(
            RegionFinding(
                check="harness",
                severity="degraded",
                evidence=f"harness crashed: {exc!r}",
                action="flagged",
            )
        )
        return layout
    block_of = _node_block_index(layout, nodes)
    for name, c in card["checks"].items():
        items = [it for it in (c.get("items") or []) if isinstance(it, dict)]
        if not items:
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
            continue
        # Structured violations: one finding per item, located at its
        # first culprit node's block, so the repair loop works areas.
        for it in items:
            nids = [str(i) for i in (it.get("node_ids") or []) if i]
            bi = next((block_of[n] for n in nids if block_of.get(n, -1) >= 0), -1)
            layout.findings.append(
                RegionFinding(
                    check=name,
                    subkind=str(it.get("subkind", "")),
                    severity=(
                        it.get("severity", "degraded")
                        if it.get("severity") in ("degraded", "fail")
                        else "degraded"
                    ),
                    evidence=str(it.get("message", ""))[:500],
                    action="flagged",
                    block_index=bi,
                    node_ids=nids,
                )
            )
    return layout
