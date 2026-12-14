# SD-02 — Text Ordering and Reading Sequence

> **Solution Design — adversarially reviewed 2026-12-06**
>
> This SD defines how text-native order is preserved and how text sequence is established within the page regions and traversal supplied by SD-18. SD-18 owns page-level spatial organization and region traversal; PD-02 does not define a competing page-wide layout engine.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-02 |
| Parent Problem Definition | PD-02 — Text Ordering and Reading Sequence |
| Group | Text Reconstruction (PD-02–PD-04) |
| Status | Revised after adversarial review; bounded design decisions complete; version-specific qualification remains mandatory |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-02 asks how native text extraction order is preserved and how text sequence is established within a region after SD-18 has reconstructed the page layout and page-level region traversal. The page-wide order in which regions are traversed is owned by PD-18/SD-18.

PyMuPDF 2.2 provides two distinct levels of evidence: direct page text observations (`Page.get_text(...)`) and the integrated layout analysis exposed by `Document.to_json()`, `Document.to_markdown()` and `Document.to_text()`. Neither is an infallible statement of human reading order. Preserve direct page observations as the source evidence; treat layout-derived element classes and reading sequence as a useful, separately identifiable interpretation. Do not create a bespoke general-purpose layout engine.

A coordinate difference is evidence; a semantic conclusion is an interpretation. Spatial position alone does not establish reading order. SD-18 combines the page's coordinate-based spatial model, region/column structure, source sequence and spatial relationships to derive page-level traversal. PD-02 uses that traversal as context and establishes text sequence within each region; it does not independently sort or reorder the page's regions.

## 2. PyMuPDF input used by this design

Use `Page.get_text("rawdict", sort=False)` as the direct page observation and retain its block/line/span/character order and source references. Use `Page.get_text("dict", sort=False)` or `Page.get_text("words", sort=False)` only as complementary views. Where the PyMuPDF 2.2 layout module is used, preserve `Document.to_json()` output (including page box class, bounds, text position and order) as a distinct interpretation. `Document.to_markdown()` / `to_text()` are derived presentation outputs, not substitutes for source observations.

## 3. Required handling

### UC-01 — PyMuPDF order is consistent with page reading order

**Why special handling is not needed:** The captured PyMuPDF sequence and/or layout result is consistent with the visually verified sequence for this page.

**Required behavior:** Preserve the sequence and source references without coordinate re-sorting. Do not reorder merely to make coordinates monotonically increase.

**Priority:** A — pass-through.

### UC-02 — Multi-column or spatially separated text

**Why special handling is needed:** A simple top-to-bottom or left-to-right sort can interleave columns or regions that should be read separately.

**Required behavior:** Consume SD-18's page-level region traversal and retain the observed block/line sequence within each region. If SD-18 preserves competing region traversals or unresolved relationships, do not flatten them into a guessed global sequence. PD-02 may establish local text sequence only within the relevant region.

**Priority:** A — prevent destructive interleaving.

### UC-03 — Text interleaved with figures, sidebars, or other page regions

**Why special handling is needed:** A page may contain text that wraps around, annotates, or is spatially adjacent to graphical content. Global coordinate sorting can place these elements incorrectly.

**Required behavior:** Preserve SD-18 region boundaries, page-level traversal and layout-derived relationships as distinct evidence. PD-02 establishes text sequence inside the relevant text region; it does not independently decide whether a figure, sidebar or other region precedes/follows that region. Do not infer semantic attachment from proximity alone. Unresolved relationships remain explicit.

**Priority:** B — targeted handling where PyMuPDF output is insufficient.

### UC-04 — Native extraction order conflicts with layout-derived or visible reading order

**Why special handling is needed:** PDF content-stream order, PyMuPDF raw extraction order, PyMuPDF layout-derived order, and human reading order are not necessarily identical.

**Required behavior:** Preserve the original rawdict extraction order, text-trace paint order where captured, and layout-derived order as separate sequences. Record any reader-applied reorder as a separate, traceable transformation with its basis. Do not overwrite source order or claim visual order without sufficient evidence.

