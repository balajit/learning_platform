# SD-04 — Text Geometry and Baseline Reconstruction

> **Solution Design — adversarially reviewed 2026-12-06**
>
> This SD defines the reader behavior needed to retain and use text geometry beyond the selected document framework's native output. It does not define a general-purpose typography or geometric reconstruction engine.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-04 |
| Parent Problem Definition | PD-04 — Text Geometry and Baseline Reconstruction |
| Group | Text Reconstruction (PD-02–PD-04) |
| Status | Revised after adversarial review; bounded design decisions complete; version-specific qualification remains mandatory |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-04 asks what spatial relationships between text elements can be established from their geometry, including bounding boxes, origins, baselines, alignment and relative displacement.

PyMuPDF 2.2 direct page extraction is the source of character/span/line geometry. The integrated layout API (`Document.to_json()` and related outputs) supplies additional derived region boxes, not replacements for direct measurements. Preserve the exact coordinate space and page transform context associated with every measurement.

A coordinate difference is evidence; a semantic conclusion is an interpretation. Vertical displacement or font-size difference alone does not prove superscript, subscript, footnote, heading, or other semantic role.

## 2. Framework input used by this design

Use `Page.get_text("rawdict", sort=False)` for character origins/bboxes and line direction/writing mode; use `dict` where span geometry and font metrics suffice. Use `Page.get_texttrace()` only for targeted low-level glyph/paint diagnostics. Use `pymupdf.recover_char_quad()`, `recover_span_quad()` and `recover_line_quad()` when oriented geometry is required. Treat `Document.to_json()` layout boxes as a separate derived geometry layer. Do not calculate redundant features when the native measurement already answers the question.

## 3. Required handling

### UC-01 — Framework geometry is sufficient

**Why special handling is not needed:** The direct PyMuPDF observation exposes the required bounds and coordinate context.

**Required behavior:** Preserve the measurements, coordinate context and page-transform metadata. Do not recalculate or replace them without a demonstrated defect.

**Priority:** A — pass-through.

### UC-02 — Geometry is needed to distinguish text alignment or relative placement

**Why special handling is needed:** Alignment, displacement and overlap may help explain the relationship between adjacent text elements or lines.

**Required behavior:** Retain the relevant bounds, origins, line direction and writing mode; compare elements only after their coordinate spaces are confirmed compatible. Record measured relationships separately from semantic interpretation.

**Priority:** A — preserve geometry needed by downstream reconstruction.

### UC-03 — Baseline or vertical displacement appears significant

**Why special handling is needed:** Smaller or vertically displaced text can represent several different constructs; geometry alone may not distinguish them.

**Required behavior:** Preserve the measured displacement and supporting font/size context. Establish a semantic role only when additional evidence supports it; otherwise leave the relationship unresolved for the relevant downstream problem.

**Priority:** B — targeted interpretation only where canonical content requires it.

### UC-04 — Coordinate spaces or transformations differ

**Why special handling is needed:** Geometry from different coordinate spaces, rotations, or page frames cannot safely be compared as if it shared one coordinate system.

**Required behavior:** Preserve coordinate-system identity and applicable page transform context. Do not compare or combine measurements until their coordinate relationship is established. Use PD-00 for page-level coordinate and transformation concerns.

**Priority:** A — prevent invalid geometric comparisons.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve rawdict geometry, layout-derived boxes, coordinate context and source references as distinct measurements; avoid mixing coordinate spaces or discarding useful measurements. |
| **B — Targeted follow-up** | Derive baseline, alignment or relative-position assessments only where native measurements do not already provide the needed fact and the direction/writing mode/coordinate transform are known. |
| **C — Post-production if demonstrated** | Build font-metric reconstruction, generalized typographic classification, or broad visual geometry adjudication. |

## 4. Canonical geometry requirements

