# PD-00 — Page-Level Source Information and Observation Context

> **Working solution record — initial capture, 2026-12-05**
>
> This is the foundational page-context investigation. It records what identifies a source PDF and page, how page geometry and coordinate systems are represented, what page-level observation context is captured, and what remains absent. It is not yet a validated capture specification or production data model.

## Investigation status and evidence discipline

- Problem: PD-00 — Page-Level Source Information and Observation Context.
- Current state: initial solution capture; investigation incomplete.
- Source corpus: the seven original PDFs and their PyMuPDF observation captures under `docs/chatgpt/testdata/`.
- Capture implementation inspected: `scripts/export_pymupdf_observations.py`.
- Existing learning-platform pipeline output is excluded from establishing expected behavior.
- The exporter is a direct-observation capture, not a canonical document converter. It explicitly excludes OCR, semantic interpretation, reading-order reconstruction, normalization and pipeline processing.
- The exporter captures image references and metadata but does not embed image binary streams.
- No production code or exporter behavior was changed during this documentation work.

### Evidence labels

| Label | Meaning |
|---|---|
| **Directly captured** | Explicitly present in the current observation export. |
| **Available through API, not currently captured** | PyMuPDF may expose it, but the current exporter does not request or preserve it. |
| **Requires PDF-level inspection** | May require inspecting PDF objects, dictionaries, streams, resources or structure beyond current page APIs. |
| **Requires rendering** | Requires rendering the original PDF and recording renderer/configuration. |
| **Derived** | Computed from captured source observations; must be stored separately from the original values. |
| **Unknown / unverified** | Not established yet. |

---

## 1. Inputs

PD-00 owns the shared source/document/page envelope that every page-content problem depends on. It does not own semantic reconstruction of the text, tables, figures, equations or other content observed within the page.

### 1.1 Source identity and capture-run context

| Input / observation | Current source | Fields / properties | Current status and concerns |
|---|---|---|---|
| Source file identity | Original PDF; exporter `sha256_file` | Filename, SHA-256, byte length | **Directly captured.** Hash is the stable identity; filename alone is not sufficient. |
| Capture format identity | Exporter payload | Format name and format version | **Directly captured.** Current values are `pymupdf-source-observations` and format version 1. |
| Capture runtime | Python/platform and PyMuPDF version values | UTC capture timestamp, Python version, PyMuPDF binding version, MuPDF version, platform | **Directly captured.** Required to interpret version-dependent behavior and reproduce observations. |
| Document properties | `Document` | Metadata, page count, is_pdf, is_encrypted, permissions, needs_pass, is_repaired, is_reflowable, version_count | **Directly captured.** These are document-level context shared by pages, not page geometry. |
| Page labels | `Document.get_page_labels()` | Page-label definitions | **Directly captured at document level.** Need to establish mapping from zero-based page index to displayed label for each page. |
| Table of contents | `Document.get_toc(simple=False)` | TOC entries and destinations | **Directly captured.** It is document navigation/structure context, not proof of visual page content or reading order. |
| Embedded-file inventory | `Document.embfile_names()` | Embedded file names | **Directly captured only as names.** Embedded payloads and metadata are not captured here. |
| Document capture errors | Exporter optional-call error list | Method name and error string | **Directly captured.** A missing API or failed observation must not be mistaken for an empty source feature. |

### 1.2 Page identity and geometry

| Input / observation | Current source | Fields / properties | Current status and concerns |
|---|---|---|---|
| Page index | `Page.number` | Zero-based and one-based page number | **Directly captured.** Preserve both or define one canonical index and document the conversion. |
| Page label | Document page-label definitions | Displayed/printed page label | Definitions are captured; resolved per-page label is not explicitly materialized in each page record. |
| Page rectangle | `Page.rect` | Visible page rectangle as exposed by PyMuPDF | **Directly captured.** Its relationship to page boxes and rotation must be understood, not assumed. |
| Media box | `Page.mediabox` | Physical page boundary | **Directly captured.** Preserve original coordinates and dimensions. |
| Crop box | `Page.cropbox` | Cropped/visible page boundary | **Directly captured.** Distinguish content outside the crop from content visible in the cropped page. |
| Rotation | `Page.rotation` | Page rotation | **Directly captured.** Must be interpreted together with matrices and coordinate spaces. |
| Transformation matrix | `Page.transformation_matrix` | PDF-to-PyMuPDF coordinate transformation | **Directly captured.** Record the exact matrix and define the coordinate spaces it relates. |
| Rotation matrix | `Page.rotation_matrix` | Rotation transformation | **Directly captured.** |
| Derotation matrix | `Page.derotation_matrix` | Inverse rotation transformation | **Directly captured.** |
| Page dimensions | Derived from page rectangles/boxes | Width, height and units | Derivable, but derived values must not replace original boxes. Need define whether values are pre- or post-rotation and which box they describe. |
| Page object identity | PDF page tree / page object | Indirect object reference, inherited page attributes and resource references | **Not currently captured as a complete page-object record.** Requires investigation of lower-level PDF object access. |

