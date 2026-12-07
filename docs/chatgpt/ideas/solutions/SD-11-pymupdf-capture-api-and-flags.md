# SD-11 — PyMuPDF capture APIs and extraction flags

**Status:** Combined capture-to-evidence solution design complete; initial PyMuPDF 2.2 empirical evidence appended; qualification open  
**Branch:** `chore/canonical-document-docs-baseline`  
**Location:** `docs/chatgpt/ideas/solutions/`  
**Scope:** Identify the PyMuPDF APIs, extraction formats, flags, coordinate contracts, and capture boundaries needed to preserve source evidence for the existing PDF-to-CanonicalDocument pipeline.  
**Implementation boundary:** This document update is documentation-only. Runtime pipeline implementation, tests, OCR expansion, and further dependency changes are not authorized by this update. The table-exploration script was separately authorized and updated for 2.2. The owner has already moved the development dependency to PyMuPDF 2.2; this document records that repository state rather than proposing or performing another dependency change.

## 1. Objective and design constraints

Define a deliberate PyMuPDF capture contract that preserves the source facts required by segmentation, detection, resolution, verification, emission, and source reconciliation. The capture is the immutable source mould; later pipeline stages may interpret, split, combine, classify, or relocate derived structures, but must not rewrite the original observations.

The design must:

1. Preserve the existing specialist scan-to-emit pipeline. Do not introduce a second extractor or a second PyMuPDF pass solely to construct a source template.
2. Capture source-native text, character geometry, span styling, drawing paths, image resources and occurrences, table observations, links, annotations, widgets, page boxes, rotation, and coordinate transforms where available.
3. Keep provider-native objects at the adapter boundary. Persist typed, provider-neutral observations and explicit source references.
4. Distinguish observed, absent, unsupported, partial, and failed facets. An empty result is not automatically proof of absence.
5. Preserve source order and geometry. Do not substitute geometric sorting or OCR order for original provider order without recording the derived ordering separately.
6. Apply resource limits and record refusal/failure rather than silently truncating evidence.
7. Avoid speculative capture of every PyMuPDF feature. Add a facet when a current canonical, processing, audit, or qualification requirement depends on it.

The original SD-10 observation baseline used PyMuPDF/MuPDF 1.28.2. The current development branch now declares `pymupdf>=2.2,<2.3` in `pyproject.toml`, and `uv.lock` resolves PyMuPDF 2.2. The seven focused table-exploration artifacts in commit `780ac0f7ff0b93fb245b00eb496bd09bd7ca2992` report PyMuPDF 2.2 / MuPDF 1.28.6 at runtime. As of 2026-12-06, PyMuPDF 2.2 (released 2026-11-26) is the current development target. The 2.x line adds integrated layout analysis and structured document outputs; 2.2 includes material table-extraction correctness fixes. The exact installed PyMuPDF and MuPDF engine versions must be recorded per extraction; documentation examples and flag availability must be checked against that installed version. This design distinguishes APIs available in the 1.28.2 observation baseline from 2.x capabilities and does not assume that newer output is source truth.

## 2. Capture architecture

### 2.1 One source capture, multiple derived views

Use the existing `capture_page(page, ...)` boundary as the only initial PyMuPDF observation pass for a page. Build the immutable `PageExtraction` from that pass and pass the same extraction context to segmentation, detection, and resolution.

Where several text representations are needed, prefer one `TextPage` created with an explicit flag set, then derive raw-dictionary, dictionary, and word views from that same `TextPage`. This avoids repeatedly constructing the underlying MuPDF text page and ensures that the views share one extraction configuration. The existing implementation currently calls `page.get_text("rawdict")`, `page.get_text("dict")`, and `page.get_text("words")` separately without explicit flags; this is a concrete place to make capture behavior intentional.

A `TextPage` is a derived extraction view, not the immutable evidence model itself. Copy the required primitive values into frozen evidence models immediately. Do not retain live `Page`, `Document`, `TextPage`, `Rect`, `Matrix`, `Table`, `Annot`, or `Widget` instances in the archive.

### 2.2 Source evidence versus interpretation

| Layer | Owns | Must not own |
|---|---|---|
| PyMuPDF capture | Native observations, original addresses, geometry, provider version, capture outcomes | Semantic claims inferred by later stages |
| Immutable extraction archive | Typed copied observations, stable source references, assets, coverage, failures, effective capture configuration | Mutable segmentation or repaired layout |
| Working PageLayout | Candidate regions, ownership, recognition, spatial grouping, specialist results | Rewritten source observations |
| CanonicalDocument | Verified typed content, relationships, provenance and dispositions | PyMuPDF objects or untraceable replacement geometry |

Keep physical source address distinct from current/logical pipeline location. The exact typed address/lineage contract remains a capability-specific design decision; do not add a generalized transformation framework merely to record a simple source-to-derived mapping.

## 3. PyMuPDF API inventory and recommended use

### 3.1 Document-level APIs

| API | Capture purpose | Treatment |
|---|---|---|
| `pymupdf.open(...)` / `Document` | Open the source document and establish page/document scope | Required. Record source digest, file characteristics, and PyMuPDF/MuPDF versions in the extraction binding/archive. |
| `Document.metadata` | Standard document metadata | Capture as a document facet; preserve missing values as missing, not fabricated defaults. |
| `Document.get_toc()` | Native outline/bookmarks and page association | Capture once per document, preserving original order, level, title, and page target. It is evidence, not a complete reading-order map. |
| `Document.get_page_labels()` | PDF page-label scheme | Capture when available; distinguish logical page label from zero-based/one-based physical page index. |
| `Document.get_xml_metadata()` | XMP metadata | Capture as a distinct metadata facet when available; do not merge it destructively with standard metadata. |
| `Document.embfile_names()`, `embfile_info()`, `embfile_get()` | Embedded files | Required only if embedded-file coverage is part of the declared extraction profile. Record per-file identity, digest, and failure. |
| `Document.get_page_images()` / `Page.get_images(full=True)` | Referenced image resources | Use for resource inventory, not for placement count. A resource can be painted multiple times or not visibly painted. |
| `Document.get_page_fonts()` / `Page.get_fonts()` | Font resource inventory | Optional diagnostic evidence when glyph mapping/font encoding is material. Do not treat a font resource list as proof of correct Unicode mapping. |
| `Document.is_encrypted`, permissions/authentication properties | Security/encryption outcome | Capture admission/security status and extraction limitations. Never interpret permission restrictions as content absence. |

The current evidence model already declares document facets including metadata, table of contents, embedded files, named destinations, optional content, and security. Preserve that coverage inventory. Do not mark a facet observed merely because an API exists.

### 3.2 Page geometry and coordinate APIs

| API/property | Purpose | Required rule |
|---|---|---|
| `Page.mediabox` | Original PDF page media box | Capture in PDF coordinate basis; it may have a non-zero origin. |
| `Page.cropbox` | Visible/cropped page region | Capture independently from MediaBox. |
| `Page.rect` / `Page.bound()` | MuPDF page rectangle, reflecting page rotation | Capture as displayed-page geometry, not as a substitute for unrotated source geometry. |
| `Page.rotation` | Page rotation (normally 0/90/180/270) | Capture exact normalized value and flag invalid/unavailable values. |
| `Page.transformation_matrix` | PDF-space to MuPDF-space transform | Capture the six matrix values and coordinate-basis identity. |
| `Page.rotation_matrix`, `Page.derotation_matrix` | Unrotated/displayed coordinate conversion | Capture both; use the appropriate transform explicitly rather than swapping width/height heuristically. |
| `Page.artbox`, `bleedbox`, `trimbox` | Optional print-production page boxes | Extensibility seam only unless a current print/layout workflow requires them. |

PyMuPDF coordinates for text, drawings, image placements, and most page methods use points with a top-left origin and y increasing down, in the unrotated page coordinate system. `Page.rect` reflects rotation; it must not be used to reinterpret unrotated element coordinates. PDF-native boxes use the PDF coordinate convention (bottom-left origin, y increasing up). The MediaBox may not start at (0, 0), so a hard-coded height flip is incorrect.

**Coordinate rules:**

- Every captured box/point must identify its coordinate system and unit.
- Preserve raw PDF boxes separately from normalized MuPDF boxes when both are available.
- Use `page.transformation_matrix` and its inverse for PDF↔MuPDF conversion.
- Use `page.rotation_matrix` to map unrotated element geometry into displayed-page geometry; use `page.derotation_matrix` for the reverse.
- Never infer rotation from width/height alone.
- Never transform a box twice. Each coordinate value must have one declared basis.
- Store the original geometry even when a normalized/display geometry is also derived.
- Include pages with non-zero MediaBox origins, non-default CropBoxes, and all right-angle rotations in qualification fixtures.

This aligns with the existing `PageGeometry` model, which already records MediaBox, CropBox, page rectangle, rotation, transformation matrix, rotation matrix, derotation matrix, and coordinate-system descriptors.

### 3.3 Text extraction APIs

| API / output | Evidence provided | Recommended role |
|---|---|---|
| `Page.get_text("rawdict")` / `TextPage.extractRAWDICT()` | Blocks → lines → spans → individual character records and geometry | Primary text evidence. Preserve original block/line/span/character hierarchy and native sequence. |
| `Page.get_text("dict")` / `TextPage.extractDICT()` | Block/line/span records with style and image block metadata | Complementary span/style view; reconcile with rawdict by native position, not text-only matching. |
| `Page.get_text("words")` / `TextPage.extractWORDS()` | Word strings, boxes, and block/line/word indices | Derived convenience index. Link each word to its span only when association is unambiguous. |
| `Page.get_text("blocks")` | Coarse block text and geometry | Diagnostic/cross-check view; not a replacement for rawdict. |
| `Page.get_text("text")` | Plain text | Diagnostic/transcription comparison only; it loses critical hierarchy and geometry. |
| `Page.get_textpage()` | Reusable text extraction object | Preferred when several text views are required from one consistent flag configuration. |
| `Page.get_texttrace()` | Lower-level text rendering trace, including character-level rendering/sequence information | Diagnostic evidence seam for ambiguous overlap, rendering order, clipping, opacity, or invisible text; do not make it a default duplicate of rawdict without a demonstrated need. |
| `Page.get_bboxlog()` | Bounding-box log in page content-stream order | Diagnostic evidence for paint order/overlap and text-versus-drawing placement; not semantic reading order. |
| `Page.search_for()` | Search hits and quads | Targeted validation/navigation only; not a source inventory. |

**Primary recommendation:** capture rawdict as the authoritative native text hierarchy because it exposes individual characters and their boxes. Retain dict when its span-level attributes are not reliably available or are more complete in the installed version. Retain words as a derived index, not a second terminal ownership inventory. Do not count block, line, span, word, and character views as independent content atoms.

The current extraction contract correctly treats the captured span (`TextRunAtom`) as the terminal text atom for flow reconciliation; characters, words, lines, and blocks are nested or derived evidence. Keep that ownership rule.

### 3.4 Images: resource versus occurrence

| API | Purpose | Recommended role |
|---|---|---|
| `Page.get_images(full=True)` | PDF image resource references, including soft-mask information | Resource census; not proof of visible placement. |
| `Page.get_image_info(hashes=True, xrefs=True)` | Image occurrences with bbox/transform and resource metadata | Preferred occurrence inventory. Hashing helps identify identical image payloads; xrefs provide PDF resource identity when recoverable. |
| `Page.get_image_rects(xref, transform=True)` | All placements of an image xref and optionally placement transforms | Fallback/cross-check when occurrence information is incomplete. |
| `Document.extract_image(xref)` | Extract resource bytes and metadata | Resource payload capture; digest bytes and apply size limits. |
| `Page.get_pixmap()` | Rendered page or clipped region | Visual QA/OCR input, not embedded-image extraction. |

Keep one `RawImageResource` per distinct resource and one `RawImageOccurrence` per placement. Repeated placements, inline images without usable xrefs, soft masks, stencil masks, transparency, colorspaces, and missing resource bytes must remain explicit. Do not use `get_images()` count as the number of figures on a page. Do not assume an image xref always exists or that every resource has a visible occurrence.

The current implementation already separates resources and occurrences and calls `get_image_info(xrefs=True)`; make hash collection an explicit decision if resource deduplication by digest is required. Avoid embedding image bytes into text extraction output when the dedicated image APIs already capture them.

### 3.5 Drawings and vector graphics

