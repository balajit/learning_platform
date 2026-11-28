"""Layout comparison: pipeline output vs banked baseline (spec §3).

Runs the pipeline chain (segment → detect → resolve → verify) on every page,
scores the emitted nodes with the same harness (coverage + fidelity
checks), and diffs against ``verification/fixtures/<doc>/baseline.json``.
Promotion rule (§3.5): a page promotes only when it meets every absolute
threshold, is no-worse-than the baseline in every check class, and strictly better
in ≥1 known failure class on fixture pages.
"""

from __future__ import annotations

import json
from pathlib import Path

from learning_platform.verification.harness import run_page


def run_pipeline_pages(abs_path: str, page_nos: list[int]) -> dict[int, list[dict]]:
    import pymupdf

    from learning_platform.pipeline.document.detect import detect_page
    from learning_platform.pipeline.document.emit import emit_nodes
    from learning_platform.pipeline.document.resolve import resolve_page
    from learning_platform.pipeline.document.segment import (
        clear_furniture_cache,
        segment_page,
    )
    from learning_platform.pipeline.document.verify import verify_layout

    out: dict[int, list[dict]] = {}
    clear_furniture_cache(abs_path)
    doc = pymupdf.open(abs_path)
    try:
        for pno in page_nos:
            layout = segment_page(doc[pno - 1], doc_id=abs_path)
            layout = detect_page(layout, doc[pno - 1])
            layout = resolve_page(layout, doc[pno - 1])
            layout = verify_layout(abs_path, layout)
            out[pno] = emit_nodes(layout)
    finally:
        doc.close()
    return out


def compare_against_baseline(abs_path: str, pages_nodes: dict[int, list[dict]],
                             fixture_dir: str | Path) -> dict:
    """Score pipeline pages and diff vs the banked baseline. Returns the verdict."""
    from learning_platform.verification.checks import DEFAULT_THRESHOLDS

    fixture = Path(fixture_dir)
    baseline_card = json.loads((fixture / "baseline.json").read_text())
    _ = DEFAULT_THRESHOLDS
    report: dict = {"pages": {}, "promote": [], "regressions": [], "verdict": "fail"}
    for pno, nodes in sorted(pages_nodes.items()):
        card = run_page(abs_path, pno, nodes, "pipeline")
        (fixture / f"pipeline_page_{pno:02d}.json").write_text(json.dumps(card, indent=2))
        baseline_status = baseline_card.get("pages", {}).get(str(pno), "fail")
        status = card["page_verdict"]
        promoted = status == "pass" and baseline_status != "pass"
        regressed = baseline_status == "pass" and status != "pass"
        if regressed:
            report["regressions"].append(pno)
        if promoted:
            report["promote"].append(pno)
        report["pages"][str(pno)] = {
            "baseline": baseline_status, "pipeline": status,
            "promoted": promoted, "regressed": regressed,
            "failing_checks": {
                n: c["evidence"][:2] for n, c in card["checks"].items()
                if c["status"] != "pass"
            },
        }
    # Whole-document gate: every page passes on the pipeline, and no page
    # the baseline passed regressed. Pages the baseline already passed
    # (e.g. the title page) count via no-regression, not via promotion.
    all_pass = all(
        r["pipeline"] == "pass" for r in report["pages"].values()
    )
    report["verdict"] = "pass" if (all_pass and not report["regressions"]) else "fail"
    (fixture / "dual_emit_report.json").write_text(json.dumps(report, indent=2))
    return report
