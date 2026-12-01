"""Scorecards + harness runner (pipeline vs native)."""

from __future__ import annotations

import json
import math
from pathlib import Path

from learning_platform.pipeline.document.profile import CHECK_DRIFT_MAX_FRAC
from learning_platform.verification.checks import CHECKS, DEFAULT_THRESHOLDS
from learning_platform.verification.ground_truth import extract_page_view


def run_page(
    abs_path: str, page_no: int, nodes: list[dict], pipeline: str, thresholds: dict | None = None
) -> dict:
    th = dict(DEFAULT_THRESHOLDS)
    if thresholds:
        th.update(thresholds)
    view = extract_page_view(abs_path, page_no)
    # Page-calibrated thresholds: absolute reference values become
    # page-relative here, once, instead of at every check site.
    diag = math.hypot(view.width, view.height)
    if diag > 0:
        th["drift_max_dist"] = CHECK_DRIFT_MAX_FRAC * diag
    checks = {}
    for name, fn in CHECKS.items():
        try:
            r = fn(nodes, page_no, view, th)
            checks[name] = {
                "status": r.status,
                "score": round(r.score, 4),
                "evidence": r.evidence,
                "action": r.action,
                "node_ids": list(r.node_ids),
                "region_ids": list(r.region_ids),
                "items": [dict(it) for it in r.items],
            }
        except Exception as exc:  # noqa: BLE001 — a check must never kill the harness
            checks[name] = {
                "status": "fail",
                "score": 0.0,
                "evidence": [f"check crashed: {exc!r}"],
                "action": "flagged",
            }
    verdict = "pass" if all(c["status"] == "pass" for c in checks.values()) else "fail"
    return {
        "document": Path(abs_path).name,
        "pipeline": pipeline,
        "page": page_no,
        "checks": checks,
        "page_verdict": verdict,
    }


def run_document(
    abs_path: str,
    pages_nodes: dict[int, list[dict]],
    pipeline: str,
    out_dir: str | Path,
    thresholds: dict | None = None,
) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    whole = {
        "document": Path(abs_path).name,
        "pipeline": pipeline,
        "pages": {},
        "pages_passed": 0,
        "pages_total": 0,
        "verdict": "fail",
    }
    for page_no in sorted(pages_nodes):
        card = run_page(abs_path, page_no, pages_nodes[page_no], pipeline, thresholds)
        (out / f"page_{page_no:02d}.json").write_text(json.dumps(card, indent=2))
        whole["pages"][str(page_no)] = card["page_verdict"]
        whole["pages_total"] += 1
        whole["pages_passed"] += card["page_verdict"] == "pass"
    whole["verdict"] = "pass" if whole["pages_passed"] == whole["pages_total"] else "fail"
    (out / "whole_pdf.json").write_text(json.dumps(whole, indent=2))
    return whole