- Preserve direct source geometry and layout-derived geometry separately, each with its coordinate-system identity.
- Keep measured bounds, origins and derived relationships distinguishable.
- Retain page/source references for every geometry observation.
- Record any coordinate transformation used to compare measurements.
- Do not encode semantic roles solely from geometric thresholds.
- Preserve unavailable or incomparable geometry as such; do not substitute guessed values.

Reuse existing geometry and provenance contracts where sufficient. This SD does not authorize a new geometry model.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Framework geometry passes through | Native bounds and coordinate context are retained. |
| Coordinate systems are not mixed | Comparisons across page frames/rotations require a verified transform. |
| Relative geometry is reproducible | Derived alignment/displacement follows from preserved source measurements. |
| Semantic roles are not guessed | Superscript/subscript or other roles remain unresolved when geometry is insufficient. |
| Missing geometry remains explicit | Unavailable measurements are not replaced by zero or fabricated bounds. |
| Provenance survives | Every measurement and derived relationship traces to its source page elements. |

Validation must include ordinary aligned text, varied font sizes, vertical displacement, rotated pages and unavailable geometry. Numeric proximity alone is not proof of semantic correctness.

## 6. Open questions

## 6. Decisions and bounded deferrals

1. Direct PyMuPDF page text geometry is expressed in MuPDF page coordinates: origin at the top-left, x increasing rightward and y increasing downward. It is not automatically rotated to match the displayed `Page.rect` on a rotated page.
2. Preserve raw character/span/line measurements and page geometry. Character-level geometry remains source evidence even when canonical visible content uses span- or block-level nodes; retain the source reference needed to recover it.
3. An axis-aligned `bbox` is not an oriented text outline. Use a recovered `Quad` where rotation or non-horizontal text makes the distinction material.
4. A baseline is a direction-aware relationship. A single y-coordinate comparison is only meaningful for compatible horizontal lines; do not apply it to rotated or vertical writing.
5. Semantic classifications (superscript, subscript, footnote, heading, equation role) are not established by geometry alone. PD-06/PD-07 and the relevant structural problem own those interpretations.
6. Do not normalize or rewrite the source PDF's page rotation to simplify geometry. Preserve the source rotation and use the documented matrices for explicit coordinate conversion.

## 7. Adversarial review: geometry APIs and coordinate correctness

### 7.1 Native geometry fields and their limits

