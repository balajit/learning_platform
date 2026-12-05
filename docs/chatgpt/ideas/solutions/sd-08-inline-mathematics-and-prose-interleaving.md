# SD-08 — Inline Mathematics and Prose Interleaving

> **Working Solution Design — 2026-12-05**
>
> This SD defines how inline mathematical content remains in its sentence context. It does not define a new prose segmenter or math expression parser.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-08 |
| Parent Problem Definition | PD-08 — Inline Mathematics and Prose Interleaving |
| Group | Mathematical Reconstruction (PD-05–PD-09) |
| Status | Proposed; framework capability review performed; validation and open questions remain |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-08 asks how sentences containing mathematics retain prose order, mathematical structure, character relationships and expression position.

PyMuPDF exposes ordered text observations in its TextPage hierarchy, character/span geometry and text direction, and low-level text trace sequence information. Its native text extraction does not itself identify inline math boundaries or provide a semantic mixed prose/math sequence.

The selected framework's mixed-content representation is primary. PyMuPDF should be used only to preserve source correspondence or resolve a demonstrated gap. A symbol or font change does not, by itself, establish the start or end of inline mathematics.

## 2. PyMuPDF capabilities relevant to this problem

- `get_text("dict")` provides text blocks, lines and spans with font/style and geometry.
- `get_text("rawdict")` provides character-level text and geometry.
- `get_texttrace()` provides low-level character sequence and geometry, but its sequence is not a semantic sentence or inline-math sequence.
- `sort=True` offers coordinate-based ordering behavior; it does not identify math/prose boundaries.
- Drawings and images can occupy positions within a sentence flow without appearing as text characters.

PyMuPDF does not expose inline-math delimiters, sentence-level semantic boundaries or a mixed-content math/prose object model.

## 3. Required handling

### UC-01 — Framework preserves inline math in sentence context

**Why special handling is not needed:** The framework already supplies ordered mixed content or a faithful text representation.

**Required behavior:** Preserve its sequence, expression representation and source references. Do not split or reassemble the sentence using PyMuPDF.

**Priority:** A — pass-through.

### UC-02 — Math and prose are flattened into one text sequence

**Why special handling is needed:** Flattening can lose the distinction between prose and expression structure, while extracting math separately can lose its position in the sentence.

**Required behavior:** Preserve the original ordered elements and identify the expression as a nested or referenced segment only where the framework or corroborating evidence establishes the boundary. Keep the surrounding prose before and after it in sequence.

**Priority:** B — targeted handling.

### UC-03 — Inline expression contains non-text components

**Why special handling is needed:** A symbol, fraction bar, radical or other expression component may be drawn graphically between text elements.

**Required behavior:** Retain the drawing/image source reference and its position relative to the sentence elements. Do not replace it with guessed text or detach it from the sentence.

**Priority:** A — preserve the mixed source sequence.

### UC-04 — Boundary between prose and mathematics is ambiguous

**Why special handling is needed:** Variables, units, numbers, punctuation and ordinary symbols may be part of prose or notation.

**Required behavior:** Use framework classification and surrounding structure. Do not split at every operator, italic span or font change. Preserve an unresolved boundary where evidence is insufficient.

**Priority:** A — avoid destructive segmentation.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve framework sequence, source text, math representation and non-text references without flattening or detaching content. |
| **B — Targeted follow-up** | Restore a missing inline boundary or source relationship only when supported by evidence. |
| **C — Post-production if demonstrated** | General semantic sentence/math boundary detection. |

## 4. Canonical requirements

- Preserve prose order around each inline expression.
- Retain the expression as a framework-provided structure or source-linked segment where available.
- Keep original text and source element boundaries recoverable.
- Preserve graphical expression components and their position in the mixed sequence.
- Do not force ambiguous content into prose or mathematics.
- Reuse existing canonical mixed-content and provenance contracts; no parallel sentence model is authorized.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Framework mixed content passes through | Existing inline math position and representation are retained. |
| Sentence order survives | Prose before, within and after expressions remains ordered. |
| Expression is not detached | Math segment remains linked to its sentence and source location. |
| Graphic components survive | Non-text expression marks retain source references and position. |
| Boundaries are not guessed | Ambiguous variables, units and symbols remain unresolved. |
| Provenance survives | Each mixed-content element maps to framework/source observations. |

Validation must include simple inline variables, multi-character expressions, fractions/radicals, units, punctuation adjacent to math, and ambiguous symbol sequences.

## 6. Open questions

1. Does the selected framework expose a mixed-content sequence or only flattened text plus separate math elements?
2. What is the smallest existing canonical construct that can preserve inline expression position without adding a parallel model?
3. Which inline boundaries are already established by the framework, and which remain genuinely unresolved?

## 7. PyMuPDF references

- [TextPage and extraction hierarchy](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text extraction details](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Page text, drawing and image APIs](https://pymupdf.readthedocs.io/en/latest/page.html)
- [Low-level text trace](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Text extraction flags](https://pymupdf.readthedocs.io/en/latest/vars.html)

The repository declares `pymupdf>=1.28.0`, not an exact version. Confirm the resolved runtime version and its API behavior before implementation; these references describe the documented framework surface and are not a substitute for that check.