**Priority:** A — preserve source order and make any derived order auditable.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve rawdict extraction order, text-trace paint sequence where captured, layout-derived order, region boundaries, and provenance. Avoid destructive flattening or unsupported reordering. |
| **B — Targeted follow-up** | Resolve material ordering conflicts using layout boxes, text hierarchy, direction/writing mode, geometry and source rendering; retain ambiguity when evidence is insufficient. |
| **C — Post-production if demonstrated** | Build a general-purpose reading-order inference engine or broad visual adjudication system. |

## 4. Canonical ordering requirements

- Preserve direct PyMuPDF extraction order and the layout module's derived reading sequence separately, each with source references.
- Keep source/extraction order distinct from derived reading order.
- Consume SD-18's ordered region traversal; represent text-local ordered sequences within each region without forcing unrelated or unresolved regions into one sequence.
- Record reader-applied ordering changes and their evidence.
- Preserve unresolved ordering rather than silently selecting a plausible sequence.

Reuse existing canonical ordering and provenance contracts where sufficient. Do not introduce a second canonical text tree merely to hold multiple provider orderings. This SD does not authorize a new document model.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Ordinary order passes through | The raw extraction and/or layout-derived order is preserved when it agrees with the visually verified source reading sequence. |
| Columns are not interleaved | Independent columns remain in their established region order. |
| Region boundaries survive | Sidebars, figure-associated text and other regions are not flattened without evidence. |
| Reordering is auditable | Derived order retains original order, source references and reason. |
| Ambiguity is preserved | Conflicting or insufficient evidence does not produce an asserted global order. |
| Source fidelity remains | Every ordered element remains traceable to its original page observation. |

Validation must include correct and deliberately conflicting PyMuPDF order, SD-18 region traversals, multi-region pages and ambiguous cases. A visually plausible sequence alone is not proof; expected region and text sequences must be independently authored and compared with the source.

## 6. Decisions and bounded deferrals

1. The authoritative source text order is the direct PyMuPDF page observation order (`rawdict`, `sort=False`) plus immutable page/source addresses. SD-18 separately derives page-level region traversal from the coordinate-based spatial model. PD-02 establishes text-local sequence within those regions. Neither derived result overwrites rawdict order.
2. Keep at least four concepts distinct when available: rawdict extraction order, `get_texttrace()` paint sequence (`seqno`), SD-18 page-level region traversal, and PD-02 text-local sequence. They answer different questions and must not be merged into one ambiguous `order` value.
3. Multiple independent regions may have local ordered sequences without a fabricated total order. If the canonical v1 shape cannot express an unresolved sequence, preserve the source observations and expose the ambiguity rather than flattening or silently omitting the region. Do not add a new model solely for hypothetical future layouts.
4. SD-18 establishes page-local region traversal; SD-02/PD-02 establishes text-local sequence within those regions. Cross-page continuation and document-wide sequence are owned by PD-19. Neither SD-18 nor SD-02 infers that a paragraph continues across a page break.

## 7. Adversarial review: PyMuPDF ordering APIs and failure modes

### 7.1 API behavior that must be understood

- `Page.get_text("text", sort=False)` returns text in the sequence stored by the document creator; this is not guaranteed to be natural reading order.
- `Page.get_text("blocks", sort=False)` exposes block bounds and block sequence numbers. A block is not guaranteed to be a semantic paragraph or a single reading region.
- `Page.get_text("words", sort=False)` exposes word bounds and block/line/word indices. It is useful for local spatial analysis but does not preserve full span formatting or character-level identity.
- `Page.get_text("dict"/"rawdict", sort=False)` preserves the TextPage block → line → span hierarchy (and characters for rawdict). `sort=True` for these dictionary formats sorts blocks by their bounding-box coordinates `(y1, x0)`; it does not solve column grouping or establish semantic order within every block.
- For `text` and `words`, `sort=True` re-synthesizes lines into a top-left-to-bottom-right presentation sequence. It is a heuristic view, not a source order and not a reliable universal multi-column algorithm. Preserve the unsorted baseline before using it.
- `Page.get_texttrace()` returns paint/text-run sequence evidence. Its `seqno` is the order in which text is painted, not the human reading sequence. Its span grouping is not a line/block hierarchy; characters may have different y positions within a span and spaces are not automatically inserted.
- PyMuPDF 2.2's integrated layout APIs (`Document.to_json()`, `to_markdown()`, `to_text()`) add layout classification and reading sequence. The JSON output provides page boxes with classes such as `text`, `picture`, `table`, `caption`, `title`, `section-header`, `page-header`, `page-footer`, `list-item`, `footnote` and `formula`. These are layout interpretations, not source-authored semantic facts.

