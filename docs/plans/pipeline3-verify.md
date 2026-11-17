# Pipeline 3 + Verification Harness — Build Spec

## Status
Agreed design. Not yet implemented.

## 0. Objective
Build Pipeline 3 (greenfield: `segment → detect → resolve → verify → structure → attach`)
on the unified layout model (Page → Column → Block → Line), and prove it against
Pipeline 2 page-by-page on **AP_Physics_1_Review.pdf** (18pp) before anything reaches the UI.
Per-page promotion with per-page provenance; whole-PDF comparison as the final gate;
scorecards as persisted, committed JSON artifacts.

Non-goals: UI changes, backend changes, touching Pipeline 2 behavior.

## 1. Corpus and fixtures
Source PDF (immutable fixture input):
`/Users/rajani/workspace/apps/master-it-backend/uploads/796/AP_Physics_1_Review.pdf`

| Page(s) | Content | Pins these failure modes |
|---|---|---|
| p5 | Torque FRQ workup (scanned) | Picture-parented prose, equation shards, label demotion, subscripts (`y₂-y₁`), garbage tables |
| p6–p7 | Unit 1 Kinematics: bullets + inline equations, 2-col `○` equation block, Fig 1.1a–1.1f ruled table, 2 prose paragraphs | Equation drift off bullets, `½`→`1 2` shards, `○`→`•` promotion, underline loss, 2-col block destroyed, pill-farm labels, prose split across cards |
| p18 | Bernoulli derivation | Prose-as-equation garbage, marker leaks, digit crumbs |
| all 18pp | Regression net | No check class regresses vs Pipeline 2 on any page |

## 2. Namespace gate (structural UI isolation)
- Pipeline 3 derives its document UUID from `stable_doc_id(abs_path + "|pipeline3")`.
  Different UUID → different `lp_books` / `lp_document_images` rows. `save_book` replaces
  per `document_id`, so the pipelines can never overwrite each other.
- Backend (`_fetch_book_chapters` → `find_by_document`) and UI keep reading Pipeline 2
  books with zero code changes; they cannot see Pipeline 3 output.
- Enforcement: a test asserts the two pipelines share no `document_id`s, book ids, or
  image keys for the same source PDF.
- UI cutover is a separate explicit step after the whole-PDF gate passes (re-point
  namespace or promote P3 rows into the live namespace). Never implicit.

## 3. Harness
### 3.1 Layout
- Harness code: `src/learning_platform/verification/` (`harness.py`, `checks.py`,
  `ground_truth.py`, `scorecard.py`).
- Artifacts (committed, reviewable diffs):
  `verification/fixtures/ap_physics_1_review/{page_05.json, …, page_18.json,
  whole_pdf.json, baseline_p2.json}` — exact filenames fixed at implementation time,
  same directory shape.
- Runner: `dual_run(abs_path, pages) -> scorecard` — runs P2 and P3, compares each
  against native ground truth and against each other.

### 3.2 Step 0 — calibrate on Pipeline 2 alone
Run harness as P2-vs-native on all 18 pages; bank `baseline_p2.json`. Any threshold a
good P2 page cannot pass is miscalibrated — fix the check, not the bar.

### 3.3 Check classes (per page; each compares native PyMuPDF view vs canonical nodes)
1. **Page attribution** — every node `page` correct; every bbox inside page rect.
2. **Text recall** — char-level native vs canonical (exact → demarked → nospace-tolerant);
   page passes at ≥ 0.95; per-block fuzzy match localizes losses.
3. **Columns/orientation** — PyMuPDF x-histogram bands vs layout columns; disagreement →
   PyMuPDF wins. Reading-order inversion count vs y,x-sorted order.
4. **Equation anchoring** — display-math regions from spans vs equation nodes; zero drifted
   equations (equation far from its anchor line = fail).
5. **List integrity** — bullet glyph census vs items+levels; no `• ·` doubles; `○` stays sub-level.
6. **Script inventory** — per-symbol sub/superscript + `½¼¾` recall.
7. **Figure/table integrity + label hygiene** — figure boxes overlap art (not text bands);
   table grids agree with row/col counts; labels capped, overlapping/near-frame only,
   no sentence-like or glued entries.
8. **Duplication** — no repeated collapsed text twice on one page.