### 1.3 Page-associated observation envelope

The exporter stores these observation families inside each page record. PD-00 checks their presence, context and capture completeness; the relevant content problem owns their interpretation.

| Observation family | Current source | Captured details | Primary reconstruction ownership |
|---|---|---|---|
| Text observations | `get_text` rawdict/dict/words/blocks and `get_texttrace` | Native extraction views, with `sort=False` | PD-01 through PD-09 |
| Drawing observations | `Page.get_drawings()` | Drawing/path descriptions | PD-13, PD-15, PD-17 and related problems |
| Image references | `Page.get_images(full=True)` | Image xrefs and reference information | PD-13/PD-14 |
| Image placement information | `Page.get_image_info(xrefs=True)` | Image dimensions, placement and available metadata | PD-13/PD-14 |
| Page font inventory | `Document.get_page_fonts(pno, full=True)` | Page font/resource information | PD-01 and relevant text/graphics problems |
| Links | `Page.get_links()` | Link records and destinations/actions as exposed | No explicit owner in current PD-01..PD-22; completeness review candidate |
| Annotations | Page annotation iteration | xref, type, info, rect, vertices, colors, opacity, flags | No explicit owner in current PD-01..PD-22; completeness review candidate |
| Bounding-box log | `Page.get_bboxlog()` | Bounding-box log entries | Supporting evidence for page content/rendering order; exact interpretation not yet investigated |
| Capture errors | Per-page optional API error list | Method and error string | PD-00 capture completeness and qualification |

### 1.4 Page appearance and rendering context

| Input / observation | Current source | Current status | Why it matters |
|---|---|---|---|
| Rendered page image | Rendering original PDF | **Not captured by the current exporter.** | Needed to compare extracted observations with what a reader sees, including clipping, overlap, visibility and composed graphical marks. |
| Renderer identity/version | Rendering environment | **Not captured.** | Visual results can vary by renderer and version; comparisons must be reproducible. |
| Render parameters | DPI/matrix, colorspace, alpha, annotations, optional-content configuration and other render options | **Not captured by current exporter.** | A rendered page is only interpretable when the rendering configuration is known. |
| Optional-content state | PDF optional-content configuration | **Not captured by current exporter.** | Different layer configurations may yield different visible page content. |
| Transparency/compositing state | PDF graphics state and renderer | Not inventoried as a page-level result | May affect visibility, overlap and appearance. Detailed graphical interpretation belongs to relevant graphics problems. |
| Page content outside visible crop | Page content streams and page boxes | Not independently inventoried | Extracted objects may exist outside the visible crop; visible-page reconstruction must distinguish page content from visible composition. |

### 1.5 Coordinate-space discipline

The current exporter preserves page rectangles, boxes, rotation and transformation matrices. It does not yet define a unified coordinate-space contract for downstream consumers.

The investigation must distinguish, at minimum:

- PDF default user space.
- PyMuPDF page coordinate space.
- Unrotated page coordinates.
- Rotated/display page coordinates.
- MediaBox and CropBox coordinate frames.
- Device/render pixel coordinates.
- Local object coordinates where form XObjects or other transformed resources are involved.

These spaces must not be mixed in a comparison merely because values are all represented as x/y coordinates.

Every geometry observation used downstream should be accompanied by, or unambiguously inherit:

- Source PDF identity and page index.
- The coordinate space in which it was reported.
- The relevant page/object transformation.
- The applicable page box and rotation state.
- The extraction or rendering API/version that produced it.

