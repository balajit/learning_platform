# SD-05 — Mathematical Content Recognition

> **Working Solution Design — 2026-12-05**
>
> This SD defines the math-specific handling the reader may need beyond PyMuPDF's native observations. It does not define a mathematical OCR system, formula classifier, or expression parser.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-05 |
| Parent Problem Definition | PD-05 — Mathematical Content Recognition |
| Group | Mathematical Reconstruction (PD-05–PD-09) |
| Status | Proposed; framework capability review performed; validation and open questions remain |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-05 asks how mathematical content can be distinguished from ordinary prose without losing its relationship to surrounding text.

PyMuPDF exposes text as blocks, lines, spans and (with `rawdict`) characters; it also exposes text geometry, font/style properties, lower-level text trace information, images and vector drawings. These are observations, not a native mathematical-content classification or expression model.

The reader must first use the selected framework's result where it already identifies usable content. PyMuPDF observations are supporting evidence for gaps the framework does not resolve. A symbol, font, coordinate pattern or drawing is not by itself proof that a region is mathematics.

## 2. PyMuPDF capabilities relevant to this problem

- `Page.get_text("dict")` provides text blocks, lines and spans with text, font/style properties and geometry.
- `Page.get_text("rawdict")` exposes individual extracted characters and their geometry.
- `Page.get_texttrace()` exposes lower-level character observations including Unicode, glyph ID, origin, bbox, font, size, direction, sequence number and visibility-related properties.
- `Page.get_drawings()` / `get_cdrawings()` expose vector paths and drawing commands; vector content can therefore be present without corresponding text characters.
- Image extraction APIs expose image placement and metadata; image payload or visual inspection may be needed to understand image-only content.

These APIs do not provide a mathematical expression tree, MathML, semantic operator relationships, or a general math-region classifier. PyMuPDF's extraction hierarchy is not a mathematical hierarchy.

## 3. Required handling

### UC-01 — Framework already identifies and preserves a math region

**Why special handling is not needed:** The framework supplies a usable math region and its source relationship.

**Required behavior:** Preserve its math representation, placement and source references. Do not reclassify or reconstruct it from PyMuPDF merely to create a second interpretation.

**Priority:** A — pass-through.

### UC-02 — Mathematical content is extracted as ordinary text

**Why special handling is needed:** Operators, variables, constants and notation may appear in ordinary text spans with no math classification.

**Required behavior:** Use framework classification first. Where absent, use the surrounding text and available text/geometry evidence only to identify a candidate math region. Keep the classification qualified unless the evidence establishes it; preserve the original text sequence and source elements.

**Priority:** B — targeted classification only where canonical output requires it.

### UC-03 — Visible mathematical marks are not text characters

**Why special handling is needed:** A fraction bar, radical stroke, arrow, integral contour or other mark may be represented by vector paths or an image rather than extracted text.

**Required behavior:** Do not fabricate characters for non-text marks. Retain the relevant drawing/image observations and their page geometry. Route their structural interpretation to PD-07; retain uncertainty if the evidence does not establish their role.

**Priority:** A — prevent loss or fabricated text.

### UC-04 — A symbol or short sequence is ambiguous between prose and mathematics

**Why special handling is needed:** Individual symbols, letters, punctuation and numeric sequences can occur in both contexts.

**Required behavior:** Do not classify from a symbol whitelist or typography alone. Use the surrounding expression and framework context; otherwise preserve the content without asserting a math classification.

**Priority:** A — avoid false-positive math regions.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve framework math identification where supplied, original text, non-text drawing/image evidence and source references. Do not invent math semantics. |
| **B — Targeted follow-up** | Identify candidate math regions only for demonstrated framework gaps, using corroborating source observations. |
| **C — Post-production if demonstrated** | General-purpose mathematical OCR, broad formula classification or semantic parsing. |

## 4. Canonical requirements

- Preserve the framework's math representation and source references where available.
- Keep original extracted text and non-text graphical observations recoverable.
- Distinguish framework classification from reader-derived candidate classification.
- Preserve the relationship and position of math regions relative to surrounding content.
- Represent unresolved classification explicitly; do not force every symbol sequence into prose or mathematics.

Reuse existing canonical content and provenance contracts where sufficient. This SD does not authorize a new general math model.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Framework result passes through | Existing math classification/representation is retained without duplicate reconstruction. |
| Ordinary prose is not misclassified | Mathematical-looking letters, numbers and punctuation in prose remain prose where appropriate. |
| Text-based math remains recoverable | Extracted characters and their order are preserved. |
| Non-text marks are not fabricated | Vector/image observations remain distinct from extracted characters. |
| Ambiguity remains explicit | Insufficient evidence does not create an asserted math region. |
| Provenance survives | Every candidate region traces to framework elements and/or PyMuPDF observations. |

Validation must cover ordinary prose, inline and display math, symbol-heavy text, and math marks represented as graphics. Plausible-looking classification is not proof.

## 6. Open questions

1. Which math identification and representation does the selected document framework actually provide, and what source references does it retain?
2. What is the minimum canonical indication for a candidate math region when no expression structure can be established?
3. Which PyMuPDF observations are available in the reader's normal path, and which require targeted extraction?

## 7. PyMuPDF references

- [TextPage and extraction hierarchy](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text extraction details](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Page text, drawing and image APIs](https://pymupdf.readthedocs.io/en/latest/page.html)
- [Low-level text trace](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Text extraction flags](https://pymupdf.readthedocs.io/en/latest/vars.html)

The repository declares `pymupdf>=1.28.0`, not an exact version. Confirm the resolved runtime version and its API behavior before implementation; these references describe the documented framework surface and are not a substitute for that check.