| API | Purpose | Recommended role |
|---|---|---|
| `Page.get_drawings()` | Vector path records, path boxes, items, stroke/fill, width, opacity, closure | Primary vector evidence. Preserve path/item order and original primitive geometry. |
| `Page.get_drawings(extended=True)` | Includes extended hierarchy such as groups and clipping-path context | Use when clip/group ownership is needed to interpret visible vector regions; qualify the additional structure before making it required. |
| `Page.get_cdrawings()` | Compact drawing representation | Performance alternative only after proving semantic parity for required fields. |
| `Page.cluster_drawings()` | Geometric clustering of nearby paths into candidate regions | Candidate generation for tables/figures/diagrams; not proof of semantic grouping or table identity. |
| `Page.get_text(..., flags=...)` with `TEXT_COLLECT_VECTORS` | Adds vector blocks to TextPage output | Do not enable by default while `get_drawings()` is the dedicated vector source; it risks duplicating vector evidence. Use only if a concrete unified TextPage ordering requirement is demonstrated. |

For drawings, preserve path identity and the distinction between one compound path and many paths. A rectangle, line, or cluster is structural evidence, not an automatic table, figure, or text boundary. Clip paths and optional-content layers can affect visibility; do not equate a captured drawing path with visible rendered ink without qualification.

### 3.6 Tables

| API | Purpose | Recommended role |
|---|---|---|
| `Page.find_tables(...)` | Table candidate detection and grid/topology extraction | Candidate/table specialist entry point, not an infallible classifier. |
| `Table.extract()` | Cell text matrix | One content view; reconcile with source text spans and cell geometry. |
| `Table.cells`, `Table.rows`, `Table.header`, `Table.bbox` | Cell/row/header geometry and topology | Preserve topology independently from extracted strings. |
| `Page.get_drawings()` / `cluster_drawings()` | Vector lines and candidate table regions | Supporting evidence, especially for lattice tables. |
| `Page.get_text("rawdict")` | Native text spans/characters inside cells | Preserve as original cell evidence; do not replace with `Table.extract()` strings. |

The current pipeline has a custom table-region inspection path and uses strict-line table detection. Retain it unless behavioral evidence demonstrates a defect. For PyMuPDF 2.2, the supported strategies are `lines`, `lines_strict`, and `text`; the default `find_tables()` call uses `use_layout=True`, which gates line-based candidates with layout analysis. `use_layout=False` is a materially different pure line-based attempt, not an equivalent fallback. Use strategy-specific parameters deliberately:

- `clip`: constrain detection to a known candidate region, with the exact clip rectangle retained as evidence.
- `vertical_lines` / `horizontal_lines`: hard constraints; do not use where other row/column detection is still required.
- `add_lines` / `add_boxes`: supplemental virtual geometry; record that it was injected and why.
- `snap_tolerance`, `join_tolerance`, `intersection_tolerance`: grid-line reconciliation; use x/y-specific variants when page geometry justifies anisotropic tolerances.
- `edge_min_length`, `min_words_vertical`, `min_words_horizontal`, `text_tolerance`: candidate filtering and text grouping; tune only against representative fixtures.

Do not treat default tolerance values as universal constants. Preserve the strategy, layout mode, union/refine flags, and effective parameter set used for each table observation. Table extraction must not flatten cell ownership, merged/split cells, row/column spans, headers, titles, equations, lists, or mixed content. The 2.2 focused run shows that layout gating changes both candidate recall and false-positive behavior; `union=True` is a defined fusion algorithm, not a guaranteed superset; and `refine=True` can materially alter topology. Preserve each output independently.

### 3.7 Links, annotations, and widgets

| API | Purpose | Treatment |
|---|---|---|
| `Page.get_links()` | Link annotations and destinations | Capture link type, source rectangle, URI/internal target, and destination details where available. |
| `Page.annots()` | Annotation objects and metadata | Capture type, rect, contents/info, flags, colors, opacity, vertices/quads, and relevant subtype fields. |
| `Page.widgets()` | Interactive form widgets | Capture field name/type/value, field flags, rect, choice options, and signature state where available. |
| `Page.first_link`, `first_annot`, `first_widget` | Linked-list navigation | Not needed when the generator APIs are available. |

A text phrase such as “see Figure 3” is not a PDF link. Preserve only source-provided link/reference information. Keep annotation/widget content separate from ordinary page text unless a declared interpretation rule establishes a relationship. Distinguish absent, unsupported, and failed enumeration.

### 3.8 OCR and rendering

| API | Purpose | Treatment |
|---|---|---|
| `Page.get_textpage_ocr(flags=..., language=..., dpi=..., full=...)` | OCR-assisted TextPage | Conditional, evidence-bearing fallback for image/vector text regions. |
| `Page.get_pixmap(matrix=...)` | Render page/region for visual inspection or OCR | Use an explicit matrix/DPI and record it with OCR provenance. |
| `Page.get_text("rawdict", textpage=ocr_textpage)` | Extract OCR TextPage output | Preserve OCR-derived text as OCR evidence, not native text. |

For partial OCR (`full=False`), PyMuPDF retains legible native text and appends OCR text for areas without legible text; the resulting order is not reading order. For full OCR (`full=True`), all text is OCR-derived and uses the OCR font marker. OCR has no clip parameter in this API and runs over the full page rectangle. Therefore:

- Keep native and OCR observations distinguishable, including provider/language/DPI/version and confidence where available.
- Reconcile duplicates spatially and conservatively; never overwrite native text silently.
- Reconstruct reading order through the normal pipeline, not by trusting OCR append order.
- Record OCR attempted/completed/empty/failed/unsupported outcomes per region.
- Do not claim OCR coverage merely because the page contains an image or because OCR was requested.
- Keep OCR optional and profile-specific; this design does not authorize expanding OCR scope.

## 4. Text extraction flags: explicit policy

PyMuPDF flag integers are bitmasks. Prefer named constants and bitwise operations over hard-coded integer literals. The default flag combination differs by extraction output. When an explicit `flags` value is supplied, it replaces the default combination: the caller must include every desired bit. Start from the format-specific `TEXTFLAGS_*` constant and add/remove only the needed options.

### 4.1 Recommended source-evidence baseline

For rawdict capture, use:

```python
raw_flags = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES
textpage = page.get_textpage(flags=raw_flags)
raw_dict = textpage.extractRAWDICT()
dict_data = textpage.extractDICT()
word_rows = textpage.extractWORDS()
```

This preserves the documented rawdict default behavior except that image payload bytes are excluded from the TextPage. Images are captured separately through image resource/occurrence APIs. If the installed version's flag constant or TextPage methods differ, fail the compatibility check explicitly and qualify the alternative; do not silently fall back to implicit defaults.

For a separate dict-only path, use `pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES`. For words-only extraction, use `pymupdf.TEXTFLAGS_WORDS`. Reuse the same TextPage when multiple compatible views are needed.

### 4.2 Flag decision table

| Flag / constant | Meaning | Decision for immutable source capture |
|---|---|---|
| `TEXTFLAGS_RAWDICT` | Version-defined rawdict defaults | **Required starting point** for character-level source capture. |
| `TEXTFLAGS_DICT` | Version-defined dict defaults | Use when the dict view is captured independently. |
| `TEXTFLAGS_WORDS` | Version-defined words defaults | Use for the derived word index if it is independently extracted. |
| `TEXT_PRESERVE_LIGATURES` | Preserve native ligature glyph sequence rather than expanding it | **Keep on.** Preserve raw source; normalization may create a linked derived representation. |
| `TEXT_PRESERVE_WHITESPACE` | Preserve whitespace observations | **Keep on.** Whitespace carries layout/column/table meaning. |
| `TEXT_PRESERVE_IMAGES` | Embed image payloads in dict/rawdict/HTML/XHTML output | **Turn off** for text capture. Capture image resources/occurrences through dedicated APIs to avoid large duplicated binary payloads. |
| `TEXT_MEDIABOX_CLIP` / legacy alias `TEXT_CLIP` | Exclude characters outside MediaBox/clipped regions | Retain the standard default for the ordinary page-content view, but do not treat it as proof that no source content exists outside the visible/MediaBox area. Any broader capture requirement must be separately specified and tested. |
| `TEXT_USE_CID_FOR_UNKNOWN_UNICODE` | Use character IDs rather than U+FFFD for unknown Unicode mappings | Retain the standard default where supported. Preserve raw glyph/code evidence and record unresolved mapping; never guess a Unicode character. |
| `TEXT_DEHYPHENATE` | Join words across line-ending hyphens | **Off for source capture.** It changes text and geometry and is a search/derived-text convenience, not immutable evidence. |
| `TEXT_INHIBIT_SPACES` | Suppress MuPDF's inferred spaces | **Off for the primary view.** Inferred spacing can be useful to reconstruct text; preserve the raw characters/geometry so it remains distinguishable from source characters. |
| `TEXT_PRESERVE_SPANS` | Force one span per line in dict-like outputs | **Off unless a specific consumer requires it.** It changes grouping and is not needed when rawdict span boundaries are retained. |
| `TEXT_COLLECT_VECTORS` | Add vector drawing blocks to TextPage | **Off by default.** Dedicated `get_drawings()` capture already owns vectors; enable only for a proven ordering/association requirement and deduplicate by source evidence identity. |
| `TEXT_ACCURATE_BBOXES` | Compute glyph-ink-based character boxes rather than font-metric boxes | **Diagnostic/targeted only.** It costs more and changes the geometry semantics. Use when font metrics demonstrably produce unusable boxes; preserve both policies distinctly if compared. Note the documented dependency on disabling quad corrections via `pymupdf.TOOLS.unset_quad_corrections(True)`; this is process-global state and must not be toggled casually in concurrent processing. |
| `TEXT_COLLECT_STRUCTURE` | Extract/generate document structure | **Do not rely on for v1.** Current documentation says detailed documentation is pending; qualify semantics and version support before use. |
| `TEXT_LAZY_VECTORS`, `TEXT_FUZZY_VECTORS` | Experimental/advanced vector collection behavior | **Deferred.** No demonstrated need in the current capture contract. |

The exact numeric values and default combinations are version-dependent API details. Do not persist only an integer flags value without also persisting the symbolic effective flag names and PyMuPDF/MuPDF versions.

### 4.3 Sorting and clipping are not harmless options

- Keep `sort=False` for source capture. `sort=True` geometrically reorders output; for text/words it can synthesize lines and for block/dict/rawdict it sorts by bounding-box position. It is a derived reading-order heuristic, not original source order.
- Do not pass a regional `clip` to the authoritative whole-page capture. Clipping can omit an item unless its characters are fully contained in the clip; this is especially dangerous for boundary-spanning glyphs and structures.
- If a downstream processor needs a clip, derive that view from the immutable full-page evidence or make a separately recorded, bounded observation. Preserve the clip rectangle and the fact that the result is partial.
- The default MediaBox clipping behavior is distinct from the `clip` argument. Test content outside CropBox/MediaBox and define the declared capture profile's intended scope; do not silently broaden or narrow it.

## 5. API-to-evidence mapping

The existing evidence model is a suitable starting point. Reuse it:

| PyMuPDF observation | Existing evidence type |
|---|---|
| Page boxes, rotation, matrices | `PageGeometry`, `BoundingBox`, `CoordinateSystem` |
| Text blocks/lines/spans/characters | `RawTextBlock`, `RawLine`, `RawSpan` / `TextRunAtom`, `RawCharacter` |
| Word records | `RawWord` |
| Image resource | `RawImageResource` |
| Image placement | `RawImageOccurrence` |
| Vector path | `RawDrawing` |
| Table candidate and cells | `RawTable`, `RawTableCell` |
| Link/annotation/widget | `RawNativeObject` |
| Coverage and API failures | `ExtractionCoverage`, `ExtractionFailure` |
| OCR region outcome | `OcrRegionOutcome` |
| Stable native address | `SourceReference` |

Do not introduce parallel types for the same observations. Add a new typed field only when a required PyMuPDF fact cannot be preserved in the existing evidence shape and an actual use case demonstrates its downstream need.

## 6. Capture sequence and execution policy

Recommended per-document/per-page sequence:

1. **Admission:** validate file type/size/encryption policy and create the extraction identity and source digest.
2. **Document metadata:** capture standard metadata, XMP, TOC, page labels, and declared document-level facets once.
3. **Page geometry:** capture MediaBox, CropBox, Rect, rotation, and all three relevant matrices before interpreting element geometry.
4. **TextPage:** create one TextPage with the explicit rawdict-based flag set; extract rawdict, dict, and words without sorting or regional clipping.
5. **Image census:** collect resource references, image occurrences/placements, transforms, resource bytes and digests subject to limits.
6. **Vector census:** capture drawings and required clip/group context; do not infer semantic structure at capture.
7. **Table observations:** run the existing bounded table candidate path; retain strategy, tolerances, region, cell topology, and source-span overlap.
8. **Native interactive objects:** capture links, annotations, and widgets with their native properties.
9. **Conditional OCR:** only where the declared profile and region-level evidence require it; retain OCR separately.
10. **Finalize evidence:** attach per-facet coverage, failures, warnings, effective flags/configuration, provider versions, and stable source references.
11. **Archive once:** persist the immutable capture and assets before later mutable interpretation can alter or discard working state.

The current pipeline already has several of these stages and explicit resource limits. This is a capture-contract consolidation, not a request to duplicate those stages or reorder the entire pipeline without evidence.

## 7. Edge cases that the capture contract must preserve

| Variation | Required capture behavior |
|---|---|
| Rotated pages (0/90/180/270) | Capture unrotated element coordinates and rotation matrices; derive display geometry separately. |
| Non-zero MediaBox origin / CropBox different from MediaBox | Preserve both boxes and matrix; no hard-coded coordinate flip or page-size assumption. |
| Text partly outside page bounds or clipped by content stream | Preserve the limitation/coverage of the selected extraction profile; do not equate omitted text with source absence. |
| Multi-column and mixed full-width elements | Preserve original text block/line order and geometry; defer reading-order resolution to the specialist pipeline. |
| RTL, vertical writing, rotated text | Preserve span writing mode/direction, character positions, and line direction; do not force left-to-right assumptions. |
| Ligatures, combining marks, surrogate/non-BMP characters, private-use glyphs, missing ToUnicode maps | Preserve raw text/code and character boundaries; make normalization/mapping transformations explicit and unresolved when unknown. |
| Hyphenated line wraps | Keep native line/span text unchanged; dehyphenated search text is a derived view only. |
| Invisible/white text, clipping paths, optional-content layers | Distinguish extractable text/drawings from visibly rendered content; use rendering/trace evidence where the declared profile requires visibility proof. |
| Duplicate/overprinted glyphs | Preserve original observations; use rendering trace/geometry for later deduplication rather than deleting during capture. |
| Images reused multiple times, inline images, masks, transparency, no xref | Separate resource and occurrence; keep unknown xrefs/placement failures explicit. |
| Vector-drawn text, chart labels, glyph outlines | Capture paths as drawings; do not pretend they are native text. OCR/vector recognition is a separate derived interpretation. |
| Borderless, lattice, irregular, merged/split tables | Preserve candidate strategy, grid/cell geometry, text evidence and ambiguity; do not make `find_tables` output the only source of cell content. |
| Annotations, links, form fields, signatures | Capture outside ordinary text flow with native identity and destination/field properties. |
| Damaged/encrypted/permission-restricted PDFs | Record admission/security/partial/failure outcomes; do not report a successful empty extraction. |
| Very large pages, image bombs, huge vector paths, malformed object graphs | Enforce existing limits before materializing unbounded data; record the exact limit/failure and affected facet. |
| OCR mixed with native text | Keep source origin and confidence distinct; deduplicate only through an explicit reconciliation result. |

## 8. What not to do

- Do not use `get_text("text", sort=True)` as the canonical text source.
- Do not use `sort=True` to manufacture original reading order.
- Do not use `TEXT_DEHYPHENATE` on immutable capture.
- Do not embed image payloads in rawdict/dict when dedicated image APIs already capture resources.
- Do not infer visible image count from `get_images()`.
- Do not treat `find_tables()` as a semantic table oracle.
- Do not flatten drawings, image occurrences, text spans, and table cells into one untyped list.
- Do not use OCR as a silent replacement for native text.
- Do not use OCR output order as reading order.
- Do not convert all page geometry using a guessed page height.
- Do not create a second PyMuPDF pass to rebuild source facts already available in the initial capture.
- Do not turn optional/experimental flags on globally without measuring cost and qualifying semantic changes.
- Do not introduce a universal PyMuPDF abstraction that merely mirrors the whole provider API.

## 9. Qualification plan and acceptance criteria

This is a design deliverable; no tests were executed and no production changes are authorized. A later, separately approved implementation increment must qualify the exact API/flag contract against the installed dependency version.

| ID | Acceptance criterion | Required evidence |
|---|---|---|
| SD11-AC-01 | Effective PyMuPDF and MuPDF versions and symbolic extraction flags are recorded with each extraction. | Archive/config inspection and deterministic replay test. |
| SD11-AC-02 | Text source capture preserves rawdict hierarchy, original character observations, ligatures, whitespace, and native order. | Native PDF fixtures with independent text/character/geometry expectations. |
| SD11-AC-03 | Text extraction does not embed duplicate image payloads; image resources and occurrences remain complete. | PDF with repeated placements, inline image, soft mask, and missing/unusual xrefs. |
| SD11-AC-04 | Page boxes and coordinate transforms remain correct for rotated pages and non-zero MediaBox origins. | 0/90/180/270 rotation and altered MediaBox/CropBox fixtures with independently computed coordinate assertions. |
| SD11-AC-05 | Drawings, tables, links, annotations, and widgets have explicit coverage and preserve native ownership/geometry. | Mixed native-object fixture and per-facet coverage assertions. |
| SD11-AC-06 | Sorting, clipping, dehyphenation, and OCR cannot silently rewrite source evidence. | Regression tests for sort=False, no whole-page clip, no dehyphenation, and explicit OCR provenance. |
| SD11-AC-07 | API failures, unsupported APIs, empty facets, and resource-limit refusals remain distinguishable. | Failure injection and oversized/damaged-document fixtures. |
| SD11-AC-08 | Captured evidence survives archive persistence/reload with stable references, digests, geometry, and facet outcomes. | Archive round-trip and digest verification. |
| SD11-AC-09 | Representative PDFs traverse the complete relevant PDF-to-CanonicalDocument workflow and produce independently asserted output. | EC-09 end-to-end behavioral tests required by `AGENTS.md` and Canonical Document Contract v1. |

The qualification corpus must include real PDFs and independently established expected outcomes. Unit tests of flag construction or mocked PyMuPDF methods are useful mechanics tests, but they do not satisfy SD11-AC-02 through SD11-AC-09 by themselves.

## 10. Decisions: required now, seams, deferred

### Required now for a capture implementation increment

- Explicit, version-recorded text extraction flags.
- Rawdict-first immutable text capture with no geometric sorting or dehyphenation.
- Dedicated image resource/occurrence capture with image bytes excluded from text payloads.
- Complete page geometry and coordinate-basis preservation.
- Explicit coverage/failure for each required native facet.
- Preservation of existing table and specialist processing paths.
- Behavioral qualification against actual PDFs and canonical output.

### Extensibility seams

- Optional page print boxes and font-resource diagnostics where a concrete workflow requires them.
- Drawing clip/group context where vector visibility or ownership cannot otherwise be resolved.
- Lower-level text rendering trace and bbox log for demonstrated overlap/invisible-text cases.
- OCR provider/language configuration as profile-specific capture metadata.

### Deferred

- Reliance on `TEXT_COLLECT_STRUCTURE` until its semantics and version stability are documented and qualified.
- Fuzzy/lazy vector collection and alternative compact drawing representations without a measured benefit.
- Broad capture of optional-content internals, embedded-file payloads, named destinations, or every PDF catalog object beyond the declared profile.
- A generic adapter framework mirroring the PyMuPDF API.
- Any production changes, tests, dependency pin changes, or expanded OCR behavior under this design-only authorization.

## 11. Source inspection and references

### Repository evidence inspected

- `AGENTS.md` on `chore/canonical-document-docs-baseline`: mandatory behavioral evidence, EC-09, design-evolution discipline, and commit authorization.
- `docs/chatgpt/designs/canonical-document-contract-v1.md`: especially §§21–22, immutable source mould, source entry points, source fidelity, and EC-01–EC-09.
- `docs/chatgpt/reviews/canonical-document-processing-gap-review-20261205.md`: PG-01–PG-06 and the required scan-to-emit behavioral evidence.
- `src/learning_platform/pipeline/document/extraction/capture.py` at `87f8dc068b250a3bc4d64789e535d5107a8a41d9` (blob `44e47cf2f6d7d1efcd94998042352ba83ec6823f`): existing page geometry, rawdict/dict/words, image, drawing, table, link, annotation, and widget capture.
- `src/learning_platform/pipeline/document/extraction/models.py` at the same revision (blob `dc6a0215d93d79d1bcd2fe2a232f2707c0691cdd`): typed evidence, coordinate systems, coverage, source references, image resource/occurrence, and OCR outcome contracts.
- `pyproject.toml` at the same revision: `pymupdf>=1.28.0`.

### Official PyMuPDF documentation

- Page API: https://pymupdf.readthedocs.io/en/latest/page.html
- Text extraction formats and behavior: https://pymupdf.readthedocs.io/en/latest/app1.html
- Text extraction flags: https://pymupdf.readthedocs.io/en/latest/vars.html
- TextPage API: https://pymupdf.readthedocs.io/en/latest/textpage.html
- Coordinate grounding and transforms: https://pymupdf.readthedocs.io/en/latest/grounding.html
- Document API: https://pymupdf.readthedocs.io/en/latest/document.html

**Evidence limitation:** the repository inspection was static. This solution does not claim that every listed API is currently called, that all optional facets are currently captured, or that any proposed flag configuration has been executed against the project test corpus. Those claims require the separately authorized implementation and qualification work.


## 12. Combined capture-to-evidence contract (SD-10 reconciliation)

This section is normative for the relationship between SD-11 capture and SD-10 table-region/boundary adjudication. It does not create a second extraction path, a generic geometry engine, or a new semantic table detector. SD-11 owns faithful acquisition and preservation of observations; SD-10 owns source-region inventory, native candidate comparison, per-edge support, local orientation interpretation, and logical region-set adjudication. PD-11 owns row/column/cell topology; PD-12 owns content-to-cell association; PD-16 owns caption/title/label association; PD-17 owns drawing interpretation; PD-18 owns page layout/spatial organization; PD-19 owns cross-page continuity; PD-20–PD-22 own ambiguity, provenance, and completeness.

### 12.1 End-to-end evidence flow and ownership

The single capture pass produces immutable page evidence. Later steps add linked observations and assessments; they never rewrite the capture.

| Stage | Input | Output / responsibility | Prohibited shortcut |
|---|---|---|---|
| 1. Capture | Source PDF and page | Versioned document/page context; immutable text, character, drawing, image-resource/occurrence, native-object, geometry and coverage observations | No semantic table assertion; no rotated-in-place coordinates |
| 2. Native table attempts | Captured page context and still-live PyMuPDF Page | Materialized default `find_tables()` baseline and only source-motivated alternates; exact arguments, version, outcome and candidate geometry | No candidate treated as source truth; no exhaustive strategy matrix |
| 3. Source inventory | Original page observations, not candidate list | Review/adjudication inventory of logical tables/charts and likely non-table lookalikes; page-local components and missed structures | No inventory derived solely from `find_tables()` |
| 4. Spatial interpretation | Immutable page-space observations plus page/component orientation evidence | Optional component-local oriented frame and projected comparison polygons | No mutation or replacement of source geometry |
| 5. Boundary adjudication | Source inventory, candidate attempts, text/drawing/image observations | Per-component, per-edge support and conflict/abstention records | No edge supported by candidate bbox, detector agreement, regularity, or cell count alone |
| 6. Logical region association | Individually assessed components plus explicit relationship evidence | One logical table/chart with one or more linked region components, or separate unresolved regions | No whitespace-spanning ownership envelope |
| 7. Specialist interpretation | Immutable evidence plus adjudicated region set | Existing PageLayout/table specialists perform topology, cell content, semantic interpretation and verification | No SD-10 boundary logic deciding PD-11 topology or PD-12 cell content |
| 8. Canonical reconciliation | Verified interpretation and complete source evidence | Canonical nodes, provenance, explicit dispositions and coverage/certification | No untraceable source relocation, omission, or replacement |