Any normalized coordinates, transformed rectangles, dimensions or derived page regions must be stored as derived values with the original source geometry preserved.

---

## 2. Processing Logic / Algorithm

### 2.1 Processing function

- **Function / operation:** Build a Page Source Context Record for every page in a source PDF.
- **Responsibility:** Establish a reproducible, provenance-preserving description of the PDF source, document capture run and each page's identity, geometry, coordinate systems, page-associated observation inventory and capture completeness.
- **Inputs:** Original PDF; PyMuPDF document/page APIs; exporter observations; capture runtime metadata; optional rendered page evidence.
- **Output:** A source/document envelope plus one page context record per page, with explicit availability, errors, coordinate conventions and links to page-associated observations.
- **Preconditions:** Source hash is computed; capture runtime and PyMuPDF/MuPDF versions are recorded; page enumeration is complete or failures are explicitly recorded.

### 2.2 Proposed page context record

Conceptual structure only; not an approved production schema.

| Record area | Candidate information | Rule |
|---|---|---|
| Source envelope | Source hash, filename, byte length, format identity | Shared by every page; avoid duplicating large source-level values in each content observation. |
| Capture envelope | Capture ID/time, exporter version, Python/PyMuPDF/MuPDF versions, platform, capture options | Every page observation must be attributable to one exact capture run. |
| Document context | Page count, metadata, PDF/encryption/repair/reflow state, permissions, page-label definitions, TOC, embedded-file inventory | Preserve values as reported and identify which are document-wide. |
| Page identity | Zero-based index, one-based index, resolved page label, page object reference if obtainable | Distinguish physical page index from printed/display label. |
| Page geometry | Page rect, MediaBox, CropBox, rotation, transformation/rotation/derotation matrices | Preserve exact source values and their coordinate-space semantics. |
| Coordinate contract | Named coordinate spaces, axis direction, units, transformation direction and composition order | No implicit coordinate conversion. |
| Observation inventory | Presence/status/counts or references for text, trace, fonts, drawings, images, links, annotations, bboxlog | Inventory does not reinterpret the content; counts are derived and must be labeled. |
| Render context | Rendered image reference/hash, renderer/version, matrix/DPI, colorspace, alpha, annotation and optional-content settings | Required for reproducible visual comparison when rendering is used. |
| Completeness and errors | Unsupported API, failed call, missing data, empty result, not requested, not applicable | Distinguish these states; null must not silently mean “no content.” |
| Provenance | Exact source/capture/page references and transformation history | All downstream observations must resolve to this context. |

### 2.3 Proposed processing sequence

1. **Identify the source.** Compute and preserve the source PDF SHA-256 and byte length. Treat the hash, not the filename, as the source identity.
2. **Record capture environment.** Capture exporter format/version, timestamp, Python, PyMuPDF, MuPDF and platform versions, plus all extraction and rendering options.
3. **Capture document envelope.** Record document metadata, page count, PDF/encryption/permission/repair/reflow state, page-label definitions, TOC, embedded-file inventory and document-level capture errors.
4. **Enumerate pages.** For each page, record both index conventions and resolve its displayed label from page-label definitions where possible. Preserve unresolved labels as unresolved.
5. **Capture page geometry.** Preserve page rect, MediaBox, CropBox, rotation, transformation matrix, rotation matrix and derotation matrix exactly as reported.
6. **Define coordinate semantics.** Establish the exact source and destination spaces for each matrix and geometry API. Verify with controlled pages covering non-zero rotation, non-default crop boxes and non-zero box origins.
7. **Inventory page observations.** Record which observation families were requested, successfully captured, unsupported, failed or returned empty. Do not treat missing API results and empty page content as equivalent.
8. **Record page-associated references.** Preserve links, annotations, font resources, image references and drawing/text observation references with page-local provenance. Their semantic interpretation remains with the owning problem.
9. **Capture rendering evidence when required.** Render the original page with an explicitly recorded renderer/version and complete render parameters. Hash and reference the image; do not silently treat a render as the PDF source itself.
10. **Assess capture completeness.** Compare expected observation families with actual results and errors. Produce an explicit completeness report rather than assuming a successful export means complete page evidence.
11. **Publish immutable context.** Downstream problem records refer to the source/page context and retain their own native observation values and derived interpretations separately.

### 2.4 Capture-state model

An observation family should not be represented only as a value or null. Candidate states:

- **Captured with data:** API call succeeded and returned observations.
- **Captured empty:** API call succeeded and returned an empty result.
- **Unsupported:** API is not available in the current PyMuPDF version.
- **Failed:** API exists but the call raised an error.
- **Not requested:** The capture configuration did not request it.
- **Not applicable:** The observation family does not apply to the source/page.
- **Unavailable:** The information cannot be obtained through the selected source/API.
- **Not investigated:** The status has not yet been established.

This distinction is important for negative evidence. An empty drawing list after a successful call is different from a drawing API failure; neither proves that the page has no visible graphical content.

### 2.5 Coordinate transformations: unresolved design issue

The current capture stores matrices but the downstream coordinate contract is not yet defined. Investigation must establish:

- The coordinate spaces used by each relevant PyMuPDF API.
- Matrix direction and composition order.
- Whether page rotation is already reflected in a reported rectangle.
- How MediaBox/CropBox origins and offsets affect transformations.
- How coordinates map to rendered pixel positions at a chosen DPI/matrix.
- How nested XObject transforms and annotation appearance transforms are handled where relevant.

No generic transform formula should be adopted until verified against the installed PyMuPDF version and controlled PDF fixtures.

---

## 3. Limitations

| Limitation / risk | Source / capture reason | Impact | Handling |
|---|---|---|---|
| Filename is not source identity | Files can be renamed or replaced | Observations may be attributed to the wrong source | Use SHA-256 and byte length; preserve filename only as descriptive metadata |
| Version-dependent API behavior | PyMuPDF/MuPDF behavior and available methods vary by version | Same source may produce different observations | Record exact versions and options; compare only with version context |
| Page index differs from printed label | Page labels can include Roman numerals, offsets or custom formats | Page references can be ambiguous | Preserve physical index and resolved page label separately |
| Multiple page boxes | MediaBox, CropBox and page rect may differ | Content may be present but not visible in the cropped display | Preserve each box and investigate their semantics |
| Rotation and transforms | Geometry APIs may report coordinates in different transformed spaces | Incorrect spatial joins or overlays | Establish and test an explicit coordinate contract |
| Null vs empty ambiguity | Unsupported/failed calls may return null while a valid page may have no observations | False claims that a page contains no such content | Record capture status separately from returned value |
| No rendered page in baseline capture | Exporter does not render pages | Cannot independently verify visual appearance from observation JSON alone | Render original PDF separately and record renderer/configuration |
| No image payloads | Exporter records image references and metadata, not image streams | Cannot inspect image content from capture alone | Use original PDF/image extraction and record exact image reference/hash |
| Page object internals not fully captured | Exporter does not preserve complete page dictionaries/content streams/resources | Some inheritance, resource and structural relationships remain unavailable | Targeted PDF-object inspection; explicitly report unavailable evidence |
| Optional content not captured | Layer configuration is not in current page record | Visibility may depend on layer state | Investigate PDF optional-content configuration and render states |
| Annotations may have separate appearance streams | Current capture records selected annotation properties, not full appearance content | Visible annotation appearance may not be reconstructible from metadata alone | Inspect annotation appearance/resources where required |
| Rendering depends on environment | Fonts, renderer, options and output scale affect pixels | Visual comparisons may not be reproducible | Pin renderer and parameters; preserve rendered image hash |
| Capture completeness is not guaranteed by successful export | Individual optional calls may fail or be unsupported | Silent omissions can be mistaken for source absence | Review page and document capture errors and explicit status for every family |

### 3.1 Boundary with other problems

PD-00 is the shared page/source context, not a replacement for content reconstruction:

- PD-01 consumes page context and investigates character identity.
- PD-02/03 investigate text order and grouping.
- PD-04 investigates text geometry and baselines.
- PD-05 through PD-09 investigate mathematical content and layout.
- PD-10 through PD-12 investigate tables.
- PD-13 through PD-16 investigate images, figures and their relationships.
- PD-17 investigates vector drawings.
- PD-18 investigates spatial layout and organization.
- PD-19 investigates cross-region and cross-page continuity.
- PD-20 through PD-22 address ambiguity, provenance and completeness.

PD-00 ensures that all these problems interpret coordinates, page identity and capture state against the same source context.

---

## 4. Examples