### 3.4 Scorecard schema (per page + whole-PDF rollup)
```json
{
  "document": "AP_Physics_1_Review.pdf",
  "pipeline": "pipeline2 | pipeline3",
  "page": 5,
  "checks": {
    "<check>": {"status": "pass | fail | degraded", "score": 0.0,
                "evidence": ["..."], "action": "repaired | flagged | none"}
  },
  "page_verdict": "pass | fail",
  "whole_pdf": { "pages_passed": 0, "recall_total": 0.0, "drifted_equations": 0,
                 "label_violations": 0, "verdict": "pass | fail" }
}
```

### 3.5 Promotion rule
Per page — ALL must hold: P3 meets every absolute threshold; P3 no-worse-than P2 in
every check class; P3 strictly better in ≥1 known-failure class on fixture pages.
Failing pages stay on P2 output; the book records per-page provenance
(`page.metadata.pipeline: 2 | 3`).
Whole-PDF gate (all 18 pages promoted + rollup green + full unit suite green) is
required before cutover and before any UI contract work.

## 4. Pipeline 3 stage contracts
Runner mirrors Pipeline 2's staged/checkpoint shape
(`prescan → segment → detect → resolve → verify → structure → attach`) so ops
tooling transfers. I/O is the unified layout model:

```
Document → Page[no, rect, columns[]] → Column → Block[kind, bbox]
  → Line[bbox, order] → Span[text, style, script, provenance{pdf_span_refs,
     ocr_ref?, detector, confidence}]
Figure{art_bbox, image_ref, Caption?, Label[text, owner_id, overlap_evidence][]}
MathBlock{lines[], latex_joined, display: inline|block, provenance[]}
Page.verdict + RegionFinding[] (typed verification output, not a metadata bag)
```

- **0 INGEST** — doc record + page rects + prescan signals (reuse Pipeline 2 prescan).
  Providers: `OcrProvider`, `TableStructureProvider` (Docling backs both on day one).
- **1 SEGMENT** — PyMuPDF spans → Lines (y-bands) → Blocks (gaps + rules) + column banding.
  Geometry only; metric is near-total recall. No semantic labels.
- **2 DETECT** — annotate without re-segmenting: OCR image-only areas; table grids
  (own + provider); figure art (embedded rects ∪ vector clusters ∪ ruled containers);
  math candidacy (italic/symbol runs, size shifts, fraction bars). Disagreements recorded
  as conflicts with confidence, never resolved by run order.
- **3 RESOLVE** — join/split lines, assign Block roles, promote shards to inline-math vs
  display-equation. Deterministic rules first; low-confidence calls keep both hypotheses
  flagged. (Absorbs scripts.py + layout.py + demote/coalesce/promote.)
- **4 VERIFY** — §3 checks as a stage; bounded repair loop (≤2 passes); findings persist typed.
- **5 STRUCTURE** — Blocks → Units (headings) AND Book (chapters/lessons/pages) in ONE
  traversal emitting live id-refs (no copies). Equation/table/figure indexes from same refs.
- **6 ATTACH** — persist book + images (PyMuPDF extraction; SVG for vector diagrams) +
  findings. API union generated from the single model (codegen or shared package).

Deletes on completion: `flatten_nodes` roundtrip, `block_group` strings,
`figure_labels: list[str]`, layout-artifact `source_nodes` copies, one caption-association
path, the polish-guesswork layer. Pipeline 2 becomes read-only fallback, then removed;
stored rows reprocessed, not migrated.

## 5. Parser decision (inside this plan)
PyMuPDF-first segmentation from day one; Docling fenced behind the two provider
interfaces. Decider experiment on fixtures (o10 ruled table, chap08 tables,
periodic-table case): own grid reconstruction vs TableFormer, direct RapidOCR vs
Docling OCR. If ours match, drop the dependency; `ocrmypdf` pre-pass is the endgame
(one parser sees everything). Image extraction stays PyMuPDF throughout
(native `extract_image` + bbox render + SVG for vector art).

## 6. Sequencing
1. Harness + fixtures + Step-0 calibration (no Pipeline 3 needed); bank `baseline_p2.json`.
2. Namespace gate + enforcement test.
3. Pipeline 3 stages in order; each promoted internally only when fixture diffs improve.
4. Dual-run → per-page promotion → whole-PDF gate → cutover → UI contract (typed
   groups/labels) as the last step.

## 7. Model invariants (no `dict[str, Any]` on new types — every field typed)
Single ordering (page→column→block→line→span; order derived); lines never split
downstream; labels/captions carry owner ids; provenance + confidence per span;
findings typed on the Page.