A table candidate and a source table are different entities. A native candidate may be false-positive, partial, over-merged, or absent even when a source table exists. Conversely, a framed panel may have a geometrically accurate rectangle but not represent tabular relationships. Semantic/source inventory and boundary geometry are two separate adjudications.

### 12.2 Immutable coordinate and orientation contract

**Page-space geometry is authoritative and immutable.** Capture page boxes, page rotation, the PyMuPDF page transformation/rotation/derotation matrices, and native element geometry in the provider's documented coordinate basis. Record which basis each geometry uses. Never assume a zero-origin MediaBox, a portrait page, a page-height coordinate flip, or that page rotation describes the orientation of content drawn on that page.

Page rotation and component-local orientation are independent:

- **Page rotation** is the PDF page's rotation metadata and the corresponding PyMuPDF page transforms.
- **Component orientation** is the orientation of a table/chart or other local structure relative to the unchanged page coordinate system. It is derived from source evidence such as text line direction/baselines, drawing segments, image-placement transforms, labels, and sequence cues.
- A portrait page at rotation 0 can contain a quarter-turned chart. Do not change the page rotation to explain that chart.

For a rotated component, define a small local orthogonal frame, not a general-purpose geometry framework:

- Origin (o): a point in immutable page coordinates.
- Unit basis (u,v): perpendicular direction vectors in page coordinates.
- Local point ((s,t)) maps to page point (p=o+s u+t v).
- Preserve the exact source observations used to establish (o,u,v), the sign/direction cues, and orientation disposition: `SUPPORTED`, `CONFLICT`, or `INSUFFICIENT_EVIDENCE`.
- Establish axis signs from evidence such as ordered labels or element sequence. Principal-axis direction without sign evidence is not enough to infer semantic progression.
- Project source geometry into this frame only for comparison. Transform **all four corners** of every rectangle and retain the resulting polygon; never transform two corners and reconstruct an axis-aligned rectangle.
- Record every edge in both page-space geometry and its local axis/coordinate. A page-vertical edge may be a component-local row/column edge.
- If an apparent region contains multiple supported orientations, split it into source-supported components with separate frames. If no unique frame or sign is supported, retain the candidate and abstain for the affected orientation/edge.

This local frame is an interpretation attached to a component. It does not replace native page geometry, change source addresses, or imply that the source itself was physically rotated.

### 12.3 Logical structures are region sets, not necessarily rectangles

Represent a logical table/chart separately from its page-local region components. A logical entity has one or more components; each component has its own:

- source page identity and immutable page-space polygon/bounds;
- optional component-local orientation frame;
- independent boundary disposition and per-edge support;
- zero, one, or several linked native candidate attempts;
- contained/intersecting/crossing/outside source-observation relationships;
- unresolved edge, orientation, or candidate conflicts.

The logical entity separately records why its components belong together, with references to explicit source evidence such as detached-series labels, matching visual conventions, or element/sequence continuity. Same page, proximity, similar grid dimensions, or a merged detector result is insufficient. If association remains plausible but unproven, retain separate unresolved source regions.

Do not construct a source-supported rectangle or polygon across intervening whitespace. A coarse envelope may be computed transiently for indexing only if marked as a derived envelope; it grants no content ownership and does not make gap content part of the structure. Titles, captions, axes, group labels and explanatory notes remain separately associated content; they do not expand the data-grid boundary by proximity.

The periodic-table example is the reference case: one logical chart, two page-space grid components (main grid and detached lanthanide/actinide block), with local orientation reconciled through labels and element sequence. Preserve both component geometries in page coordinates; do not merge them into a large whitespace-spanning box or treat them as unrelated charts solely because the native detector emits two candidates.

### 12.4 Edge-support record and adjudication rule

Boundary support is assessed **per component and per edge**, not once for a candidate bbox. For a rectangular component, assess all four outer edges. For a source-supported polygonal component, assess every required outer edge/segment.

The minimum edge-support record contains:

| Field | Meaning |
|---|---|
| Component and edge identity | Stable IDs within the extraction/review record |
| Page-space geometry | Original segment or polygon in the recorded page coordinate basis |
| Local frame | Frame identity and local axis/coordinate, when applicable |
| Evidence kind | Drawing edge; text extent/alignment; image-placement extent; stable grouping/whitespace; targeted rendered-page evidence |
| Source references | Stable references to the exact captured observations supporting or conflicting with the edge |
| Provenance class | Direct source observation or derived comparison/visual adjudication |
| Support disposition | Supported, conflicting, or insufficient |
| Conflict/abstention | Competing edge, missing span, crossing content, ambiguous orientation, or other reason |

Evidence roles are not interchangeable:

- Drawing segments, stroked paths, and filled border rectangles can directly support ruled edges; preserve their native geometry and coordinate frame.
- Borderless edges require repeated text/image alignment, stable row/column grouping, and spatial separation from adjacent content. A single text extent is not enough to invent an outer edge.
- Image placements are spatial source evidence even when their payload is unavailable or uninterpreted. Record placements contained by, intersecting, crossing, or lying outside each component. Placement does not establish semantic cell ownership; PD-12 owns that.
- Text, drawing, and image observations that cross or lie outside a candidate must be recorded. Inclusion/overlap is a coverage fact, not proof that an object semantically belongs to the table.
- A native candidate bbox is algorithm output, never independent support. Candidate agreement, `union`, `refine`, cell count, extracted text, visual regularity, or repeated calls over the same paths cannot independently close an edge.
- A table title/caption/axis label can be associated with the logical structure while remaining outside the data-grid boundary.

A component is `BOUNDARY_SUPPORTED` only when every required outer edge has recorded independent source support and no unresolved conflict changes the selected boundary. A logical entity is boundary-supported only when all required components are individually supported **and** their logical association is supported. If only one edge/component/association is unresolved, preserve the supported portions and mark only the unresolved portion unresolved; do not promote the whole entity or discard independently supported evidence.

### 12.5 Native attempt provenance and bounded discovery

Every `Page.find_tables()` call is retained as an attempt with exact PyMuPDF/MuPDF version, configuration, source page, outcome, candidate bounds/cell geometry and materialized diagnostics. Classify attempts as:

- `BASELINE`: default `find_tables()`; mandatory first attempt.
- `ALTERNATE`: bounded alternate strategy selected because a specific source observation suggests a missed/degraded dimension.
- `DERIVED`: reuses/transforms evidence, including captured `paths`, `union`, `refine`, and virtual `add_lines`/`add_boxes`.
- `PARAMETER_PROBE`: controlled parameter experiment with an explicit hypothesis; not routine production discovery.

A derived attempt is not an independent source observation. Strategy aliases, explicit-default tolerance probes, path reuse, union, and refinement are not independent votes. Use the baseline first. An alternate must name the observed source construction and suspected failure it targets. Do not run an exhaustive matrix to select the most regular-looking output. Non-default tolerance experiments require a stated hypothesis and controlled comparison.

Materialize all required TableFinder/Table candidate properties while the owning PyMuPDF Page is alive; do not persist live PyMuPDF objects. Keep native candidates distinct from source-review dispositions. Runtime attempt outcomes remain `TABLE_CANDIDATE`, `BOUNDARY_SUPPORTED`, `BOUNDARY_CONFLICT`, `PARTIAL_CANDIDATE`, `NO_TABLE_IDENTIFIED`, `INSUFFICIENT_EVIDENCE`, `DETECTION_FAILED`, and `UNSUPPORTED`. Review-only dispositions may include `SOURCE_TABLE_CONFIRMED`, `SOURCE_TABLE_ABSENT`, `CANDIDATE_FALSE_POSITIVE`, `CANDIDATE_PARTIAL`, `CANDIDATE_OVER_MERGED`, `SOURCE_TABLE_MISSED`, and `SOURCE_BOUNDARY_UNRESOLVED`; do not introduce these review labels as CanonicalDocument enums.

`NO_TABLE_IDENTIFIED` means only that a particular attempt returned no candidate. It never means `SOURCE_TABLE_ABSENT`. Empty, unsupported, failed, partial, and unattempted facets remain distinct.

### 12.6 Capture-to-evidence execution sequence

1. Admit the source and establish source digest, extraction identity, resource policy, and PyMuPDF/MuPDF versions.
2. Capture document metadata and page identity; preserve original page numbering even when processing a page subset.
3. Capture page boxes, page rotation, and page transformation/rotation/derotation matrices before interpreting any element geometry.
4. Create the explicit-flags TextPage described in §§2–4; extract rawdict, dict and words without sorting or regional clipping. Preserve native character/span order and direction vectors.
5. Capture image resources separately from every image occurrence/placement and its transform; retain source identity and geometry even when bytes are unavailable.
6. Capture drawings and required clip/group context once; preserve source paths and page-space coordinates.
7. While the Page remains alive, run the default native table attempt and materialize candidate/cell geometry and diagnostics. Only run a bounded alternate when the captured source evidence motivates it.
8. Capture links, annotations and widgets as separate native facets. Apply existing resource limits and explicit coverage/failure outcomes.
9. Build/maintain the independent source-region inventory for adjudication. Match attempts to components; do not infer the inventory from detector output.
10. Establish component-local frames where source direction evidence requires them; preserve frame evidence and transform full rectangles to polygons for comparison.
11. Compare each component edge against drawing, text and image-placement evidence; record contained/intersecting/crossing/outside observations and unresolved conflicts.
12. Establish logical component associations from explicit labels/sequence/conventions. Do not include titles, labels or gap whitespace in the data-grid boundary without separate evidence.
13. Finalize immutable capture plus attempt provenance, per-facet coverage/failures, edge support, orientation dispositions, component associations and stable references. Archive source evidence before mutable interpretation.
14. Pass the same evidence and adjudicated region-set context to existing segmentation/detection/resolution/verification/emission specialists. Preserve physical source address separately from derived PageLayout/logical location.
15. Reconcile canonical output against source evidence with explicit represented/transformed/excluded/unsupported/unresolved/failed dispositions; do not claim certification from successful extraction or geometric coverage alone.

This sequence consolidates the existing stages; it is not permission to duplicate capture or reorder the production pipeline without source-backed need.

### 12.7 Required behavior and qualification additions

The existing SD11-AC-01 through SD11-AC-09 remain. The following criteria close the SD-10/SD-11 integration requirements for a future, separately authorized implementation:

| ID | Acceptance criterion | Required behavioral evidence |
|---|---|---|
| SD11-AC-10 | Page-space source geometry remains immutable and correctly identified; page rotation is distinguished from component-local orientation. | Actual PDFs with page rotations 0/90/180/270, non-zero MediaBox origins, and rotated-in-page content; assert original coordinates and independently computed transforms. |
| SD11-AC-11 | Rotated component comparison uses an evidence-derived local frame with sign cues; all four rectangle corners survive projection as polygons. | Quarter-turned chart/table with direction vectors, labels and sequence; assert round-trip/corner geometry and abstention when orientation/sign is ambiguous. |
| SD11-AC-12 | One logical table/chart can own multiple discontiguous page-local components without claiming the gap as content. | Periodic-chart fixture; assert two components, one evidence-backed logical association, no whitespace-spanning ownership, and separate label associations. |
| SD11-AC-13 | Every selected component boundary has independent per-edge source support; image placements and crossing/outside observations participate in coverage. | Ruled, partially ruled, and borderless fixtures with text/drawing/image placements; assert each edge's evidence refs and unresolved edge behavior. |
| SD11-AC-14 | Native attempts preserve exact provenance and are not miscounted as independent evidence; source inventory is independent of detector candidates. | False-positive framed panels, missed tables, over-merged candidates, baseline/alternate/derived attempts; assert source inventory, candidate matching, and review dispositions separately. |
| SD11-AC-15 | The combined evidence archive preserves capture, attempt, coordinate-frame, component, edge-support, conflict and source-reference records across reload. | Archive round-trip with stable references/digests and independently asserted page geometry, region sets, edge evidence and coverage outcomes. |
| SD11-AC-16 | The full scan-to-emit workflow preserves source ownership and produces canonical content consistent with the adjudicated source region set. | EC-09 end-to-end PDFs with independently established expected canonical content, reading order, spatial relationships, table topology/cell content, provenance and explicit source dispositions. |

The qualification corpus must include the seven SD-10 review fixtures and controlled synthetic fixtures for rotated, non-zero-origin, ruled, borderless, partially ruled, adjacent/over-merged, and discontiguous structures. The seven existing fixtures are regression evidence, not a universal golden oracle. The original PDFs must be rendered for the unresolved Table JJ/KK boundaries and periodic-chart grouping/transcription before those fixture expectations are promoted to visually adjudicated goldens. The source descriptions are not a substitute for the PDFs.