The current corpus contains seven one-page PDFs. The following examples are investigation targets; no page geometry or coordinate result is asserted here without a version-matched direct inspection.

| Source PDF / page | Page-level concern | Why it matters | Current evidence status |
|---|---|---|---|
| `e_equations.pdf` | Page geometry and coordinate context for equations, text and vector notation | Character, glyph and drawing positions must be interpreted in the correct page coordinate space | Capture contains page boxes, rotation and matrices; exact geometry has not yet been adjudicated |
| `a2_p09.pdf` | Alignment of text and graphical circuit symbols in Table O | Symbol/text association depends on consistent page coordinates and source region boundaries | Drawing/image/text observations are captured; visual and object-level reconciliation remains |
| `t_periodic.pdf` | Spatial organization with detached lanthanide/actinide rows and intentional empty positions | Page geometry and coordinate context are prerequisites for understanding the chart's spatial relationships | Source description identifies the layout; page-level geometric validation remains |
| `chem_p12.pdf` | Two-column layout, continuation from prior page and figure/caption placement | Page coordinate context is needed before region and reading-order reconstruction | Source description identifies these features; page context must be inspected |
| `t_quantities.pdf` | Table layout and note below the table | Page boxes and coordinate transforms are prerequisites for relating the note and table | Source description identifies the layout; exact geometry remains unverified |

### 4.1 Controlled coordinate fixtures required

The current seven-page corpus may not cover all geometry edge cases. Add controlled fixtures if the corpus lacks:

- Non-zero page rotation.
- CropBox different from MediaBox.
- Non-zero MediaBox/CropBox origin.
- Page dimensions that differ across pages.
- Rotated text or content transforms.
- Nested form XObject transforms.
- Annotation appearance outside or overlapping the page crop.
- Optional-content layers with different visibility configurations.
- Content positioned outside the visible CropBox.

These fixtures should be designed to establish coordinate and capture behavior, not to supply semantic reconstruction examples.

---

## 5. Validation

No PD-00 validation tests have been executed as part of this initial documentation capture.

| Test / case | Source / fixture | Expected result established independently | Validation method | Result |
|---|---|---|---|---|
| Source identity | Each of seven corpus PDFs | Captured SHA-256 and byte length identify the exact source bytes | Independently hash source and compare to capture | Not executed |
| Page enumeration | Each corpus PDF | Captured page count and page indices match source document | Compare document page count and enumerated page records | Not executed |
| Page-label resolution | PDF with custom labels, if available | Physical index and displayed page label remain distinct and correctly mapped | Inspect page-label definitions and rendered/source navigation | Not executed |
| MediaBox/CropBox | Controlled fixture | Original boxes and offsets are preserved exactly | Inspect PDF page dictionary and PyMuPDF observations | Not executed |
| Rotation | Controlled fixture | Rotation and matrices produce consistent coordinate conversion | Compare known PDF coordinates, PyMuPDF coordinates and rendered pixels | Not executed |
| Coordinate matrix direction | Controlled fixture with known points | Transform direction and composition are established | Transform known points and compare against render | Not executed |
| Empty observation | Page with no drawings or links | Successful empty result is distinguished from unavailable or failed capture | Inspect capture status and source page | Not executed |
| Unsupported API | Run against a version lacking an optional method | Unsupported state is explicit and not interpreted as no source content | Controlled version/API test | Not executed |
| Capture failure | Inject or simulate optional API failure | Error is recorded and completeness is downgraded | Failure-injection test | Not executed |
| Rendering reproducibility | Same PDF and pinned renderer/options | Render output can be reproduced or differences explained | Repeat render and compare image hash/pixels | Not executed |
| Image payload boundary | Page with embedded raster image | Metadata/reference capture is distinguished from payload capture | Compare image refs/info with extracted image payload and hash | Not executed |
| Annotation capture | Page with annotation/widget appearance | Annotation metadata and visible appearance are not conflated | Inspect annotation objects, appearance streams and render | Not executed |
| Completeness accounting | All corpus pages | Every expected observation family has an explicit status | Compare capture schema, API requests, results and errors | Not executed |

### 5.1 Acceptance evidence

Before PD-00 can be considered established, we need:

- A documented source/document/page context schema.
- A complete inventory of current captured page/document fields.
- A precise coordinate-space and matrix contract verified against controlled PDFs.
- A clear distinction among empty, unsupported, failed, unrequested and unavailable observations.
- A rendering procedure with pinned renderer and parameters, where visual comparison is required.
- Evidence that every page record is tied to the correct source hash and capture run.
- An explicit list of information not captured by the baseline exporter.

---

## 6. Current capture inventory and gaps

Based on direct inspection of `scripts/export_pymupdf_observations.py`, the current exporter already captures:

**Document/source level**
- Source filename, SHA-256 and byte length.
- Capture format name/version, timestamp, Python/PyMuPDF/MuPDF versions and platform.
- Document metadata, page count, PDF/encryption/permission/repair/reflow/version state.
- Page-label definitions, TOC and embedded-file names.
- Document-level capture errors.

**Page level**
- Zero-based and one-based page number.
- Page rect, MediaBox, CropBox, rotation, transformation matrix, rotation matrix and derotation matrix.
- Rawdict, dict, words, blocks and texttrace.
- Drawings.
- Image references and image information.
- Page fonts.
- Links.
- Selected annotation metadata.
- Bounding-box log.
- Per-page capture errors.

**Not currently captured or not fully captured**
- Rendered page images and renderer configuration.
- Image binary payloads.
- Full page dictionaries, page-tree inheritance and complete page resource dictionaries.
- Raw page content streams and their object-level provenance.
- Resolved page label materialized per page.
- Explicit coordinate-space metadata and verified transform contracts.
- Optional-content configuration/state.
- Full annotation appearance streams and widget/form semantics.
- Detailed embedded-file payloads and metadata.
- Complete structure-tree/tagged-PDF information.
- A per-observation status model that consistently distinguishes empty, unsupported, failed, not requested and unavailable.

This inventory is based on the inspected exporter source, not on a fresh execution of the exporter. The actual capture files may contain version-specific values or errors that still need inspection.

---

## 7. Open investigation questions and next work

1. What exact coordinate spaces do the captured PyMuPDF page geometry and content APIs use in the pinned version?
2. What are the matrix direction and composition rules for transformation, rotation and derotation matrices?
3. How do page rect, MediaBox and CropBox differ under rotation and non-zero origins?
4. How should document page-label definitions be resolved to each page?
5. Which page-tree inherited attributes/resources are relevant to content interpretation and currently omitted?
6. Should raw content streams and page object references be captured for provenance, or should targeted PDF-object inspection remain a separate diagnostic step?
7. What renderer and parameters should be standardized for visual adjudication?
8. How should optional-content state and annotation appearance be represented?
9. Which observation families require payload capture versus references/metadata only?
10. What completeness contract should the exporter provide to distinguish empty, unsupported, failed, unrequested and unavailable observations?

### Recommended sequence

1. Verify the current exporter schema against one actual observation file and document any mismatch.
2. Establish coordinate semantics with small controlled PDFs, not assumptions based on field names.
3. Resolve page-label mapping and page-box/rotation behavior.
4. Define the shared page context contract.
5. Decide which missing page-level observations are required for the stated reconstruction objective.
6. Only after those decisions, consider changes to the observation exporter. This document does not authorize implementation changes.

---

## 8. Current conclusion

Page-level source information is foundational evidence, not incidental metadata to be repeated inside every content-specific solution.

The current exporter already captures a useful page envelope, but it does not yet establish a complete coordinate contract, render context, full page-object/resource provenance or a comprehensive capture-completeness model.

The recommended architecture is:

- **PD-00:** establish source/document/page identity, page geometry, coordinate spaces, transformations, page observation inventory and capture completeness.
- **PD-01 onward:** consume PD-00 context and focus their Inputs sections on the observations specific to their reconstruction responsibility.
- Preserve native source observations and derived transformations separately.
- Never interpret a missing/failed capture as proof that the source contains no corresponding content.

**Core rule:** Every page-content observation must be interpretable in the context of the exact source PDF, page, coordinate space, capture version and observation status that produced it.

---

## 9. Change and refinement history

| Date | Change | Reason / preserved context |
|---|---|---|
| 2026-12-05 | Initial PD-00 solution record created after inspection of the problem register, PD-01 solution, observation exporter and test-data README. | Separate shared page/source context from character-specific evidence; preserve the existing capture inventory and identify missing page-level context without changing production capture behavior. |
