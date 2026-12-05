# SD-07 — Mathematical Expression Structure

> **Working Solution Design — 2026-12-05**
>
> This SD defines the limits and targeted handling for mathematical structures not already represented by the selected framework. It does not authorize a general-purpose equation parser or PDF graphics reconstruction engine.

## Design status

| Field | Value |
|---|---|
| Solution Design | SD-07 |
| Parent Problem Definition | PD-07 — Mathematical Expression Structure |
| Group | Mathematical Reconstruction (PD-05–PD-09) |
| Status | Proposed; framework capability review performed; validation and open questions remain |
| Implementation | No production changes authorized |

## 1. Problem context and evidence boundary

PD-07 covers structures such as fractions, radicals, exponents, indices, summations, integrals, matrices, operators, delimiters and multi-line expressions.

PyMuPDF exposes the ingredients from which some relationships may be investigated: extracted characters and text hierarchy, character/span geometry and direction, font information, text trace, vector drawing paths/commands, and image observations. It does not expose a mathematical expression tree, MathML, numerator/denominator roles, radical scope, operator binding, matrix cell relationships or a general equation-layout interpretation.

The reader should preserve structures already supplied by the selected framework. It should only add special handling where that output demonstrably lacks a relationship required by the canonical document.

## 2. PyMuPDF capabilities relevant to this problem

- `rawdict`: individual extracted characters with geometry, nested in text lines/spans.
- `dict`: span text, font/style properties, origins and bounds.
- `get_texttrace()`: lower-level character/glyph observations, direction, sequence and font context.
- `get_drawings()` / `get_cdrawings()`: vector paths and commands that may represent fraction bars, radical strokes, arrows, delimiters or other marks.
- Image APIs: image placement/metadata and, where requested, image payload access.
- `get_text("blocks")` and related formats: text block order/geometry, not mathematical grouping.

None of these APIs identifies the semantic role of a path or assembles a mathematical expression tree.

## 3. Required handling

### UC-01 — Framework supplies usable mathematical structure

**Why special handling is not needed:** The framework already represents the expression and its component relationships.

**Required behavior:** Preserve that structure and its source mapping. Do not rebuild it from lower-level PyMuPDF observations.

**Priority:** A — pass-through.

### UC-02 — Structure is represented by text characters and relative placement

**Why special handling is needed:** Fractions, exponents, indices, matrices and aligned notation may be distributed across text spans or lines.

**Required behavior:** Use existing framework relationships first. If a required relationship is absent, retain the relevant text elements and geometry and derive only the narrowly demonstrated relationship. Keep derived structure distinct from source observations and preserve ambiguity where multiple interpretations remain possible.

**Priority:** B — targeted structure recovery.

### UC-03 — A structural mark is represented by vector drawing or image content

**Why special handling is needed:** Fraction bars, radical strokes, arrows and delimiters may not appear in extracted text.

**Required behavior:** Preserve the relevant path/image observation and its geometry. Interpret it as a mathematical component only when its relationship to nearby text is supported. Do not synthesize a Unicode character or structural node solely because a line or curve is nearby.

**Priority:** A — preserve non-text evidence; B for interpretation.

### UC-04 — Complex or ambiguous expression structure

**Why special handling is needed:** Nested fractions/radicals, large operators, matrices, piecewise expressions and multi-line equations can admit multiple structural readings from geometry alone.

**Required behavior:** Preserve component order, source references and spatial relationships. Represent only relationships established by the framework or corroborating evidence. Leave unresolved structure explicit rather than emitting a plausible but unsupported expression tree.

**Priority:** B — targeted handling; C for generalized parsing.

### 3.1 ABC delivery priority

| Priority | Required scope |
|---|---|
| **A — Initial reader** | Preserve framework structure, text/glyph observations, relevant vector/image evidence and provenance. |
| **B — Targeted follow-up** | Recover specific missing relationships needed by canonical consumers when source evidence is sufficient. |
| **C — Post-production if demonstrated** | General equation parsing, broad symbolic reasoning or reconstruction of arbitrary vector mathematics. |

## 4. Canonical requirements

- Preserve framework-provided expression structure and component relationships.
- Retain source references for text and non-text components.
- Keep observed components distinct from derived mathematical roles.
- Preserve component ordering and geometry where they affect structure.
- Represent unavailable or ambiguous relationships explicitly.
- Reuse existing canonical structure/provenance contracts where sufficient; no general expression AST is authorized by this SD.

## 5. Validation requirements

| Requirement | Test evidence |
|---|---|
| Framework structure passes through | Existing component relationships are retained without duplicate interpretation. |
| Text-based structures remain traceable | Fractions, indices and operators retain their source text and geometry. |
| Graphic marks are preserved | Vector/image components remain available even when not extracted as text. |
| Semantic roles require evidence | Nearby lines/curves are not automatically assigned fraction/radical/operator roles. |
| Complex structures do not get guessed | Ambiguous nested or multi-line structures remain unresolved. |
| Provenance survives | Every emitted component/relationship traces to framework or source observations. |

Validation must cover fractions, radicals, superscripts/subscripts, summations/integrals, matrices, delimiters, vector arrows and multi-line expressions, including ambiguous and graphical cases.

## 6. Open questions

1. Which mathematical structures does the selected framework actually emit, and in what representation?
2. Which missing structures are required by the initial canonical document consumers?
3. Can the required gaps be addressed with a small set of evidence-backed rules, or do they require a separate capability decision?

## 7. PyMuPDF references

- [TextPage and extraction hierarchy](https://pymupdf.readthedocs.io/en/latest/textpage.html)
- [Text extraction details](https://pymupdf.readthedocs.io/en/latest/app1.html)
- [Page text, drawing and image APIs](https://pymupdf.readthedocs.io/en/latest/page.html)
- [Low-level text trace](https://pymupdf.readthedocs.io/en/latest/functions.html)
- [Text extraction flags](https://pymupdf.readthedocs.io/en/latest/vars.html)

The repository declares `pymupdf>=1.28.0`, not an exact version. Confirm the resolved runtime version and its API behavior before implementation; these references describe the documented framework surface and are not a substitute for that check.