Unit tests for frame math, edge records, or attempt classification are useful mechanics tests. They do not satisfy the component/contract, workflow, archive-round-trip, or EC-09 end-to-end requirements. Exact test commands and actual results must be reported; no tests are claimed by this design.

### 12.8 Required now, seams, and deferred

**Required now in the combined design**
- One immutable PyMuPDF capture with explicit versions, flags, coordinate basis and per-facet coverage.
- Source-native text, drawing, image-resource and image-occurrence geometry preserved as independent observations.
- Default table attempt plus only source-motivated bounded alternates, with full attempt provenance.
- Independent source inventory, distinct from native candidate output.
- Page-space immutability and component-local orientation frames where source evidence requires them.
- Discontiguous logical region sets with evidence-backed component associations.
- Per-component, per-edge support and explicit abstention/conflict handling, including image-placement coverage.
- Clear boundaries with PD-11/12/16/17/18/19/20–22 and reuse of existing evidence/archive types where they suffice.

**Extensibility seam**
- The component-local frame is an origin plus orthogonal unit basis vectors. A more general affine/projective model is justified only by an approved real source case demonstrating skew, perspective or non-orthogonal distortion not represented by existing PDF transforms.

**Deferred**
- OCR-based raster-table discovery and promotion; preserve suspected raster regions and their placement as unresolved evidence.
- Generalized arbitrary-shape table detection beyond the source-supported component polygons.
- Automatic chart semantic mapping without labels/sequence evidence.
- Cross-page region grouping (PD-19).
- New detector/classifier, universal geometry engine, second extraction pass, speculative evidence hierarchy or duplicate canonical types.
- Production changes, tests, dependency changes, OCR expansion or qualification-profile changes absent separate implementation authorization.

### 12.9 SD-10/SD-11 disposition and remaining qualification

**Solutioning disposition: COMPLETE.** SD-10 supplies the boundary and region-set rules; SD-11 supplies the capture APIs, flags, source-coordinate preservation, and the combined evidence flow. Their responsibilities and hand-off are now explicit.

**Source-evidence qualification: PARTIAL / OPEN.** The committed seven-document review inspected structured observation bundles but did not render the original PDFs. Table JJ's lower/right boundary, Table KK's unruled outer boundary, and the periodic chart's full visual grouping/transcription remain visual-adjudication items. The current solution does not claim those fixtures are fully visually qualified.

**Implementation qualification: NOT STARTED / NOT AUTHORIZED.** No production code, tests, dependency changes, or runtime behavior are authorized by this design. Later implementation must satisfy SD11-AC-01 through SD11-AC-16 and EC-09 with exact executed test evidence.

## 13. Change history

- **2026-12-06:** Initial PyMuPDF capture API and explicit extraction-flags solution.
- **2026-12-06:** Reconciled SD-11 with SD-10 §§9.10–9.13 and the seven-document adversarial review; added immutable page/local orientation semantics, discontiguous region sets, edge-support records, attempt provenance, combined capture-to-evidence flow, and integrated qualification criteria. No production implementation authorized.


## 14. PDF table construction space: the input taxonomy

### 14.1 The governing distinction

A PDF normally does not contain a first-class table object. A visually tabular region is commonly a composition of page content-stream operations: text-showing operations, paths, fills, images, clipping, transforms and sometimes marked-content/tagging. A table extractor therefore has to infer a table from observations. The same visible table can be encoded in materially different ways, and the same PDF primitive can represent either a table or a non-table visual.

The platform must not define its supported universe as a list of detector strategies or a handful of fixture PDFs. Define it as a construction taxonomy, map each construction to observable evidence and known API limits, and then define a disposition policy. The taxonomy is deliberately factored into mostly independent dimensions; testing every Cartesian combination would be wasteful. The matrix in §15 identifies the construction families that create distinct processing problems.

### 14.2 Construction families

| ID | Construction family | How the PDF may encode it | Main inference problem |
|---|---|---|---|
| PDF-T01 | Fully ruled grid | Horizontal/vertical strokes, separate line segments, rectangles, compound paths, or cell-border rectangles | Recover connected grid, distinguish outer boundary from internal rules, handle gaps and overlaps |
| PDF-T02 | Partially ruled grid | Outer border only, selected row/column rules, interrupted rules, mixed ruled/unruled sections | Infer unsupported edges without hallucinating missing lines; separate true gaps from broken strokes |
| PDF-T03 | Borderless/alignment table | Ordinary text objects positioned into rows/columns; whitespace and repeated alignment are the only separators | Infer row/column bands, reading direction and table extent from repeated spatial relationships |
| PDF-T04 | Fill/shading-defined table | Cell/background fills, alternating bands, borderless colored regions, white-on-color text | Distinguish cell fills from decorative panels and page backgrounds; preserve fill geometry and layering |
| PDF-T05 | Text + vector hybrid | Text plus rules, underlines, leader lines, bullets, callouts, separators or decorative geometry | Decide which paths are table topology versus decoration; map text to cells |
| PDF-T06 | Image/raster table | Whole-page scan, embedded table crop, rasterized cells, photographed/low-resolution content | Locate image regions, render/crop, OCR, recover table topology and content with confidence |
| PDF-T07 | Mixed native/raster table | Native text over a scanned background, raster cells with native labels, mixed image/text rows | Reconcile native and OCR observations without duplicate or conflicting ownership |
| PDF-T08 | Glyph-outline / non-Unicode text | Text visually rendered as vector outlines, glyph IDs, custom encodings or unusable ToUnicode maps | Detect visual text without reliable character transcription; distinguish glyph outlines from ordinary graphics |
| PDF-T09 | Merged/spanning/irregular cells | Missing internal rules, cells spanning rows/columns, asymmetric rows, nested subgrids, variable column counts | Recover topology independently of text strings; preserve spans and irregular adjacency |
| PDF-T10 | Rotated / transformed table | Rotated text, rotated graphics, non-zero page rotation, local transforms, mixed orientations | Separate page coordinate rotation from component-local orientation; compare in a local frame without changing source coordinates |
| PDF-T11 | Discontiguous logical table | Main grid plus detached continuation, footnote/series block, detached header or legend | Decide whether spatially separate components are one logical structure using explicit labels/sequence/conventions |
| PDF-T12 | Multi-panel / side-by-side tables | Multiple independent grids or matrices in columns, panels or regions on one page | Avoid merging adjacent tables; determine panel ownership and reading order |
| PDF-T13 | Cross-page continuation | Repeated header, split rows, continuation marker, page break inside a table | Infer continuity across page-local components; distinguish continuation from repeated independent tables |
| PDF-T14 | Nested / embedded table | A table inside a cell, a table-like subgrid inside a panel, or a table within a figure/form | Bound recursion and ownership; avoid double-counting nested content |
| PDF-T15 | Semantic matrix / chart-like table | Periodic table, timetable, seating chart, matrix, schedule, comparison grid | Recognize spatial grid structure without assuming conventional row-major prose semantics |
| PDF-T16 | Form / report layout | AcroForm fields, label-value rows, financial statement, key-value blocks, checklists | Distinguish a true table from form controls or repeated label/value layout; preserve field semantics separately |
| PDF-T17 | Tagged/structured PDF table | Marked content and logical structure elements may label table/row/cell roles | Validate whether structure-tree semantics are present, accessible and trustworthy; reconcile tags with rendered content |
| PDF-T18 | Corrupt / adversarial construction | Broken content streams, clipped/off-page geometry, overlapping/overprinted text, invisible/transparent content, malformed boxes | Preserve partial evidence and failure provenance; prevent false certainty and resource exhaustion |

These are not mutually exclusive. One page may combine T02 + T04 + T09, or T06 + T07, or T10 + T11. Each observed component should carry the relevant construction attributes rather than being forced into one exclusive class.

### 14.3 Cross-cutting dimensions (not a second taxonomy)

For every table candidate or source-region component, record or derive the dimensions that materially affect processing:

- **Text substrate:** native Unicode text; native text with uncertain mapping; glyph-only/vector outlines; OCR-only; mixed native and OCR; no recoverable text.
- **Geometry:** axis-aligned; right-angle rotated; arbitrary local rotation; skewed/irregular; clipped; partially outside page.
- **Rule evidence:** complete; partial; interrupted; absent; fill-only; decorative/ambiguous.
- **Cell topology:** regular; merged/spanning; split; nested; ragged; variable row/column count; unknown.
- **Spatial composition:** single component; multiple components on one page; multiple panels; cross-page components; nested region.
- **Content composition:** text; numeric; symbols; equations; images; mixed; empty cells.
- **Semantic appearance:** table; matrix/chart; schedule; form; diagram; decorative panel; ambiguous.
- **Quality/adversity:** clean; low resolution; low contrast; noisy; overprinted; transparent/invisible; malformed; incomplete.
- **Source support:** direct vector/text/image/tag evidence; derived spatial pattern; OCR evidence; rendered adjudication; conflicting/insufficient.

Do not create a generalized feature ontology merely to store every dimension. Store the minimum typed facts required by the approved evidence and qualification contract; use a test fixture manifest for richer taxonomy labels when those labels are qualification metadata rather than runtime semantics.

### 14.4 Non-table lookalikes are first-class negative cases

The source inventory must include visual structures that resemble tables but are not tables: equation alignment, multi-column prose, framed text panels, figure legends, chart axes, decorative cards, repeated form labels, code listings, and page furniture. A detector candidate is not a semantic table. False-positive resistance is a capability requirement, not cleanup after recall tuning.

---

## 15. The missing engineering artifact: a capability and limitation matrix

**This matrix is the central next deliverable for the table workstream.** It is the bridge between the PDF construction space (§14), the available PyMuPDF observations, and the platform's supported/conditional/partial/abstain decisions. It is not a claim that every family is already implemented or qualified.

### 15.1 Matrix interpretation and disposition vocabulary

- **Native evidence** means an observation exposed from PDF content or document objects (text, glyph/character geometry, vector path, image occurrence, page transform, annotation/widget, or structure data if actually exposed).
- **Layout evidence** means a higher-level PyMuPDF Layout analysis result. It is useful as a candidate/interpretation source, not independent source evidence.
- **Candidate** means an algorithm-generated region/table/grid. It is never proof of source boundary or semantic table identity.
- **Reconstruction** means a platform-produced region/topology/content interpretation.
- **Supported** means the construction has a defined evidence path and qualification evidence demonstrates the required behavior for the declared profile.
- **Conditional** means a supported path exists only under explicit prerequisites (for example, readable native text or OCR enabled).
- **Partial** means some source facets can be preserved but required table content/topology cannot be reliably reconstructed.
- **Abstain** means preserve observations and uncertainty, but do not emit an unsupported table interpretation.
- **Unsupported** means no approved path exists in the declared profile; preserve a clear unsupported disposition rather than fabricate content.

The status labels are profile- and version-specific. A family must not be marked Supported merely because an API returns a candidate.

### 15.2 Capability and limitation matrix