### 7.2 Preserve all student material, including repeated and marginal content

The reading-order review must explicitly account for headers, footers, page numbers, footnotes, marginal notes, running chapter labels, sidebars, callouts, captions, table content, figure labels, list markers, equation labels and text inside/overlapping images. Some of these may be peripheral to a particular reading path but are still part of the student's source material. No class may be silently discarded because it is classified as a header/footer, decoration or low-priority region.

`Document.to_markdown()` can omit headers and footers under its default header/footer handling. If it is used to produce a student-facing rendition, configure inclusion deliberately and reconcile the resulting content against the raw page inventory. A layout result that excludes an element is not evidence that the source element did not exist.

### 7.3 Adversarial layouts

Qualification must cover:

- Two or more columns with unequal heights, variable column starts, spanning headings, and full-width figures/tables that interrupt column flow.
- Sidebars, marginalia, callout boxes, pull quotes, captions and text wrapping around figures.
- Headers/footers and footnotes whose positions overlap the body text's vertical range.
- Rotated and vertical writing, right-to-left and mixed bidirectional text, and lines whose visual direction differs from the page's left-to-right axis.
- Overprinted/duplicate text, hidden OCR text, transparent text and text covered by later paint operations.
- Pages with only images/drawings, sparse labels, or disconnected text regions.
- A page where a layout classifier assigns a plausible but wrong class/order; independently authored fixture expectations and offline inspection of the original source page must expose the error. Human visual inspection is qualification evidence, not a runtime review payload or approval gate.

### 7.4 Bounded ordering rule

Establish an ordered sequence only within a region when the source/layout evidence supports that local sequence. Establish relationships between regions only when layout structure or visual evidence supports them. If the page supports more than one plausible traversal, retain both the evidence and unresolved relationship; do not force a single global order for the sake of a continuous text string. Student presentation must still make all retained regions discoverable and must not drop content because its reading position is unresolved.

## 8. Validation additions

For each representative real PDF page, independently inspect the rendered page and compare:

1. Every rawdict text element against the layout JSON page boxes and the final student-visible text inventory.
2. The preserved rawdict sequence, any text-trace `seqno`, and the layout-derived reading sequence as distinct orderings.
3. Multi-column and full-width interruption behavior, including column resumption after the interruption.
4. Presence and source location of headers, footers, footnotes, labels, captions, sidebars and marginalia.
5. Explicit handling of ambiguous order, invisible/overprinted text and layout-classification errors.

Assertions must compare actual text and region relationships, not merely block counts or a visually plausible concatenated string. Include correct, conflicting, ambiguous, rotated, vertical and bidirectional cases. Record exact engine versions and layout/OCR settings.

## 9. PyMuPDF references

- [Page.get_text() formats and sorting behavior](https://pymupdf.readthedocs.io/en/latest/page.html)
- [TextPage extraction hierarchy](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [PyMuPDF FAQ: reading order and multi-column limitations](https://pymupdf.readthedocs.io/en/latest/faq/index.html)
- [Document.to_json(), to_markdown() and to_text()](https://pymupdf.readthedocs.io/en/latest/document.html)
- [PyMuPDF 2.2 change log](https://pymupdf.readthedocs.io/en/latest/changes.html)



## 10. Ownership clarification — 2026-12-14

The page-level and text-local ordering responsibilities are deliberately separate:

- **SD-18 / PD-18:** reconstruct the coordinate-based page model, spatial regions/columns and page-level traversal across those regions. Preserve competing or unresolved traversal when the evidence does not support one sequence.
- **SD-02 / PD-02:** preserve raw text extraction order, paint order where available, and establish text sequence within the regions supplied by SD-18. It does not run a competing page-wide region-ordering algorithm.
- **SD-03 / PD-03:** establish text grouping and continuity without replacing the page map.
- **SD-04 / PD-04:** preserve and interpret text geometry and baseline evidence.

Columns and regions are spatial features, not automatic ownership boundaries. A content element may span or cross them. Existing hard content-owner boundaries (for example paragraph, list item and table cell) remain governed by their respective owner contracts. Human visual inspection is used to qualify fixture/corpus expectations offline; production ordering consumes captured evidence and does not wait for a manual review artifact.
