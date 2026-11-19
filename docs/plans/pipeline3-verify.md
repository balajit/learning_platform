# Pipeline 3 + Verification Harness — Build Spec

## Status
Design partially implemented (working tree, uncommitted as of 2026-11-17).
Pipeline 3 (`segment → detect → resolve → verify → structure → attach`) runs
end-to-end; harness + fixtures banked; 18/18 pages pass with 0 regressions;
P3 is the default `run_mode` with a `pagewise` kill-switch. See §8 for the
line-by-line findings round that corrected both the pipeline and the harness,
and §9 for the census/ledger phase that follows.

## 0. Objective
Build Pipeline 3 (greenfield: `segment → detect → resolve → verify → structure → attach`)
on the unified layout model (Page → Column → Block → Line), and prove it against
Pipeline 2 page-by-page on **AP_Physics_1_Review.pdf** (18pp) before anything reaches the UI.
Per-page promotion with per-page provenance; whole-PDF comparison as the final gate;
scorecards as persisted, committed JSON artifacts.

Non-goals (original): UI changes, backend changes, touching Pipeline 2 behavior.
Update: the whole-PDF gate passed, so the minimal backend read-path change
landed (study-plan tries the v3 namespace id first, falls back to P2).
UI code untouched; P2 behavior untouched.

## 1. Corpus and fixtures
Source PDF (immutable fixture input):
`/Users/rajani/workspace/apps/master-it-backend/uploads/796/AP_Physics_1_Review.pdf`

| Page(s) | Content | Pins these failure modes |
|---|---|---|
| p5 | Torque FRQ workup — top ~45% is RASTER (scanned worked example: apparatus Fig 2, Table 1, annotated graph Fig 3, red teacher ink, green step circles ①–⑦); bottom half native steps 1–7 | "Unit 0" hostile class: image-embedded text invisible to text-layer checks, label soup, table-with-empty-cells, blank grid that is not a table, student-fill blanks, equation shattering (served-UI evidence: `FT = (5Mg/6)(1/sinθ)` as 6 fragments incl. 2 code blocks) |
| p6–p7 | Unit 1 Kinematics: bullets + inline equations, 2-col `○` equation block, Fig 1.1a–1.1f ruled table, 2 prose paragraphs | Equation drift off bullets, `½`→`1 2` shards, `○`→`•` promotion, underline loss, 2-col block destroyed, pill-farm labels, prose split across cards |
| p18 | Bernoulli derivation | Prose-as-equation garbage, marker leaks, digit crumbs |
| all 18pp | Regression net | No check class regresses vs Pipeline 2 on any page |