| Construction | PyMuPDF 1.28.2 observation baseline | PyMuPDF 2.2 capability / added information | Principal limitation / residual work | Platform disposition target |
|---|---|---|---|---|
| T01 Fully ruled | get_drawings(), get_cdrawings(), cluster_drawings(), find_tables(), Table.cells/rows/extract(), rawdict | Layout-aware analysis; find_tables(use_layout=...); optional union and refine; structured to_json() / to_markdown() cross-view | Grid/cell candidates can still omit, merge or split geometry; path visibility/clip/layer behavior needs qualification; native candidates do not prove outer edges | **Supported candidate path**; boundary and topology still independently verified |
| T02 Partially ruled | Drawing paths + rawdict text geometry; table strategies and tolerances | Layout analysis can contribute candidate grids; refine can split merged rows/columns using text and shading | Missing rules remain missing evidence; inferred edges require repeated alignment/spacing or other independent support | **Conditional**; partial evidence retained, abstain on unsupported edges |
| T03 Borderless/alignment | rawdict/dict/words, character/span bboxes and direction; find_tables(strategy="text") | Layout analyzer can propose table regions; JSON output provides layout boxes and table view | Text strategy may produce page-wide or over-merged candidates; whitespace/alignment is not semantic proof; reading order may differ from spatial order | **Conditional**; requires independent source inventory and per-edge support |
| T04 Fill/shading | Drawing fill paths/colors, text geometry, render; some shading may be represented as paths | refine can use background shading to split merged line grids; layout output may classify table areas | Fill-only tables are harder; background fills may be decorative or clipped; preserve layer/opacity and distinguish white opaque shapes | **Conditional / partial**; require fill geometry + text/grid evidence and negative controls |
| T05 Text/vector hybrid | rawdict + drawing primitives + bbox log/text trace where needed | Layout classification plus line/layout fusion through find_tables(union=True) | Decorations, leaders and underlines create false edges; line/path ordering does not define cell ownership | **Conditional**; edge-by-edge adjudication |
| T06 Image/raster | get_images(), get_image_info(), get_image_rects(), get_pixmap(); OCR TextPage API | Layout analysis and to_json() / to_markdown() may classify picture/table regions; OCR options in document conversion | Layout classification does not itself recover reliable raster cell text; OCR confidence/reading order and cell topology need a separate qualified recognition path | **Partial** unless OCR/table recognition is separately enabled and qualified; otherwise abstain |
| T07 Mixed native/raster | Native text plus image occurrences, rendering, OCR TextPage | Layout analysis can help identify picture/table extents and combine layout context | Duplicate native/OCR text, image overlays and mismatched coordinate frames; need conservative reconciliation and provenance | **Conditional**; preserve both modalities and explicit ownership |
| T08 Glyph-outline / non-Unicode | Drawing paths; text trace may expose glyph/render information; font inventory and rawdict may show missing/incorrect Unicode | Layout may classify region, but structured text output cannot restore missing glyph semantics by itself | Outlines are not characters; glyph mapping may require font/CMap-specific recovery or OCR; arbitrary path-to-text inference is unsafe | **Partial / abstain** without a validated glyph or OCR path |
| T09 Merged/spanning/irregular | Table cells/rows and raw text; custom topology inspection | refine explicitly targets line grids that merged rows/columns and reconstructs merged cells/header rows; structured HTML output can preserve some spans | Refinement is an algorithmic hypothesis; complex nested/ragged structures still need topology reconciliation and source evidence | **Conditional**; topology specialist must verify cell adjacency/spans independently |
| T10 Rotated/transformed | Page rotation and matrices; rawdict line direction; drawing/image transforms; full geometry | Layout-aware output may improve grouping, but does not replace explicit component-local frame rules | Page rotation and in-page orientation are distinct; transformed AABBs can lose corners; mixed orientations may remain ambiguous | **Conditional**; SD-10 local-frame contract required; abstain on ambiguous frame/sign |
| T11 Discontiguous logical table | Independent page-space components, text labels/sequence, candidate attempts | Layout may return multiple regions and can contribute grouping candidates | No automatic whitespace bridge; same page/proximity/similar grids are insufficient evidence of one logical entity | **Conditional**; evidence-backed association only, otherwise keep separate |
| T12 Multi-panel | Multiple candidates, text/drawing spatial inventory, layout boxes | Layout analysis may segment panels and table candidates | Adjacent panels may be fused or split inconsistently; page reading order and table identity are separate | **Conditional**; component ownership and negative merge tests |
| T13 Cross-page | Per-page capture, page labels, TOC, repeated headers/text, page geometry | Document-level layout/chunking and structured outputs can expose page-level elements | PyMuPDF page-local table detection does not establish logical continuation across pages; repeated header is not sufficient | **Deferred to PD-19**; page-local capture supported, continuity requires separate logic |
| T14 Nested/embedded | Nested geometry/text/image evidence; recursive candidate calls possible | Layout boxes and structured JSON may expose nested regions at some levels | Recursion/ownership ambiguity, duplicated content, and bounded-depth policy; no automatic semantic ownership | **Partial / conditional**; bounded specialist ownership, otherwise abstain |
| T15 Semantic matrix/chart | Native text, drawings, image placements, transforms; table candidate if grid-like | Layout table/picture classification and structured outputs; table refinement where applicable | Semantics (period, group, time axis, matrix meaning) are not guaranteed by table detection; orientation/labels drive interpretation | **Conditional**; retain chart specialist and evidence-backed logical region set |
| T16 Form/report | Widget APIs, annotations, text geometry, paths; page layout evidence | Extended form-field support in 2.2; richer form hierarchy/group/alias information | Label/value layout is not automatically a table; widgets may be independent from visible printed labels | **Conditional**; preserve widget semantics separately; table promotion requires evidence |
| T17 Tagged/structured | Standard high-level table APIs are not a guarantee of tagged table semantics; inspect low-level document/object APIs before claiming support | 2.x structured JSON is PyMuPDF's interpreted output, not a promise of source-tag preservation | Need a dedicated experiment for StructTreeRoot, ParentTree, MCIDs, marked-content ownership and malformed tags; do not assume to_json() preserves PDF tags | **Unqualified / deferred** pending explicit low-level API feasibility and fixtures |
| T18 Corrupt/adversarial | API exceptions, malformed geometry, clipping, text trace/bbox log, resource limits, render/OCR outcomes | 2.x fixes some known correctness issues; version-specific behavior and errors still need regression tests | No library release eliminates malformed input, pathological resource use, hidden content, or ambiguous semantics | **Partial with explicit failure/abstention**; bounded processing and evidence preservation |

**Important interpretation:** 2.2's layout analyzer, table refinement and structured outputs increase candidate coverage and provide a valuable independent algorithmic view. They do not create independent source evidence: layout boxes, find_tables output, union, refine, and to_json() are all derived from the same PDF. Do not count agreement among them as multiple independent observations. Source-native text, drawing, image placement, form, and rendered observations remain the evidence basis for SD-10 edge adjudication.

### 15.3 Capability boundary by processing stage

| Stage | Required responsibility | PyMuPDF contribution | Platform responsibility / boundary |
|---|---|---|---|
| Source acquisition | Open, identify and preserve source | Document/page APIs, version metadata, raw PDF boxes and assets | Digest, immutable archive, limits, coverage/failure statuses |
| Native observation | Preserve what the PDF exposes | Text/rawdict, trace, bbox log, drawings, image occurrences, links, annotations, widgets | Copy provider-neutral values; stable source addresses and provenance |
| Layout candidate generation | Propose likely regions and elements | 2.x Layout; Document.to_json(), to_markdown(), to_text(); Page.find_tables() | Retain candidate algorithm/version/config; do not promote candidates to source truth |
| Source inventory | Establish what table-like structures actually exist | Provides evidence but cannot certify completeness | Independent region inventory, including negative/non-table lookalikes |
| Boundary adjudication | Decide supported outer edges | Direct line/fill/text/image geometry and rendered evidence | SD-10 per-component/per-edge support, conflict and abstention |
| Topology reconstruction | Infer rows, columns, merged cells and nested structure | Table cells/rows/header, refine, text and shading evidence | PD-11 owns topology; verify adjacency/spans and retain uncertainty |
| Content-to-cell association | Assign spans, characters, images, equations to cells | Text geometry, table extraction strings, image placements | PD-12 owns association; native extracted strings are not sole content source |
| Semantic interpretation | Determine table/matrix/chart/form meaning | Labels, sequence, text, widget and layout hints | Specialist interpretation; never infer semantics from grid regularity alone |
| Cross-page continuity | Link page-local components | Page labels, repeated headers, text/geometry evidence | PD-19 owns continuity; do not infer from same bbox or header alone |
| Verification/emission | Reconcile output to source | Rendered page and source observations | Canonical contract, provenance, source dispositions, EC-09 end-to-end assertions |

### 15.4 What PyMuPDF does not guarantee

The following must remain explicit platform responsibilities or qualification gaps:

1. A complete census of semantic tables on a page.
2. Correct semantic distinction between a table and a lookalike panel, chart, equation layout or form.
3. Complete recovery of borderless, fill-only, scanned, glyph-outline or malformed tables.
4. Correct table topology for every merged, nested, ragged or multi-component construction.
5. Correct association of every text/image/equation to its logical cell.
6. Logical grouping of detached regions or continuation across pages.
7. Correct reading order for rotated, multi-column or mixed-orientation content.
8. Visual visibility semantics for all clipping, optional-content, transparency and overprint cases.
9. Source-tag/marked-content table semantics merely because structured JSON output is available.
10. Canonical fidelity merely because Markdown, JSON, a DataFrame or a table candidate was produced.

A newer release improves available information and algorithms; it does not remove the need for source-grounded platform decisions.

---

## 16. Combined architecture: construction space to verified CanonicalDocument

The architecture is a sequence of distinct reasoning responsibilities, not a single table detector:

PDF construction space → versioned PyMuPDF observations → candidate/layout hypotheses → independent source-region inventory → orientation and boundary adjudication → topology reconstruction → content ownership → semantic interpretation → source reconciliation → CanonicalDocument

1. **PDF construction space.** Classify the source by observable construction attributes from §14. The classification may be multi-label and may be unknown until inspection.
2. **Versioned observation.** One initial capture preserves immutable text, glyph, vector, image, geometry, form and document evidence. Record PyMuPDF and MuPDF versions, effective flags/configuration, coordinate basis and per-facet outcomes.
3. **Candidate/layout hypotheses.** Run the baseline table detector and selected layout-analysis view. Every output is a versioned algorithm attempt with exact configuration. Alternate/derived attempts need a source-observation hypothesis.
4. **Independent source-region inventory.** Identify source regions independently of candidate results, including non-table lookalikes and missed structures. The inventory may be manually adjudicated for qualification and progressively automated only with demonstrated evidence.
5. **Orientation and boundary adjudication.** Use immutable page-space geometry, component-local frames where justified, discontiguous components, and per-edge independent support. Ambiguity remains explicit.
6. **Topology reconstruction.** Determine rows, columns, merged/spanning cells, nested grids and header topology. This is downstream from outer-boundary adjudication; it cannot repair unsupported outer edges by regularity alone.
7. **Content ownership.** Associate spans, characters, images, equations and mixed content with cells using source geometry and explicit rules. Keep text extraction views linked to original observations.
8. **Semantic interpretation.** Distinguish table, matrix/chart, schedule, form and non-table structures. Associate titles/captions/labels without expanding the data-grid boundary.
9. **Source reconciliation and verification.** Account for every relevant source observation as represented, transformed, associated, excluded, unsupported, unresolved or failed. Verify topology, content, reading order, relationships and layout.
10. **Canonical emission.** Emit only the verified interpretation. Preserve partial results and abstentions; never replace missing source evidence with plausible-looking regular tables.

SD-10 is the boundary/region adjudication contract within stages 4–5. SD-11 is the immutable acquisition and evidence hand-off contract in stages 2–3. PD-11/12 and the other existing specialists retain their downstream ownership. The capability matrix governs which construction families may enter each path and what disposition is permitted.

---

## 17. PyMuPDF version decision and upgrade policy

### 17.1 Version findings as of 2026-12-06

| Version | Relevant changes for this workstream | Engineering consequence |
|---|---|---|
| 1.28.2 (historical observation baseline) | Uses MuPDF 1.28.2; includes find_tables(use_layout=...), union, and refine parameters; fixed a zero-cell layout candidate error and a get_texttrace() reference leak | Preserve the original SD-10 observation artifacts as historical source evidence. No matching seven-fixture table-exploration output bundle is currently present for a same-script comparison. |
| 2.0 (2026-10-19) | Integrated PyMuPDF Layout and PyMuPDF4LLM; layout analysis enabled by default; adds Document.to_markdown(), to_json(), to_text() and to_chunks(); changes layout-aware table processing | Materially expands the evidence/candidate surface; major-version transition requires compatibility and behavior review |
| 2.1 (2026-11-02) | Fixes layout eager-initialization overhead, page-label parsing edge cases and get_texttrace() character bbox height; uses MuPDF 1.28.6 | Relevant correctness fixes for long-running workers, page labels and text geometry |
| 2.2 (2026-11-26) | Adds extended form-field support and fuzzy text search; fixes find_tables(lines_strict) phantom rows from opaque white fill+stroke rectangles; fixes 2.0 Table.extract() decimal-point corruption; fixes a ligature issue in PyMuPDF4LLM and other defects | Latest candidate is materially better for table correctness and form evidence; must be tested against existing fixtures before adoption |

