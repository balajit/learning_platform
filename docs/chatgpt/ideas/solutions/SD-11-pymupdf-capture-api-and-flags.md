# SD-11 — PyMuPDF capture APIs and extraction flags

**Status:** Solution design — documentation-only  
**Branch:** `chore/canonical-document-docs-baseline`  
**Location:** `docs/chatgpt/ideas/solutions/`  
**Scope:** Identify the PyMuPDF APIs, extraction formats, flags, coordinate contracts, and capture boundaries needed to preserve source evidence for the existing PDF-to-CanonicalDocument pipeline.  
**Implementation authorization:** None. This document does not authorize production code, tests, dependency changes, OCR expansion, or changes to the PDF qualification profile.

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

The inspected repository baseline pins `pymupdf>=1.28.0` in `pyproject.toml`. The precise installed PyMuPDF and MuPDF engine versions must be recorded per extraction; documentation examples and flag availability must be checked against that installed version. This design uses the current official API documentation as the API reference, not as evidence that every optional API is used by the current pipeline.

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

The current pipeline has a custom table-region inspection path and uses strict-line table detection. Retain it unless behavioral evidence demonstrates a defect. For `find_tables`, the supported strategies include `lines`, `lines_strict`, and `text`. Use strategy-specific parameters deliberately:

- `clip`: constrain detection to a known candidate region, with the exact clip rectangle retained as evidence.
- `vertical_lines` / `horizontal_lines`: hard constraints; do not use where other row/column detection is still required.
- `add_lines` / `add_boxes`: supplemental virtual geometry; record that it was injected and why.
- `snap_tolerance`, `join_tolerance`, `intersection_tolerance`: grid-line reconciliation; use x/y-specific variants when page geometry justifies anisotropic tolerances.
- `edge_min_length`, `min_words_vertical`, `min_words_horizontal`, `text_tolerance`: candidate filtering and text grouping; tune only against representative fixtures.

Do not treat default tolerance values as universal constants. Preserve the strategy and effective parameter set used for each table observation. Table extraction must not flatten cell ownership, merged/split cells, row/column spans, headers, titles, equations, lists, or mixed content.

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