Note (resolved 2026-11-17): "Unit 0" is not a separate document — it is the
raster FRQ region on p5 ("How to do the Graphing Part of FRQ #3" → "the
example on the next page"). Text-layer search misses it entirely; only OCR
sees it. p5 is therefore the proving ground for raster-region handling (§9).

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
Whole-PDF gate (every page passes on P3 + zero regressions of P2-passed pages +
rollup green + full unit suite green) is required before cutover and before any
UI contract work. (Gate bug fixed 2026-11-17: the verdict wrongly required every
page to *promote*; pages P2 already passed count via no-regression.)

### 3.6 Line-by-line audit (added 2026-11-17 — answers "did we compare against the PDF?")
Aggregate checks proved nothing was dropped but could not see wrong grouping.
The audit maps every native text line (reading order) to its owning node in
each pipeline and flags type/coverage disagreements; rendered PDF pages are
compared by eye against P3 grouping for flagged pages. Artifacts:
per-page reports (working copy: `/tmp/v3_line_audit/page_*.txt`; to be
committed as `verification/line_audit/` tooling + reports in §9).
Audit vocabulary is normalized across pipelines (`text_item` ≡ `paragraph`).
Known audit noise (not product signal): P2 Docling unicode vs native
(`𝒎`→`m`) causes false MISSINGs; granularity differences (P2 shatters lines
into nodes, P3 merges) flag without implying wrongness. Direction is judged
by reading, against pixels — see §8.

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
  Fixes (2026-11-17): numbered-bullet markers restricted to short forms
  (`\d+` or single letter) — ordinary sentence starts (`points. Find…`)
  no longer flip runs into bullet lists; near-duplicate art rects merged
  at IoU>0.7 (image rects outrank ruled frames; union box kept) so one
  picture persists/renders once; bold whole-line rule without length cap
  (plus terminal-punctuation test) so long bold subsection titles become
  headings.
- **2 DETECT** — annotate without re-segmenting: OCR image-only areas; table grids
  (own + provider); figure art (embedded rects ∪ vector clusters ∪ ruled containers);
  math candidacy (italic/symbol runs, size shifts, fraction bars). Disagreements recorded
  as conflicts with confidence, never resolved by run order.
  Fixes (2026-11-17): default OCR is torch-backed RapidOCR behind the
  `OcrProvider` protocol (onnxruntime absent in venv); OCR fills *voids*
  (figure regions with zero overlapping native lines — covers p9 bordered
  panels and p3/p10 scans, not just fully textless pages); the provider is
  content-agnostic with an injected `line_filter`, the English-doc CJK
  policy lives explicitly at pipeline level (`english_line_filter`).
- **3 RESOLVE** — join/split lines, assign Block roles, promote shards to inline-math vs
  display-equation. Deterministic rules first; low-confidence calls keep both hypotheses
  flagged. (Absorbs scripts.py + layout.py + demote/coalesce/promote.)
  Fixes (2026-11-17): OCR-void lines are content by construction and exempt
  from label attachment (killed a 43-label pill farm on p9); centered short
  line after a section gap is a lead-in/caption, never a wrapped bullet
  continuation (`Here are some examples:`).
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
Recorded 2026-11-17: default OCR is torch RapidOCR (lazy singleton) behind
`OcrProvider`; provider is content-agnostic with injectable `line_filter`,
document policy (`english_line_filter`) at pipeline level. The OCR bake-off
is still open and must be scored as character error rate on the p5/p9 raster
panels (P2 engine reads `Fq`, P3 engine reads `Fp`, truth is `FT`) — §9.

## 6. Sequencing
1. Harness + fixtures + Step-0 calibration (no Pipeline 3 needed); bank `baseline_p2.json`. DONE.
2. Namespace gate + enforcement test. DONE.
3. Pipeline 3 stages in order; each promoted internally only when fixture diffs improve. DONE (18/18, 0 regressions).
4. Dual-run → per-page promotion → whole-PDF gate → cutover → UI contract (typed
   groups/labels) as the last step. CUT OVER: single pipeline (the v3 chain);
   `run_mode` carries neutral "default", kill-switch removed; the run is
   enqueue → poller → attach → agent-enqueue. UI contract still last.
5. Census/ledger phase (§9): p5 raster region as proving ground, then general
   census tooling; OCR CER bake-off; equation-integrity check. Gate extension
   for lab-FRQ pages before cutover claims extend to them.

## 7. Model invariants (no `dict[str, Any]` on new types — every field typed)
Single ordering (page→column→block→line→span; order derived); lines never split
downstream; labels/captions carry owner ids; provenance + confidence per span;
findings typed on the Page.

## 8. Findings log — line-by-line round (2026-11-17)
Trigger: served-P2 UI screenshot (p5 raster region) showed equation shattering
(`FT = (5Mg/6)(1/sinθ)` as 6 fragments incl. 2 code blocks) and `Fq` for `FT`.
Method: §3.6 audit + rendered-page comparison. Each item: defect → fix → test.

Generality sweep (same day): all P3 + harness fixes re-proved on 11 unseen
Cornell-notes physics PDFs (`06*_Forces in One Dimension`, 84 pages, never
used during development). Score went 58/84 → 84/84 with zero AP regressions
(18/18 gate, 915 unit green throughout). Every fix below is structural
(font/private-use/codepoint geometry), never document-specific:
6. PUA bullet markers: Symbol/Calibri map bullets to `U+F072`-class codepoints;
   unrelated engines extract different glyphs for them, so matching is by
   class + line-start position. All four bullet regex copies centralized into
   `v3/markers.py` (segment/emit/checks/ground-truth had already drifted).
7. Glyph-substitute rasters: 2×2px images placed inline as symbols were
   emitted as figure blocks around equation text. `is_glyph_image` (<10px
   source dims) shared by segment + ground truth + census.
8. Table lattice (`v3/tables.py`): line-strict `find_tables` + ≥2×2 filter;
   1×N Cornell frames excluded structurally; 70%-page-spanning "tables"
   excluded as layout furniture. Cell text by native-line→cell assignment
   (preserves span tokenization the harness compares), not `extract()`.
9. Display-math merge + relation gate: adjacent candidates merge (dangling
   operators bridge wider gaps); groups without `=`/operands drop back to
   prose/labels. Shift test counts only smaller shifted spans (same-size
   shifts are layout artifacts). 11 false equations on one page → 2.
10. Column-band substance: only ≥15-char lines vote (short fragments chained
   phantom bands); table-cell lines excluded when a table node covers the
   grid (both sides must see the same column flow).
11. Hierarchy (first connection slice): P3 emit stamps per-item `level`
   (sub=1) in item metadata; assembler flattens to `item_levels` (parallel
   to items, P2 defaults to 0); backend `ListItemMetadata.item_levels`
   (absent = flat, backward compatible); UI nests `<ul>` inside the parent
   `<li>` with clamped level jumps. Verified on synthetic + all corpora
   unchanged (84/84 generic, 18/18 AP).
12. Side-by-side (second connection slice): emit stamps real `column_no`
   (group seeds now column-scoped — bare indices collided across columns)
   and same-row peers via a generic position rule (≥8pt and ≥40% height
   overlap, x-disjoint ≤5pt, both ≥15pt wide, complete-linkage so debris
   cannot chain). Row mates share a block_group (one card); backend
   `BaseItemMetadata.layout_row/layout_col`; UI chunks consecutive same-row
   entries into an auto-fit grid (side-by-side wide, stacked narrow).
   Verified on synthetic + all corpora unchanged (84/84 generic, 18/18 AP).
13. Attach FK (live Review2 P3 run): `lp_books.document_id` FK-references
   `lp_documents`, but P3 `attach_book` never wrote the canonical document —
   every P3 attach died on `fk_lp_books_document` while the process still
   reported completed with 0 attached. Fix: `DocumentRepository.save_document`
   (upsert) before `save_book`; runner now marks units complete/failed instead
   of leaving them pending. Pinned by an ordering test; verified live
   (book + canonical doc rows present, `item_levels`/`layout_row` in served
   items). Backend worker needs a restart — it caches pre-fix modules and
   will fail the next P3 attach identically.

P3 defects fixed (P3 was uglier):
1. Numbered-bullet regex (`word.` + space) marked ordinary sentence starts as
   bullets; one such line flipped a whole run → 22 prose lines + a subsection
   heading rendered as one bullet list (p4). Markers restricted to short forms.
2. Near-duplicate art rects (image bbox + stroked frame) → every picture
   persisted/rendered twice (42 image rows ≈ 2×). IoU>0.7 merge, image rank wins.
3. 80-char bold cap demoted real subsection titles to paragraph text
   (`Slopes, y-Intercepts, …`, 82 chars). Bold + no-terminal-punctuation rule.
4. Image-embedded text (p9 panels, ~125 words) invisible — text-layer checks
   cannot see raster. Void-OCR (regions with zero native-line overlap).
   Follow-on bug caught same day: OCR lines eaten as 43 figure labels
   (pill farm); OCR lines are content, exempt from label attachment; pure-CJK
   lines dropped via pipeline-level filter.
5. Centered lead-in glued onto bullet item (`Here are some examples:`);
   centered-short-after-gap never continues a bullet.

P2 defects confirmed in the same audit (not fixed — P2 is the baseline):
44 nodes for 17 lines (p9), byte-identical duplicate figures (p4, p5),
pill-farm labels, drifted equations, `Fq` corruption, code blocks for math.

Structural rules adopted:
- No-code-for-math: math-shaped content in a code block is a defect by
  definition (UI renders code with Copy buttons). P3 has no code path for math.
- Equation integrity (raster): one native equation → exactly one equation node;
  shattering is the failure mode token recall cannot see (§9).

## 8b. Findings log — 03h fidelity round (2026-11-18)
Trigger: live P3 re-parse of `03h_Vectors.pdf` (8pp, Cornell-notes physics)
audited page-by-page vs the PDF; 48 issues across 5 pages + 1 UI finding.
Method: dual-emit harness + page-by-page original-vs-extracted comparison;
issues tracked per-page in `.opencode/plan/03h-vectors-issues.md`
(all 42 fixed + re-verified, 7 documented residuals).
Harness gap found first: 8/8 checks passed with token recall 1.000 on a
semantically destroyed page — coverage without arrangement. Five fidelity
checks added (fusion, shatter, cross-type duplicates, list legitimacy;
math-visibility folded into equations-uncovered after proving redundancy):
all fire on pre-fix output, all pass post-fix (03h 5/5 × 12 PASS).
Root causes fixed (all structural, never document-specific):
PUA hygiene at segment (font-keyed Symbol remap, else drop — zero PUA in
emitted nodes); PUA never a list marker (Calibri U+F072 is arrow/bullet/
tail by position, not glyph); indent subordination by sibling x0 (the ○/•
distinction exists only in render); list-item discipline (bullets only,
leading prose splits); break/merge evidence (gap/indent/marker/size/native
boundary with paragraph-continuation and stacked-fraction exemptions);
math both-sides relation gate (kills `F =`, `=→`); stacked-fraction
rejoin (`m/s` with `/`, base absorption, suffix joins); rail-band drop;
label/flow exclusivity (position-gated, verb-aware, heading-intro aware,
equation blocks exempt); wrapped-title heading gates + identical dedup;
orbit-tail rejoin (prose + equation tails); code-only dotted-section
heads (`2.1.B.3`); dotted section codes as list markers (Fig-refs excluded
by digit-lead); orphan-stub reclaim across columns; x0-start column
assignment (not centers); baseline-ordered visual-line merge.
Judge symmetry fixes: ground truth reads through the same PUA hygiene;
rail chrome excluded; nospace-subsequence recall; paragraph-origin column
votes; stopword-aware cross-type with figure-neighborhood gate.
UI type authority (D8): `normalizeDoclingItems` never coerces
pipeline-typed nodes (`metadata.v3_kind` end-to-end: LP emit → backend
`BaseItemMetadata.v3_kind` → studyApi `pipelineKind` → LessonContent gate),
+ vitest + backend passthrough tests; tsc clean.
Regression net held throughout: LP unit 921→940 green; AP old-8 zero
diffs vs banked P3 (promote [4,13], regressions []); generic 06* sweep
29/84 → 78/84 all-12 (remaining 6 pages: real minor damage — fragment
pages, wrap joins, equation truncation — each triaged, none a false
positive on good pages).

## 9. Census/ledger phase (next)
The harness correlates tokens and counts; the ledger reconciles *elements*.
Per page: (A) native census — PyMuPDF-only, deliberately dumber than the
pipeline (columns, line/word counts, font inventory, bullet-like lines,
math-suspicious lines, vector rect/curve counts, image count + coverage,
table candidates via `find_tables` + ruled grids, margin chrome,
annotations/links); (B) extracted census from each pipeline's nodes;
(C) reconciliation — matched / missing / surplus per category, chrome
*classified with reason*, never silently ignored.
New ledger categories from the p5 region: intentional voids (student-fill
blanks, empty table cells, blank grids — expected-absent, OCR must not
complete them); table structure vs text (`5 rows · 4 columns, k of n filled`);
blank ruled grids → figure (workspace), not table; labels grouped per parent
figure, never flow text.
Proving ground first: p5 raster region (equation units + labels + Table 1 +
blanks), then general census tooling, then OCR CER bake-off. Lab-FRQ pages
stay outside cutover claims until the ledger covers them.

### 9.1 Element taxonomy (what a PDF page can contain)
Stored elements (the PDF declares them) vs emergent elements (every pipeline
infers them — where P2 and P3 disagree and ugliness hides):

| # | Element kind | Where it lives | PyMuPDF extraction | Other libraries |
|---|---|---|---|---|
| 1 | Body text (chars/words/lines) | Text layer: positioned glyphs + font refs | `get_text("dict"/"rawdict")` → spans (text, bbox, size, font, flags, color, baseline shift) | pdfplumber (richer geometry), Docling (layout order) |
| 2 | Columns / reading order | Emergent from x-positions | Infer: cluster line-start x-positions into bands | Docling layout, pdfplumber `extract_text(layout=…)` |
| 3 | Headings / titles | Emergent from size/bold/spacing | Size vs median, bold flags, gap isolation | Docling section headers, `unstructured` Title |
| 4 | Bullets + numbered markers | Glyphs (`•`, `o`, `1.`, `a)`) — sometimes Dingbats/Wingdings with odd codepoints | Text layer + line-start regex; handle font-mapped glyphs (`○`→`o`, `·`) | Same regex layer; nothing semantic |
| 5 | Sub-lists / nesting | Emergent — indent + marker-style change | x-indent + marker class (`•` vs `o`/`▪`) | None reliably; custom |
| 6 | Inline math / display equations | Mixed: normal + small/shifted spans + symbol fonts + sometimes vector glyphs | Size/baseline-shift geometry + symbol-font detection + Unicode math ranges; curves missed | pix2tex/LaTeX-OCR, Mathpix, Docling CodeItem |
| 7 | Raster images | XObject images | `get_images(full=True)`, `get_image_rects()`, dpi, colorspace; `get_pixmap(clip=…)` | PIL/OpenCV on renders |
| 8 | Vector art | Content-stream path operators | `get_drawings()` → rects/lines/curves + fill/stroke | pdfplumber, OpenCV on renders |
| 9 | Tables | Emergent — ruled lines and/or whitespace alignment; almost never tagged | `find_tables()` (lattice/stream); ruled-rect containment; cell text via span overlap | TableFormer via Docling (serious one), Camelot, Tabula, pdfplumber |
| 10 | Captions / labels / callouts | Text near art | Text layer + proximity/overlap to art bboxes | Custom (resolve) |
| 11 | Headers / footers / page numbers | Margin strips, often repeated | Margin zone + repetition-across-pages | Custom |
| 12 | Annotations | Annotation objects (not content stream) | `page.annots()` — types, rects, contents | Rarely consumed |
| 13 | Links | Link annotations / destinations | `page.get_links()`, `resolve_names()` | — |
| 14 | Form fields / widgets | AcroForm | `page.widgets()` | — |
| 15 | Layers (OCGs) | Visibility flags | `doc.get_ocgs()`, `page.get_oc()` | — |
| 16 | Embedded files | File specs | `doc.embfile_names()` | — |
| 17 | Fonts inventory | Font descriptors (embedded/subset) | `page.get_fonts()` (symbol/Dingbats/subset detection) | — |
| 18 | Page furniture | Page dict | `page.rect`, `rotation`, mediabox/cropbox | — |

### 9.2 Reconciliation shape (per page, rolled up whole-doc)
- Stage A — native census, PyMuPDF-only, shared by both pipelines so it
  cannot favor either.
- Stage B — extracted census from each pipeline's nodes (same categories).
- Stage C — ledger: per category matched / missing / surplus, with
  tolerances where inference is legitimately ambiguous (e.g., 1-vs-2 columns
  on a title band). Every surplus/missing links back to the concrete node
  or native line. Chrome is classified, not ignored — the ledger records
  *why* each excluded element was excluded.

### 9.3 Pitfalls (design constraints, all previously hit)
- Double counting: image bbox + stroked frame read as two figures; table
  frame + cell rects read as N tables (IoU merge is the fix pattern).
- Text as curves: logos/decorative titles drawn as vector outlines have no
  text layer — census counts curve-clusters as art; recall must not demand
  their tokens.
- Scanned pages: text categories read zero; ledger flips to OCR-coverage
  mode instead of reporting everything missing.
- Shared-code bias: census classifiers stay dumber than pipeline rules
  (raw marker-shape counts, not role decisions); reusing pipeline regexes
  forfeits independence.

### 9.4 Open decision
Ledger strictness: pass/fail per category (like today's gate) vs report card
with mismatch budgets (e.g., ≤2 unaccounted lines per page). Recommendation:
report card with budgets first (the audit shows legitimate granularity
differences between pipelines), promote to pass/fail per category once
budgets hold across the corpus.

## 8c. Findings log — residual-bucket round (2026-11-18)
Sweep stood at 581/596 over 100 PDFs (15 fails: 14 shatter + 3
cross-type, 2 overlapping) plus AP 17/18 (p11 shatter). Every residual
was read page-by-page (native block lines vs emitted node homes) before
any code change. Fixes are structural, never document-specific; the
harness was touched once (cross-type single-token hardening, leniency
only — it cannot create violations).

Pipeline fixes (all in `pipeline/v3/resolve.py` unless noted):
- Same-visual-line join (new `_join_same_line_splits`): adjacent
  same-column PROSE blocks sharing a baseline (y-overlap ≥50%) with a
  ≤12pt x-meet — gap or small edge overlap — are one line split by the
  column bander (footnote `*` opener + indented `3 instead...`
  continuation on one baseline; stacked `2m`/`s` halves). Neither side
  may carry a bullet (list assembly owns markers: gluing flow onto
  `• v` forged an item no native bullet anchors, 11a p2); math lines
  may join (relation-less fragments demote to prose, real equations
  re-split by status — only markers never re-split). Gutters (~40pt)
  and deep overlaps never qualify. Fixes 02f p8, 03e p9.
- Margin-note strip (new `_strip_margin_notes`, runs first): short lines
  starting ≥40pt left of the column body measure are rail words fused
  onto paragraph baselines (`honors`, `(not AP®)`), never content.
  Stashed as rail chrome, never dropped; bullet blocks untouched. Fixes
  02h p5 (with the merge below).
- Prose wrap-merge (extended `_rejoin_continuations`, runs BEFORE
  mixed-block splitting, not after): multi-line tails; lookback past
  FIGURE / EQUATION_SET / short-x-disjoint-heading blocks; same-band
  wraps bridged by an embedded figure (symbols mid-line);
  tail starts read past wrapping punctuation only (`, how far`,
  `(there is no ...` — math openers like `= d = ...` are equation
  debris, never wraps; an `=`-led tail regressed 05b/05c/05d via
  fusion and was reverted); punct-only math flags (`,`, `.`) demoted
  in flow blocks first (they veto merges, then split back off — never
  equation structure); numbered openers restricted to short markers
  (`1.`, `a)` — `difficult. The ...` is a sentence, not a head).
  Split-first ordering was tried and reverted: demotion erases the math
  flags that let splitting rescue over-merges (04d-p9, 04g-p3 broke).
  Fixes 02h p5, 03j p3, 04d p10, 05a p4, 09c p3, 13e p9.
- List skip-merge (extended `_merge_list_runs`): BULLET_LIST runs join
  across EQUATION_SET gaps with the adjacent-run gates plus a
  non-terminal previous line. Fixes AP p11 (18/18 gate).
- Cross-column seam stitch (new `_join_cross_column_seams`): one visual
  line chopped across sliver columns (same band, ≤12pt x-meet —
  genuine gutters never qualify) with continuation evidence; a leading
  punct-only line defers the signal to the first alnum line. Fixes 04d
  p10, 05a p4 (block 7; block 6 was already passing).
- Stacked-fragment reclaim/attach (extended `_reclaim_orphan_stubs`
  containment + `_rejoin_continuations` band-sharing lookback for clean
  prose): subscript/denominator shards (`b` under `...tip of the F`,
  `s` under its value) rejoin their sentence; math-flagged singletons
  never route into prose (split_mixed would eject them as equation
  nodes — same scatter, new type, a fake heterogeneity pass). Fixes
  04g p5, 06e b30/b47, 09c p3, 13e p9.
- Cross-type single-token hardening (`verification/checks.py`): a flow
  carrying a math operator (`τ =`, `= 0 3. = 0.55s`) is equation ink,
  never a label restatement; a flow adding content words (`best-fit
  line` vs token `line`) names something else. Fixes 02h p5, 05a p4,
  08c p6 (08c fully passes).

Residuals (honest family-a: need inline-model equation assembly; each
read individually, none safe to merge with structural gates):
- 04a p5 (`t` denominator side-columned away from `a = Δv/Δt`),
- 05a p10 (`v₀cosθ` inline assembly + 1 lost),
- 06e p3 blocks 33/41 (math-flagged subscript `b` singletons),
- 07a p3 (tan⁻¹ calc readout + 5 lost),
- 09c p1 block 17 (`v_ave = d/t` + 2 lost),
- 13c p1 block 22 (P₁/F₁/A₁ definition assembly across math/prose).
All other buckets closed; 03e p9 briefly regressed under the new
same-line join (its gap gate excluded the stacked `2m`/`s` overlap) and
was restored by the edge-overlap allowance — re-verified deterministic
3/3 on final code. 11a p2 (list_legitimacy) caught a same-line join
gluing prose onto a `• v` marker and now guards the join. A1/A2
(equation/reference tables), I_Index, and the Notes-whole/Notes-1
giants (byte-identical duplicates) were never swept by the baseline
(596 pages cannot contain a 627-page file) — first survey here, table-
dense class needs its own round; not regressions, out of scope.

## 8d. Findings log — span-level inline round (2026-11-18)
Reviewing the 6 family-a residuals 1-by-1 with the user settled the
representation: a solved problem is ONE paragraph node with inline
styled runs (`F_b`, `v_ave = d/t`, `Fe`), never scattered shard nodes —
and the UI had no run roles to render them differently. Implemented
end-to-end, all generic:
- Pipeline `_join_inline_fragments` (`resolve.py`, runs AFTER
  `_split_mixed_blocks`): short fragment lines (≤8 chars) join the
  band-sharing prose line they touch (y-overlap ≥50%, x-touch ≤6pt or
  containment; cross-column allowed, gutters excluded) on
  span-typographic evidence (smaller size, shifted baseline, math flag,
  short symbol). Hosts are bullet-free prose (11a guard holds); lists,
  tables, figures, EQUATION_SET untouched. Late position is
  load-bearing: running before math grouping redistributes lines and
  demotes readout shards that label-dedupe then drops (07a regressed,
  reverted). Recurses to stability (v+ave+= chains).
- Emit `_block_runs` (`emit.py`): paragraphs/headings carry one run per
  style-uniform span run (size, baseline_shift, bold/italic, math flag)
  instead of one flat string; clean prose still coalesces to ~1
  run/line. `DocumentNode`/`TextRun` schema already supports all of it
  (font, baseline_shift, metadata) — no backend change; unstyled
  single-run nodes serialize exactly as before.
- UI: `RichTextRun` gains `isSubscript/isSuperscript/isMath/fontSize`;
  `mapTextRuns` maps baseline_shift (∓0.5pt) and `style.metadata.math`;
  `RenderRichText` renders `<sub>`/`<sup>` and serif-italic math spans
  in the same paragraph.
- Check-side: `_collapse` now spaces `=` like `/` (extraction glues
  `K=`+`1`; symmetric, and `=` is already a dup-stopword so duplicates
  unaffected). Strictly lenient — cannot create violations.
Closed by this round: 05a p10 (`v₀cosθ`), 06e p3 (`F_b` subscripts),
07a p3 held. Remain (segment-level, need their own round): 04a p5
(orphan tail across side-column equation debris), 09c p1 (spaceless
`dvelocity` fusion at segment + 9pt period seam + stacked `d/t`
unpaired across blocks), 13c p1 (same inline family, larger span).
No regressions: LP unit suite green (3 new tests), AP 18/18, tsc
clean, lesson tests 16/16, full-corpus rinse before/after.

## 8e. Findings log — coordinate-guided join round (2026-11-19)
User screenshots (Notes-Physics-1 p155, o12/p12): two fusions — the AP
code-list wrap (`1.1.A.3, ...`) fused with the bullets below plus the
`Mastery Objective(s):` head riding into list item 0, and `Tier 2
Vocabulary: ...` fused into the `Explain ...` bullet item. Rule adopted:
joins strictly on coordinates, guided by font/size. All generic:
- Segment `_classify_bullet`: a dotted curriculum code is a marker only
  when it heads words — a digit-led remainder (`1.1.A.3, 1.1.A.2,` →
  `1.1.A.3, ...`) is a wrapped code list (wrap indent, same size/font,
  tight gap), classified none so rejoin can claim it.
- Resolve `_split_head_lines` (before `_rejoin_continuations`): a
  term-head line (`Term: ...`, leading bold, or larger size) outdented
  >8pt past the previous line splits into its own block (single all-bold
  short run → HEADING). Same-x0 heads (`Unit:` → `NGSS:` → `AP ...`)
  stay; math lines never heads (bold math variable `d =` is debris —
  regressed 04d p9, guarded).
- Resolve `_merge_list_runs` take-branch: a PROSE tail joins the open
  list item only when it keeps the item indent (x0 ≥ tail − 5pt) and is
  not a term head — `Tier 2 Vocabulary: ...` (outdented to the body
  edge) stays its own paragraph.
Notes p155 now emits: AP paragraph complete with wrap, `Mastery` own
node, two real bullets, `Explain` bullet alone, `Tier 2` own paragraph.
No regressions: LP unit 946 green (2 new tests), tall gate at baseline
(04a p5, 04g p4, 05a p10, 13c p1 — all pre-existing), AP p11 held in the
tall set (full AP 18-page gate not rerun this round). Deferred (out-of-scope Notes, known stacked family):
`1 m/s ... and the direction is north` split around the stacked `s`
denominator — same segment-level fraction class as 04a/09c/13c.