Sources: [official PyMuPDF changelog](https://pymupdf.readthedocs.io/en/latest/changes.html), [Page.find_tables API](https://pymupdf.readthedocs.io/en/latest/page.html), [Document structured-output APIs](https://pymupdf.readthedocs.io/en/latest/document.html), [PyMuPDF FAQ — table extraction limits](https://pymupdf.readthedocs.io/en/latest/faq/index.html), and [PyMuPDF 2.1 release notes](https://pymupdf.io/blog/pymupdf-2-1). The version numbers and release dates are time-scoped to this document; re-check before implementation or deployment.

### 17.2 Recommendation

**PyMuPDF 2.2 is now the development dependency and the active qualification target, not merely a proposed target.** The current branch declares `pymupdf>=2.2,<2.3`; `uv.lock` resolves `pymupdf==2.2`. The 2.2 artifacts establish an initial behavioral baseline, but do not yet qualify all supported PDF constructions. The reasons for retaining 2.2 as the development target are:

- Integrated layout analysis provides a second, higher-level candidate view and page element classes.
- find_tables can use layout gating and line-based candidates; union and refine provide controlled candidate fusion and topology refinement.
- Structured JSON output provides page boxes, table/figure/layout classifications and machine-readable candidate information for comparison.
- 2.2 fixes two table-specific correctness defects relevant to this workstream: opaque white fill/stroke phantom rows and decimal-point corruption in Table.extract().
- 2.1 fixes a text-trace geometry defect relevant to source evidence.

The development dependency is already constrained to the 2.2 minor line and locked to 2.2. Keep that explicit range and lock resolution synchronized with the probe/runtime version. Because the project is still in development, there is no reason to preserve 1.28.x compatibility solely for a hypothetical production migration; retain 1.28.2 as a historical comparison point unless a concrete compatibility requirement emerges. Do not assume 2.x and 1.x are behaviorally interchangeable. The 2.2 release notes describe fixes for opaque white fill/stroke phantom rows and decimal-point corruption in `Table.extract()`, but this artifact set does not compare those exact cases against 1.28.2, so those release-note fixes are not independently verified here.

### 17.3 Required 1.28.2 versus 2.2 comparison

To complete the version comparison, execute the same deterministic corpus and configuration under 1.28.2 and 2.2. The development dependency has already moved to 2.2; the remaining comparison is evidence work, not a prerequisite to editing the dependency file:

1. Re-run all seven SD-10 table fixtures with exact baseline/alternate configurations; compare candidates, false positives, false negatives, bboxes, cell grids and extracted strings.
2. Include the existing repository PDF corpus, not just the seven adversarial pages. Map each fixture to construction families in §14 and existing test coverage.
3. Add/identify targeted cases for opaque white fill/stroke, decimal points and numeric formatting, ligatures, page labels with unusual prefixes, get_texttrace() geometry, non-zero MediaBox origins and rotations.
4. Compare find_tables() with explicit use_layout=True and False; compare baseline line strategies separately from union and refine. Treat each as a provenance-bearing candidate attempt, not a vote.
5. Compare Document.to_json() / to_markdown() outputs with raw native observations and existing specialist results. Inspect layout classes and boxes for missed tables, false-positive panels, merged cells, images and rotated/discontiguous structures.
6. Assert source fidelity: original text characters, decimal points, Unicode/ligatures, character boxes, drawing paths, image occurrences, page transforms and native order must not regress.
7. Measure throughput, memory, startup/import cost, worker/thread behavior, OCR cost and output/archive size. 2.x layout processing may change resource and latency profiles.
8. Run the complete relevant tests and EC-09 scan-to-emit behavioral fixtures against the candidate version. A green unit suite alone is insufficient.
9. Record a version-delta report with expected behavior changes, defects fixed, regressions, unsupported families, and explicit disposition per construction family.

The SD-10 native source-observation corpus was generated with 1.28.2; do not rewrite or relabel those historical observations as 2.2 results. The current seven-file 2.2 table-exploration bundle is a separate set of derived candidate/layout outputs. A same-script 1.28.2 table-exploration bundle was not found at the prior v3 artifact path (GitHub returned 404), so a numerical version delta cannot yet be claimed. Preserve both source-observation and candidate-output lineages distinctly.

### 17.4 Capture contract under 2.x

- Continue capturing native source observations directly and immutably. Do not use to_json() or to_markdown() as a replacement for rawdict, drawings, image occurrence capture or original source addresses.
- Treat layout output as a separately versioned derived facet with its own status, provenance and candidate references. `Document.to_json()` page boxes use unrounded floating-point coordinates in the unrotated page coordinate system; `Document.to_markdown(page_chunks=True)` returns rounded page-box bboxes plus `pos` offsets into the page Markdown. Retain both as distinct projections, not interchangeable geometry.
- Record whether layout was enabled and all relevant layout/table parameters. In 2.2, the default `find_tables()` path is layout-gated (`use_layout=True`); record implicit defaults as well as explicit overrides. `union` and `refine` must be separate attempt identities.
- Materialize all table and layout objects into provider-neutral values while the owning document/page is alive.
- Preserve the distinction between native evidence and algorithmic layout interpretation in archives and downstream records.
- Avoid running both full-document layout parsing and every page-level layout/table route by default. Select one bounded candidate profile, reuse captured paths where supported, and add alternate attempts only when source evidence motivates them.
- Do not let a layout class of table auto-promote a region to a semantic table or close SD-10 boundary support.

### 17.5 Version disposition

**Development dependency state: `pymupdf>=2.2,<2.3`; `uv.lock` resolves PyMuPDF 2.2 — CONFIRMED in repository at artifact commit `780ac0f`.**  
**2.2 focused API execution: INITIAL EVIDENCE CAPTURED across seven pages; see §21.**  
**Version-delta qualification: OPEN; no matching 1.28.2 table-exploration output bundle or performance comparison is available.**  
**Construction-family and EC-09 qualification: OPEN.**  
**No dependency or runtime pipeline changes were made by this documentation update.**

---

## 18. Qualification strategy derived from the matrix

Qualification must test construction families and failure boundaries, not merely maximize table-detection recall on a finite set of PDFs.

### 18.1 Two complementary fixture populations

1. **Existing real-world corpus:** inventory the PDFs already in tests/unit/fixtures/pdfs/ and their source-page/manifests. Map each document/page/table-like region to the construction families, existing tests, trusted expected transcription, and the actual pipeline path. This is ecological evidence and regression protection.
2. **Controlled construction fixtures:** generate minimal PDFs for construction properties that the real corpus does not isolate (for example, opaque white fills, interrupted rules, fill-only cells, outlined glyphs, rotated local frames, detached components, merged cells, image-only cells and tagged structure). Synthetic fixtures establish causality and boundary conditions; they do not replace real-world evidence.

Do not generate a fixture for every combination. Generate one when an unisolated construction feature or interaction has a concrete risk and no existing real fixture isolates it.

### 18.2 Risk-based interaction coverage

At minimum, qualify these interactions because they change the evidence path:

- borderless + rotated text;
- fill-only + opaque white/transparent overlays;
- partially ruled + merged cells;
- native text + raster background;
- image placements crossing candidate boundaries;
- detached components + orientation-local labels/sequence;
- adjacent independent tables + similar grid dimensions;
- table-like equation/multi-column lookalikes;
- multi-page continuation + repeated headers;
- Unicode/ligature/numeric decimal content + 2.0/2.2 table extraction;
- page rotation + non-zero MediaBox/CropBox origins;
- clipping/optional-content/overprint + vector boundary evidence.

### 18.3 Qualification record

Each fixture-region record should state:

- source PDF digest, page identity and source-region ID;
- construction-family labels and cross-cutting attributes;
- expected semantic disposition (table, matrix/chart, form, lookalike, ambiguous);
- independently established boundary and component geometry;
- expected topology (row/column/cell/span structure) where applicable;
- expected text/content transcription and source ownership;
- source evidence references and adjudication method;
- PyMuPDF/MuPDF version, layout enabled/disabled, flags, strategy and effective parameters;
- pipeline path and assertion level (unit, component, workflow, end-to-end, regression);
- known limitations and allowed partial/abstain result.

A family is not qualified by a single passing candidate. Acceptance requires both positive examples and negative/lookalike controls, with observable content/topology/ownership assertions.

### 18.4 Qualification completion gates

1. **Taxonomy coverage:** every existing corpus fixture is inventoried and mapped; unknown classes are explicitly recorded.
2. **Capability coverage:** every Required-now construction family has at least one real or controlled fixture and an explicit platform disposition.
3. **Negative coverage:** each detector path is tested against non-table lookalikes and over-merge/false-positive cases.
4. **Version coverage:** 1.28.2 and 2.2 comparison is executed with reproducible configuration and archived outputs.
5. **Evidence coverage:** boundary, orientation, image-placement and region-association rules from SD-10 are asserted.
6. **Topology/content coverage:** merged/ragged/nested structures and content-to-cell ownership are asserted where claimed supported.
7. **End-to-end coverage:** EC-09 verifies actual PDF → scan → emit → CanonicalDocument behavior, including persistence/reload where part of the workflow.
8. **Disposition coverage:** unsupported or ambiguous constructions result in explicit partial/abstain/failure outcomes, never plausible fabricated tables.

---

## 19. Central next deliverable and work disposition

The central next deliverable is the **PDF table capability and limitation matrix** (§15), maintained alongside the construction taxonomy (§14) and the versioned architecture (§16–17). This is the engineering artifact that should drive the next phase; additional visual review of a small number of PDFs is useful only for adjudicating specific source claims, not for defining the platform's capability universe.

### Required next actions

| ID | Action | Provenance | Status |
|---|---|---|---|
| CAP-01 | Inventory existing PDF corpus and map pages/regions to §14 construction families and existing tests | Existing owner direction / derived requirement | NOT_STARTED |
| CAP-02 | Establish independent expected source-region inventory, including non-table lookalikes and missed candidates | Existing SD-10 decision | IN_PROGRESS (seven-document inventory plus 2.2 candidate/layout comparison; full corpus mapping and visual adjudication outstanding) |
| CAP-03 | Execute controlled 1.28.2-versus-2.2 behavior and performance comparison | Derived from owner-authorized version assessment | IN_PROGRESS (matched seven-page shared-attempt comparison recorded; full-corpus coverage, targeted release-fix verification and performance/resource comparison outstanding) |
| CAP-04 | Qualify 2.2 layout/table outputs against immutable native observations and SD-10 boundary evidence | Derived requirement | IN_PROGRESS (seven focused outputs analyzed; source-visual boundary, topology and content-ownership qualification outstanding) |
| CAP-05 | Map construction families to actual pipeline specialists, CanonicalDocument fields and explicit abstention behavior | Derived requirement | NOT_STARTED |
| CAP-06 | Execute EC-09 real-PDF scan-to-emit behavioral qualification for claimed supported families | Existing decision | NOT_STARTED |

**Design status:** architecture and capability matrix documented; this is a design artifact, not proof that each family is implemented or qualified.  
**Qualification status:** OPEN; CAP-01 through CAP-06 remain outstanding as above. CAP-03 and CAP-04 have initial 2.2 evidence but are not verified complete.  
**Implementation status:** No runtime pipeline implementation/tests are authorized by this documentation update; the exploration script was separately authorized and its 2.2 update was committed.  
**Dependency status:** Development dependency has already moved to `pymupdf>=2.2,<2.3`, with `uv.lock` resolving 2.2; no dependency change was made in this update.

## 20. Change history

- **2026-12-06:** Added PDF table construction taxonomy, the central capability/limitation matrix, stage ownership, construction-to-canonical architecture, PyMuPDF 2.2 version assessment and upgrade policy, and risk-based qualification strategy.
- **2026-12-06:** Reconciled the version decision with the current development branch's `pymupdf>=2.2,<2.3` constraint and locked 2.2 runtime. Added empirical results from seven 2.2 focused artifacts, including layout serializer disagreements, layout-gated versus pure-line/union behavior, over-merge/false-positive cases, and refinement risks. CAP-03 and CAP-04 moved to IN_PROGRESS; qualification remains open.
- **2026-12-07:** Adversarial review corrected the matched 1.28.2/2.2 evidence status and union comparison, clarified targeted glyph/visibility evidence, and restated the capture contract around preservation of student learning material and explicit qualification boundaries.

## 21. PyMuPDF 2.2 focused-run analysis — 2026-12-06

### 21.1 Evidence set and execution envelope

The owner supplied commit [`780ac0f7ff0b93fb245b00eb496bd09bd7ca2992`](https://github.com/balajit/learning_platform/commit/780ac0f7ff0b93fb245b00eb496bd09bd7ca2992), which adds seven `focused` artifacts under `artifacts/pymupdf-table-exploration-v4/`. Each artifact contains one page and six table attempts: default layout-gated detection, explicit `strategy="lines"` with layout enabled, pure line detection, pure line detection with refinement, layout+line union, and union with refinement. Each also contains `Document.to_json()` and `Document.to_markdown(page_chunks=True, table_output="html")` output.

- Runtime in all seven artifacts: PyMuPDF 2.2, MuPDF 1.28.6, Python 3.13.15, macOS 27.2.1 arm64.
- OCR was disabled for both structured-layout serializers.
- All 42 `find_tables()` attempts completed with `SUCCEEDED`; all 14 layout serializer calls returned `AVAILABLE`.
- The artifacts do not contain a paired 1.28.2 run, visual-render adjudication, performance measurements, or end-to-end CanonicalDocument outputs.

### 21.2 Observed candidate counts and topology

| Fixture | `find_tables()` default / `use_layout=True` | `use_layout=False` | `union=True` | `to_json()` table boxes | Important discrepancy |
|---|---:|---:|---:|---:|---|
| `a2_p09` | 2 | 4 | 4 | 2 + 1 picture | Layout-gated returns O/P; pure lines and union return M/N/O/P. `to_json()` classifies the upper region as picture and merges N/O into one 8×7 table; `to_markdown()` labels three regions as tables. |
| `a2_p19` | 1 | 1 | 1 | 1 | Layout-gated returns one page-spanning 51×13 candidate covering JJ/KK/LL; `to_json()` represents it as a 52×8 table. Pure lines and union return only LL (10×2). Distinct source tables are over-merged while other content is missed. |
| `bigler_p314` | 0 | 1 | 1 | 0 | Layout classes identify formula/text/picture regions; pure lines and union create a page-wide 1×2 false-positive table. `to_markdown()` has a `table` page box where `to_json()` reports formula. |
| `chem_p12` | 0 | 0 | 0 | 0 | Layout output consists of text, picture, section-header and list-item boxes; no table candidate. Useful negative control. |
| `e_equations` | 0 | 1 | 1 | 0 | `to_json()` identifies a formula region and layout-gated detection returns none; pure lines and union create a page-wide 1×2 false positive. `to_markdown()` labels a region as table. |
| `t_periodic` | 1 | 2 | 2 | 1 | Layout-gated returns main 18×7 grid only; pure lines/union also return detached 14×2 component. `to_json()` table view is 18×2, not the 18×7 `find_tables()` grid. |
| `t_quantities` | 1 | 0 | 0 | 1 | Layout-gated returns 39×8; `to_json()` reports 40×5; pure lines/union return none. Layout analysis contributes candidate coverage that line-only detection misses. |

Totals across these pages: five layout-gated `find_tables()` candidates, nine pure-line candidates, and nine union candidates. These are raw candidate counts, not precision/recall scores. In this matched sample, `union=True` preserves the pure-line candidate count, bounds, and row/column dimensions on all seven pages, although the flattened `Table.cells` sequence differs for some pages. Relative to the layout-gated default, union exposes components that the default misses; it does not add candidates relative to pure lines in this sample. It still admits the Bigler/equations false positives.

### 21.3 Refinement is a hypothesis, not a correction

`refine=True` changed A2 page 9 Table N from 4×3 to 14×6; A2 page 19 Table LL from 10×2 to 23×3; and the periodic main/detached components from 18×7 + 14×2 to 19×14 + 20×4. The periodic refined extraction preview contains damaged strings such as `Er rbium` and `Fm rmium`. Preserve both pre-refine and post-refine grids, cells and extraction output. Require independent checks of row/column boundaries, merged-cell reconstruction and source text ownership before any refined grid is accepted.

### 21.4 Layout JSON and Markdown are distinct projections

`Document.to_json()` returns structured page boxes with unrounded floating-point coordinates, type-specific table cell/extraction data, text lines/spans and box classes such as `text`, `picture`, `table`, `formula`, `list-item`, `section-header`, `page-header` and `page-footer`. `Document.to_markdown(page_chunks=True)` returns page Markdown and `page_boxes`; each box has a class, rounded bbox and `pos` character offsets into that page's Markdown text. The two outputs disagreed on classifications in A2 page 9, Bigler and equations. The `pos` offsets are useful for tracing generated Markdown to a layout box, but neither projection is an independent source observation. See the official [Document structured-output API](https://pymupdf.readthedocs.io/en/latest/document.html), [JSON schema](https://pymupdf.readthedocs.io/en/latest/json-schema.html), and [PyMuPDF grounding guide](https://pymupdf.readthedocs.io/en/latest/grounding.html) for the serialization and page-box contracts.

Keep the serializer outputs as separate derived facets. Do not use one to silently overwrite the other, and do not treat agreement between either serializer and `find_tables()` as independent corroboration. `to_json()` table topology, `find_tables()` topology and `to_markdown()` page-box classification must be compared with immutable rawdict, drawing and image-placement observations and the independent source-region inventory.

### 21.5 Architecture and capability-matrix updates

The 2.2 run changes the engineering interpretation of the matrix (§15), not the platform's qualification status:

- **T01 ruled / T02 partially ruled / T05 hybrid:** 2.2 layout and line candidates are useful, but candidate splitting/merging differs materially across modes. Preserve competing grids and independently adjudicate edges.
- **T03 borderless/alignment and T04 fill/shading:** layout-enabled detection found Table C on `t_quantities` where pure line detection found none. The specific construction family still needs confirmation from source geometry; this is evidence of an added layout-gated candidate on this fixture, not universal support.
- **T06 image/raster and T07 mixed:** the A2 page 9 upper region is a `picture` in `to_json()` even though the source inventory includes table-like content there; layout classification does not imply cell extraction. Image/table hybrids remain partial pending image/text ownership qualification.
- **T09 merged/spanning/irregular:** refinement can create substantially denser grids and damaged content grouping. It is conditional and must be validated against independent cell topology and content expectations.
- **T10 rotated and T11 discontiguous:** the periodic chart demonstrates that `find_tables()` may return the main and detached components separately only in a different candidate mode; `to_json()` and `find_tables()` may disagree on dimensions. Preserve the SD-10 local frame and region-set rules.
- **T12 multi-panel / adjacent tables:** A2 page 9 and page 19 show over-merge and split behavior. A layout table box is not a logical table identity.
- **Negative/lookalike controls:** Bigler and equations show why pure line/union candidates cannot be promoted without semantic/source inventory; chemistry demonstrates a no-table page with mixed text/picture/list layout.

### 21.6 Version and qualification disposition

The current repository state at the supplied artifact commit is `pymupdf>=2.2,<2.3` in `pyproject.toml` and PyMuPDF 2.2 in `uv.lock`. The artifacts report MuPDF 1.28.6. This is the current development baseline, not proof of full platform qualification.

The matched 1.28.2/2.2 comparison is now recorded in SD-10 §9.15. The 1.28.2 v2 exploration artifacts and 2.2 focused v4 artifacts share seven source PDFs; the common pure-line outputs match across the materialized fields listed there. The two probe matrices are not identical, so this is a comparison of shared attempts, not a full same-script/version parity qualification. CAP-03 remains IN_PROGRESS for full-corpus coverage, targeted release-fix cases (including opaque white fill/stroke and decimal-point behavior), and performance/resource comparison—not because the seven-page matched comparison is absent. CAP-04 remains IN_PROGRESS because independent visual boundary adjudication, content-to-cell ownership and EC-09 are not demonstrated by candidate artifacts.

**Current conclusion:** PyMuPDF 2.2 provides valuable structured layout views and a useful layout-gated table candidate path, while pure-line and union attempts can recover components that layout gating misses. Neither path is complete or safe as an autonomous classifier. Keep source-native observations and SD-10 adjudication authoritative; use the 2.2 outputs as competing, provenance-bearing hypotheses.



## 22. Adversarial review — capture fidelity and API evidence boundaries (2026-12-07)

This is a learning-material capture contract. Preserve the original instructional information that students need to read and study, including prose, examples, equations, diagrams, tables, labels, captions, page context, and source-provided navigation. Do not turn this into a mandate to model every PDF feature or every decorative paint operation. A facet is required when it carries source content, affects interpretation/presentation, or is needed to establish that relevant content was not silently omitted; otherwise retain the existing profile boundary and defer it.

### 22.1 Review finding SD11-R1 — reconcile the version evidence

The previous §21.6 wording incorrectly treated the absence of a v3 path as proof that no matched 1.28.2 comparison existed. The v2 1.28.2 exploration artifacts and v4 2.2 focused artifacts do provide a seven-document comparison of shared attempts, as documented in SD-10 §9.15. The comparison is deliberately bounded: it establishes exact agreement for the captured common pure-line materialized outputs on those seven pages, not complete parity across all configurations, the corpus, release-note fixes, or performance. CAP-03 therefore remains IN_PROGRESS for full-corpus coverage, targeted release-fix cases (including opaque white fill/stroke and decimal-point behavior), and performance/resource comparison—not because the seven-page matched comparison is absent. This correction supersedes the stale v3-path statement.

### 22.2 Review finding SD11-R2 — distinguish glyph text from glyph identity

Rawdict character values and geometry are the primary source text observation, but a Unicode character emitted by MuPDF is not necessarily the original PDF character code or a complete glyph identity. For a concrete ambiguous-glyph case—such as missing/incorrect ToUnicode mapping, private-use mapping, Type 3 glyphs, duplicate/overprinted text, or disagreement between extracted text and rendered appearance—retain a targeted `Page.get_texttrace()` observation (including available glyph IDs, font/resource context, rendering sequence and geometry) and, where needed, compare it with the source font resources and a rendered crop. Keep this diagnostic evidence linked to the original rawdict character/span; it must not become a second competing text inventory or a global duplicate pass. If the available APIs still do not establish the character, preserve the source glyph/rendering evidence and an unresolved character result rather than guessing. This is a conditional evidence path for demonstrated ambiguity, not a requirement to capture texttrace for every page.

### 22.3 Review finding SD11-R3 — visibility and appearance are not identical to extraction

Raw text, drawing paths, image placements, annotation/widget data, and layout serializers describe different aspects of a PDF. Extractable text may be invisible, clipped, overprinted, or hidden by optional-content state; a captured drawing path may be clipped, transparent, or covered; an image resource may have no visible placement. Conversely, rendering can show content that is not represented by a native text or drawing observation. Preserve the separate evidence roles already defined in §§3 and 7. Use targeted rendering and trace/clip/layer evidence when visibility materially changes what the student should see. Do not infer that every captured object is visible, or that a missing native observation proves visual absence. Do not make rendering every page or capturing every optional-content catalog object a default requirement absent a demonstrated need.

### 22.4 Review finding SD11-R4 — page geometry and content context

The coordinate contract must retain MediaBox, CropBox, unrotated page-space observations, the PDF-to-MuPDF transformation, and page rotation/derotation matrices as separate facts. A rotated-page screenshot or `Page.rect` cannot be used directly against unrotated text/drawing/table bboxes. The current seven table fixtures all have page rotation zero; they do not qualify non-zero rotations, non-zero MediaBox origins, CropBox offsets, or clipping behavior. Those remain explicit qualification cases, not reasons to add a generalized transform engine. The original PDF remains the authority when the rendered study page and native observations disagree.

### 22.5 Review finding SD11-R5 — resource and failure boundaries

The design already separates image resources from placements, source-native objects from ordinary text, and observed/empty/unsupported/failed outcomes. Preserve those distinctions while keeping resource limits practical for student materials: large image payloads, embedded files, malformed resources, and OCR must have explicit limits and outcomes. A limit or unsupported API must not silently erase the corresponding source occurrence; retain enough metadata, location, and failure reason to identify what could not be captured. Do not require broad embedded-file payload capture unless the learning workflow actually consumes those attachments.

**Disposition:** The capture API and flag design is complete at the design level for the declared source facets, versioned behavior, coordinate contracts, and bounded diagnostics. The version comparison and full source-to-canonical behavioral qualification remain open as explicitly recorded. This review authorizes no runtime implementation, test, OCR expansion, or dependency change.

- **2026-12-07:** Adversarial review corrected the matched 1.28.2/2.2 evidence status and union comparison, clarified targeted glyph/visibility evidence, and restated the capture contract around preservation of student learning material and explicit qualification boundaries.