- In `Page.get_text("rawdict")`, each character provides `origin` (the character's left baseline point) and `bbox` (an axis-aligned character rectangle); the owning line provides `dir` and `wmode`. The span provides a bbox, origin, font, size, ascender and descender context.
- In `Page.get_text("dict")`, spans provide text and the same general span-level geometry/formatting context, but no per-character positions.
- `Page.get_texttrace()` provides lower-level span/character geometry, font-relative glyph IDs, `dir`, `wmode`, `bidi`, font metrics and paint sequence. Its spans are not necessarily visual lines. In PyMuPDF 2.1 a character-bbox height issue was fixed; record the actual runtime version and do not compare historical trace geometry across versions as if identical.
- `bbox` is a convenient enclosing rectangle, not a rotated text quadrilateral. For oriented geometry, use `pymupdf.recover_char_quad(line["dir"], span, char)`, `recover_span_quad(...)` or `recover_line_quad(...)` with the original owning line/span data. These recover functions do not establish semantic relationships; they provide a more faithful geometric shape.
- `Page.get_bboxlog()` can provide page paint-order bounding boxes for text, images and paths. Its sequence index corresponds to `seqno` in `get_texttrace()` and drawing records; intersecting later-painted objects can help explain occlusion. It is diagnostic evidence, not a reason to delete covered text.

### 7.2 Coordinate systems must be explicit

Keep these coordinate spaces distinct:

1. **MuPDF page coordinates:** text extraction geometry uses top-left origin, positive y downward, and normally the unrotated page coordinate frame.
2. **PDF user space:** PDF object coordinates use a different origin/orientation. `Page.transformation_matrix` converts PDF coordinates to MuPDF coordinates; its inverse converts back.
3. **Rotated display coordinates:** `Page.rotation_matrix` converts unrotated page coordinates to rotated coordinates; `Page.derotation_matrix` performs the inverse. `Page.rect` reflects page rotation, while most returned text coordinates do not.
4. **Rendered pixel coordinates:** `Page.get_pixmap()` coordinates require the render scale (`dpi / 72`) and rotation transform. A crop/vision measurement must be transformed back before comparison with rawdict geometry.
5. **Layout JSON page boxes:** PyMuPDF 2.2 documents these as point coordinates from the top-left of the unrotated page. Keep them separately identified and verify alignment against direct rawdict coordinates for the exact runtime build.

Also retain relevant page boxes (`mediabox`, `cropbox`, `Page.rect`), page rotation, and capture clip. Do not assume the cropbox, mediabox and rotated page rectangle are interchangeable. A coordinate comparison is invalid until both measurements are in the same space and use the same page frame.

### 7.3 Direction-aware baseline and alignment interpretation

`origin` is a point on the baseline, not a complete baseline segment. For a line, use its `dir` unit vector and `wmode` to interpret the writing direction. Horizontal, rotated and vertical lines require different comparison logic. For characters on the same line, relative position should be evaluated along and perpendicular to the line direction, not by sorting or thresholding raw x/y values alone. Bidirectional text also carries `bidi` information; geometric left-to-right order is not necessarily logical character order.

Font `size`, `ascender` and `descender` help explain glyph extents but do not by themselves prove baseline identity or semantic role. Text-trace font flags do not provide a reliable semantic superscript flag. Preserve measurements first; classify only with corroborating context.

### 7.4 Geometry use cases that must be qualified

- Horizontal text at multiple font sizes, mixed fonts and mixed baselines.
- Rotated text at arbitrary angles and vertical writing (`wmode=1`).
- Right-to-left and mixed bidirectional runs.
- Superscripts, subscripts, inline equations, footnote markers and stacked notation.
- Text with skewed/rotated quads whose axis-aligned bboxes overlap misleadingly.
- Pages with non-zero cropbox offsets, differing media/crop boxes, 90/180/270 degree rotation and transformed PDF coordinates.
- Text partially outside the visible crop, clipped text, duplicate overlays, OCR layers and later-painted objects covering earlier text.
- Missing, degenerate, zero-area or non-finite geometry; these must remain unavailable/invalid rather than replaced by zero rectangles.

## 8. Validation additions

Use representative actual PDFs and independently inspect the rendered source. For each geometry assertion:

1. Record the source coordinate space, page boxes, rotation, extraction clip and runtime version.
2. Compare rawdict character/span/line bounds and origins with recovered quads where text is rotated or vertical.
3. Verify transforms between PDF, unrotated MuPDF, rotated display and pixel spaces in both directions using known page landmarks.
4. Verify baseline/alignment calculations against direction and writing mode, including rotated, vertical and bidirectional text.
5. Compare layout JSON boxes with direct page geometry without treating a classifier box as a replacement for character geometry.
6. Confirm missing/invalid geometry remains explicit and does not become a fabricated point, zero-size rectangle or plausible default.
7. Verify geometry and source references survive canonical serialization/reload and can locate the same source region for student review.

Do not use geometry-only assertions to claim superscript/subscript or semantic roles. Test both supported and ambiguous cases; retain ambiguity when evidence is insufficient.

## 9. PyMuPDF references

- [TextPage geometry fields and line direction](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Page coordinate and rotation matrices](https://pymupdf.readthedocs.io/en/latest/page.html)
- [PyMuPDF grounding and coordinate conversions](https://pymupdf.readthedocs.io/en/latest/grounding.html)
- [recover_char_quad(), recover_span_quad() and recover_line_quad()](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [get_texttrace() and get_bboxlog()](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [PyMuPDF 2.2 change log](https://pymupdf.readthedocs.io/en/latest/changes.html)

